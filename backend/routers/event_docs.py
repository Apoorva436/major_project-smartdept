"""
SMARTDEPT Backend - Event Documentation, Parsing, Participant Import & Intelligent Report Router
Strictly RBAC-protected for authorized Faculty, HOD, and Admin users (403 for Students & unauthorized activities).
"""
from datetime import datetime, timezone
import json
import random
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import require_roles
from models import (
    Activity,
    ActivityBudgetItem,
    ActivityDocument,
    ActivityRegistration,
    ActivityReportHistory,
    AttendanceSession,
    AuditLog,
    Department,
    DepartmentEvent,
    DocumentExtractionRecord,
    EventParticipant,
    Student,
    User,
    UserRole,
)
from routers.registrations import _is_activity_authorized, _resolve_user_scope
from services.conflict_engine import run_conflict_scan
from services.documents_engine import (
    IMAGE_EXTENSIONS,
    analyze_participant_rows,
    extract_document_payload,
    format_size_label,
    resolve_secure_path,
    save_secure_file,
    validate_upload_bytes,
)
from services.report_generator import REPORT_TYPES, assemble_report_context, build_event_report_pdf

router = APIRouter(prefix="/api/event-docs", tags=["Event Documentation & Reports"])


class ManualDetailsBody(BaseModel):
    description: Optional[str] = None
    objectives: Optional[str] = None
    organizing_committee: Optional[str] = None
    achievements_outcomes: Optional[str] = None
    date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    student_coordinators: Optional[List[str]] = None


class ManualParticipantRow(BaseModel):
    name: str
    usn: Optional[str] = None
    academic_year: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    team_members: Optional[str] = "Individual"
    event_id: Optional[str] = None


class ManualParticipantsBatchBody(BaseModel):
    participants: List[ManualParticipantRow]


class ManualAttendanceBody(BaseModel):
    session_name: str
    session_date: Optional[str] = None
    venue: Optional[str] = None
    total_registered: int
    present_count: int
    notes: Optional[str] = None


class ExtractionDecisionBody(BaseModel):
    action: str  # approve | reject
    event_id: Optional[str] = None
    approved_participants: Optional[List[Dict[str, Any]]] = None
    approved_budget_items: Optional[List[Dict[str, Any]]] = None
    edited_text: Optional[str] = None


class DocumentPatchBody(BaseModel):
    caption: Optional[str] = None
    category: Optional[str] = None


class GenerateReportBody(BaseModel):
    report_type: str = "Complete Event Report"
    title: Optional[str] = None
    included_sections: Optional[List[str]] = None
    edited_sections: Optional[Dict[str, str]] = None
    selected_photo_ids: Optional[List[str]] = None
    photo_captions: Optional[Dict[str, str]] = None


async def _authorize_activity(db: AsyncSession, activity_id: str, current_user: User) -> Activity:
    scope = await _resolve_user_scope(db, current_user)
    act = (await db.execute(select(Activity).where(Activity.id == activity_id))).scalar_one_or_none()
    if not act:
        raise HTTPException(status_code=404, detail=f"Activity '{activity_id}' not found.")
    if not _is_activity_authorized(act, scope):
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to access internal documentation or reports for this activity.",
        )
    return act


def _serialize_doc(d: ActivityDocument, ext_rec: Optional[DocumentExtractionRecord] = None) -> Dict[str, Any]:
    """Never expose private `storage_key` path."""
    ext_low = (d.file_ext or "").lower()
    is_img = ext_low in IMAGE_EXTENSIONS or "photo" in (d.category or "").lower()
    return {
        "id": str(d.id),
        "activity_id": d.activity_id,
        "name": d.name,
        "doc_type": d.doc_type,
        "category": d.category,
        "size": d.size,
        "size_bytes": d.size_bytes,
        "file_ext": d.file_ext,
        "mime_type": d.mime_type,
        "is_image": is_img,
        "has_file": bool(d.storage_key),
        "caption": d.caption,
        "uploaded_by_email": d.uploaded_by_email,
        "extraction_status": d.extraction_status,
        "approval_status": d.approval_status,
        "date": d.date_label,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "extraction_id": str(ext_rec.id) if ext_rec else None,
        "detected_entity_type": ext_rec.detected_entity_type if ext_rec else None,
        "parser_used": ext_rec.parser_used if ext_rec else None,
    }


