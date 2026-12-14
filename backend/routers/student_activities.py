"""
SMARTDEPT Backend - Student-Only Activity Registration Router
Strictly restricted to authenticated STUDENT accounts.
Endpoints:
  GET    /api/student/profile
  GET    /api/student/activities
  GET    /api/student/activities/{activity_id}
  POST   /api/student/activities/{activity_id}/register
  DELETE /api/student/activities/{activity_id}/register
  GET    /api/student/my-registrations
"""
from datetime import datetime, timezone
import json
import random
import re
from typing import Annotated, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from dependencies import require_roles
from models import (
    Activity,
    ActivityRegistration,
    AuditLog,
    Department,
    DepartmentEvent,
    Notification,
    NotificationRecipient,
    Student,
    User,
    UserRole,
)
from schemas import (
    DepartmentEventPublic,
    StudentAvailableActivityPublic,
    StudentRegistrationPublic,
)
from services.conflict_engine import run_conflict_scan

router = APIRouter(prefix="/api/student", tags=["Student Activity Registration"])

PUBLISHED_STATUSES = {"Approved", "Scheduled", "Ongoing", "Completed"}
OPEN_FOR_REGISTRATION_STATUSES = {"Approved", "Scheduled", "Ongoing"}

DEPT_KEYWORDS = {
    "DEPT-CSE": ("cse", "computer science"),
    "DEPT-ISE": ("ise", "information science"),
    "DEPT-ECE": ("ece", "electronics"),
    "DEPT-AIDS": ("aids", "ai & ds", "artificial intelligence"),
    "DEPT-CYB": ("cyb", "cybersecurity", "cyber security"),
}

YEAR_ALIASES = {
    "1st": ("1st", "first year", "i year"),
    "2nd": ("2nd", "second year", "ii year"),
    "3rd": ("3rd", "third year", "iii year"),
    "4th": ("4th", "fourth year", "iv year", "final year"),
}


async def _resolve_authenticated_student(db: AsyncSession, current_user: User) -> Student:
    """Fetch the Student record bound to the authenticated STUDENT user without manual form input."""
    student = (
        await db.execute(select(Student).where(Student.user_id == current_user.id))
    ).scalar_one_or_none()
    if not student and current_user.email:
        student = (
            await db.execute(
                select(Student).where(func.lower(Student.email) == current_user.email.lower())
            )
        ).scalar_one_or_none()
        if student and student.user_id is None:
            student.user_id = current_user.id
            await db.flush()

    if not student:
        usn = (current_user.usn_or_employee_id or "").strip().upper()
        if not usn:
            raise HTTPException(
                status_code=404,
                detail="No student profile is linked to this account. Contact the department administrator.",
            )
        student = Student(
            user_id=current_user.id,
            department_id=current_user.department_id or "DEPT-CSE",
            usn=usn,
            name=current_user.name,
            email=current_user.email.lower(),
            academic_year="1st Year",
            activity_points=0,
            points_required=400,
        )
        db.add(student)
        await db.flush()
    return student


def _extract_year_token(text: Optional[str]) -> Optional[str]:
    low = (text or "").lower()
    for canon, aliases in YEAR_ALIASES.items():
        if any(a in low for a in aliases):
            return canon
    return None


def _check_student_eligibility(
    act: Activity,
    student: Student,
    dept_names: dict,
) -> Tuple[bool, Optional[str]]:
    """Validate department & academic year eligibility against activity configuration."""
    target_text = f"{act.target_students or ''} {act.eligibility or ''}".strip()
    low = target_text.lower()

    # Non-student / faculty-only guard
    if ("faculty" in low or "board of studies" in low) and "student" not in low:
        return False, "This activity is intended only for faculty and staff members."

    # Department check
    open_all_depts = any(
        phrase in low
        for phrase in (
            "all engineering",
            "all department",
            "all departments",
            "all ug",
            "inter-department",
            "open to all students",
        )
    )
    if not open_all_depts:
        mentioned_depts = {
            dept_id
            for dept_id, kws in DEPT_KEYWORDS.items()
            if any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in kws)
        }
        if mentioned_depts and student.department_id not in mentioned_depts:
            allowed_labels = [dept_names.get(d, d.replace("DEPT-", "")) for d in sorted(mentioned_depts)]
            return False, f"Restricted to {', '.join(allowed_labels)} students."

    # Academic year check
    allowed_years = {
        canon
        for canon, aliases in YEAR_ALIASES.items()
        if any(re.search(rf"\b{re.escape(a)}\b", low) for a in aliases)
    }
    if allowed_years and student.academic_year:
        stu_year = _extract_year_token(student.academic_year)
        if stu_year and stu_year not in allowed_years:
            return False, f"Restricted to {', '.join(sorted(allowed_years))} Year students."

    return True, None


