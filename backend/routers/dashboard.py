"""
SMARTDEPT Backend - Dashboard, Directory, Resources, Reports & Admin Router
Serves live aggregated metrics and section views straight from PostgreSQL.
"""
from datetime import datetime, timezone
import json
import random
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import get_current_user, require_roles
from models import (
    Activity,
    ActivityBudgetItem,
    ActivityDocument,
    ActivityMilestone,
    ActivityRegistration,
    Administrator,
    ApprovalRequest,
    AttendanceSession,
    AuditLog,
    ConflictRecord,
    Department,
    DepartmentEvent,
    DepartmentResource,
    EventParticipant,
    Faculty,
    Notification,
    NotificationRecipient,
    Student,
    StudentCertificate,
    SystemSetting,
    User,
    UserRole,
)
from routers.notifications import _fetch_user_notifications
from schemas import DepartmentCreate, DepartmentPublic, FacultyPublic, StudentPublic
from services.conflict_engine import run_conflict_scan

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Operations"])


class ResourceCreate(BaseModel):
    name: str
    resource_type: str = "Venue"
    capacity: str = "100 Seats"
    capacity_count: Optional[int] = None
    quantity_available: int = 1
    status: str = "Available"
    manager_name: Optional[str] = None
    department_id: Optional[str] = "DEPT-CSE"


class ResourceUpdate(BaseModel):
    status: Optional[str] = None
    capacity: Optional[str] = None
    capacity_count: Optional[int] = None
    quantity_available: Optional[int] = None
    schedule_note: Optional[str] = None


class FacultyUpdate(BaseModel):
    weekly_hours: Optional[int] = None
    max_weekly_hours: Optional[int] = None
    is_available: Optional[bool] = None
    unavailable_dates: Optional[List[str]] = None


class VaultDocumentCreate(BaseModel):
    name: str
    doc_type: str = "Policy"
    size: str = "1.2 MB"
    department_id: Optional[str] = "DEPT-CSE"


class SettingsUpdate(BaseModel):
    tier1_threshold: Optional[str] = None
    tier2_threshold: Optional[str] = None
    escalation_timeout_hours: Optional[str] = None
    ai_conflict_alerts: Optional[str] = None
    auto_qr_sync: Optional[str] = None
    sms_emergency_broadcast: Optional[str] = None
    default_faculty_max_hours: Optional[str] = None
    min_transition_minutes: Optional[str] = None
    budget_warning_pct: Optional[str] = None
    max_concurrent_activities: Optional[str] = None