# ── Option 1: Manual Entry Endpoints ──────────────────────────────────────

@router.put("/activities/{activity_id}/manual-details", summary="Manually enter/update activity details, committee, objectives & outcomes")
async def save_manual_activity_details(
    activity_id: str,
    body: ManualDetailsBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    if body.description is not None:
        act.description = body.description
    if body.objectives is not None:
        act.objectives = body.objectives
    if body.organizing_committee is not None:
        act.organizing_committee = body.organizing_committee
    if body.achievements_outcomes is not None:
        act.achievements_outcomes = body.achievements_outcomes
    if body.date is not None:
        act.date = body.date
    if body.start_time is not None:
        act.start_time = body.start_time
    if body.end_time is not None:
        act.end_time = body.end_time
    if body.venue is not None:
        act.venue = body.venue
    if body.coordinator is not None:
        act.coordinator = body.coordinator
    if body.student_coordinators is not None:
        act.student_coordinators = json.dumps(body.student_coordinators)

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Manual Event Details Updated",
        details=f"Updated manual event records for {act.id} ({act.title})",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    return {"message": "Event details saved to PostgreSQL.", "activity_id": act.id}


@router.post("/activities/{activity_id}/manual-participants", summary="Manually add organizer-entered participants (source=MANUAL_ENTRY)")
async def add_manual_participants(
    activity_id: str,
    body: ManualParticipantsBatchBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    if not body.participants:
        raise HTTPException(status_code=400, detail="Provide at least one participant record.")

    events = (
        await db.execute(select(DepartmentEvent).where(DepartmentEvent.activity_id == act.id).order_by(DepartmentEvent.order_index))
    ).scalars().all()

    default_evt = events[0] if events else None
    if default_evt is None:
        default_evt = DepartmentEvent(
            id=f"EVT-{act.id}-MAIN",
            activity_id=act.id,
            name=f"{act.title} — Participants",
            category=act.category,
            date=act.date,
            time=act.start_time,
            venue=act.venue,
            order_index=1,
        )
        db.add(default_evt)
        await db.flush()

    ev_by_id = {e.id: e for e in events}
    ev_by_id[default_evt.id] = default_evt
    studs_by_usn = {s.usn.strip().upper(): s for s in (await db.execute(select(Student))).scalars().all()}

    added_cnt = 0
    skipped_cnt = 0
    for row in body.participants:
        tgt_ev = ev_by_id.get(row.event_id) or default_evt
        usn_clean = (row.usn or "").strip().upper() or None
        stu_match = studs_by_usn.get(usn_clean) if usn_clean else None

        if stu_match:
            exists = (
                await db.execute(
                    select(EventParticipant).where(
                        EventParticipant.event_id == tgt_ev.id,
                        EventParticipant.student_id == stu_match.id,
                    )
                )
            ).scalar_one_or_none()
            if exists:
                skipped_cnt += 1
                continue

        max_reg = (
            await db.execute(select(EventParticipant.registration_id).where(EventParticipant.event_id == tgt_ev.id))
        ).scalars().all()
        next_reg = max([r for r in max_reg if r is not None] or [0]) + 1

        db.add(EventParticipant(
            event_id=tgt_ev.id,
            student_id=stu_match.id if stu_match else None,
            registration_id=next_reg,
            name=row.name.strip(),
            usn=usn_clean,
            academic_year=row.academic_year or (stu_match.academic_year if stu_match else None),
            email=(row.email or (stu_match.email if stu_match else None)),
            phone=row.phone,
            team_members=row.team_members or "Individual",
            timestamp=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            status="Confirmed",
            participant_source="MANUAL_ENTRY",
        ))
        added_cnt += 1

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Manual Participants Added",
        details=f"Added {added_cnt} MANUAL_ENTRY participants to {act.id} ({skipped_cnt} duplicates skipped)",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    return {"added": added_cnt, "skipped_duplicates": skipped_cnt}


@router.put("/activities/{activity_id}/attendance-summary", summary="Record/update attendance session summary for activity")
async def save_manual_attendance(
    activity_id: str,
    body: ManualAttendanceBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    if body.present_count < 0 or body.total_registered < 0 or body.present_count > max(body.total_registered, body.present_count):
        raise HTTPException(status_code=400, detail="Attendance counts must be non-negative.")

    session = AttendanceSession(
        activity_id=act.id,
        session_name=body.session_name.strip(),
        session_date=body.session_date or (act.date or datetime.now().strftime("%Y-%m-%d")),
        session_time=act.start_time,
        venue=body.venue or act.venue,
        capture_mode="Manual Organizer Entry",
        total_registered=body.total_registered,
        present_count=body.present_count,
        notes=body.notes,
    )
    db.add(session)
    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Attendance Session Recorded",
        details=f"Recorded {body.present_count}/{body.total_registered} attendance for {act.id}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.commit()
    return {"id": str(session.id), "message": "Attendance session saved to PostgreSQL."}


# ── Option 2: Secure Upload, Extraction Preview & Human Approval ──────────

@router.get("/activities/{activity_id}/documents", summary="List documents & extraction status in activity repository")
async def list_activity_documents(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    docs = (
        await db.execute(
            select(ActivityDocument)
            .where(ActivityDocument.activity_id == act.id, ActivityDocument.is_report == False)
            .order_by(ActivityDocument.created_at.desc())
        )
    ).scalars().all()
    exts = (
        await db.execute(
            select(DocumentExtractionRecord)
            .where(DocumentExtractionRecord.activity_id == act.id)
            .order_by(DocumentExtractionRecord.created_at.desc())
        )
    ).scalars().all()
    latest_ext_by_doc = {}
    for ex in exts:
        latest_ext_by_doc.setdefault(ex.document_id, ex)

    return [_serialize_doc(d, latest_ext_by_doc.get(d.id)) for d in docs]


@router.post("/activities/{activity_id}/upload", status_code=201, summary="Upload file to activity repository and extract structured preview")
async def upload_activity_document(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    file: UploadFile = File(...),
    category: str = Form("Supporting"),
    caption: Optional[str] = Form(None),
):
    act = await _authorize_activity(db, activity_id, current_user)
    content = await file.read()
    try:
        safe_name, ext = validate_upload_bytes(file.filename or "upload", content)
        storage_key = save_secure_file(f"activities/{act.id}", safe_name, content)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    extraction = extract_document_payload(safe_name, ext, category, content)

    doc_rec = ActivityDocument(
        activity_id=act.id,
        department_id=act.department_id,
        name=safe_name,
        doc_type=category,
        category=category,
        size=format_size_label(len(content)),
        size_bytes=len(content),
        file_ext=ext,
        mime_type=file.content_type or "application/octet-stream",
        storage_key=storage_key,
        uploaded_by_user_id=current_user.id,
        uploaded_by_email=current_user.email,
        extraction_status=extraction["extraction_status"],
        approval_status="PendingReview",
        caption=caption,
        date_label=datetime.now().strftime("%b %d, %Y"),
        is_report=False,
    )
    db.add(doc_rec)
    await db.flush()

    ext_rec = DocumentExtractionRecord(
        document_id=doc_rec.id,
        activity_id=act.id,
        parser_used=extraction["parser_used"],
        detected_entity_type=extraction["detected_entity_type"],
        raw_extracted_json=json.dumps(extraction["parsed"]),
        status="PendingReview",
    )
    db.add(ext_rec)
    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Event File Uploaded",
        details=f"Uploaded '{safe_name}' ({category}, {doc_rec.size}) to {act.id} -> {extraction['extraction_status']}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(doc_rec)
    await db.refresh(ext_rec)

    return {
        "document": _serialize_doc(doc_rec, ext_rec),
        "extraction": {
            "id": str(ext_rec.id),
            "parser_used": ext_rec.parser_used,
            "detected_entity_type": ext_rec.detected_entity_type,
            "status": ext_rec.status,
            "parsed": extraction["parsed"],
        },
    }


@router.patch("/activities/{activity_id}/documents/{doc_id}", summary="Update document caption or category")
async def patch_activity_document(
    activity_id: str,
    doc_id: str,
    body: DocumentPatchBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    await _authorize_activity(db, activity_id, current_user)
    doc_rec = (
        await db.execute(
            select(ActivityDocument).where(ActivityDocument.id == doc_id, ActivityDocument.activity_id == activity_id)
        )
    ).scalar_one_or_none()
    if not doc_rec:
        raise HTTPException(status_code=404, detail="Document not found under this activity.")
    if body.caption is not None:
        doc_rec.caption = body.caption
    if body.category is not None:
        doc_rec.category = body.category
        doc_rec.doc_type = body.category
    await db.commit()
    return _serialize_doc(doc_rec)


@router.get("/activities/{activity_id}/documents/{doc_id}/download", summary="Download or view an authorized uploaded file")
async def download_activity_document(
    activity_id: str,
    doc_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    inline: bool = Query(False),
):
    await _authorize_activity(db, activity_id, current_user)
    doc_rec = (
        await db.execute(
            select(ActivityDocument).where(ActivityDocument.id == doc_id, ActivityDocument.activity_id == activity_id)
        )
    ).scalar_one_or_none()
    if not doc_rec or not doc_rec.storage_key:
        raise HTTPException(status_code=404, detail="Stored file not found for this document record.")
    try:
        fpath = resolve_secure_path(doc_rec.storage_key)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid file reference.")
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="Stored file missing from repository.")

    disp = "inline" if inline else "attachment"
    return FileResponse(
        path=str(fpath),
        media_type=doc_rec.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'{disp}; filename="{doc_rec.name}"'},
    )


@router.get("/activities/{activity_id}/extractions/{doc_id}", summary="Inspect parsed extraction preview & USN matching report")
async def get_document_extraction_preview(
    activity_id: str,
    doc_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    doc_rec = (
        await db.execute(
            select(ActivityDocument).where(ActivityDocument.id == doc_id, ActivityDocument.activity_id == activity_id)
        )
    ).scalar_one_or_none()
    if not doc_rec:
        raise HTTPException(status_code=404, detail="Document not found.")

    ext_rec = (
        await db.execute(
            select(DocumentExtractionRecord)
            .where(DocumentExtractionRecord.document_id == doc_rec.id)
            .order_by(DocumentExtractionRecord.created_at.desc())
        )
    ).scalars().first()
    if not ext_rec:
        raise HTTPException(status_code=404, detail="No extraction record exists for this document.")

    parsed = json.loads(ext_rec.raw_extracted_json)
    participant_match = None

    sheets = parsed.get("sheets") or []
    if sheets and ext_rec.detected_entity_type in ("participants", "attendance", "document_text"):
        students = (await db.execute(select(Student))).scalars().all()
        students_by_usn = {s.usn.strip().upper(): s for s in students if s.usn}
        depts = {d.id: d.code for d in (await db.execute(select(Department))).scalars().all()}

        # Existing event participants across all sub-events of this activity
        ev_ids = (await db.execute(select(DepartmentEvent.id).where(DepartmentEvent.activity_id == act.id))).scalars().all()
        existing_usns = set()
        if ev_ids:
            ep_rows = (await db.execute(select(EventParticipant.usn).where(EventParticipant.event_id.in_(ev_ids)))).scalars().all()
            existing_usns = {u.strip().upper() for u in ep_rows if u}

        portal_usns = {
            u.strip().upper()
            for u in (
                await db.execute(
                    select(Student.usn)
                    .join(ActivityRegistration, ActivityRegistration.student_id == Student.id)
                    .where(ActivityRegistration.activity_id == act.id, ActivityRegistration.status == "Registered")
                )
            ).scalars().all()
            if u
        }

        participant_match = analyze_participant_rows(sheets, students_by_usn, existing_usns, portal_usns, depts)

    return {
        "document": _serialize_doc(doc_rec, ext_rec),
        "extraction_id": str(ext_rec.id),
        "parser_used": ext_rec.parser_used,
        "detected_entity_type": ext_rec.detected_entity_type,
        "status": ext_rec.status,
        "reviewed_by_email": ext_rec.reviewed_by_email,
        "reviewed_at": ext_rec.reviewed_at.isoformat() if ext_rec.reviewed_at else None,
        "parsed": parsed,
        "participant_match": participant_match,
    }


@router.post("/activities/{activity_id}/extractions/{doc_id}/approve", summary="Human approval/rejection and PostgreSQL commit for extracted data")
async def approve_or_reject_extraction(
    activity_id: str,
    doc_id: str,
    body: ExtractionDecisionBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    doc_rec = (
        await db.execute(
            select(ActivityDocument).where(ActivityDocument.id == doc_id, ActivityDocument.activity_id == activity_id)
        )
    ).scalar_one_or_none()
    if not doc_rec:
        raise HTTPException(status_code=404, detail="Document not found.")

    ext_rec = (
        await db.execute(
            select(DocumentExtractionRecord)
            .where(DocumentExtractionRecord.document_id == doc_rec.id)
            .order_by(DocumentExtractionRecord.created_at.desc())
        )
    ).scalars().first()
    if not ext_rec:
        raise HTTPException(status_code=404, detail="Extraction record not found.")

    now_utc = datetime.now(timezone.utc)
    act_verb = body.action.strip().lower()
    if act_verb not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="Action must be 'approve' or 'reject'.")

    if act_verb == "reject":
        ext_rec.status = "Rejected"
        ext_rec.reviewed_by_email = current_user.email
        ext_rec.reviewed_at = now_utc
        doc_rec.approval_status = "Rejected"
        db.add(AuditLog(
            log_code=f"LOG-{random.randint(1000, 9999)}",
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            action="Document Extraction Rejected",
            details=f"Rejected extraction for '{doc_rec.name}' under {act.id}",
            ip_address="127.0.0.1",
            status="Completed",
            time_label="Just now",
        ))
        await db.commit()
        return {"status": "Rejected", "imported_participants": 0, "imported_budget_items": 0}

    imported_participants = 0
    skipped_unmatched = 0
    imported_budget = 0

    if body.approved_participants:
        events = (
            await db.execute(select(DepartmentEvent).where(DepartmentEvent.activity_id == act.id).order_by(DepartmentEvent.order_index))
        ).scalars().all()
        target_evt = next((e for e in events if body.event_id and e.id == body.event_id), None) or (events[0] if events else None)
        if target_evt is None:
            target_evt = DepartmentEvent(
                id=f"EVT-{act.id}-IMP",
                activity_id=act.id,
                name=f"{act.title} — Imported Participants",
                category=act.category,
                date=act.date,
                time=act.start_time,
                venue=act.venue,
                order_index=1,
            )
            db.add(target_evt)
            await db.flush()

        studs_by_usn = {s.usn.strip().upper(): s for s in (await db.execute(select(Student))).scalars().all() if s.usn}
        existing_stu_ids = set(
            (await db.execute(select(EventParticipant.student_id).where(EventParticipant.event_id == target_evt.id))).scalars().all()
        )
        max_reg = (
            await db.execute(select(EventParticipant.registration_id).where(EventParticipant.event_id == target_evt.id))
        ).scalars().all()
        next_reg = max([r for r in max_reg if r is not None] or [0]) + 1

        for row in body.approved_participants:
            usn_clean = str(row.get("usn") or "").strip().upper()
            db_stu = studs_by_usn.get(usn_clean)
            if not db_stu:
                skipped_unmatched += 1
                continue
            if db_stu.id in existing_stu_ids:
                continue
            existing_stu_ids.add(db_stu.id)
            db.add(EventParticipant(
                event_id=target_evt.id,
                student_id=db_stu.id,
                registration_id=next_reg,
                name=str(row.get("name") or db_stu.name).strip(),
                usn=db_stu.usn,
                academic_year=str(row.get("academic_year") or db_stu.academic_year or ""),
                email=str(row.get("email") or db_stu.email or "") or None,
                phone=row.get("phone"),
                team_members=str(row.get("team_members") or "Individual"),
                timestamp=datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                status="Confirmed",
                participant_source="SPREADSHEET_IMPORT",
            ))
            next_reg += 1
            imported_participants += 1

    if body.approved_budget_items:
        for bi in body.approved_budget_items:
            cat_name = str(bi.get("category") or "Extracted Expense").strip()
            alloc_val = int(float(bi.get("allocated") or 0))
            spent_val = int(float(bi.get("spent") or 0))
            db.add(ActivityBudgetItem(
                activity_id=act.id,
                category=cat_name,
                allocated=max(0, alloc_val),
                spent=max(0, spent_val),
                status=str(bi.get("status") or "Settled"),
            ))
            imported_budget += 1
        await db.flush()
        all_items = (await db.execute(select(ActivityBudgetItem).where(ActivityBudgetItem.activity_id == act.id))).scalars().all()
        act.spent_budget = sum(i.spent for i in all_items)
        act.estimated_budget = max(act.estimated_budget or 0, sum(i.allocated for i in all_items))

    approved_snapshot = {
        "text_preview": body.edited_text,
        "imported_participants": imported_participants,
        "skipped_unmatched": skipped_unmatched,
        "imported_budget_items": imported_budget,
    }
    ext_rec.approved_payload_json = json.dumps(approved_snapshot)
    ext_rec.status = "Approved"
    ext_rec.reviewed_by_email = current_user.email
    ext_rec.reviewed_at = now_utc
    doc_rec.approval_status = "Approved"

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Spreadsheet / Extraction Approved",
        details=f"Approved '{doc_rec.name}' for {act.id}: {imported_participants} SPREADSHEET_IMPORT participants, {imported_budget} budget items",
        ip_address="127.0.0.1",
        status="Approved",
        time_label="Just now",
    ))

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    return {
        "status": "Approved",
        "imported_participants": imported_participants,
        "skipped_unmatched": skipped_unmatched,
        "imported_budget_items": imported_budget,
    }


# ── Module 4: Intelligent Report Preview, Generation & History ────────────

@router.get("/activities/{activity_id}/report-preview", summary="Assemble live PostgreSQL report preview & missing sections check")
async def get_intelligent_report_preview(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
    report_type: str = Query("Complete Event Report"),
):
    await _authorize_activity(db, activity_id, current_user)
    if report_type not in REPORT_TYPES:
        report_type = "Complete Event Report"
    ctx = await assemble_report_context(db, activity_id, report_type=report_type)
    ctx["available_report_types"] = REPORT_TYPES
    return ctx


@router.get("/activities/{activity_id}/reports", summary="List generated report history for an activity")
async def list_generated_reports(
    activity_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    await _authorize_activity(db, activity_id, current_user)
    rows = (
        await db.execute(
            select(ActivityReportHistory)
            .where(ActivityReportHistory.activity_id == activity_id)
            .order_by(ActivityReportHistory.generated_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "report_code": r.report_code,
            "activity_id": r.activity_id,
            "report_type": r.report_type,
            "title": r.title,
            "missing_sections": json.loads(r.missing_sections_json or "[]"),
            "generated_by_email": r.generated_by_email,
            "generated_at": r.generated_at.isoformat() if r.generated_at else None,
        }
        for r in rows
    ]


@router.post("/activities/{activity_id}/reports/generate", status_code=201, summary="Generate and persist intelligent PDF report for activity")
async def generate_intelligent_report(
    activity_id: str,
    body: GenerateReportBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    act = await _authorize_activity(db, activity_id, current_user)
    rtype = body.report_type if body.report_type in REPORT_TYPES else "Complete Event Report"
    ctx = await assemble_report_context(db, act.id, report_type=rtype)

    # Resolve secure photo paths on server only
    doc_rows = (
        await db.execute(select(ActivityDocument).where(ActivityDocument.activity_id == act.id, ActivityDocument.is_report == False))
    ).scalars().all()
    photo_paths = {}
    for d in doc_rows:
        if d.storage_key:
            try:
                photo_paths[str(d.id)] = str(resolve_secure_path(d.storage_key))
            except ValueError:
                pass
    ctx["_photo_paths"] = photo_paths

    report_code = f"RPT-{datetime.now().year}-{random.randint(10000, 99999)}"
    while (await db.execute(select(ActivityReportHistory).where(ActivityReportHistory.report_code == report_code))).scalar_one_or_none():
        report_code = f"RPT-{datetime.now().year}-{random.randint(10000, 99999)}"

    final_title = (body.title or f"{act.title} — {rtype}").strip()
    included = body.included_sections or ctx["recommended_sections"]
    edited = body.edited_sections or {}
    sel_photos = body.selected_photo_ids if body.selected_photo_ids is not None else [p["id"] for p in ctx["photos"]]
    captions = body.photo_captions or {}

    pdf_bytes = build_event_report_pdf(
        context=ctx,
        report_code=report_code,
        title=final_title,
        included_sections=included,
        edited_sections=edited,
        selected_photo_ids=sel_photos,
        photo_captions=captions,
    )

    storage_key = save_secure_file(f"reports/{act.id}", f"{report_code}.pdf", pdf_bytes)

    hist = ActivityReportHistory(
        report_code=report_code,
        activity_id=act.id,
        report_type=rtype,
        title=final_title,
        sections_config_json=json.dumps(included),
        edited_content_json=json.dumps(edited),
        selected_photo_ids_json=json.dumps(sel_photos),
        missing_sections_json=json.dumps(ctx["missing_sections"]),
        generated_by_user_id=current_user.id,
        generated_by_email=current_user.email,
        storage_key=storage_key,
    )
    db.add(hist)

    db.add(ActivityDocument(
        activity_id=act.id,
        department_id=act.department_id,
        name=f"{final_title[:180]}.pdf",
        doc_type=rtype,
        category="Report",
        size=format_size_label(len(pdf_bytes)),
        size_bytes=len(pdf_bytes),
        file_ext=".pdf",
        mime_type="application/pdf",
        storage_key=storage_key,
        uploaded_by_user_id=current_user.id,
        uploaded_by_email=current_user.email,
        extraction_status="NotExtracted",
        approval_status="Approved",
        date_label=datetime.now().strftime("%b %d, %Y"),
        code=report_code,
        is_report=True,
    ))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="Intelligent Report Generated",
        details=f"Generated {rtype} ({report_code}) for {act.id} ({len(pdf_bytes)} bytes)",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.commit()
    await db.refresh(hist)
    return {
        "id": str(hist.id),
        "report_code": hist.report_code,
        "activity_id": hist.activity_id,
        "report_type": hist.report_type,
        "title": hist.title,
        "missing_sections": ctx["missing_sections"],
        "size": format_size_label(len(pdf_bytes)),
        "generated_at": hist.generated_at.isoformat() if hist.generated_at else None,
    }


@router.get("/activities/{activity_id}/reports/{report_id}/download", summary="Download generated event PDF report (RBAC protected)")
async def download_generated_report(
    activity_id: str,
    report_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    await _authorize_activity(db, activity_id, current_user)
    rep = (
        await db.execute(
            select(ActivityReportHistory).where(
                ActivityReportHistory.id == report_id,
                ActivityReportHistory.activity_id == activity_id,
            )
        )
    ).scalar_one_or_none()
    if not rep:
        raise HTTPException(status_code=404, detail="Generated report not found.")
    try:
        fpath = resolve_secure_path(rep.storage_key)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid report reference.")
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="Report PDF missing from storage.")

    return FileResponse(
        path=str(fpath),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{rep.report_code}.pdf"'},
    )
