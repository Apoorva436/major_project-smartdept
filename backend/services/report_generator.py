"""
SMARTDEPT - Intelligent Event Report Builder & Multi-Page PDF Generator
Aggregates verified PostgreSQL data for any selected activity:
  - Activity metadata, objectives, organizing committee, outcomes
  - Student Portal registrations (SMARTDEPT_REGISTRATION)
  - Imported & manual event participants (SPREADSHEET_IMPORT / MANUAL_ENTRY)
  - Attendance sessions & statistics
  - Budget allocation & expenditure ledger
  - Student feedback ratings & reviews
  - Uploaded photos (selected with captions) & supporting documents (approved extractions)
Identifies missing sections honestly — NEVER fabricates values.
"""
from datetime import datetime
import io
import json
import os
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import (
    Activity,
    ActivityDocument,
    ActivityRegistration,
    Department,
    DepartmentEvent,
    DocumentExtractionRecord,
    Student,
)
from services.documents_engine import IMAGE_EXTENSIONS, resolve_secure_path

REPORT_TYPES = [
    "Complete Event Report",
    "Participant Report",
    "Attendance Report",
    "Budget Report",
    "Feedback Report",
    "Activity Summary Report",
]

DEFAULT_SECTIONS_BY_TYPE = {
    "Complete Event Report": [
        "overview",
        "objectives",
        "committee",
        "events_schedule",
        "participants",
        "attendance",
        "budget",
        "feedback",
        "photographs",
        "outcomes",
        "documents_annexure",
    ],
    "Participant Report": ["overview", "participants", "events_schedule"],
    "Attendance Report": ["overview", "attendance", "participants"],
    "Budget Report": ["overview", "budget"],
    "Feedback Report": ["overview", "feedback"],
    "Activity Summary Report": ["overview", "objectives", "committee", "outcomes", "photographs"],
}


def _parse_json_list(raw: Optional[str]) -> List:
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return v if isinstance(v, list) else []
    except Exception:
        return []


