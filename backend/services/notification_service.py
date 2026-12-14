"""
SMARTDEPT - Centralised Notification Delivery Service
- Persists conflict & operational notifications to PostgreSQL `notifications`
  and `notification_recipients` tables.
- Enforces strict role-based recipient routing (never sends faculty workload,
  internal budget, or HOD approval alerts to students).
- Deduplicates notifications for existing unresolved conflicts.
- Supports optional SMTP alert delivery without affecting OTP authentication.
"""
import json
import logging
from typing import Iterable, List, Optional, Set
from email.mime.text import MIMEText

import aiosmtplib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models import (
    Activity,
    ConflictRecord,
    DepartmentEvent,
    EventParticipant,
    Faculty,
    Notification,
    NotificationRecipient,
    Student,
    User,
    UserRole,
)

logger = logging.getLogger("smartdept.notifications")


def _severity_to_notif_type(severity: str) -> str:
    sev = (severity or "INFO").upper()
    if sev == "CRITICAL":
        return "danger"
    if sev in ("HIGH", "MEDIUM"):
        return "warning"
    return "info"


async def _send_optional_alert_email(recipient_email: str, title: str, message: str) -> None:
    """Best-effort SMTP email for CRITICAL/HIGH alerts when SMTP is configured."""
    settings = get_settings()
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        return
    try:
        msg = MIMEText(f"SmartDept Alert\n\n{title}\n\n{message}\n", "plain")
        msg["Subject"] = f"[SmartDept Alert] {title}"
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = recipient_email
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=True,
        )
    except Exception as exc:
        logger.warning("Optional notification email failed for %s: %s", recipient_email, exc)


async def resolve_conflict_recipients(
    db: AsyncSession,
    conflict: ConflictRecord,
    activities_by_id: dict,
    users: List[User],
    faculty_rows: List[Faculty],
) -> Set[User]:
    """
    Determines exact affected User rows for a conflict according to role isolation rules:
      - ADMIN: sees all operational conflicts.
      - HOD: sees all department-wide operational conflicts.
      - FACULTY: sees conflicts affecting their assigned activities or their faculty record.
      - STUDENT: NEVER sees confidential faculty workload, budget, or internal HOD approvals.
                 Only sees public scheduling/venue/participation alerts on their registered activities.
    """
    recipients: Set[User] = set()
    try:
        act_ids = json.loads(conflict.affected_activity_ids or "[]")
    except Exception:
        act_ids = []

    affected_acts: List[Activity] = [activities_by_id[aid] for aid in act_ids if aid in activities_by_id]
    fac_by_id = {f.id: f for f in faculty_rows}

    # Matched coordinator emails/names/user_ids on affected activities
    coord_user_ids = set()
    coord_emails = set()
    coord_names = set()
    if conflict.affected_faculty_id and conflict.affected_faculty_id in fac_by_id:
        f = fac_by_id[conflict.affected_faculty_id]
        if f.user_id:
            coord_user_ids.add(f.user_id)
        if f.email:
            coord_emails.add(f.email.lower())
        coord_names.add(f.name.lower())

    for a in affected_acts:
        if a.coordinator_faculty_id and a.coordinator_faculty_id in fac_by_id:
            f = fac_by_id[a.coordinator_faculty_id]
            if f.user_id:
                coord_user_ids.add(f.user_id)
            if f.email:
                coord_emails.add(f.email.lower())
            coord_names.add(f.name.lower())
        if a.coordinator_email:
            coord_emails.add(a.coordinator_email.lower())
        if a.coordinator:
            coord_names.add(a.coordinator.lower())

    # Registered student user_ids on affected activities (ONLY for student-visible alerts)
    student_user_ids = set()
    if conflict.conflict_type in ("PARTICIPATION", "VENUE", "SCHEDULING") and act_ids:
        part_rows = (
            await db.execute(
                select(Student.user_id)
                .join(EventParticipant, EventParticipant.student_id == Student.id)
                .join(DepartmentEvent, DepartmentEvent.id == EventParticipant.event_id)
                .where(
                    DepartmentEvent.activity_id.in_(act_ids),
                    Student.user_id.isnot(None),
                )
            )
        ).scalars().all()
        student_user_ids.update(part_rows)

    for u in users:
        if not u.is_active:
            continue
        if u.role in (UserRole.ADMIN, UserRole.HOD):
            recipients.add(u)
        elif u.role == UserRole.FACULTY:
            if (
                u.id in coord_user_ids
                or u.email.lower() in coord_emails
                or u.name.lower() in coord_names
            ):
                recipients.add(u)
        elif u.role == UserRole.STUDENT:
            # Students only receive alerts for registered events and NEVER budget/faculty/approval internals
            if conflict.conflict_type in ("PARTICIPATION", "VENUE", "SCHEDULING") and u.id in student_user_ids:
                recipients.add(u)

    return recipients