def _compute_registration_state(
    act: Activity,
    reg: Optional[ActivityRegistration],
    eligible: bool,
    elig_reason: Optional[str],
    now_utc: datetime,
) -> dict:
    is_published = act.status in PUBLISHED_STATUSES and (act.lifecycle_stage or "").lower() != "draft"
    deadline_passed = bool(act.registration_deadline and now_utc > act.registration_deadline)
    is_closed = (
        not is_published
        or act.status not in OPEN_FOR_REGISTRATION_STATUSES
        or not act.registration_open
        or deadline_passed
    )
    max_cap = act.max_participants or 0
    enrolled = act.enrolled_count or 0
    is_full = max_cap > 0 and enrolled >= max_cap
    available_seats = max(0, max_cap - enrolled) if max_cap > 0 else None

    if is_closed:
        reg_status = "Closed"
    elif is_full:
        reg_status = "Full"
    else:
        reg_status = "Open"

    is_registered = bool(reg and reg.status == "Registered")

    cannot_reason = None
    if is_registered:
        cannot_reason = "Already registered."
    elif not is_published:
        cannot_reason = "Activity is not published for student registration."
    elif not act.registration_open:
        cannot_reason = "Registration has been closed by the coordinator."
    elif act.status not in OPEN_FOR_REGISTRATION_STATUSES:
        cannot_reason = f"Registration is closed because activity status is '{act.status}'."
    elif deadline_passed:
        cannot_reason = "Registration deadline has passed."
    elif not eligible:
        cannot_reason = elig_reason or "You do not meet the eligibility criteria."
    elif is_full:
        cannot_reason = "Maximum participant capacity reached (Full)."

    can_register = (not is_registered) and (cannot_reason is None)
    can_cancel = bool(
        is_registered
        and act.cancellation_allowed
        and act.status not in ("Completed", "Ongoing", "Cancelled")
        and not deadline_passed
    )

    return {
        "registration_status": reg_status,
        "available_seats": available_seats,
        "is_registered": is_registered,
        "can_register": can_register,
        "cannot_register_reason": cannot_reason,
        "can_cancel": can_cancel,
        "deadline_passed": deadline_passed,
    }


def _build_student_activity_public(
    act: Activity,
    reg: Optional[ActivityRegistration],
    eligible: bool,
    elig_reason: Optional[str],
    dept_names: dict,
    now_utc: datetime,
) -> StudentAvailableActivityPublic:
    state = _compute_registration_state(act, reg, eligible, elig_reason, now_utc)
    events_out = [
        DepartmentEventPublic(
            id=evt.id,
            name=evt.name,
            category=evt.category,
            date=evt.date,
            time=evt.time,
            venue=evt.venue,
            description=evt.description,
            rules=evt.rules or [],
            team_size_info=evt.team_size_info,
            teamSizeInfo=evt.team_size_info,
            order_index=evt.order_index or 0,
            orderIndex=evt.order_index or 0,
            participants_count=len(evt.participants) if evt.participants else 0,
            participants=[],
        )
        for evt in sorted(act.events or [], key=lambda e: e.order_index or 0)
    ]

    return StudentAvailableActivityPublic(
        id=act.id,
        title=act.title,
        subtitle=act.subtitle,
        description=act.description,
        category=act.category,
        department=act.department,
        department_id=act.department_id,
        academic_year=act.academic_year,
        date=act.date,
        start_time=act.start_time,
        end_time=act.end_time,
        venue=act.venue,
        coordinator=act.coordinator,
        coordinator_email=act.coordinator_email,
        eligibility=act.eligibility,
        target_students=act.target_students,
        max_participants=act.max_participants or 0,
        enrolled_count=act.enrolled_count or 0,
        available_seats=state["available_seats"],
        points_value=act.points_value,
        status=act.status,
        registration_deadline=act.registration_deadline.isoformat() if act.registration_deadline else None,
        registration_open=act.registration_open,
        cancellation_allowed=act.cancellation_allowed,
        registration_status=state["registration_status"],
        is_registered=state["is_registered"],
        my_registration_id=str(reg.id) if reg else None,
        my_registration_code=reg.registration_code if reg else None,
        my_registration_status=reg.status if reg else None,
        registered_at=reg.registered_at.isoformat() if (reg and reg.registered_at) else None,
        can_register=state["can_register"],
        cannot_register_reason=state["cannot_register_reason"],
        can_cancel=state["can_cancel"],
        events=events_out,
    )


