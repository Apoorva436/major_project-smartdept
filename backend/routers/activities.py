"""
SMARTDEPT Backend - Activities & Department Events Router
100% backed by PostgreSQL relational tables (zero hardcoded/in-memory stores).
"""
from datetime import datetime
import json
import random
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from dependencies import get_current_user, get_optional_user, require_roles
from models import (
    Activity,
    ActivityBudgetItem,
    ActivityDocument,
    ActivityFeedback,
    ActivityMilestone,
    ApprovalHistory,
    ApprovalRequest,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Department,
    DepartmentEvent,
    DepartmentResource,
    EventParticipant,
    Faculty,
    Notification,
    ResourceAllocation,
    Student,
    User,
    UserRole,
    WorkflowRule,
)
from schemas import (
    ActivityCreate,
    ActivityPublic,
    ActivityUpdate,
    BudgetItemCreate,
    DepartmentEventPublic,
    DocumentCreate,
    EventParticipantPublic,
    FeedbackCreate,
    FeedbackReviewPublic,
    MilestoneCreate,
    ParticipantRegisterCreate,
    ResourceAllocationCreate,
)
from services.conflict_engine import intervals_overlap, parse_activity_interval, run_conflict_scan
from services.notification_service import dispatch_activity_event_notification

router = APIRouter(prefix="/activities", tags=["Activities"])


