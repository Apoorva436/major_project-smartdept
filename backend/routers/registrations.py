"""
SMARTDEPT Backend - Role-Based Activity Registration Monitoring & CSV Export Router
Strictly enforces PostgreSQL-backed RBAC:
  - STUDENT: 403 Forbidden (students use /api/student/my-registrations for own records only)
  - FACULTY: Only activities coordinated/managed by the logged-in faculty member
  - HOD: Only activities belonging to their department
  - ADMIN: Institution-wide authorized activities across all departments
Endpoints:
  GET /api/registrations/summary
  GET /api/registrations/activities
  GET /api/registrations/activities/{activity_id}/participants
  GET /api/registrations/activities/{activity_id}/export
  GET /api/registrations/export-summary
"""
import csv
from datetime import datetime, timezone
import io
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import require_roles
from models import (
    Activity,
    ActivityRegistration,
    Department,
    Faculty,
    Student,
    User,
    UserRole,
)

router = APIRouter(prefix="/api/registrations", tags=["Registration Monitoring"])

PUBLISHED_STATUSES = {"Approved", "Scheduled", "Ongoing", "Completed"}
OPEN_REG_STATUSES = {"Approved", "Scheduled", "Ongoing"}


def _safe_csv_cell(val: Any) -> str:
    s = "" if val is None else str(val)
    if s and s[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s


async def _resolve_user_scope(db: AsyncSession, current_user: User) -> Dict[str, Any]:
    """Resolve authenticated user's exact faculty profile or HOD department from PostgreSQL."""
    fac_profile = None
    hod_dept_id = None

    if current_user.role == UserRole.FACULTY:
        fac_profile = (
            await db.execute(
                select(Faculty).where(
                    (Faculty.user_id == current_user.id)
                    | (func.lower(Faculty.email) == current_user.email.lower())
                )
            )
        ).scalar_one_or_none()
    elif current_user.role == UserRole.HOD:
        dept = (
            await db.execute(
                select(Department).where(func.lower(Department.hod_email) == current_user.email.lower())
            )
        ).scalar_one_or_none()
        if dept:
            hod_dept_id = dept.id
        elif current_user.department_id:
            hod_dept_id = current_user.department_id

    return {
        "role": current_user.role,
        "user": current_user,
        "faculty": fac_profile,
        "hod_dept_id": hod_dept_id,
    }


def _is_activity_authorized(act: Activity, scope: Dict[str, Any]) -> bool:
    role = scope["role"]
    user: User = scope["user"]
    fac: Optional[Faculty] = scope["faculty"]
    hod_dept_id: Optional[str] = scope["hod_dept_id"]

    if role == UserRole.ADMIN:
        return True
    if role == UserRole.HOD:
        return bool(hod_dept_id and act.department_id == hod_dept_id)
    if role == UserRole.FACULTY:
        if fac and act.coordinator_faculty_id and act.coordinator_faculty_id == fac.id:
            return True
        if act.coordinator_email and act.coordinator_email.strip().lower() == user.email.strip().lower():
            return True
        if fac and act.coordinator and fac.name.strip().lower() in act.coordinator.strip().lower():
            return True
        if act.coordinator and user.name and user.name.strip().lower() in act.coordinator.strip().lower():
            return True
        return False
    return False


def _activity_reg_status(act: Activity, reg_active: int, now_utc: datetime) -> str:
    is_published = act.status in PUBLISHED_STATUSES and (act.lifecycle_stage or "").lower() != "draft"
    deadline_passed = bool(act.registration_deadline and now_utc > act.registration_deadline)
    if (
        not is_published
        or act.status not in OPEN_REG_STATUSES
        or not act.registration_open
        or deadline_passed
    ):
        return "Closed"
    max_cap = act.max_participants or 0
    used = max(reg_active, act.enrolled_count or 0)
    if max_cap > 0 and used >= max_cap:
        return "Full"
    return "Open"


async def _load_scoped_activities_with_counts(
    db: AsyncSession,
    scope: Dict[str, Any],
    department_id: Optional[str] = None,
    reg_status_filter: Optional[str] = None,
    search: Optional[str] = None,
) -> List[Dict[str, Any]]:
    # Reject cross-department filter attempts by HOD
    if scope["role"] == UserRole.HOD and department_id and department_id != "ALL":
        if department_id != scope["hod_dept_id"]:
            raise HTTPException(
                status_code=403,
                detail="HOD users can only monitor activities belonging to their own department.",
            )

    all_acts = (
        await db.execute(select(Activity).order_by(Activity.created_at.desc()))
    ).scalars().all()
    authorized_acts = [a for a in all_acts if _is_activity_authorized(a, scope)]

    if scope["role"] == UserRole.ADMIN and department_id and department_id != "ALL":
        authorized_acts = [a for a in authorized_acts if a.department_id == department_id]

    if not authorized_acts:
        return []

    act_ids = [a.id for a in authorized_acts]
    agg_rows = (
        await db.execute(
            select(
                ActivityRegistration.activity_id,
                ActivityRegistration.status,
                func.count(ActivityRegistration.id),
            )
            .where(ActivityRegistration.activity_id.in_(act_ids))
            .group_by(ActivityRegistration.activity_id, ActivityRegistration.status)
        )
    ).all()

    counts_map: Dict[str, Dict[str, int]] = {}
    for aid, st, cnt in agg_rows:
        entry = counts_map.setdefault(aid, {"Registered": 0, "Cancelled": 0})
        if st == "Registered":
            entry["Registered"] += int(cnt)
        elif st == "Cancelled":
            entry["Cancelled"] += int(cnt)

    now_utc = datetime.now(timezone.utc)
    q_low = (search or "").strip().lower()
    st_filter_norm = (reg_status_filter or "ALL").strip().lower()

    items: List[Dict[str, Any]] = []
    for a in authorized_acts:
        c = counts_map.get(a.id, {"Registered": 0, "Cancelled": 0})
        active_cnt = c["Registered"]
        cancelled_cnt = c["Cancelled"]
        total_cnt = active_cnt + cancelled_cnt

        max_cap = a.max_participants or 0
        effective_used = max(active_cnt, a.enrolled_count or 0)
        avail_seats = max(0, max_cap - effective_used) if max_cap > 0 else None
        util_pct = round(min(100.0, (active_cnt / max_cap) * 100.0), 1) if max_cap > 0 else 0.0
        reg_stat = _activity_reg_status(a, active_cnt, now_utc)

        if st_filter_norm not in ("all", "") and reg_stat.lower() != st_filter_norm:
            continue
        if q_low:
            hay = f"{a.id} {a.title} {a.department} {a.coordinator or ''} {a.venue or ''}".lower()
            if q_low not in hay:
                continue

        items.append({
            "activity_id": a.id,
            "title": a.title,
            "category": a.category,
            "department_id": a.department_id,
            "department": a.department,
            "coordinator": a.coordinator or "Coordinator",
            "coordinator_email": a.coordinator_email,
            "date": a.date,
            "start_time": a.start_time,
            "end_time": a.end_time,
            "venue": a.venue,
            "activity_status": a.status,
            "registration_status": reg_stat,
            "registered_count": active_cnt,
            "cancelled_count": cancelled_cnt,
            "total_registrations": total_cnt,
            "max_participants": max_cap,
            "available_seats": avail_seats,
            "utilization_pct": util_pct,
            "registration_deadline": a.registration_deadline.isoformat() if a.registration_deadline else None,
            "registration_open": bool(a.registration_open),
        })

    return items


@router.get("/summary", summary="Get role-scoped registration KPI summary from PostgreSQL")
async def get_registration_summary(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    department_id: Optional[str] = Query(None),
):
    scope = await _resolve_user_scope(db, current_user)
    rows = await _load_scoped_activities_with_counts(db, scope, department_id=department_id)

    depts = (await db.execute(select(Department).order_by(Department.code))).scalars().all()
    if current_user.role == UserRole.HOD and scope["hod_dept_id"]:
        visible_depts = [
            {"id": d.id, "code": d.code, "name": d.name}
            for d in depts
            if d.id == scope["hod_dept_id"]
        ]
    elif current_user.role == UserRole.ADMIN:
        visible_depts = [{"id": d.id, "code": d.code, "name": d.name} for d in depts]
    else:
        allowed_dept_ids = {r["department_id"] for r in rows if r["department_id"]}
        visible_depts = [
            {"id": d.id, "code": d.code, "name": d.name}
            for d in depts
            if d.id in allowed_dept_ids
        ]

    active_regs = sum(r["registered_count"] for r in rows)
    cancelled_regs = sum(r["cancelled_count"] for r in rows)
    total_regs = sum(r["total_registrations"] for r in rows)
    acts_with_regs = sum(1 for r in rows if r["registered_count"] > 0)
    open_cnt = sum(1 for r in rows if r["registration_status"] == "Open")
    full_cnt = sum(1 for r in rows if r["registration_status"] == "Full")
    closed_cnt = sum(1 for r in rows if r["registration_status"] == "Closed")

    capped_rows = [r for r in rows if r["max_participants"] > 0]
    total_cap = sum(r["max_participants"] for r in capped_rows)
    total_avail = sum(r["available_seats"] or 0 for r in capped_rows)
    cap_util_pct = round(min(100.0, (active_regs / total_cap) * 100.0), 1) if total_cap > 0 else 0.0

    return {
        "role": current_user.role.value,
        "hod_department_id": scope["hod_dept_id"],
        "total_activities": len(rows),
        "activities_with_registrations": acts_with_regs,
        "total_registrations": total_regs,
        "active_registrations": active_regs,
        "cancelled_registrations": cancelled_regs,
        "activities_open": open_cnt,
        "activities_full": full_cnt,
        "activities_closed": closed_cnt,
        "total_capacity": total_cap,
        "total_available_seats": total_avail,
        "capacity_utilization_pct": cap_util_pct,
        "departments": visible_depts,
    }


@router.get("/activities", summary="List authorized activities with live PostgreSQL registration counts")
async def list_registration_activities(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    department_id: Optional[str] = Query(None),
    status: Optional[str] = Query("ALL"),
    search: Optional[str] = Query(None),
):
    scope = await _resolve_user_scope(db, current_user)
    return await _load_scoped_activities_with_counts(
        db,
        scope,
        department_id=department_id,
        reg_status_filter=status,
        search=search,
    )


@router.get(
    "/activities/{activity_id}/participants",
    summary="Get paginated student registration list for an authorized activity",
)
async def get_activity_participants(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    status: Optional[str] = Query("ALL"),
    search: Optional[str] = Query(None),
    academic_year: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
):
    scope = await _resolve_user_scope(db, current_user)
    act = (await db.execute(select(Activity).where(Activity.id == activity_id))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")

    if not _is_activity_authorized(act, scope):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access registration details for this activity.",
        )

    dept_map = {d.id: d.name for d in (await db.execute(select(Department))).scalars().all()}

    base_stmt = (
        select(ActivityRegistration, Student)
        .join(Student, ActivityRegistration.student_id == Student.id)
        .where(ActivityRegistration.activity_id == activity_id)
    )

    if status and status.upper() != "ALL":
        base_stmt = base_stmt.where(ActivityRegistration.status == status)
    if academic_year and academic_year.upper() != "ALL":
        base_stmt = base_stmt.where(Student.academic_year == academic_year)
    if search and search.strip():
        pat = f"%{search.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Student.name.ilike(pat),
                Student.usn.ilike(pat),
                Student.email.ilike(pat),
                ActivityRegistration.registration_code.ilike(pat),
            )
        )

    total_matching = (
        await db.execute(select(func.count()).select_from(base_stmt.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(
            base_stmt.order_by(ActivityRegistration.registered_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    # Exact status counts across the entire activity (independent of filters)
    status_counts = (
        await db.execute(
            select(ActivityRegistration.status, func.count(ActivityRegistration.id))
            .where(ActivityRegistration.activity_id == activity_id)
            .group_by(ActivityRegistration.status)
        )
    ).all()
    active_cnt = sum(int(cnt) for st, cnt in status_counts if st == "Registered")
    cancelled_cnt = sum(int(cnt) for st, cnt in status_counts if st == "Cancelled")

    max_cap = act.max_participants or 0
    avail_seats = max(0, max_cap - max(active_cnt, act.enrolled_count or 0)) if max_cap > 0 else None
    reg_stat = _activity_reg_status(act, active_cnt, datetime.now(timezone.utc))

    items = [
        {
            "id": str(reg.id),
            "registration_code": reg.registration_code,
            "activity_id": reg.activity_id,
            "student_id": str(stu.id),
            "student_name": stu.name,
            "usn": stu.usn,
            "email": stu.email,
            "department_id": stu.department_id,
            "department": dept_map.get(stu.department_id, stu.department_id),
            "academic_year": stu.academic_year,
            "semester": stu.semester,
            "registered_at": reg.registered_at.isoformat() if reg.registered_at else None,
            "cancelled_at": reg.cancelled_at.isoformat() if reg.cancelled_at else None,
            "status": reg.status,
        }
        for reg, stu in rows
    ]

    total_pages = max(1, (int(total_matching) + page_size - 1) // page_size)
    return {
        "activity": {
            "activity_id": act.id,
            "title": act.title,
            "category": act.category,
            "department": act.department,
            "department_id": act.department_id,
            "coordinator": act.coordinator,
            "date": act.date,
            "start_time": act.start_time,
            "end_time": act.end_time,
            "venue": act.venue,
            "max_participants": max_cap,
            "available_seats": avail_seats,
            "registered_count": active_cnt,
            "cancelled_count": cancelled_cnt,
            "registration_status": reg_stat,
        },
        "items": items,
        "total": int(total_matching),
        "active_count": active_cnt,
        "cancelled_count": cancelled_cnt,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


@router.get(
    "/activities/{activity_id}/export",
    summary="Export authorized activity registration list as CSV",
)
async def export_activity_participants_csv(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    status: Optional[str] = Query("ALL"),
    search: Optional[str] = Query(None),
):
    scope = await _resolve_user_scope(db, current_user)
    act = (await db.execute(select(Activity).where(Activity.id == activity_id))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")
    if not _is_activity_authorized(act, scope):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to export participant records for this activity.",
        )

    dept_map = {d.id: d.name for d in (await db.execute(select(Department))).scalars().all()}
    stmt = (
        select(ActivityRegistration, Student)
        .join(Student, ActivityRegistration.student_id == Student.id)
        .where(ActivityRegistration.activity_id == activity_id)
    )
    if status and status.upper() != "ALL":
        stmt = stmt.where(ActivityRegistration.status == status)
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Student.name.ilike(pat),
                Student.usn.ilike(pat),
                Student.email.ilike(pat),
                ActivityRegistration.registration_code.ilike(pat),
            )
        )

    rows = (await db.execute(stmt.order_by(ActivityRegistration.registered_at.desc()))).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Sl. No.",
        "Registration Code",
        "Student Name",
        "USN",
        "Email",
        "Department",
        "Academic Year",
        "Semester",
        "Registration Timestamp",
        "Status",
    ])
    for idx, (reg, stu) in enumerate(rows, start=1):
        writer.writerow([
            idx,
            _safe_csv_cell(reg.registration_code),
            _safe_csv_cell(stu.name),
            _safe_csv_cell(stu.usn),
            _safe_csv_cell(stu.email or ""),
            _safe_csv_cell(dept_map.get(stu.department_id, stu.department_id)),
            _safe_csv_cell(stu.academic_year or ""),
            _safe_csv_cell(stu.semester or ""),
            _safe_csv_cell(reg.registered_at.isoformat() if reg.registered_at else ""),
            _safe_csv_cell(reg.status),
        ])

    buf.seek(0)
    filename = f"registrations_{activity_id}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/export-summary",
    summary="Export role-scoped activity registration summary as CSV",
)
async def export_registration_summary_csv(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    department_id: Optional[str] = Query(None),
    status: Optional[str] = Query("ALL"),
):
    scope = await _resolve_user_scope(db, current_user)
    rows = await _load_scoped_activities_with_counts(
        db,
        scope,
        department_id=department_id,
        reg_status_filter=status,
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Activity ID",
        "Activity Title",
        "Department",
        "Coordinator",
        "Date",
        "Venue",
        "Active Registrations",
        "Cancelled Registrations",
        "Capacity",
        "Available Seats",
        "Utilization %",
        "Registration Status",
    ])
    for r in rows:
        writer.writerow([
            _safe_csv_cell(r["activity_id"]),
            _safe_csv_cell(r["title"]),
            _safe_csv_cell(r["department"]),
            _safe_csv_cell(r["coordinator"]),
            _safe_csv_cell(r["date"] or ""),
            _safe_csv_cell(r["venue"] or ""),
            r["registered_count"],
            r["cancelled_count"],
            r["max_participants"] if r["max_participants"] > 0 else "Unlimited",
            r["available_seats"] if r["available_seats"] is not None else "Unlimited",
            f"{r['utilization_pct']}%",
            _safe_csv_cell(r["registration_status"]),
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="registration_summary.csv"'},
    )