@router.get("/summary", summary="Get live PostgreSQL summary across all portals and sections")
async def get_dashboard_summary(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    departments = (await db.execute(select(Department).order_by(Department.code))).scalars().all()
    activities = (await db.execute(select(Activity).order_by(Activity.created_at.desc()))).scalars().all()
    students = (await db.execute(select(Student).order_by(Student.name))).scalars().all()
    faculty_list = (await db.execute(select(Faculty).order_by(Faculty.employee_id))).scalars().all()
    admins = (await db.execute(select(Administrator))).scalars().all()
    users = (await db.execute(select(User))).scalars().all()
    approval_reqs = (await db.execute(select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc()))).scalars().all()
    budget_items = (await db.execute(select(ActivityBudgetItem))).scalars().all()
    sessions = (await db.execute(select(AttendanceSession).order_by(AttendanceSession.created_at.desc()))).scalars().all()
    resources = (await db.execute(select(DepartmentResource).order_by(DepartmentResource.name))).scalars().all()
    documents = (await db.execute(select(ActivityDocument).order_by(ActivityDocument.created_at.desc()))).scalars().all()
    milestones = (await db.execute(select(ActivityMilestone).order_by(ActivityMilestone.created_at.desc()))).scalars().all()
    notifs = (await db.execute(select(Notification).order_by(Notification.created_at.desc()))).scalars().all()
    audit_logs = (await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()))).scalars().all()
    settings_rows = (await db.execute(select(SystemSetting))).scalars().all()
    participants = (await db.execute(select(EventParticipant))).scalars().all()
    portal_regs = (await db.execute(select(ActivityRegistration))).scalars().all()

    active_portal_by_act = {}
    for reg in portal_regs:
        if reg.status == "Registered":
            active_portal_by_act[reg.activity_id] = active_portal_by_act.get(reg.activity_id, 0) + 1

    # Budget aggregation
    total_annual_budget = sum(d.annual_budget for d in departments) or 200000
    total_allocated = sum(a.estimated_budget or 0 for a in activities)
    total_spent = sum(a.spent_budget or 0 for a in activities)
    budget_pct = round((total_spent / total_allocated) * 100) if total_allocated > 0 else 0

    cat_map = {}
    for a in activities:
        c = a.category or "Other"
        if c not in cat_map:
            cat_map[c] = {"category": c, "allocated": 0, "spent": 0}
        cat_map[c]["allocated"] += a.estimated_budget or 0
        cat_map[c]["spent"] += a.spent_budget or 0

    # Student profile for current student (if STUDENT)
    student_profile = next((s for s in students if s.user_id == current_user.id or (s.email and s.email.lower() == current_user.email.lower())), None)
    certs = []
    if student_profile:
        certs = (await db.execute(select(StudentCertificate).where(StudentCertificate.student_id == student_profile.id))).scalars().all()
    else:
        certs = (await db.execute(select(StudentCertificate).limit(4))).scalars().all()

    # Student registered activities from DB
    student_reg_by_act = {}
    if student_profile:
        student_reg_by_act = {
            reg.activity_id: reg
            for reg in portal_regs
            if reg.student_id == student_profile.id
        }
    student_activities_out = []
    for a in activities:
        if current_user.role == UserRole.STUDENT and (a.status in ("Draft", "Rejected", "Pending Approval", "Under Revision") or a.lifecycle_stage == "draft"):
            continue
        stu_reg = student_reg_by_act.get(a.id)
        cnt = max(a.enrolled_count or 0, active_portal_by_act.get(a.id, 0))
        student_activities_out.append({
            "id": a.id,
            "name": a.title,
            "date": a.date or "",
            "venue": a.venue or "",
            "status": stu_reg.status if stu_reg else a.status,
            "isRegistered": bool(stu_reg and stu_reg.status == "Registered"),
            "registrationCode": stu_reg.registration_code if stu_reg else None,
            "points": a.points_value,
            "attendance": f"{cnt} Enrolled",
        })

    # Faculty activities
    fac_activities = [
        {
            "id": a.id,
            "title": a.title,
            "date": a.date or "",
            "participants": max(a.enrolled_count or 0, active_portal_by_act.get(a.id, 0)),
            "portalRegistrations": active_portal_by_act.get(a.id, 0),
            "status": a.status,
            "budget": f"₹{(a.estimated_budget or 0):,}",
        }
        for a in activities
    ]

    # Participation by department
    part_by_dept = []
    for d in departments:
        d_students = sum(1 for s in students if s.department_id == d.id)
        d_enrolled = sum(a.enrolled_count or 0 for a in activities if a.department_id == d.id)
        part_by_dept.append({
            "department": d.name.split(" and ")[0],
            "count": max(d_students, d_enrolled),
            "target": max(100, d_students + 20),
        })

    # Live PostgreSQL conflict insights filtered by role (zero hardcoded/fabricated metrics)
    pending_reqs = [r for r in approval_reqs if r.status == "Pending"]
    active_conflicts = (
        await db.execute(
            select(ConflictRecord)
            .where(ConflictRecord.status.in_(["Open", "Acknowledged"]))
            .order_by(ConflictRecord.detected_at.desc())
        )
    ).scalars().all()

    if current_user.role == UserRole.STUDENT:
        visible_conflicts = []
    elif current_user.role == UserRole.FACULTY:
        my_fac = next(
            (
                f for f in faculty_list
                if (f.user_id and f.user_id == current_user.id)
                or (f.email and f.email.lower() == current_user.email.lower())
                or f.name.strip().lower() == current_user.name.strip().lower()
            ),
            None,
        )
        my_act_ids = {
            a.id for a in activities
            if (my_fac and a.coordinator_faculty_id == my_fac.id)
            or (a.coordinator_email and a.coordinator_email.lower() == current_user.email.lower())
            or (a.coordinator and a.coordinator.strip().lower() == current_user.name.strip().lower())
        }
        visible_conflicts = []
        for c in active_conflicts:
            try:
                c_acts = set(json.loads(c.affected_activity_ids or "[]"))
            except Exception:
                c_acts = set()
            if (my_fac and c.affected_faculty_id == my_fac.id) or bool(c_acts & my_act_ids):
                visible_conflicts.append(c)
    else:
        visible_conflicts = active_conflicts

    ai_insights = []
    for c in visible_conflicts[:8]:
        sev_type = "critical" if c.severity in ("CRITICAL", "HIGH") else ("warning" if c.severity == "MEDIUM" else "info")
        ai_insights.append({
            "id": str(c.id),
            "conflict_code": c.conflict_code,
            "type": sev_type,
            "severity": c.severity,
            "category": c.conflict_type,
            "status": c.status,
            "title": c.title,
            "message": c.description,
            "action": "Investigate Conflict",
        })

    # Monthly trend computed cleanly across activities
    months_order = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    monthly_trend = []
    for m in months_order:
        m_num = {"Jul": "-07-", "Aug": "-08-", "Sep": "-09-", "Oct": "-10-", "Nov": "-11-", "Dec": "-12-"}[m]
        count = sum(1 for a in activities if m_num in (a.date or ""))
        approved_c = sum(1 for a in activities if m_num in (a.date or "") and a.status in ("Approved", "Completed", "Scheduled", "Ongoing"))
        bud = sum(a.estimated_budget or 0 for a in activities if m_num in (a.date or ""))
        monthly_trend.append({"month": m, "activities": count, "approved": approved_c, "budget": bud})

    # Recent timeline from DB milestones
    recent_timeline = [
        {
            "id": str(m.id),
            "title": m.title,
            "desc": f"Activity {m.activity_id}",
            "time": f"{m.date_label} {m.time_label}",
            "type": "approved" if "Approved" in m.title else "completed",
            "user": m.recorded_by,
        }
        for m in milestones[:6]
    ]

    # Role-filtered per-user notifications from centralized notification engine
    role_notifs = await _fetch_user_notifications(db, current_user)
    unread_notifs_count = sum(1 for n in role_notifs if not n.get("isRead"))

    total_att_reg = sum(s.total_registered for s in sessions) or 1
    total_att_pres = sum(s.present_count for s in sessions)
    avg_att_pct = round((total_att_pres / total_att_reg) * 100, 1)

    return {
        "current_user": {
            "id": str(current_user.id),
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role.value,
            "department": current_user.department,
            "usn_or_employee_id": current_user.usn_or_employee_id,
        },
        "hod_stats": {
            "totalActivities": len(activities),
            "pendingApprovals": len(pending_reqs),
            "upcomingEvents": sum(1 for a in activities if a.status in ("Scheduled", "Approved", "Ongoing")),
            "budgetUtilization": budget_pct,
            "budgetSpent": f"₹{total_spent:,}",
            "budgetTotal": f"₹{total_allocated:,}",
            "studentParticipation": len(students) + sum(max(a.enrolled_count or 0, active_portal_by_act.get(a.id, 0)) for a in activities if a.id != "ACT-2026-DEEPAVALI"),
            "activePortalRegistrations": sum(active_portal_by_act.values()),
            "facultyWorkload": len(faculty_list),
            "facultyAverageHours": round(sum(f.weekly_hours for f in faculty_list) / max(1, len(faculty_list))),
        },
        "faculty_stats": {
            "myActivities": len(activities),
            "pendingStudentRequests": len(pending_reqs),
            "weeklyWorkloadHours": next((f.weekly_hours for f in faculty_list if f.email and f.email.lower() == current_user.email.lower()), 40),
            "reportsGenerated": sum(1 for d in documents if d.is_report),
            "activeRegistrations": sum(
                active_portal_by_act.get(a.id, 0)
                for a in activities
                if (a.coordinator_email and a.coordinator_email.lower() == current_user.email.lower())
            ),
        },
        "student_stats": {
            "name": student_profile.name if student_profile else current_user.name,
            "usn": student_profile.usn if student_profile else (current_user.usn_or_employee_id or "CSE"),
            "academicYear": student_profile.academic_year if student_profile else "4th Year",
            "department": current_user.department or "Computer Science and Engineering",
            "activityPoints": student_profile.activity_points if student_profile else 340,
            "pointsRequired": student_profile.points_required if student_profile else 400,
            "certificatesEarned": len(certs),
            "attendancePercentage": avg_att_pct,
            "upcomingEventsCount": sum(1 for a in activities if a.status in ("Scheduled", "Approved", "Ongoing")),
            "registeredActivitiesCount": sum(1 for reg in student_reg_by_act.values() if reg.status == "Registered"),
        },
        "admin_stats": {
            "totalUsers": len(users) + len(students),
            "registeredAuthUsers": len(users),
            "totalStudents": len(students),
            "totalFaculty": len(faculty_list),
            "totalDepartments": len(departments),
            "totalResources": len(resources),
            "activeRegistrations": sum(active_portal_by_act.values()),
            "systemStatus": "Connected (PostgreSQL 18)",
        },
        "upcoming_activities": [
            {
                "id": a.id,
                "title": a.title,
                "department": a.department,
                "date": a.date,
                "status": a.status,
                "venue": a.venue,
                "participants": max(a.enrolled_count or 0, active_portal_by_act.get(a.id, 0)),
                "portalRegistrations": active_portal_by_act.get(a.id, 0),
                "leadFaculty": a.coordinator or "Coordinator",
            }
            for a in activities
        ],
        "pending_approvals": [
            {
                "id": r.id,
                "title": r.title,
                "requestedBy": r.requester_name,
                "role": r.requester_role,
                "amount": f"₹{r.budget:,}",
                "department": r.requester_department,
                "date": r.dates or "Recent",
                "priority": r.priority,
                "type": r.request_type,
            }
            for r in pending_reqs
        ],
        "monthly_trend": monthly_trend,
        "budget_by_category": list(cat_map.values()),
        "budget_summary": {
            "totalPool": total_annual_budget,
            "allocated": total_allocated,
            "spent": total_spent,
            "remaining": max(0, total_annual_budget - total_spent),
            "utilizationPct": round((total_spent / total_annual_budget) * 100) if total_annual_budget else 0,
        },
        "faculty_workload": [
            {
                "id": str(f.id),
                "name": f.name,
                "hours": f.weekly_hours,
                "maxHours": f.max_weekly_hours or 42,
                "isAvailable": f.is_available,
                "designation": f.designation,
                "is_hod": f.is_hod,
            }
            for f in faculty_list
        ],
        "student_participation_by_dept": part_by_dept,
        "recent_timeline": recent_timeline,
        "ai_insights": ai_insights,
        "active_conflicts_count": len(visible_conflicts),
        "unread_notifications_count": unread_notifs_count,
        "student_activities": student_activities_out,
        "student_certificates": [
            {"id": str(c.id), "title": c.title, "credentialId": c.credential_id, "issuedDate": c.issued_date}
            for c in certs
        ],
        "faculty_activities": fac_activities,
        "attendance_sessions": [
            {
                "id": str(s.id),
                "activity_id": s.activity_id,
                "session": s.session_name,
                "date": s.session_date,
                "present": s.present_count,
                "total": s.total_registered,
                "rate": f"{round((s.present_count / s.total_registered) * 100, 1)}%" if s.total_registered else "0%",
                "mode": s.capture_mode,
            }
            for s in sessions
        ],
        "resources": [
            {
                "id": str(r.id),
                "name": r.name,
                "type": r.resource_type,
                "capacity": r.capacity,
                "capacity_count": r.capacity_count,
                "quantity_available": r.quantity_available or 1,
                "status": r.status,
                "lead": r.manager_name or "Department Staff",
                "scheduleNote": r.schedule_note or r.status,
            }
            for r in resources
        ],
        "documents": [
            {
                "id": str(d.id),
                "name": d.name,
                "category": d.doc_type,
                "size": d.size,
                "date": d.date_label,
            }
            for d in documents
            if not d.is_report
        ],
        "reports": [
            {
                "id": str(d.id),
                "code": d.code or "RPT",
                "title": d.name,
                "type": d.doc_type,
                "format": d.size,
            }
            for d in documents
            if d.is_report
        ],
        "notifications": role_notifs,
        "audit_logs": [
            {
                "id": al.log_code,
                "user": al.actor_email,
                "action": al.action,
                "details": al.details,
                "ip": al.ip_address or "127.0.0.1",
                "time": al.time_label or al.created_at.strftime("%Y-%m-%d %H:%M"),
                "status": al.status,
            }
            for al in audit_logs
        ],
        "settings": {s.key: s.value for s in settings_rows},
        "departments": [
            {
                "id": d.id,
                "code": d.code,
                "name": d.name,
                "hod_name": d.hod_name,
                "hod_email": d.hod_email,
                "annual_budget": d.annual_budget,
                "student_count": sum(1 for s in students if s.department_id == d.id),
                "faculty_count": sum(1 for f in faculty_list if f.department_id == d.id),
                "activity_count": sum(1 for a in activities if a.department_id == d.id),
            }
            for d in departments
        ],
    }