async def assemble_report_context(
    db: AsyncSession,
    activity_id: str,
    report_type: str = "Complete Event Report",
) -> Dict[str, Any]:
    """Gather all verified PostgreSQL records, documents, photos, and missing-section flags."""
    act = (
        await db.execute(
            select(Activity)
            .where(Activity.id == activity_id)
            .options(
                selectinload(Activity.events).selectinload(DepartmentEvent.participants),
                selectinload(Activity.budget_items),
                selectinload(Activity.feedback_items),
                selectinload(Activity.attendance_sessions),
                selectinload(Activity.documents),
                selectinload(Activity.milestones),
            )
        )
    ).scalar_one_or_none()
    if not act:
        raise ValueError(f"Activity '{activity_id}' not found.")

    depts = {d.id: d.name for d in (await db.execute(select(Department))).scalars().all()}

    # Portal registrations (SMARTDEPT_REGISTRATION)
    portal_rows = (
        await db.execute(
            select(ActivityRegistration, Student)
            .join(Student, ActivityRegistration.student_id == Student.id)
            .where(
                ActivityRegistration.activity_id == act.id,
                ActivityRegistration.status == "Registered",
            )
            .order_by(ActivityRegistration.registered_at.asc())
        )
    ).all()

    portal_registrations = [
        {
            "registration_code": reg.registration_code,
            "name": stu.name,
            "usn": stu.usn,
            "email": stu.email or "",
            "department": depts.get(stu.department_id, stu.department_id),
            "academic_year": stu.academic_year or "",
            "registered_at": reg.registered_at.strftime("%Y-%m-%d %H:%M") if reg.registered_at else "",
            "source": "SMARTDEPT_REGISTRATION",
        }
        for reg, stu in portal_rows
    ]

    # Event participants grouped cleanly with preserved source
    event_participants_list: List[Dict[str, Any]] = []
    for evt in sorted(act.events or [], key=lambda e: e.order_index or 0):
        for p in sorted(evt.participants or [], key=lambda x: x.registration_id or 0):
            event_participants_list.append({
                "event_name": evt.name,
                "name": p.name,
                "usn": p.usn or "—",
                "academic_year": p.academic_year or "—",
                "email": p.email or "",
                "team": p.team_members or p.team_name or "Individual",
                "status": p.status or "Confirmed",
                "source": getattr(p, "participant_source", None) or "MANUAL_ENTRY",
            })

    # Uploaded documents & images
    docs = [d for d in sorted(act.documents or [], key=lambda x: x.created_at) if not d.is_report]
    photos = []
    supporting_docs = []
    for d in docs:
        ext = (d.file_ext or "").lower()
        is_img = ext in IMAGE_EXTENSIONS or "photo" in (d.category or "").lower() or "image" in (d.doc_type or "").lower()
        doc_meta = {
            "id": str(d.id),
            "name": d.name,
            "category": getattr(d, "category", "Supporting"),
            "doc_type": d.doc_type,
            "size": d.size,
            "date": d.date_label,
            "caption": d.caption or d.name,
            "approval_status": d.approval_status,
            "extraction_status": d.extraction_status,
            "has_file": bool(d.storage_key),
        }
        if is_img and d.storage_key:
            photos.append(doc_meta)
        else:
            supporting_docs.append(doc_meta)

    extractions = (
        await db.execute(
            select(DocumentExtractionRecord)
            .where(
                DocumentExtractionRecord.activity_id == act.id,
                DocumentExtractionRecord.status == "Approved",
            )
            .order_by(DocumentExtractionRecord.created_at.asc())
        )
    ).scalars().all()
    approved_notes = []
    for ex in extractions:
        payload_txt = ex.approved_payload_json or ex.raw_extracted_json
        try:
            pj = json.loads(payload_txt)
            tp = pj.get("text_preview")
            if tp:
                approved_notes.append({"parser": ex.parser_used, "text": tp[:1200]})
        except Exception:
            pass

    budget_items = [
        {
            "category": b.category,
            "allocated": b.allocated,
            "spent": b.spent,
            "status": b.status,
        }
        for b in sorted(act.budget_items or [], key=lambda x: x.created_at)
    ]

    attendance_sessions = [
        {
            "session_name": s.session_name,
            "session_date": s.session_date,
            "session_time": s.session_time or "",
            "venue": s.venue or act.venue or "",
            "total_registered": s.total_registered,
            "present_count": s.present_count,
            "rate_pct": round((s.present_count / s.total_registered) * 100, 1) if s.total_registered else 0.0,
        }
        for s in sorted(act.attendance_sessions or [], key=lambda x: x.created_at)
    ]

    feedback_reviews = [
        {
            "reviewer_name": f.reviewer_name,
            "academic_year": f.academic_year or "",
            "rating": f.rating,
            "comment": f.comment,
        }
        for f in sorted(act.feedback_items or [], key=lambda x: x.created_at, reverse=True)
    ]
    if act.feedback_responses_override is not None:
        fb_count = act.feedback_responses_override
        fb_avg = act.feedback_score_override or 0.0
    elif feedback_reviews:
        fb_count = len(feedback_reviews)
        fb_avg = round(sum(r["rating"] for r in feedback_reviews) / fb_count, 2)
    else:
        fb_count = 0
        fb_avg = 0.0

    # Identify missing data clearly (never invent details)
    missing_sections: List[str] = []
    if not (act.objectives or "").strip():
        missing_sections.append("Event Objectives (not entered)")
    if not portal_registrations and not event_participants_list:
        missing_sections.append("Verified Participant / Registration Records")
    if not attendance_sessions or all(s["total_registered"] == 0 and s["present_count"] == 0 for s in attendance_sessions):
        missing_sections.append("Attendance Statistics (no check-ins recorded)")
    if not budget_items and (act.estimated_budget or 0) == 0 and (act.spent_budget or 0) == 0:
        missing_sections.append("Budget Allocation & Expenditure")
    if not feedback_reviews and fb_count == 0:
        missing_sections.append("Participant Feedback & Survey Responses")
    if not photos:
        missing_sections.append("Event Photographs (none uploaded for this activity)")
    if not (act.achievements_outcomes or "").strip():
        missing_sections.append("Outcomes & Achievements Summary (not entered)")

    student_coords = _parse_json_list(act.student_coordinators)

    # Default narrative blocks built strictly from existing DB values
    intro_text = act.description or "No introductory description has been recorded for this activity in PostgreSQL."
    objectives_text = act.objectives or "No specific objectives have been recorded for this activity yet."
    committee_text = act.organizing_committee or (
        f"Faculty Coordinator: {act.coordinator or 'Not specified'}\n"
        f"Head of Department: {act.hod_name or 'Not specified'} ({act.hod_designation or 'HOD'})\n"
        f"Student Coordinators: {', '.join(student_coords) if student_coords else 'None listed'}"
    )
    outcomes_text = act.achievements_outcomes or "No post-event outcomes or achievements have been recorded yet."

    default_sections = DEFAULT_SECTIONS_BY_TYPE.get(report_type, DEFAULT_SECTIONS_BY_TYPE["Complete Event Report"])

    return {
        "activity": {
            "id": act.id,
            "title": act.title,
            "subtitle": act.subtitle or "",
            "category": act.category,
            "department": act.department,
            "academic_year": act.academic_year or "",
            "semester": act.semester or "",
            "date": act.date or "Date TBA",
            "start_time": act.start_time or "",
            "end_time": act.end_time or "",
            "venue": act.venue or "Venue TBA",
            "status": act.status,
            "coordinator": act.coordinator or "Not assigned",
            "coordinator_email": act.coordinator_email or "",
            "hod_name": act.hod_name or "",
            "hod_designation": act.hod_designation or "",
            "student_coordinators": student_coords,
            "estimated_budget": act.estimated_budget or 0,
            "spent_budget": act.spent_budget or 0,
            "funding_source": act.funding_source or "",
        },
        "report_type": report_type,
        "recommended_sections": default_sections,
        "missing_sections": missing_sections,
        "editable_defaults": {
            "introduction": intro_text,
            "objectives": objectives_text,
            "committee": committee_text,
            "outcomes": outcomes_text,
            "conclusion": (
                f"{act.title} was organized under {act.department} "
                f"with {len(portal_registrations)} portal registration(s) and {len(event_participants_list)} sub-event participant record(s)."
            ),
        },
        "portal_registrations": portal_registrations,
        "event_participants": event_participants_list,
        "events": [
            {
                "id": e.id,
                "name": e.name,
                "category": e.category or "",
                "date": e.date or "",
                "time": e.time or "",
                "venue": e.venue or "",
                "description": e.description or "",
                "participant_count": len(e.participants or []),
            }
            for e in sorted(act.events or [], key=lambda x: x.order_index or 0)
        ],
        "attendance_sessions": attendance_sessions,
        "budget_items": budget_items,
        "feedback": {
            "average_score": fb_avg,
            "total_responses": fb_count,
            "reviews": feedback_reviews,
        },
        "photos": photos,
        "supporting_documents": supporting_docs,
        "approved_extractions": approved_notes,
    }