def _build_registration_public(
    reg: ActivityRegistration,
    act: Activity,
    student: Student,
    dept_names: dict,
    now_utc: datetime,
) -> StudentRegistrationPublic:
    deadline_passed = bool(act.registration_deadline and now_utc > act.registration_deadline)
    can_cancel = bool(
        reg.status == "Registered"
        and act.cancellation_allowed
        and act.status not in ("Completed", "Ongoing", "Cancelled")
        and not deadline_passed
    )
    return StudentRegistrationPublic(
        id=str(reg.id),
        registration_code=reg.registration_code,
        activity_id=act.id,
        student_id=str(student.id),
        student_name=student.name,
        student_usn=student.usn,
        student_email=student.email,
        student_department=dept_names.get(student.department_id, student.department_id),
        student_academic_year=student.academic_year,
        activity_title=act.title,
        activity_category=act.category,
        activity_description=act.description,
        activity_department=act.department,
        activity_date=act.date,
        start_time=act.start_time,
        end_time=act.end_time,
        venue=act.venue,
        coordinator=act.coordinator,
        coordinator_email=act.coordinator_email,
        points_value=act.points_value,
        activity_status=act.status,
        registration_deadline=act.registration_deadline.isoformat() if act.registration_deadline else None,
        cancellation_allowed=act.cancellation_allowed,
        can_cancel=can_cancel,
        status=reg.status,
        registered_at=reg.registered_at.isoformat(),
        cancelled_at=reg.cancelled_at.isoformat() if reg.cancelled_at else None,
    )


@router.get("/profile", summary="Get authenticated student profile from PostgreSQL (Student only)")
async def get_student_profile(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
):
    student = await _resolve_authenticated_student(db, current_user)
    dept = (await db.execute(select(Department).where(Department.id == student.department_id))).scalar_one_or_none()
    await db.commit()
    return {
        "id": str(student.id),
        "user_id": str(current_user.id),
        "name": student.name,
        "usn": student.usn,
        "email": student.email or current_user.email,
        "phone": student.phone,
        "department_id": student.department_id,
        "department": dept.name if dept else (current_user.department or student.department_id),
        "academic_year": student.academic_year,
        "semester": student.semester,
        "activity_points": student.activity_points,
        "points_required": student.points_required,
    }


@router.get(
    "/activities",
    response_model=List[StudentAvailableActivityPublic],
    summary="List published department activities eligible for the authenticated student",
)
async def list_student_available_activities(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
    include_closed: bool = Query(True, description="Include Closed/Full published activities along with Open ones"),
):
    student = await _resolve_authenticated_student(db, current_user)
    depts = (await db.execute(select(Department))).scalars().all()
    dept_names = {d.id: d.code for d in depts}

    activities = (
        await db.execute(
            select(Activity)
            .where(Activity.status.in_(list(PUBLISHED_STATUSES)), Activity.lifecycle_stage != "draft")
            .options(selectinload(Activity.events).selectinload(DepartmentEvent.participants))
            .order_by(Activity.created_at.desc())
        )
    ).scalars().all()

    my_regs = (
        await db.execute(
            select(ActivityRegistration).where(ActivityRegistration.student_id == student.id)
        )
    ).scalars().all()
    reg_by_act = {r.activity_id: r for r in my_regs}

    now_utc = datetime.now(timezone.utc)
    result: List[StudentAvailableActivityPublic] = []
    for act in activities:
        reg = reg_by_act.get(act.id)
        eligible, elig_reason = _check_student_eligibility(act, student, dept_names)
        # Always include activities the student is already registered for, and filter others by eligibility
        if not eligible and not (reg and reg.status == "Registered"):
            continue
        item = _build_student_activity_public(act, reg, eligible, elig_reason, dept_names, now_utc)
        if not include_closed and item.registration_status != "Open" and not item.is_registered:
            continue
        result.append(item)

    await db.commit()
    return result