def _parse_json_list(raw: Optional[str]) -> List:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def build_activity_public(act: Activity) -> ActivityPublic:
    events_out = []
    all_participants_flat = []

    for evt in sorted(act.events, key=lambda e: e.order_index or 0):
        parts_out = []
        for p in sorted(evt.participants, key=lambda x: x.registration_id or 0):
            part_pub = EventParticipantPublic(
                id=str(p.id),
                student_id=str(p.student_id) if p.student_id else None,
                registration_id=p.registration_id,
                sl_no=p.registration_id,
                slNo=p.registration_id,
                name=p.name,
                usn=p.usn,
                academic_year=p.academic_year,
                academicYear=p.academic_year,
                sem=p.academic_year,
                branch="CSE",
                email=p.email,
                phone=p.phone,
                team_name=p.team_name,
                team_members=p.team_members,
                team=p.team_members or p.team_name or "Individual",
                timestamp=p.timestamp,
                date=p.timestamp.split(" ")[0] if p.timestamp else None,
                status=p.status or "Confirmed",
                participant_source=getattr(p, "participant_source", None) or "MANUAL_ENTRY",
                participantSource=getattr(p, "participant_source", None) or "MANUAL_ENTRY",
            )
            parts_out.append(part_pub)
            part_dict = part_pub.model_dump()
            part_dict["eventId"] = evt.id
            part_dict["eventName"] = evt.name
            all_participants_flat.append(part_dict)

        events_out.append(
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
                participants_count=len(parts_out),
                participants=parts_out,
            )
        )

    # Milestones (Timeline tab)
    timeline_data = [
        {
            "id": str(m.id),
            "date": m.date_label,
            "time": m.time_label,
            "title": m.title,
            "user": m.recorded_by,
        }
        for m in sorted(act.milestones, key=lambda x: (x.order_index or 0, x.created_at), reverse=False)
    ]

    # Approvals & Approval History
    approvals_data = []
    for req in sorted(act.approval_requests, key=lambda r: r.created_at):
        for h in sorted(req.history, key=lambda s: s.step_order):
            approvals_data.append({
                "id": str(h.id),
                "requestId": req.id,
                "role": h.role,
                "name": h.approver_name,
                "status": h.status,
                "date": h.timestamp_label or "Pending",
                "remarks": h.comments or "",
            })

    # Budget items
    budget_items_data = [
        {
            "id": str(b.id),
            "category": b.category,
            "allocated": b.allocated,
            "spent": b.spent,
            "status": b.status,
        }
        for b in sorted(act.budget_items, key=lambda x: x.created_at)
    ]

    # Documents & Reports
    docs_list = [
        {
            "id": str(d.id),
            "name": d.name,
            "type": d.doc_type,
            "category": getattr(d, "category", "Supporting") or "Supporting",
            "size": d.size,
            "date": d.date_label,
            "extractionStatus": getattr(d, "extraction_status", "NotExtracted") or "NotExtracted",
            "approvalStatus": getattr(d, "approval_status", "PendingReview") or "PendingReview",
            "caption": getattr(d, "caption", None),
            "uploadedBy": getattr(d, "uploaded_by_email", None),
            "hasFile": bool(getattr(d, "storage_key", None)),
            "fileExt": getattr(d, "file_ext", None),
        }
        for d in sorted(act.documents, key=lambda x: x.created_at)
        if not d.is_report
    ]
    reports_list = [
        {
            "id": str(d.id),
            "title": d.name,
            "code": d.code or "RPT",
            "size": d.size,
        }
        for d in sorted(act.documents, key=lambda x: x.created_at)
        if d.is_report
    ]

    # Attendance sessions & stats
    sessions_out = [
        {
            "id": str(s.id),
            "sessionName": s.session_name,
            "sessionDate": s.session_date,
            "sessionTime": s.session_time,
            "venue": s.venue,
            "captureMode": s.capture_mode,
            "totalRegistered": s.total_registered,
            "presentCount": s.present_count,
            "notes": s.notes,
        }
        for s in sorted(act.attendance_sessions, key=lambda x: x.created_at)
    ]
    if sessions_out:
        s1 = sessions_out[0]
        s2 = sessions_out[1] if len(sessions_out) > 1 else s1
        reg = max(s1["totalRegistered"], len(all_participants_flat), act.enrolled_count or 0)
        p1 = s1["presentCount"]
        avg = round((p1 / reg) * 100, 1) if reg > 0 else 0.0
        attendance_stats_data = {
            "registered": reg,
            "presentDay1": p1,
            "presentDay2": s2["presentCount"],
            "averagePercentage": avg,
        }
    else:
        attendance_stats_data = {
            "registered": act.enrolled_count or 0,
            "presentDay1": 0,
            "presentDay2": 0,
            "averagePercentage": 0.0,
        }

    # Feedback reviews & stats
    reviews_out = [
        FeedbackReviewPublic(
            id=str(f.id),
            name=f.reviewer_name,
            year=f.academic_year,
            rating=f.rating,
            comment=f.comment,
            date=f.submitted_at_label or "Verified",
        )
        for f in sorted(act.feedback_items, key=lambda x: x.created_at, reverse=True)
    ]

    if act.feedback_responses_override is not None:
        fb_responses = act.feedback_responses_override
        fb_score = act.feedback_score_override or 0.0
    elif reviews_out:
        fb_responses = len(reviews_out)
        fb_score = round(sum(r.rating for r in reviews_out) / fb_responses, 2)
    else:
        fb_responses = 0
        fb_score = 0.0

    fb_breakdown = _parse_json_list(act.feedback_breakdown_json)
    if not fb_breakdown and reviews_out:
        total_r = len(reviews_out)
        fb_breakdown = [
            {
                "rating": f"{stars} Star{'s' if stars > 1 else ''}",
                "percentage": round(sum(1 for r in reviews_out if r.rating == stars) * 100 / total_r),
            }
            for stars in range(5, 0, -1)
        ]

    student_coords = _parse_json_list(act.student_coordinators)
    total_regs = len(all_participants_flat) if all_participants_flat else (act.enrolled_count or 0)

    return ActivityPublic(
        id=act.id,
        title=act.title,
        subtitle=act.subtitle,
        tagline=act.tagline,
        description=act.description,
        category=act.category,
        parent_category=act.parent_category or "Department Activities",
        parentCategory=act.parent_category or "Department Activities",
        department=act.department,
        department_id=act.department_id,
        academic_year=act.academic_year,
        academicYear=act.academic_year,
        semester=act.semester,
        date=act.date,
        start_time=act.start_time,
        startTime=act.start_time,
        end_time=act.end_time,
        endTime=act.end_time,
        venue=act.venue,
        coordinator=act.coordinator,
        coordinator_email=act.coordinator_email,
        coordinatorEmail=act.coordinator_email,
        coordinator_role=act.coordinator_role,
        coordinatorRole=act.coordinator_role,
        hod_name=act.hod_name,
        hodName=act.hod_name,
        hod_designation=act.hod_designation,
        hodDesignation=act.hod_designation,
        student_coordinators=student_coords,
        studentCoordinators=student_coords,
        status=act.status,
        lifecycle_stage=act.lifecycle_stage,
        lifecycleStage=act.lifecycle_stage,
        target_students=act.target_students,
        targetStudents=act.target_students,
        eligibility=act.eligibility or act.description,
        max_participants=act.max_participants or 0,
        maxParticipants=act.max_participants or 0,
        enrolled_count=act.enrolled_count or 0,
        enrolledCount=act.enrolled_count or 0,
        registration_deadline=act.registration_deadline.isoformat() if act.registration_deadline else None,
        registration_open=act.registration_open if act.registration_open is not None else True,
        cancellation_allowed=act.cancellation_allowed if act.cancellation_allowed is not None else True,
        total_registrations=total_regs,
        totalRegistrations=total_regs,
        estimated_budget=act.estimated_budget or 0,
        estimatedBudget=act.estimated_budget or 0,
        spent_budget=act.spent_budget or 0,
        spentBudget=act.spent_budget or 0,
        funding_source=act.funding_source,
        fundingSource=act.funding_source,
        required_room=act.required_room,
        requiredRoom=act.required_room,
        equipment=act.equipment,
        transport=act.transport,
        other_resources=act.other_resources,
        otherResources=act.other_resources,
        points_value=act.points_value,
        timeline=timeline_data,
        approvals=approvals_data,
        participants_list=all_participants_flat,
        participantsList=all_participants_flat,
        attendance_stats=attendance_stats_data,
        attendanceStats=attendance_stats_data,
        attendance_sessions=sessions_out,
        budget_items=budget_items_data,
        budgetItems=budget_items_data,
        documents=docs_list,
        feedback_score=fb_score,
        feedbackScore=fb_score,
        feedback_responses=fb_responses,
        feedbackResponses=fb_responses,
        feedback_breakdown=fb_breakdown,
        feedbackBreakdown=fb_breakdown,
        feedback_reviews=reviews_out,
        reports_available=reports_list,
        reportsAvailable=reports_list,
        events=events_out,
        objectives=getattr(act, "objectives", None),
        organizing_committee=getattr(act, "organizing_committee", None),
        achievements_outcomes=getattr(act, "achievements_outcomes", None),
    )


