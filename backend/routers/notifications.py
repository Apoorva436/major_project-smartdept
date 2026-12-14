"""
SMARTDEPT Backend - Centralised Notifications API Router
Endpoints:
  GET   /api/notifications
  GET   /api/notifications/unread-count
  PATCH /api/notifications/{notification_id}/read
  PATCH /api/notifications/read-all
"""
from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import get_current_user
from models import Notification, NotificationRecipient, User, UserRole

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def _is_legacy_visible_to_user(n: Notification, user: User) -> bool:
    """Safely filter legacy broadcast Notification rows (without NotificationRecipient entries)."""
    if n.user_id is not None:
        return n.user_id == user.id
    if user.role == UserRole.STUDENT:
        # Students NEVER see faculty workload, budget, or internal HOD approvals
        if n.category in ("FACULTY", "BUDGET", "APPROVAL"):
            return False
        if n.target_role and n.target_role != "STUDENT":
            return False
        return n.target_role == "STUDENT" or n.category in ("PARTICIPATION", "VENUE", "SCHEDULING", "SCHEDULE")
    if n.target_role is None:
        return True
    return n.target_role == user.role.value


async def _fetch_user_notifications(
    db: AsyncSession,
    current_user: User,
    unread_only: bool = False,
    category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    # 1. Per-user NotificationRecipient rows
    rec_rows = (
        await db.execute(
            select(Notification, NotificationRecipient)
            .join(NotificationRecipient, NotificationRecipient.notification_id == Notification.id)
            .where(NotificationRecipient.user_id == current_user.id)
            .order_by(Notification.created_at.desc())
        )
    ).all()

    seen_ids = set()
    items: List[Dict[str, Any]] = []

    for n, rec in rec_rows:
        seen_ids.add(n.id)
        if current_user.role == UserRole.STUDENT and (n.category or "").upper() in ("FACULTY", "BUDGET", "APPROVAL"):
            continue
        if unread_only and rec.is_read:
            continue
        if category and category.upper() != "ALL" and (n.category or "SYSTEM").upper() != category.upper():
            continue
        dest = n.action_destination or ("activities" if n.related_activity_id else "notifications")
        cid = str(n.related_conflict_id) if n.related_conflict_id else None
        items.append({
            "id": str(n.id),
            "title": n.title,
            "description": n.message,
            "message": n.message,
            "severity": n.severity or "INFO",
            "category": n.category or "SYSTEM",
            "type": n.notif_type or "info",
            "related_activity_id": n.related_activity_id,
            "relatedActivityId": n.related_activity_id,
            "related_conflict_id": cid,
            "relatedConflictId": cid,
            "recipient_user_id": str(current_user.id),
            "action_destination": dest,
            "actionDestination": dest,
            "is_read": rec.is_read,
            "isRead": rec.is_read,
            "read_at": rec.read_at.isoformat() if rec.read_at else None,
            "created_at": n.created_at.isoformat() if n.created_at else None,
            "time": n.time_label or (n.created_at.strftime("%b %d, %I:%M %p") if n.created_at else "Recent"),
        })

    # 2. Legacy broadcast rows (created before per-user NotificationRecipient table)
    all_notifs = (
        await db.execute(
            select(Notification)
            .where(Notification.related_conflict_id.is_(None))
            .order_by(Notification.created_at.desc())
        )
    ).scalars().all()

    for n in all_notifs:
        if n.id in seen_ids:
            continue
        # Only include if it doesn't have recipient rows for other users
        has_recs = (
            await db.execute(
                select(NotificationRecipient.id).where(NotificationRecipient.notification_id == n.id).limit(1)
            )
        ).scalar_one_or_none()
        if has_recs:
            continue
        if not _is_legacy_visible_to_user(n, current_user):
            continue
        if unread_only and n.is_read:
            continue
        if category and category.upper() != "ALL" and (n.category or "SYSTEM").upper() != category.upper():
            continue
        dest = n.action_destination or "activities"
        items.append({
            "id": str(n.id),
            "title": n.title,
            "description": n.message,
            "message": n.message,
            "severity": n.severity or "INFO",
            "category": n.category or "SYSTEM",
            "type": n.notif_type or "info",
            "related_activity_id": n.related_activity_id,
            "relatedActivityId": n.related_activity_id,
            "related_conflict_id": None,
            "relatedConflictId": None,
            "recipient_user_id": str(current_user.id),
            "action_destination": dest,
            "actionDestination": dest,
            "is_read": n.is_read,
            "isRead": n.is_read,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat() if n.created_at else None,
            "time": n.time_label or (n.created_at.strftime("%b %d, %I:%M %p") if n.created_at else "Recent"),
        })

    items.sort(key=lambda x: x["created_at"] or "", reverse=True)
    return items


@router.get("", summary="Get notifications for current authenticated user")
async def list_notifications(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    unread_only: bool = Query(default=False),
    category: Optional[str] = Query(default=None),
):
    return await _fetch_user_notifications(db, current_user, unread_only=unread_only, category=category)


@router.get("/unread-count", summary="Get unread notification count for current user")
async def get_unread_count(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    items = await _fetch_user_notifications(db, current_user, unread_only=True)
    return {"unread_count": len(items)}


@router.patch("/{notification_id}/read", summary="Mark a single notification as read")
async def mark_notification_read(
    notification_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    now_utc = datetime.now(timezone.utc)
    rec = (
        await db.execute(
            select(NotificationRecipient).where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()

    if rec:
        rec.is_read = True
        rec.read_at = now_utc
        await db.commit()
        return {"id": notification_id, "is_read": True, "read_at": now_utc.isoformat()}

    # Legacy broadcast fallback
    n = (await db.execute(select(Notification).where(Notification.id == notification_id))).scalar_one_or_none()
    if not n or not _is_legacy_visible_to_user(n, current_user):
        raise HTTPException(status_code=404, detail="Notification not found for current user.")
    n.is_read = True
    n.read_at = now_utc
    await db.commit()
    return {"id": notification_id, "is_read": True, "read_at": now_utc.isoformat()}


@router.patch("/read-all", summary="Mark all notifications read for current user")
async def mark_all_notifications_read(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    now_utc = datetime.now(timezone.utc)
    await db.execute(
        update(NotificationRecipient)
        .where(
            NotificationRecipient.user_id == current_user.id,
            NotificationRecipient.is_read == False,
        )
        .values(is_read=True, read_at=now_utc)
    )
    # Also mark matching legacy direct/role rows
    legacy_rows = (
        await db.execute(
            select(Notification).where(
                Notification.related_conflict_id.is_(None),
                Notification.is_read == False,
            )
        )
    ).scalars().all()
    for n in legacy_rows:
        if _is_legacy_visible_to_user(n, current_user):
            n.is_read = True
            n.read_at = now_utc

    await db.commit()
    return {"message": "All notifications marked as read.", "read_at": now_utc.isoformat()}