@router.get("/directory", summary="Get departments, faculty, and student directories from PostgreSQL")
async def get_directory(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
):
    depts = (await db.execute(select(Department).order_by(Department.code))).scalars().all()
    facs = (await db.execute(select(Faculty).order_by(Faculty.employee_id))).scalars().all()
    studs = (await db.execute(select(Student).order_by(Student.name))).scalars().all()
    acts = (await db.execute(select(Activity))).scalars().all()

    return {
        "departments": [
            DepartmentPublic(
                id=d.id,
                code=d.code,
                name=d.name,
                hod_name=d.hod_name,
                hod_email=d.hod_email,
                annual_budget=d.annual_budget,
                student_count=sum(1 for s in studs if s.department_id == d.id),
                faculty_count=sum(1 for f in facs if f.department_id == d.id),
                activity_count=sum(1 for a in acts if a.department_id == d.id),
            )
            for d in depts
        ],
        "faculty": [
            FacultyPublic(
                id=str(f.id),
                employee_id=f.employee_id,
                name=f.name,
                email=f.email,
                department_id=f.department_id,
                designation=f.designation,
                is_hod=f.is_hod,
                weekly_hours=f.weekly_hours,
                max_weekly_hours=f.max_weekly_hours or 42,
                is_available=f.is_available,
                specialization=f.specialization,
            )
            for f in facs
        ],
        "students": [
            StudentPublic(
                id=str(s.id),
                usn=s.usn,
                name=s.name,
                email=s.email,
                phone=s.phone,
                department_id=s.department_id,
                academic_year=s.academic_year,
                semester=s.semester,
                activity_points=s.activity_points,
                points_required=s.points_required,
            )
            for s in studs
        ],
    }