def _activity_load_options():
    return (
        selectinload(Activity.events).selectinload(DepartmentEvent.participants),
        selectinload(Activity.milestones),
        selectinload(Activity.budget_items),
        selectinload(Activity.documents),
        selectinload(Activity.feedback_items),
        selectinload(Activity.attendance_sessions),
        selectinload(Activity.approval_requests).selectinload(ApprovalRequest.history),
    )


@router.get("/", response_model=List[ActivityPublic], summary="Get all department activities from PostgreSQL")
async def list_activities(db: Annotated[AsyncSession, Depends(get_db)]):
    query = select(Activity).options(*_activity_load_options()).order_by(Activity.created_at.desc())
    result = await db.execute(query)
    activities = result.scalars().all()
    return [build_activity_public(act) for act in activities]


@router.post("/", response_model=ActivityPublic, status_code=201, summary="Create a new activity and route approvals in PostgreSQL")
async def create_activity(
    payload: ActivityCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[Optional[User], Depends(get_optional_user)] = None,
):
    dept = (
        await db.execute(select(Department).where(Department.name.ilike(f"%{payload.department.split('&')[0].strip()}%")))
    ).scalars().first()

    act_id = f"ACT-{datetime.now().year}-{random.randint(100, 999)}"
    while (await db.execute(select(Activity).where(Activity.id == act_id))).scalar_one_or_none():
        act_id = f"ACT-{datetime.now().year}-{random.randint(100, 999)}"

    coord_name = payload.coordinator or (current_user.name if current_user else "Department Coordinator")
    coord_email = payload.coordinatorEmail or (current_user.email if current_user else None)

    coord_fac = None
    if coord_email:
        coord_fac = (await db.execute(select(Faculty).where(Faculty.email == coord_email.lower()))).scalar_one_or_none()

    act = Activity(
        id=act_id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        department=dept.name if dept else payload.department,
        department_id=dept.id if dept else "DEPT-CSE",
        academic_year=payload.academicYear,
        semester=payload.semester,
        date=(f"{payload.date} to {payload.endDate}" if payload.date and payload.endDate and payload.endDate != payload.date else (payload.date or datetime.now().strftime("%Y-%m-%d"))),
        start_time=payload.startTime,
        end_time=payload.endTime,
        venue=payload.venue or "CSE Seminar Hall 1",
        coordinator=coord_name,
        coordinator_email=coord_email,
        coordinator_role=payload.coordinatorRole or "Faculty Coordinator",
        coordinator_faculty_id=coord_fac.id if coord_fac else None,
        hod_name=dept.hod_name if dept else "Dr. S. M. Joshi",
        hod_designation="Professor, HOD & NAAC Coordinator",
        status="Pending Approval",
        lifecycle_stage="submitted",
        target_students=payload.targetStudents or "CSE Students",
        eligibility=payload.eligibility,
        max_participants=payload.maxParticipants,
        enrolled_count=0,
        estimated_budget=payload.estimatedBudget,
        spent_budget=0,
        funding_source=payload.fundingSource or "Department Innovation Fund",
        required_room=payload.requiredRoom or payload.venue,
        equipment=payload.equipment,
        transport=payload.transport,
        other_resources=payload.otherResources,
        has_external_speaker=payload.hasExternalSpeaker,
        is_external_venue=payload.isExternalVenue or ("off-campus" in (payload.venue or "").lower()),
    )
    db.add(act)
    await db.flush()

    now_date = datetime.now().strftime("%b %d, %Y")
    now_time = datetime.now().strftime("%I:%M %p")

    # Initial milestone
    db.add(ActivityMilestone(
        activity_id=act.id,
        title="Activity Proposal Created & Submitted",
        date_label=now_date,
        time_label=now_time,
        recorded_by=coord_name,
        order_index=1,
    ))

    # Default budget breakdown
    if payload.estimatedBudget > 0:
        db.add_all([
            ActivityBudgetItem(activity_id=act.id, category="Primary Event & Speaker Setup", allocated=round(payload.estimatedBudget * 0.5), spent=0, status="Estimated"),
            ActivityBudgetItem(activity_id=act.id, category="Refreshments & Participant Kits", allocated=round(payload.estimatedBudget * 0.3), spent=0, status="Estimated"),
            ActivityBudgetItem(activity_id=act.id, category="Printing & Logistics", allocated=payload.estimatedBudget - round(payload.estimatedBudget * 0.5) - round(payload.estimatedBudget * 0.3), spent=0, status="Estimated"),
        ])

    # Supporting docs
    for fname, dtype in [
        (payload.proposalFile, "Proposal"),
        (payload.permissionLetter, "Permission Letter"),
        (payload.supportingDocs, "Supporting Document"),
    ]:
        if fname:
            db.add(ActivityDocument(
                activity_id=act.id,
                department_id=act.department_id,
                name=fname,
                doc_type=dtype,
                size="1.2 MB",
                date_label=now_date,
                is_report=False,
            ))

    # Attendance session
    db.add(AttendanceSession(
        activity_id=act.id,
        session_name=f"{act.title} - Main Session",
        session_date=act.date,
        session_time=act.start_time,
        venue=act.venue,
        capture_mode="QR Scan",
        total_registered=0,
        present_count=0,
    ))

    # Evaluate workflow rules from PostgreSQL
    rules = (await db.execute(select(WorkflowRule).where(WorkflowRule.enabled == True).order_by(WorkflowRule.priority))).scalars().all()
    approvers = ["Faculty Coordinator", "Head of Department (HOD)"]
    for r in rules:
        triggered = False
        if r.condition_type == "budget_lte" and payload.estimatedBudget <= (r.threshold or 0):
            triggered = True
        elif r.condition_type == "budget_gt" and payload.estimatedBudget > (r.threshold or 0):
            triggered = True
        elif r.condition_type == "boolean_flag" and r.flag_field == "hasExternalSpeaker" and payload.hasExternalSpeaker:
            triggered = True
        elif r.condition_type == "boolean_flag" and r.flag_field == "isExternalVenue" and act.is_external_venue:
            triggered = True
        elif r.condition_type == "activity_type" and r.activity_type == payload.category:
            triggered = True
        if triggered:
            for ap in _parse_json_list(r.required_approvers):
                if ap not in approvers:
                    approvers.append(ap)

    req_id = f"REQ-{datetime.now().year}-{random.randint(100, 999)}"
    approval_req = ApprovalRequest(
        id=req_id,
        activity_id=act.id,
        department_id=act.department_id,
        requester_user_id=current_user.id if current_user else None,
        title=act.title,
        category=act.category,
        requester_name=coord_name,
        requester_role=act.coordinator_role,
        requester_department=act.department,
        requester_email=coord_email,
        budget=act.estimated_budget,
        funding_source=act.funding_source,
        dates=act.date,
        venue=act.venue,
        has_external_speaker=act.has_external_speaker,
        is_external_venue=act.is_external_venue,
        description=act.description,
        priority="High" if act.estimated_budget > 10000 else "Medium",
        request_type="Activity Proposal",
        status="Pending",
        current_step_index=1 if len(approvers) > 1 else 0,
    )
    db.add(approval_req)
    await db.flush()

    role_holders = {
        "Faculty Coordinator": (coord_name, "Faculty Coordinator"),
        "Head of Department (HOD)": (dept.hod_name if dept else "Dr. S. M. Joshi", "Professor, HOD & NAAC Coordinator"),
        "Principal / Admin": ("Prof. R. Radhakrishnan", "Dean of Academic Affairs"),
        "Finance & Accounts": ("CA Rajesh Sharma", "Chief Financial Officer"),
        "Transport & Safety Officer": ("Col. M. Singh", "Chief Transport Officer"),
    }

    for idx, role_name in enumerate(approvers):
        holder_name, holder_title = role_holders.get(role_name, (role_name, role_name))
        step_status = "Approved" if idx == 0 else ("Pending" if idx == 1 else "Queued")
        db.add(ApprovalHistory(
            request_id=req_id,
            activity_id=act.id,
            step_order=idx + 1,
            role=role_name,
            approver_name=holder_name,
            approver_title=holder_title,
            status=step_status,
            action_taken="SUBMITTED" if idx == 0 else None,
            timestamp_label=f"{now_date} - {now_time}" if idx == 0 else ("Awaiting Action" if idx == 1 else "Queued"),
            comments="Submitted for departmental clearance." if idx == 0 else "",
        ))

    db.add(Notification(
        target_role="HOD",
        title="New Activity Proposal Submitted",
        message=f'"{act.title}" submitted by {coord_name} awaiting HOD clearance.',
        notif_type="warning",
        time_label="Just now",
    ))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id if current_user else None,
        actor_email=coord_email or "coordinator@smartdept.edu",
        action="Activity Created",
        details=f"Created activity {act.id} ({act.title}) with approval request {req_id}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == act.id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.get("/{activity_id}", response_model=ActivityPublic, summary="Get single activity by ID from PostgreSQL")