def build_event_report_pdf(
    context: Dict[str, Any],
    report_code: str,
    title: str,
    included_sections: List[str],
    edited_sections: Dict[str, str],
    selected_photo_ids: List[str],
    photo_captions: Dict[str, str],
) -> bytes:
    """Render multi-page formatted PDF strictly from verified data & user edits using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
    )

    styles = getSampleStyleSheet()
    h_cover = ParagraphStyle("CoverTitle", parent=styles["Title"], fontSize=22, leading=26, textColor=colors.HexColor("#1E293B"), spaceAfter=8)
    h_sub = ParagraphStyle("CoverSub", parent=styles["Normal"], fontSize=11, leading=15, textColor=colors.HexColor("#4F6EF7"), spaceAfter=14)
    h_sec = ParagraphStyle("SecHdr", parent=styles["Heading2"], fontSize=13, leading=16, textColor=colors.HexColor("#1D4ED8"), spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=14, textColor=colors.HexColor("#334155"), spaceAfter=6)
    muted = ParagraphStyle("Muted", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#64748B"), spaceAfter=6)

    act = context["activity"]
    story: List[Any] = []

    def _safe_p(text: Any) -> str:
        s = str(text or "")
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")

    # ── Cover Header ──
    story.append(Paragraph("SDM COLLEGE OF ENGINEERING AND TECHNOLOGY", muted))
    story.append(Paragraph(_safe_p(act["department"]), h_sub))
    story.append(Paragraph(_safe_p(title or act["title"]), h_cover))
    story.append(Paragraph(f"Report Type: {_safe_p(context['report_type'])} &nbsp;|&nbsp; Report Code: {_safe_p(report_code)}", muted))
    story.append(Spacer(1, 6))

    meta_rows = [
        ["Activity ID", act["id"], "Academic Year", act["academic_year"] or "—"],
        ["Date & Time", f"{act['date']} {act['start_time']}".strip(), "Venue", act["venue"]],
        ["Coordinator", act["coordinator"], "Status", act["status"]],
        ["Generated On", datetime.now().strftime("%Y-%m-%d %H:%M"), "Portal Reg / Event Part.", f"{len(context['portal_registrations'])} / {len(context['event_participants'])}"],
    ]
    meta_tbl = Table(meta_rows, colWidths=[32 * mm, 55 * mm, 35 * mm, 52 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 10))

    if context["missing_sections"]:
        story.append(Paragraph(
            f"<b>Data Completeness Notice:</b> No fabricated values were generated for unrecorded fields: "
            f"{_safe_p(', '.join(context['missing_sections']))}.",
            muted,
        ))

    def _add_table(headers: List[str], rows_data: List[List[Any]], widths: List[float]):
        tbl_data = [headers] + [[Paragraph(_safe_p(c), ParagraphStyle("Cell", fontSize=8, leading=10)) for c in r] for r in rows_data]
        tbl = Table(tbl_data, colWidths=widths, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 8))

    # ── Dynamic Sections ──
    sec_set = set(included_sections or context["recommended_sections"])
    ed = edited_sections or {}
    defaults = context["editable_defaults"]

    if "overview" in sec_set:
        story.append(Paragraph("1. Introduction & Event Overview", h_sec))
        story.append(Paragraph(_safe_p(ed.get("introduction") or ed.get("overview") or defaults["introduction"]), body))

    if "objectives" in sec_set:
        story.append(Paragraph("2. Objectives", h_sec))
        story.append(Paragraph(_safe_p(ed.get("objectives", defaults["objectives"])), body))

    if "committee" in sec_set:
        story.append(Paragraph("3. Organizing Committee & Coordinators", h_sec))
        story.append(Paragraph(_safe_p(ed.get("committee", defaults["committee"])), body))

    if "events_schedule" in sec_set and context["events"]:
        story.append(Paragraph("4. Sub-Events & Schedule", h_sec))
        ev_rows = [
            [e["name"], e["date"] or "—", e["time"] or "—", e["venue"] or "—", str(e["participant_count"])]
            for e in context["events"]
        ]
        _add_table(["Sub-Event", "Date", "Time", "Venue", "Participants"], ev_rows, [52 * mm, 28 * mm, 28 * mm, 44 * mm, 22 * mm])

    if "participants" in sec_set:
        story.append(Paragraph("5. Verified Participant & Registration Records", h_sec))
        p_portal = context["portal_registrations"]
        p_evt = context["event_participants"]
        if not p_portal and not p_evt:
            story.append(Paragraph("No student registrations or imported participant records are currently stored for this activity.", muted))
        if p_portal:
            story.append(Paragraph(f"<b>SMARTDEPT Portal Registrations ({len(p_portal)}):</b>", body))
            rows_p = [[str(i + 1), r["registration_code"], r["name"], r["usn"], r["academic_year"], r["registered_at"]] for i, r in enumerate(p_portal[:120])]
            _add_table(["#", "Reg Code", "Student Name", "USN", "Year", "Timestamp"], rows_p, [10 * mm, 30 * mm, 48 * mm, 30 * mm, 22 * mm, 34 * mm])
        if p_evt:
            story.append(Paragraph(f"<b>Event / Spreadsheet Imported & Manual Participants ({len(p_evt)}):</b>", body))
            rows_e = [[str(i + 1), r["event_name"], r["name"], r["usn"], r["team"], r["source"]] for i, r in enumerate(p_evt[:150])]
            _add_table(["#", "Event", "Participant", "USN", "Team", "Source"], rows_e, [10 * mm, 38 * mm, 42 * mm, 26 * mm, 26 * mm, 32 * mm])

    if "attendance" in sec_set:
        story.append(Paragraph("6. Attendance Statistics", h_sec))
        att = context["attendance_sessions"]
        if not att:
            story.append(Paragraph("No attendance sessions recorded for this activity.", muted))
        else:
            att_rows = [[s["session_name"], s["session_date"], s["venue"], str(s["total_registered"]), str(s["present_count"]), f"{s['rate_pct']}%"] for s in att]
            _add_table(["Session", "Date", "Venue", "Registered", "Present", "Rate"], att_rows, [48 * mm, 26 * mm, 38 * mm, 22 * mm, 20 * mm, 20 * mm])

    if "budget" in sec_set:
        story.append(Paragraph("7. Budget Allocation & Expenditure", h_sec))
        bud = context["budget_items"]
        if not bud and act["estimated_budget"] == 0 and act["spent_budget"] == 0:
            story.append(Paragraph("No financial or budget allocation data recorded for this activity.", muted))
        else:
            bud_rows = [[b["category"], f"Rs. {b['allocated']:,}", f"Rs. {b['spent']:,}", b["status"]] for b in bud]
            bud_rows.append(["TOTAL SUMMARY", f"Rs. {act['estimated_budget']:,}", f"Rs. {act['spent_budget']:,}", act["funding_source"] or "Department Fund"])
            _add_table(["Budget Head", "Allocated", "Spent", "Status"], bud_rows, [66 * mm, 34 * mm, 34 * mm, 40 * mm])

    if "feedback" in sec_set:
        story.append(Paragraph("8. Feedback Analysis", h_sec))
        fb = context["feedback"]
        if fb["total_responses"] == 0 and not fb["reviews"]:
            story.append(Paragraph("No feedback survey responses recorded for this activity.", muted))
        else:
            story.append(Paragraph(f"Average Rating: <b>{fb['average_score']} / 5.0</b> across <b>{fb['total_responses']}</b> recorded response(s).", body))
            if fb["reviews"]:
                fb_rows = [[r["reviewer_name"], r["academic_year"] or "—", f"{r['rating']}/5", r["comment"][:180]] for r in fb["reviews"][:25]]
                _add_table(["Reviewer", "Year", "Rating", "Comment"], fb_rows, [38 * mm, 24 * mm, 18 * mm, 94 * mm])

    if "photographs" in sec_set:
        story.append(Paragraph("9. Event Photographs", h_sec))
        chosen_ids = set(selected_photo_ids) if selected_photo_ids is not None else {p["id"] for p in context["photos"]}
        chosen_photos = [p for p in context["photos"] if p["id"] in chosen_ids]
        if not chosen_photos:
            story.append(Paragraph("No photographs selected or uploaded for this report.", muted))
        else:
            doc_records_by_id = {p["id"]: p for p in chosen_photos}
            # Caller supplies storage paths via internal context key `_photo_paths`
            photo_paths = context.get("_photo_paths") or {}
            for pid, pmeta in doc_records_by_id.items():
                spath = photo_paths.get(pid)
                if spath and os.path.exists(spath):
                    try:
                        img = RLImage(spath, width=130 * mm, height=80 * mm, kind="proportional")
                        story.append(img)
                        cap = photo_captions.get(pid) or pmeta.get("caption") or pmeta["name"]
                        story.append(Paragraph(f"<i>Caption: {_safe_p(cap)}</i>", muted))
                        story.append(Spacer(1, 6))
                    except Exception:
                        story.append(Paragraph(f"[Photograph '{_safe_p(pmeta['name'])}' could not be embedded]", muted))

    if "outcomes" in sec_set:
        story.append(Paragraph("10. Outcomes & Conclusion", h_sec))
        story.append(Paragraph(_safe_p(ed.get("outcomes", defaults["outcomes"])), body))
        story.append(Paragraph(_safe_p(ed.get("conclusion", defaults["conclusion"])), body))

    if "documents_annexure" in sec_set:
        story.append(Paragraph("11. Supporting Documents & Approved Extractions", h_sec))
        sdocs = context["supporting_documents"]
        if not sdocs:
            story.append(Paragraph("No additional supporting files attached.", muted))
        else:
            d_rows = [[d["name"], d["category"], d["size"], d["approval_status"]] for d in sdocs]
            _add_table(["Filename", "Category", "Size", "Approval"], d_rows, [74 * mm, 38 * mm, 28 * mm, 34 * mm])
        for ex in context["approved_extractions"][:5]:
            story.append(Paragraph(f"<b>Approved Extract ({_safe_p(ex['parser'])}):</b> {_safe_p(ex['text'][:600])}", muted))

    def _footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, 10 * mm, f"SMARTDEPT • {act['id']} • {report_code}")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