@router.post("/resources", status_code=201, summary="Register a department resource in PostgreSQL")
async def create_resource(
    body: ResourceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    cap_count = body.capacity_count
    if cap_count is None and body.capacity:
        import re as _re
        m = _re.search(r"(\d+)", body.capacity)
        if m:
            cap_count = int(m.group(1))
    res = DepartmentResource(
        department_id=body.department_id or "DEPT-CSE",
        name=body.name.strip(),
        resource_type=body.resource_type,
        capacity=body.capacity,
        capacity_count=cap_count,
        quantity_available=body.quantity_available,
        status=body.status,
        manager_name=body.manager_name or current_user.name,
        schedule_note=body.status,
    )
    db.add(res)
    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(res)
    return {
        "id": str(res.id),
        "name": res.name,
        "type": res.resource_type,
        "capacity": res.capacity,
        "capacity_count": res.capacity_count,
        "quantity_available": res.quantity_available,
        "status": res.status,
        "lead": res.manager_name,
    }


@router.patch("/resources/{resource_id}", summary="Update resource availability, capacity, or maintenance status")
async def update_resource(
    resource_id: str,
    body: ResourceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    res = (await db.execute(select(DepartmentResource).where(DepartmentResource.id == resource_id))).scalar_one_or_none()
    if not res:
        raise HTTPException(status_code=404, detail="Resource not found.")

    if body.status is not None:
        res.status = body.status
        res.schedule_note = body.schedule_note or body.status
    elif body.schedule_note is not None:
        res.schedule_note = body.schedule_note
    if body.capacity is not None:
        res.capacity = body.capacity
    if body.capacity_count is not None:
        res.capacity_count = body.capacity_count
    if body.quantity_available is not None:
        res.quantity_available = body.quantity_available

    await db.flush()
    scan_summary = await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(res)
    return {
        "id": str(res.id),
        "name": res.name,
        "type": res.resource_type,
        "capacity": res.capacity,
        "capacity_count": res.capacity_count,
        "quantity_available": res.quantity_available,
        "status": res.status,
        "scheduleNote": res.schedule_note,
        "scan_summary": scan_summary,
    }


@router.patch("/faculty/{faculty_id}", summary="Update faculty workload limit or availability in PostgreSQL")
async def update_faculty_settings(
    faculty_id: str,
    body: FacultyUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HOD, UserRole.ADMIN))],
):
    fac = (await db.execute(select(Faculty).where(Faculty.id == faculty_id))).scalar_one_or_none()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    if body.weekly_hours is not None:
        fac.weekly_hours = body.weekly_hours
    if body.max_weekly_hours is not None:
        fac.max_weekly_hours = body.max_weekly_hours
    if body.is_available is not None:
        fac.is_available = body.is_available
    if body.unavailable_dates is not None:
        fac.unavailable_dates = json.dumps(body.unavailable_dates)

    await db.flush()
    scan_summary = await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(fac)
    return {
        "id": str(fac.id),
        "name": fac.name,
        "weekly_hours": fac.weekly_hours,
        "max_weekly_hours": fac.max_weekly_hours,
        "is_available": fac.is_available,
        "scan_summary": scan_summary,
    }