async def dispatch_conflict_notification(
    db: AsyncSession,
    conflict: ConflictRecord,
    activities_by_id: dict,
    users: List[User],
    faculty_rows: List[Faculty],
) -> Optional[Notification]:
    """
    Creates one persistent Notification + NotificationRecipient rows for a NEW active conflict.
    Idempotent guard: skips if a notification already exists for `conflict.id`.
    """
    existing = (
        await db.execute(
            select(Notification).where(Notification.related_conflict_id == conflict.id)
        )
    ).scalar_one_or_none()
    if existing:
        return None

    recipients = await resolve_conflict_recipients(db, conflict, activities_by_id, users, faculty_rows)
    if not recipients:
        return None

    try:
        act_ids = json.loads(conflict.affected_activity_ids or "[]")
    except Exception:
        act_ids = []
    primary_act_id = act_ids[0] if act_ids and act_ids[0] in activities_by_id else None

    notif = Notification(
        target_role=None,  # Scoped strictly via notification_recipients per user
        user_id=None,
        title=f"[{conflict.severity}] {conflict.title}",
        message=f"{conflict.description} Action: {conflict.recommended_action}",
        notif_type=_severity_to_notif_type(conflict.severity),
        severity=conflict.severity,
        category=conflict.conflict_type,
        related_activity_id=primary_act_id,
        related_conflict_id=conflict.id,
        action_destination="ai-insights",
        is_read=False,
        time_label="Just now",
    )
    db.add(notif)
    await db.flush()

    for u in recipients:
        db.add(
            NotificationRecipient(
                notification_id=notif.id,
                user_id=u.id,
                is_read=False,
            )
        )

    # Optional email alert for CRITICAL conflicts if SMTP is configured
    if conflict.severity == "CRITICAL":
        for u in recipients:
            if u.role in (UserRole.HOD, UserRole.ADMIN):
                await _send_optional_alert_email(u.email, notif.title, notif.message)

    return notif


async def dispatch_activity_event_notification(
    db: AsyncSession,
    activity: Activity,
    title: str,
    message: str,
    severity: str = "INFO",
    category: str = "SCHEDULE",
    include_students: bool = True,
) -> Optional[Notification]:
    """
    Dispatches persistent notifications for activity schedule/venue/status changes
    to assigned faculty, HOD, Admin, and (when appropriate) registered students.
    """
    users = (await db.execute(select(User).where(User.is_active == True))).scalars().all()
    student_user_ids = set()
    if include_students:
        rows = (
            await db.execute(
                select(Student.user_id)
                .join(EventParticipant, EventParticipant.student_id == Student.id)
                .join(DepartmentEvent, DepartmentEvent.id == EventParticipant.event_id)
                .where(DepartmentEvent.activity_id == activity.id, Student.user_id.isnot(None))
            )
        ).scalars().all()
        student_user_ids.update(rows)

    recipients: Set[User] = set()
    for u in users:
        if u.role in (UserRole.ADMIN, UserRole.HOD):
            recipients.add(u)
        elif u.role == UserRole.FACULTY:
            if (activity.coordinator_email and u.email.lower() == activity.coordinator_email.lower()) or (
                activity.coordinator and u.name.lower() in activity.coordinator.lower()
            ):
                recipients.add(u)
        elif u.role == UserRole.STUDENT and include_students:
            # Notify students enrolled in the activity (or all CSE students for department-wide announcements)
            if u.id in student_user_ids or activity.department_id == u.department_id:
                recipients.add(u)

    if not recipients:
        return None

    notif = Notification(
        target_role=None,
        title=title,
        message=message,
        notif_type=_severity_to_notif_type(severity),
        severity=severity,
        category=category,
        related_activity_id=activity.id,
        action_destination="activities",
        is_read=False,
        time_label="Just now",
    )
    db.add(notif)
    await db.flush()

    for u in recipients:
        db.add(NotificationRecipient(notification_id=notif.id, user_id=u.id, is_read=False))
    return notif
