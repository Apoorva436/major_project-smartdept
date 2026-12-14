"""
SMARTDEPT Backend - AI Insights & Conflict Detection API Router
Endpoints:
  GET   /api/insights/overview
  GET   /api/insights/conflicts
  GET   /api/insights/conflicts/{conflict_id}
  POST  /api/insights/scan
  PATCH /api/insights/conflicts/{conflict_id}/status
"""
from datetime import datetime, timezone
import json
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import require_roles
from models import Activity, AuditLog, ConflictRecord, Faculty, User, UserRole
from services.ai_explainer import get_intelligence_mode
from services.conflict_engine import evaluate_all_conflicts, run_conflict_scan

router = APIRouter(prefix="/api/insights", tags=["AI Insights & Conflicts"])


class ConflictStatusUpdate(BaseModel):
    status: str = Field(..., pattern=r"^(Open|Acknowledged|Resolved|Dismissed)$")


def _parse_ids(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def _conflict_to_dict(c: ConflictRecord, activities_by_id: Dict[str, Activity]) -> Dict[str, Any]:
    act_ids = _parse_ids(c.affected_activity_ids)
    affected_activities = [
        {
            "id": aid,
            "title": activities_by_id[aid].title if aid in activities_by_id else aid,
            "date": activities_by_id[aid].date if aid in activities_by_id else None,
            "venue": activities_by_id[aid].venue if aid in activities_by_id else None,
            "status": activities_by_id[aid].status if aid in activities_by_id else None,
        }
        for aid in act_ids
    ]
    return {
        "id": str(c.id),
        "conflict_code": c.conflict_code,
        "conflict_key": c.conflict_key,
        "conflict_type": c.conflict_type,
        "severity": c.severity,
        "title": c.title,
        "description": c.description,
        "affected_activity_ids": act_ids,
        "affected_activities": affected_activities,
        "affected_entity_type": c.affected_entity_type,
        "affected_entity_id": c.affected_entity_id,
        "affected_entity_name": c.affected_entity_name,
        "detection_source": c.detection_source,
        "recommended_action": c.recommended_action,
        "explanation": c.explanation,
        "status": c.status,
        "detected_at": c.detected_at.isoformat() if c.detected_at else None,
        "last_checked_at": c.last_checked_at.isoformat() if c.last_checked_at else None,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
    }


async def _filter_conflicts_for_user(
    db: AsyncSession,
    conflicts: List[ConflictRecord],
    current_user: User,
    activities_by_id: Dict[str, Activity],
) -> List[ConflictRecord]:
    if current_user.role in (UserRole.ADMIN, UserRole.HOD):
        return conflicts

    # Faculty sees ONLY conflicts involving their assigned activities or their faculty record
    fac = (
        await db.execute(
            select(Faculty).where(
                (Faculty.user_id == current_user.id) | (Faculty.email == current_user.email.lower())
            )
        )
    ).scalars().first()

    my_act_ids = set()
    for aid, act in activities_by_id.items():
        if (
            (fac and act.coordinator_faculty_id == fac.id)
            or (act.coordinator_email and act.coordinator_email.lower() == current_user.email.lower())
            or (act.coordinator and current_user.name.lower() in act.coordinator.lower())
        ):
            my_act_ids.add(aid)

    visible = []
    for c in conflicts:
        if fac and c.affected_faculty_id == fac.id:
            visible.append(c)
            continue
        c_acts = set(_parse_ids(c.affected_activity_ids))
        if c_acts & my_act_ids:
            visible.append(c)
    return visible


@router.get("/overview", summary="Operational conflict metrics & intelligence overview")
async def get_insights_overview(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    all_conflicts = (
        await db.execute(select(ConflictRecord).order_by(ConflictRecord.detected_at.desc()))
    ).scalars().all()
    acts = {a.id: a for a in (await db.execute(select(Activity))).scalars().all()}
    visible = await _filter_conflicts_for_user(db, all_conflicts, current_user, acts)

    active = [c for c in visible if c.status in ("Open", "Acknowledged")]
    resolved = [c for c in visible if c.status == "Resolved"]
    dismissed = [c for c in visible if c.status == "Dismissed"]

    sev_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    cat_counts = {
        "VENUE": 0,
        "FACULTY": 0,
        "SCHEDULING": 0,
        "RESOURCE": 0,
        "BUDGET": 0,
        "APPROVAL": 0,
        "PARTICIPATION": 0,
    }
    for c in active:
        if c.severity in sev_counts:
            sev_counts[c.severity] += 1
        if c.conflict_type in cat_counts:
            cat_counts[c.conflict_type] += 1

    latest_check = max((c.last_checked_at for c in visible if c.last_checked_at), default=None)

    return {
        "total_conflicts": len(visible),
        "unresolved_count": len(active),
        "resolved_count": len(resolved),
        "dismissed_count": len(dismissed),
        "status_counts": {
            "Open": sum(1 for c in visible if c.status == "Open"),
            "Acknowledged": sum(1 for c in visible if c.status == "Acknowledged"),
            "Resolved": len(resolved),
            "Dismissed": len(dismissed),
        },
        "priority_counts": sev_counts,
        "category_counts": cat_counts,
        "last_checked_at": latest_check.isoformat() if latest_check else None,
        "intelligence": get_intelligence_mode(),
    }


@router.get("/conflicts", summary="List conflicts filtered by role, category, severity, and status")
async def list_conflicts(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    conflict_type: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
):
    stmt = select(ConflictRecord).order_by(ConflictRecord.detected_at.desc())
    if conflict_type and conflict_type.upper() != "ALL":
        stmt = stmt.where(ConflictRecord.conflict_type == conflict_type.upper())
    if severity and severity.upper() != "ALL":
        stmt = stmt.where(ConflictRecord.severity == severity.upper())
    if status_filter and status_filter.lower() != "all":
        stmt = stmt.where(ConflictRecord.status == status_filter)

    rows = (await db.execute(stmt)).scalars().all()
    acts = {a.id: a for a in (await db.execute(select(Activity))).scalars().all()}
    visible = await _filter_conflicts_for_user(db, rows, current_user, acts)

    sev_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    visible_sorted = sorted(
        visible,
        key=lambda c: (
            0 if c.status in ("Open", "Acknowledged") else 1,
            sev_rank.get(c.severity, 9),
            -(c.detected_at.timestamp() if c.detected_at else 0),
        ),
    )
    return [_conflict_to_dict(c, acts) for c in visible_sorted]


@router.get("/conflicts/{conflict_id}", summary="Get single conflict detail")
async def get_conflict_detail(
    conflict_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    c = (await db.execute(select(ConflictRecord).where(ConflictRecord.id == conflict_id))).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Conflict record not found.")

    acts = {a.id: a for a in (await db.execute(select(Activity))).scalars().all()}
    visible = await _filter_conflicts_for_user(db, [c], current_user, acts)
    if not visible:
        raise HTTPException(status_code=403, detail="You do not have permission to view this conflict.")
    return _conflict_to_dict(c, acts)


@router.post("/scan", summary="Trigger PostgreSQL conflict scan and notification dispatch")
async def trigger_conflict_scan(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    result = await run_conflict_scan(db, source="Manual Scan")
    await db.commit()
    return result


@router.patch("/conflicts/{conflict_id}/status", summary="Update conflict status with live DB resolution verification")
async def update_conflict_status(
    conflict_id: str,
    body: ConflictStatusUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    c = (await db.execute(select(ConflictRecord).where(ConflictRecord.id == conflict_id))).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Conflict record not found.")

    acts = {a.id: a for a in (await db.execute(select(Activity))).scalars().all()}
    visible = await _filter_conflicts_for_user(db, [c], current_user, acts)
    if not visible:
        raise HTTPException(status_code=403, detail="Access denied for this conflict.")

    if body.status in ("Resolved", "Dismissed") and current_user.role == UserRole.FACULTY:
        raise HTTPException(
            status_code=403,
            detail="Only HOD or Admin can mark conflicts as Resolved or Dismissed.",
        )

    # Verify underlying database issue before allowing Resolved status
    if body.status == "Resolved":
        live_detected = await evaluate_all_conflicts(db, detection_source="Resolution Check")
        still_present = any(d["conflict_key"] == c.conflict_key for d in live_detected)
        if still_present:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Cannot mark conflict as Resolved because the underlying issue still exists in PostgreSQL. "
                    f"Recommended action: {c.recommended_action}"
                ),
            )
        c.resolved_by = current_user.id
        c.resolved_at = datetime.now(timezone.utc)

    if body.status == "Acknowledged":
        c.acknowledged_by = current_user.id

    c.status = body.status
    c.last_checked_at = datetime.now(timezone.utc)

    db.add(AuditLog(
        log_code=f"CNF-{c.conflict_code}-{int(datetime.now().timestamp()) % 10000}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action=f"Conflict {body.status}",
        details=f"Marked conflict {c.conflict_code} ({c.title}) as {body.status}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.commit()
    await db.refresh(c)
    return _conflict_to_dict(c, acts)