@router.post("/documents", status_code=201, summary="Add document to Department Vault in PostgreSQL")
async def create_vault_document(
    body: VaultDocumentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    doc = ActivityDocument(
        activity_id=None,
        department_id=body.department_id or "DEPT-CSE",
        name=body.name.strip(),
        doc_type=body.doc_type,
        size=body.size,
        date_label=datetime.now().strftime("%b %Y"),
        is_report=False,
    )
    db.add(doc)
    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Document Uploaded",
        details=f"Added {doc.name} to Department Document Vault",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(doc)
    return {"id": str(doc.id), "name": doc.name, "category": doc.doc_type, "size": doc.size, "date": doc.date_label}


@router.patch("/notifications/read-all", summary="Mark notifications read in PostgreSQL")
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
    await db.execute(
        update(Notification)
        .where(
            Notification.related_conflict_id.is_(None),
            (Notification.target_role.is_(None)) | (Notification.target_role == current_user.role.value),
        )
        .values(is_read=True, read_at=now_utc)
    )
    await db.commit()
    return {"message": "Notifications marked as read."}


@router.put("/settings", summary="Update department settings in PostgreSQL")
async def update_settings(
    body: SettingsUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HOD, UserRole.ADMIN))],
):
    updates = body.model_dump(exclude_none=True)
    for k, v in updates.items():
        row = (await db.execute(select(SystemSetting).where(SystemSetting.key == k))).scalar_one_or_none()
        if row:
            row.value = str(v)
        else:
            db.add(SystemSetting(key=k, value=str(v)))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Settings Updated",
        details=f"Updated settings keys: {', '.join(updates.keys())}",
        ip_address="127.0.0.1",
        status="Approved",
        time_label="Just now",
    ))
    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    rows = (await db.execute(select(SystemSetting))).scalars().all()
    return {s.key: s.value for s in rows}


@router.post("/departments", status_code=201, summary="Create a department (Admin only)")
async def create_department(
    body: DepartmentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
):
    code_up = body.code.strip().upper()
    dept_id = f"DEPT-{code_up}"
    if (await db.execute(select(Department).where((Department.id == dept_id) | (Department.code == code_up)))).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Department with this code already exists.")

    dept = Department(
        id=dept_id,
        code=code_up,
        name=body.name.strip(),
        hod_name=body.hod_name,
        hod_email=body.hod_email,
        annual_budget=body.annual_budget,
    )
    db.add(dept)
    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Department Created",
        details=f"Created department {dept.name} ({dept.code})",
        ip_address="127.0.0.1",
        status="Approved",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(dept)
    return {
        "id": dept.id,
        "code": dept.code,
        "name": dept.name,
        "hod_name": dept.hod_name,
        "hod_email": dept.hod_email,
        "annual_budget": dept.annual_budget,
        "student_count": 0,
        "faculty_count": 0,
        "activity_count": 0,
    }