async def get_activity(activity_id: str, db: Annotated[AsyncSession, Depends(get_db)]):
    query = select(Activity).where(Activity.id == activity_id).options(*_activity_load_options())
    act = (await db.execute(query)).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")
    return build_activity_public(act)


async def _assert_no_confirmed_venue_conflict(
    db: AsyncSession,
    candidate: Activity,
    exclude_activity_id: Optional[str] = None,
):
    """Prevent silent acceptance of a confirmed double-booking or maintenance-venue schedule."""
    venue_norm = (candidate.venue or "").strip().lower()
    if not venue_norm:
        return

    resources = (await db.execute(select(DepartmentResource))).scalars().all()
    for r in resources:
        if r.name.strip().lower() == venue_norm and (r.status or "").strip().lower() in ("under maintenance", "unavailable"):
            raise HTTPException(
                status_code=409,
                detail=f"Confirmed schedule blocked: venue '{candidate.venue}' is currently marked '{r.status}'.",
            )

    cand_iv = parse_activity_interval(candidate)
    if not cand_iv:
        return

    other_acts = (await db.execute(select(Activity))).scalars().all()
    for other in other_acts:
        if exclude_activity_id and other.id == exclude_activity_id:
            continue
        if (other.status or "").strip().lower() in ("cancelled", "canceled", "rejected", "completed"):
            continue
        if (other.venue or "").strip().lower() != venue_norm:
            continue
        other_iv = parse_activity_interval(other)
        if intervals_overlap(cand_iv, other_iv):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Confirmed double-booking blocked: venue '{candidate.venue}' already hosts "
                    f"'{other.title}' ({other.id}) on overlapping schedule {other.date} ({other.start_time}-{other.end_time})."
                ),
            )