@router.get(
    "/activities/{activity_id}",
    response_model=StudentAvailableActivityPublic,
    summary="Get detailed activity info & student registration state (Student only)",
)
async def get_student_activity_detail(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
):
    student = await _resolve_authenticated_student(db, current_user)
    depts = (await db.execute(select(Department))).scalars().all()
    dept_names = {d.id: d.code for d in depts}

    act = (
        await db.execute(
            select(Activity)
            .where(Activity.id == activity_id)
            .options(selectinload(Activity.events).selectinload(DepartmentEvent.participants))
        )
    ).scalar_one_or_none()

    if not act or act.status not in PUBLISHED_STATUSES or (act.lifecycle_stage or "").lower() == "draft":
        raise HTTPException(status_code=404, detail="Published activity not found.")

    reg = (
        await db.execute(
            select(ActivityRegistration).where(
                ActivityRegistration.activity_id == act.id,
                ActivityRegistration.student_id == student.id,
            )
        )
    ).scalar_one_or_none()

    eligible, elig_reason = _check_student_eligibility(act, student, dept_names)
    if not eligible and not (reg and reg.status == "Registered"):
        raise HTTPException(status_code=403, detail=elig_reason or "You are not eligible for this activity.")

    await db.commit()
    return _build_student_activity_public(act, reg, eligible, elig_reason, dept_names, datetime.now(timezone.utc))


@router.post(
    "/activities/{activity_id}/register",
    response_model=StudentRegistrationPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Register authenticated student for a published activity (PostgreSQL transaction-safe)",
)
async def register_student_for_activity(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
):
    student = await _resolve_authenticated_student(db, current_user)
    depts = (await db.execute(select(Department))).scalars().all()
    dept_names = {d.id: d.code for d in depts}
    dept_full = {d.id: d.name for d in depts}

    # Acquire PostgreSQL row-level lock on the activity to serialize concurrent capacity checks
    act = (
        await db.execute(
            select(Activity).where(Activity.id == activity_id).with_for_update()
        )
    ).scalar_one_or_none()

    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")

    if act.status not in PUBLISHED_STATUSES or (act.lifecycle_stage or "").lower() == "draft":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot register: activity '{act.title}' is not published (current status: {act.status}).",
        )

    if act.status not in OPEN_FOR_REGISTRATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Registration is closed because activity status is '{act.status}'.",
        )

    if not act.registration_open:
        raise HTTPException(status_code=400, detail="Registration for this activity has been closed by the organizer.")

    now_utc = datetime.now(timezone.utc)
    if act.registration_deadline and now_utc > act.registration_deadline:
        raise HTTPException(status_code=400, detail="Registration deadline has already passed.")

    eligible, elig_reason = _check_student_eligibility(act, student, dept_names)
    if not eligible:
        raise HTTPException(status_code=403, detail=elig_reason or "You are not eligible to register for this activity.")

    existing_reg = (
        await db.execute(
            select(ActivityRegistration).where(
                ActivityRegistration.activity_id == act.id,
                ActivityRegistration.student_id == student.id,
            )
        )
    ).scalar_one_or_none()

    if existing_reg and existing_reg.status == "Registered":
        raise HTTPException(status_code=409, detail="You are already registered for this activity.")

    max_cap = act.max_participants or 0
    enrolled = act.enrolled_count or 0
    if max_cap > 0 and enrolled >= max_cap:
        raise HTTPException(
            status_code=409,
            detail=f"Activity capacity reached ({enrolled}/{max_cap} seats filled). No seats available.",
        )

    reg_code = f"REG-{datetime.now().year}-{random.randint(10000, 99999)}"
    while (
        await db.execute(select(ActivityRegistration).where(ActivityRegistration.registration_code == reg_code))
    ).scalar_one_or_none():
        reg_code = f"REG-{datetime.now().year}-{random.randint(10000, 99999)}"

    try:
        if existing_reg:
            # Reactivate previously cancelled registration cleanly under unique constraint
            existing_reg.status = "Registered"
            existing_reg.registered_at = now_utc
            existing_reg.cancelled_at = None
            reg = existing_reg
        else:
            reg = ActivityRegistration(
                registration_code=reg_code,
                activity_id=act.id,
                student_id=student.id,
                status="Registered",
                registered_at=now_utc,
            )
            db.add(reg)
        act.enrolled_count = enrolled + 1
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="You are already registered for this activity.")

    notif = Notification(
        target_role=None,
        user_id=current_user.id,
        title=f"Registration Confirmed: {act.title}",
        message=(
            f"You are registered ({reg.registration_code}) for '{act.title}' "
            f"on {act.date or 'TBD'} at {act.venue or 'Department Venue'}."
        ),
        notif_type="success",
        severity="INFO",
        category="PARTICIPATION",
        related_activity_id=act.id,
        action_destination="my-registrations",
        is_read=False,
        time_label="Just now",
    )
    db.add(notif)
    await db.flush()
    db.add(NotificationRecipient(notification_id=notif.id, user_id=current_user.id, is_read=False))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Student Activity Registration",
        details=f"Student {student.usn} registered ({reg.registration_code}) for {act.id} ({act.title})",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(reg)
    return _build_registration_public(reg, act, student, dept_full, now_utc)