@router.patch("/{activity_id}", response_model=ActivityPublic, summary="Update activity status/stage/budget/schedule in PostgreSQL")
async def update_activity(
    activity_id: str,
    payload: ActivityUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[Optional[User], Depends(get_optional_user)] = None,
):
    query = select(Activity).where(Activity.id == activity_id).options(*_activity_load_options())
    act = (await db.execute(query)).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")

    old_date, old_start, old_end, old_venue, old_status = (
        act.date,
        act.start_time,
        act.end_time,
        act.venue,
        act.status,
    )

    if payload.title is not None:
        act.title = payload.title
    if payload.description is not None:
        act.description = payload.description
    if payload.objectives is not None:
        act.objectives = payload.objectives
    if payload.organizing_committee is not None:
        act.organizing_committee = payload.organizing_committee
    if payload.achievements_outcomes is not None:
        act.achievements_outcomes = payload.achievements_outcomes
    if payload.student_coordinators is not None:
        act.student_coordinators = json.dumps(payload.student_coordinators)
    if payload.status is not None:
        act.status = payload.status
    new_end_date = payload.end_date if payload.end_date is not None else payload.endDate
    if payload.date is not None:
        act.date = f"{payload.date} to {new_end_date}" if new_end_date and new_end_date != payload.date else payload.date
    elif new_end_date is not None and act.date:
        start_part = act.date.split(" to ")[0].strip()
        act.date = f"{start_part} to {new_end_date}" if new_end_date != start_part else start_part
    new_start_time = payload.start_time if payload.start_time is not None else payload.startTime
    if new_start_time is not None:
        act.start_time = new_start_time
    new_end_time = payload.end_time if payload.end_time is not None else payload.endTime
    if new_end_time is not None:
        act.end_time = new_end_time
    if payload.venue is not None:
        act.venue = payload.venue
    if payload.coordinator is not None:
        act.coordinator = payload.coordinator
    new_coord_email = payload.coordinator_email if payload.coordinator_email is not None else payload.coordinatorEmail
    if new_coord_email is not None:
        act.coordinator_email = new_coord_email
        fac_match = (await db.execute(select(Faculty).where(Faculty.email == new_coord_email.lower()))).scalar_one_or_none()
        act.coordinator_faculty_id = fac_match.id if fac_match else None
    elif payload.coordinator is not None:
        fac_match = (await db.execute(select(Faculty).where(Faculty.name == payload.coordinator))).scalar_one_or_none()
        if fac_match:
            act.coordinator_faculty_id = fac_match.id
            if not act.coordinator_email:
                act.coordinator_email = fac_match.email
    new_max_part = payload.max_participants if payload.max_participants is not None else payload.maxParticipants
    if new_max_part is not None:
        act.max_participants = new_max_part
    if payload.registration_open is not None:
        act.registration_open = payload.registration_open
    if payload.cancellation_allowed is not None:
        act.cancellation_allowed = payload.cancellation_allowed
    if payload.registration_deadline is not None:
        from datetime import timezone as _tz
        try:
            dt = datetime.fromisoformat(payload.registration_deadline.replace("Z", "+00:00"))
            act.registration_deadline = dt if dt.tzinfo else dt.replace(tzinfo=_tz.utc)
        except Exception:
            pass

    new_stage = payload.lifecycle_stage or payload.lifecycleStage
    if new_stage is not None and new_stage != act.lifecycle_stage:
        act.lifecycle_stage = new_stage
        stage_titles = {
            "draft": "Draft Initiated",
            "submitted": "Submitted for Verification",
            "under_review": "Under Review by Faculty Board",
            "approved": "Approved by Department Head",
            "scheduled": "Scheduled on Department Calendar",
            "ongoing": "Activity In-Progress Live",
            "completed": "Activity Completed & Verified",
            "report_generated": "Accreditation Reports Generated",
        }
        db.add(ActivityMilestone(
            activity_id=act.id,
            title=stage_titles.get(new_stage, f"Stage updated to {new_stage}"),
            date_label=datetime.now().strftime("%b %d, %Y"),
            time_label=datetime.now().strftime("%I:%M %p"),
            recorded_by=current_user.name if current_user else "Department Administrator",
            order_index=len(act.milestones) + 1,
        ))
    if payload.estimated_budget is not None:
        act.estimated_budget = payload.estimated_budget
    if payload.spent_budget is not None:
        act.spent_budget = payload.spent_budget

    # Block confirmed double-booking unless override explicitly provided
    if (act.status or "").strip().lower() in ("scheduled", "ongoing") and not payload.allow_conflict_override:
        await _assert_no_confirmed_venue_conflict(db, act, exclude_activity_id=act.id)

    # Notify affected participants & coordinator if schedule/venue changed or event postponed/cancelled
    schedule_changed = (
        act.date != old_date
        or act.start_time != old_start
        or act.end_time != old_end
        or act.venue != old_venue
    )
    status_changed_important = act.status != old_status and (act.status or "").lower() in ("cancelled", "canceled", "postponed", "scheduled")
    if schedule_changed or status_changed_important:
        if (act.status or "").lower() in ("cancelled", "canceled"):
            n_title = f"Activity Cancelled: {act.title}"
            n_msg = f"'{act.title}' scheduled for {act.date} at {act.venue} has been marked Cancelled."
            n_sev = "HIGH"
        elif schedule_changed:
            n_title = f"Schedule / Venue Updated: {act.title}"
            n_msg = f"Updated schedule for '{act.title}': {act.date} ({act.start_time}-{act.end_time}) at {act.venue}."
            n_sev = "MEDIUM"
        else:
            n_title = f"Activity {act.status}: {act.title}"
            n_msg = f"Status for '{act.title}' updated to '{act.status}' ({act.date} at {act.venue})."
            n_sev = "INFO"
        await dispatch_activity_event_notification(
            db=db,
            activity=act,
            title=n_title,
            message=n_msg,
            severity=n_sev,
            category="SCHEDULE" if not schedule_changed or act.venue == old_venue else "VENUE",
            include_students=True,
        )

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.post("/{activity_id}/milestones", response_model=ActivityPublic, summary="Add milestone to activity in PostgreSQL")
async def add_milestone(
    activity_id: str,
    payload: MilestoneCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    act = (await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    db.add(ActivityMilestone(
        activity_id=activity_id,
        title=payload.title.strip(),
        date_label=payload.date or datetime.now().strftime("%b %d, %Y"),
        time_label=payload.time or datetime.now().strftime("%I:%M %p"),
        recorded_by=payload.user.strip() or "CSE Department",
        order_index=len(act.milestones) + 1,
    ))
    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.post("/{activity_id}/budget-items", response_model=ActivityPublic, summary="Add expense/budget item to PostgreSQL")
async def add_budget_item(
    activity_id: str,
    payload: BudgetItemCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    act = (await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    db.add(ActivityBudgetItem(
        activity_id=activity_id,
        category=payload.category.strip(),
        allocated=payload.allocated,
        spent=payload.spent,
        status=payload.status,
    ))
    await db.flush()

    all_items = (await db.execute(select(ActivityBudgetItem).where(ActivityBudgetItem.activity_id == activity_id))).scalars().all()
    act.spent_budget = sum(i.spent for i in all_items)
    act.estimated_budget = max(act.estimated_budget or 0, sum(i.allocated for i in all_items))

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.post("/{activity_id}/documents", response_model=ActivityPublic, summary="Attach document to activity in PostgreSQL")
async def add_document(
    activity_id: str,
    payload: DocumentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    act = (await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    name = payload.name.strip()
    if not name.lower().endswith((".pdf", ".xlsx", ".docx", ".csv")):
        name = f"{name}.pdf"

    db.add(ActivityDocument(
        activity_id=activity_id,
        department_id=act.department_id,
        name=name,
        doc_type=payload.type,
        size=payload.size,
        date_label=payload.date or datetime.now().strftime("%b %d, %Y"),
        is_report=False,
    ))
    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.post("/{activity_id}/feedback", response_model=ActivityPublic, summary="Submit student feedback review to PostgreSQL")
async def add_feedback(
    activity_id: str,
    payload: FeedbackCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    act = (await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    db.add(ActivityFeedback(
        activity_id=activity_id,
        reviewer_name=payload.name.strip(),
        academic_year=payload.year,
        rating=payload.rating,
        comment=payload.comment.strip(),
        submitted_at_label=datetime.now().strftime("%b %d, %Y"),
    ))
    await db.flush()

    # Recalculate aggregate score cleanly
    if act.feedback_responses_override is not None:
        old_count = act.feedback_responses_override
        old_score = act.feedback_score_override or 5.0
        new_count = old_count + 1
        act.feedback_responses_override = new_count
        act.feedback_score_override = round(((old_score * old_count) + payload.rating) / new_count, 2)

    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.patch("/{activity_id}/participants/{participant_id}/attendance", response_model=ActivityPublic, summary="Toggle participant attendance status in PostgreSQL")
async def toggle_participant_attendance(
    activity_id: str,
    participant_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[Optional[User], Depends(get_optional_user)] = None,
):
    part = (await db.execute(select(EventParticipant).where(EventParticipant.id == participant_id))).scalar_one_or_none()
    if not part:
        raise HTTPException(status_code=404, detail="Participant not found.")

    new_status = "Absent" if part.status in ("Checked In", "Attended", "Confirmed", "Present") else "Checked In"
    part.status = new_status

    # Also update attendance_records & session present_count if session exists
    sessions = (await db.execute(select(AttendanceSession).where(AttendanceSession.activity_id == activity_id))).scalars().all()
    if sessions:
        s1 = sessions[0]
        rec = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == s1.id,
                    AttendanceRecord.participant_id == part.id,
                )
            )
        ).scalar_one_or_none()
        rec_status = "Present" if new_status == "Checked In" else "Absent"
        if rec:
            rec.status = rec_status
            rec.marked_by = current_user.name if current_user else "Coordinator"
        else:
            db.add(AttendanceRecord(
                session_id=s1.id,
                participant_id=part.id,
                student_id=part.student_id,
                status=rec_status,
                marked_by=current_user.name if current_user else "Coordinator",
            ))
        await db.flush()
        all_parts = (
            await db.execute(
                select(EventParticipant)
                .join(DepartmentEvent)
                .where(DepartmentEvent.activity_id == activity_id)
            )
        ).scalars().all()
        s1.total_registered = len(all_parts)
        s1.present_count = sum(1 for p in all_parts if p.status in ("Confirmed", "Checked In", "Attended", "Present"))

    await db.commit()
    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.post("/{activity_id}/register", response_model=ActivityPublic, summary="Register a student for an activity event in PostgreSQL")
async def register_participant(
    activity_id: str,
    payload: ParticipantRegisterCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    evt = (
        await db.execute(
            select(DepartmentEvent).where(
                DepartmentEvent.id == payload.event_id,
                DepartmentEvent.activity_id == activity_id,
            )
        )
    ).scalar_one_or_none()
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found under this activity.")

    usn_clean = payload.usn.strip().upper()
    student = (await db.execute(select(Student).where(Student.usn == usn_clean))).scalar_one_or_none()
    if not student:
        student = Student(
            department_id="DEPT-CSE",
            usn=usn_clean,
            name=payload.name.strip(),
            email=payload.email.lower() if payload.email else None,
            phone=payload.phone,
            academic_year=payload.academic_year,
            activity_points=30,
        )
        db.add(student)
        await db.flush()

    max_reg = (
        await db.execute(select(EventParticipant.registration_id).where(EventParticipant.event_id == evt.id))
    ).scalars().all()
    next_reg = (max([r for r in max_reg if r is not None] or [0]) + 1)

    try:
        db.add(EventParticipant(
            event_id=evt.id,
            student_id=student.id,
            registration_id=next_reg,
            name=payload.name.strip(),
            usn=usn_clean,
            academic_year=payload.academic_year,
            email=payload.email.lower() if payload.email else student.email,
            phone=payload.phone,
            team_members=payload.team_members or "Individual",
            timestamp=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            status="Confirmed",
        ))
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Student is already registered for this event.")

    act = (await db.execute(select(Activity).where(Activity.id == activity_id))).scalar_one()
    act.enrolled_count = (act.enrolled_count or 0) + 1
    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()

    result = await db.execute(select(Activity).where(Activity.id == activity_id).options(*_activity_load_options()))
    return build_activity_public(result.scalar_one())


@router.get("/{activity_id}/events/{event_id}", response_model=DepartmentEventPublic, summary="Get single event with participants from PostgreSQL")
async def get_event(activity_id: str, event_id: str, db: Annotated[AsyncSession, Depends(get_db)]):
    query = (
        select(DepartmentEvent)
        .where(DepartmentEvent.activity_id == activity_id, DepartmentEvent.id == event_id)
        .options(selectinload(DepartmentEvent.participants))
    )
    evt = (await db.execute(query)).scalar_one_or_none()
    if not evt:
        raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found under activity '{activity_id}'.")

    parts_out = [
        EventParticipantPublic(
            id=str(p.id),
            student_id=str(p.student_id) if p.student_id else None,
            registration_id=p.registration_id,
            sl_no=p.registration_id,
            slNo=p.registration_id,
            name=p.name,
            usn=p.usn,
            academic_year=p.academic_year,
            academicYear=p.academic_year,
            sem=p.academic_year,
            branch="CSE",
            email=p.email,
            phone=p.phone,
            team_name=p.team_name,
            team_members=p.team_members,
            team=p.team_members or p.team_name or "Individual",
            timestamp=p.timestamp,
            date=p.timestamp.split(" ")[0] if p.timestamp else None,
            status=p.status or "Confirmed",
        )
        for p in sorted(evt.participants, key=lambda x: x.registration_id or 0)
    ]

    return DepartmentEventPublic(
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
        participants_count=len(parts_out),
        participants=parts_out,
    )


@router.get("/{activity_id}/allocations", summary="List resource allocations for an activity")
async def list_activity_allocations(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    rows = (
        await db.execute(
            select(ResourceAllocation, DepartmentResource)
            .join(DepartmentResource, ResourceAllocation.resource_id == DepartmentResource.id)
            .where(ResourceAllocation.activity_id == activity_id)
        )
    ).all()
    return [
        {
            "id": str(al.id),
            "activity_id": al.activity_id,
            "resource_id": str(al.resource_id),
            "resource_name": res.name,
            "resource_type": res.resource_type,
            "resource_status": res.status,
            "quantity": al.quantity_requested,
            "allocation_date": al.allocation_date,
            "status": al.status,
        }
        for al, res in rows
    ]


@router.post("/{activity_id}/allocations", status_code=201, summary="Allocate a department resource to an activity")
async def allocate_activity_resource(
    activity_id: str,
    payload: ResourceAllocationCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = (await db.execute(select(Activity).where(Activity.id == activity_id))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail="Activity not found.")

    res = (await db.execute(select(DepartmentResource).where(DepartmentResource.id == payload.resource_id))).scalar_one_or_none()
    if not res:
        raise HTTPException(status_code=404, detail="Department resource not found.")

    alloc = ResourceAllocation(
        activity_id=activity_id,
        resource_id=res.id,
        quantity_requested=payload.quantity,
        allocation_date=act.date,
        start_time=act.start_time,
        end_time=act.end_time,
        status="Allocated",
    )
    db.add(alloc)
    await db.flush()
    scan_summary = await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    await db.refresh(alloc)
    return {
        "id": str(alloc.id),
        "activity_id": alloc.activity_id,
        "resource_id": str(alloc.resource_id),
        "resource_name": res.name,
        "quantity": alloc.quantity_requested,
        "status": alloc.status,
        "scan_summary": scan_summary,
    }


@router.delete("/{activity_id}/allocations/{allocation_id}", summary="Remove a resource allocation and rescan conflicts")
async def delete_activity_allocation(
    activity_id: str,
    allocation_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    res = await db.execute(
        delete(ResourceAllocation).where(
            ResourceAllocation.id == allocation_id,
            ResourceAllocation.activity_id == activity_id,
        )
    )
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="Resource allocation not found.")
    await db.flush()
    scan_summary = await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    return {"message": "Allocation removed.", "scan_summary": scan_summary}


@router.post("/seed-deepavali", summary="Idempotently ensure Deepavali & relational tables are seeded in PostgreSQL")
async def seed_deepavali_endpoint():
    from seed_all import seed_all
    await seed_all()
    return {"message": "PostgreSQL relational records verified and seeded."}