@router.delete(
    "/activities/{activity_id}/register",
    response_model=StudentRegistrationPublic,
    summary="Cancel student registration if allowed by activity workflow rules",
)
async def cancel_student_registration(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
):
    student = await _resolve_authenticated_student(db, current_user)
    depts = (await db.execute(select(Department))).scalars().all()
    dept_full = {d.id: d.name for d in depts}

    act = (
        await db.execute(select(Activity).where(Activity.id == activity_id).with_for_update())
    ).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    reg = (
        await db.execute(
            select(ActivityRegistration).where(
                ActivityRegistration.activity_id == act.id,
                ActivityRegistration.student_id == student.id,
            )
        )
    ).scalar_one_or_none()

    if not reg or reg.status != "Registered":
        raise HTTPException(status_code=404, detail="Active registration not found for this activity.")

    now_utc = datetime.now(timezone.utc)
    if not act.cancellation_allowed:
        raise HTTPException(status_code=400, detail="Cancellation is disabled for this activity.")
    if act.status in ("Completed", "Ongoing", "Cancelled"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel registration while activity status is '{act.status}'.",
        )
    if act.registration_deadline and now_utc > act.registration_deadline:
        raise HTTPException(status_code=400, detail="Cannot cancel registration after the registration deadline.")

    reg.status = "Cancelled"
    reg.cancelled_at = now_utc
    act.enrolled_count = max(0, (act.enrolled_count or 0) - 1)

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Student Registration Cancelled",
        details=f"Student {student.usn} cancelled {reg.registration_code} for {act.id}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(reg)
    return _build_registration_public(reg, act, student, dept_full, now_utc)


@router.get(
    "/my-registrations",
    response_model=List[StudentRegistrationPublic],
    summary="List all activity registrations belonging to the currently logged-in student",
)
async def list_my_registrations(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.STUDENT))],
):
    student = await _resolve_authenticated_student(db, current_user)
    depts = (await db.execute(select(Department))).scalars().all()
    dept_full = {d.id: d.name for d in depts}

    rows = (
        await db.execute(
            select(ActivityRegistration, Activity)
            .join(Activity, ActivityRegistration.activity_id == Activity.id)
            .where(ActivityRegistration.student_id == student.id)
            .order_by(ActivityRegistration.registered_at.desc())
        )
    ).all()

    now_utc = datetime.now(timezone.utc)
    await db.commit()
    return [_build_registration_public(reg, act, student, dept_full, now_utc) for reg, act in rows]
