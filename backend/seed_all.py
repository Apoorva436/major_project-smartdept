"""
SMARTDEPT Backend - Comprehensive Idempotent PostgreSQL Seeder & Backfill
Populates all relational tables in smartdept_db without overwriting or
destroying existing user logins, OTP history, or Deepavali participant records.
"""
import asyncio
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from database import AsyncSessionLocal, engine
from models import (
    Activity,
    ActivityBudgetItem,
    ActivityDocument,
    ActivityFeedback,
    ActivityMilestone,
    Administrator,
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
    Student,
    StudentCertificate,
    SystemSetting,
    User,
    UserRole,
    WorkflowRule,
)

DATA_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verified_70_entries.json")


DEPARTMENTS_SEED = [
    {
        "id": "DEPT-CSE",
        "code": "CSE",
        "name": "Computer Science and Engineering",
        "hod_name": "Dr. S. M. Joshi",
        "hod_email": "hod@gmail.com",
        "annual_budget": 200000,
    },
    {
        "id": "DEPT-ISE",
        "code": "ISE",
        "name": "Information Science and Engineering",
        "hod_name": "HOD (ISE)",
        "hod_email": "ise.hod@smartdept.edu",
        "annual_budget": 150000,
    },
    {
        "id": "DEPT-ECE",
        "code": "ECE",
        "name": "Electronics and Communication",
        "hod_name": "HOD (ECE)",
        "hod_email": "ece.hod@smartdept.edu",
        "annual_budget": 160000,
    },
    {
        "id": "DEPT-AIDS",
        "code": "AI-DS",
        "name": "Artificial Intelligence and Data Science",
        "hod_name": "HOD (AI-DS)",
        "hod_email": "aids.hod@smartdept.edu",
        "annual_budget": 140000,
    },
    {
        "id": "DEPT-CYB",
        "code": "CYB",
        "name": "Cybersecurity",
        "hod_name": "HOD (Cybersecurity)",
        "hod_email": "cyb.hod@smartdept.edu",
        "annual_budget": 120000,
    },
]


FACULTY_SEED = [
    {"employee_id": "FAC-CSE-001", "name": "Dr. U. P. Kulkarni", "email": "faculty1@gmail.com", "department_id": "DEPT-CSE", "designation": "Professor", "is_hod": False, "weekly_hours": 40, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-002", "name": "Dr. S. M. Joshi", "email": "hod@gmail.com", "department_id": "DEPT-CSE", "designation": "Professor, HOD & NAAC Coordinator", "is_hod": True, "weekly_hours": 42, "specialization": "Department Administration & NAAC Coordination"},
    {"employee_id": "FAC-CSE-003", "name": "Prof. Jayateerth V. Vadavi", "email": "faculty2@gmail.com", "department_id": "DEPT-CSE", "designation": "Associate Professor & Dean SW", "is_hod": False, "weekly_hours": 42, "specialization": "Student Welfare & Computer Science"},
    {"employee_id": "FAC-CSE-004", "name": "Dr. Raghavendra G. S.", "email": None, "department_id": "DEPT-CSE", "designation": "Associate Professor & MIS Officer", "is_hod": False, "weekly_hours": 40, "specialization": "Management Information Systems & CSE"},
    {"employee_id": "FAC-CSE-005", "name": "Dr. S. B. Kulkarni", "email": None, "department_id": "DEPT-CSE", "designation": "Associate Professor and Dean IPD", "is_hod": False, "weekly_hours": 40, "specialization": "Institutional Planning & Development"},
    {"employee_id": "FAC-CSE-006", "name": "Dr. Nita G. Kulkarni", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-007", "name": "Dr. Vidyagouri Kulkarni", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-008", "name": "Dr. Ranganath G. Yadawad", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 38, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-009", "name": "Dr. Anand Vaidya", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-010", "name": "Dr. Shreedhar G. Yadawad", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-011", "name": "Prof. Govind Negalur", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-012", "name": "Dr. Smitesh Patravali", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor & Coordinator CCF", "is_hod": False, "weekly_hours": 40, "specialization": "Central Computing Facility & CSE"},
    {"employee_id": "FAC-CSE-013", "name": "Dr. Sandhya S. V.", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-014", "name": "Prof. Prathap Kumar M. K.", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-015", "name": "Prof. Basavaraj Vaddatti", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-016", "name": "Prof. Anand S. Pashupatimath", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-017", "name": "Dr. Sharada H. N.", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-018", "name": "Prof. Chaitali Arun Chate (Dixit)", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
    {"employee_id": "FAC-CSE-019", "name": "Prof. Radhika Amashi", "email": None, "department_id": "DEPT-CSE", "designation": "Assistant Professor", "is_hod": False, "weekly_hours": 36, "specialization": "Computer Science and Engineering"},
]


ADMINS_SEED = [
    {
        "employee_id": "ADMIN-001",
        "name": "Department Administrator",
        "email": "admin@gmail.com",
        "department_id": "DEPT-CSE",
        "role_title": "System Administrator",
        "access_level": "SUPER_ADMIN",
    },
    {
        "employee_id": "ADMIN-DEAN-01",
        "name": "Prof. R. Radhakrishnan",
        "email": "dean.academics@smartdept.edu",
        "department_id": "DEPT-CSE",
        "role_title": "Dean of Academic Affairs / Principal",
        "access_level": "INSTITUTIONAL_APPROVER",
    },
    {
        "employee_id": "ADMIN-FIN-01",
        "name": "CA Rajesh Sharma",
        "email": "finance@smartdept.edu",
        "department_id": None,
        "role_title": "Chief Financial Officer",
        "access_level": "FINANCE_APPROVER",
    },
    {
        "employee_id": "ADMIN-TRN-01",
        "name": "Col. M. Singh",
        "email": "transport@smartdept.edu",
        "department_id": None,
        "role_title": "Chief Transport & Safety Officer",
        "access_level": "SAFETY_APPROVER",
    },
]


WORKFLOW_RULES_SEED = [
    {
        "id": "RULE-001",
        "name": "Standard Department Activity (Budget <= ₹10,000)",
        "description": "Internal activities within standard department financial discretion",
        "enabled": True,
        "condition_type": "budget_lte",
        "threshold": 10000,
        "required_approvers": json.dumps(["Faculty Coordinator", "Head of Department (HOD)"]),
        "risk_level": "Low",
        "priority": 1,
    },
    {
        "id": "RULE-002",
        "name": "High-Budget Expenditure (Budget > ₹10,000)",
        "description": "Capital outlays and large-scale summits requiring institutional executive review",
        "enabled": True,
        "condition_type": "budget_gt",
        "threshold": 10000,
        "required_approvers": json.dumps([
            "Faculty Coordinator",
            "Head of Department (HOD)",
            "Principal / Admin",
            "Finance & Accounts",
        ]),
        "risk_level": "High",
        "priority": 2,
    },
    {
        "id": "RULE-003",
        "name": "External Guest Speaker / Dignitary Protocol",
        "description": "Invited foreign or industry keynote speakers requiring administrative clearance",
        "enabled": True,
        "condition_type": "boolean_flag",
        "flag_field": "hasExternalSpeaker",
        "required_approvers": json.dumps([
            "Faculty Coordinator",
            "Head of Department (HOD)",
            "Principal / Admin",
        ]),
        "risk_level": "Medium",
        "priority": 3,
    },
    {
        "id": "RULE-004",
        "name": "Off-Campus / External Venue Reservation",
        "description": "Activities hosted at non-campus conference centers requiring external liability approval",
        "enabled": True,
        "condition_type": "boolean_flag",
        "flag_field": "isExternalVenue",
        "required_approvers": json.dumps([
            "Faculty Coordinator",
            "Head of Department (HOD)",
            "Principal / Admin",
        ]),
        "risk_level": "Medium",
        "priority": 4,
    },
    {
        "id": "RULE-005",
        "name": "Industrial Visit & Field Study Protocol",
        "description": "Off-campus student excursions requiring fleet transport and safety officer sign-off",
        "enabled": True,
        "condition_type": "activity_type",
        "activity_type": "Industrial Visit",
        "required_approvers": json.dumps([
            "Faculty Coordinator",
            "Head of Department (HOD)",
            "Principal / Admin",
            "Transport & Safety Officer",
        ]),
        "risk_level": "High",
        "priority": 5,
    },
]


RESOURCES_SEED = [
    {
        "department_id": "DEPT-CSE",
        "name": "Main Auditorium A",
        "resource_type": "Venue",
        "capacity": "500 Seats",
        "capacity_count": 500,
        "quantity_available": 1,
        "status": "In Use",
        "manager_name": "AV Team 1",
        "schedule_note": "Booked (Sep 12-14)",
    },
    {
        "department_id": "DEPT-CSE",
        "name": "High-Performance GPU Cluster",
        "resource_type": "Compute Lab",
        "capacity": "32 Nodes",
        "capacity_count": 32,
        "quantity_available": 32,
        "status": "Operational",
        "manager_name": "Dr. Smitesh Patravali",
        "schedule_note": "Available",
    },
    {
        "department_id": "DEPT-CSE",
        "name": "Innovation Hub Lab 2",
        "resource_type": "Workshop Space",
        "capacity": "80 Seats",
        "capacity_count": 80,
        "quantity_available": 1,
        "status": "Available",
        "manager_name": "Dr. Raghavendra G. S.",
        "schedule_note": "Booked (Sep 20)",
    },
    {
        "department_id": "DEPT-CSE",
        "name": "CSE Seminar Hall 1",
        "resource_type": "Presentation Hall",
        "capacity": "150 Seats",
        "capacity_count": 150,
        "quantity_available": 1,
        "status": "Available",
        "manager_name": "Prof. Govind Negalur",
        "schedule_note": "Available",
    },
    {
        "department_id": "DEPT-ECE",
        "name": "Embedded Systems Testbed",
        "resource_type": "Hardware Lab",
        "capacity": "40 Benches",
        "capacity_count": 40,
        "quantity_available": 1,
        "status": "Under Maintenance",
        "manager_name": "Dr. S. B. Kulkarni",
        "schedule_note": "Maintenance",
    },
]


SETTINGS_SEED = [
    ("tier1_threshold", "2500", "Requests under this amount require single-level approval"),
    ("tier2_threshold", "15000", "Requests over this amount require direct HOD clearance"),
    ("escalation_timeout_hours", "48", "Unanswered requests auto-escalate after this duration"),
    ("ai_conflict_alerts", "true", "Notify when venue or speaker overlaps occur"),
    ("auto_qr_sync", "true", "Auto-credit activity points on QR scan"),
    ("sms_emergency_broadcast", "false", "Send urgent schedule cancellations via SMS"),
    ("default_faculty_max_hours", "42", "Configured weekly workload ceiling (hours) per faculty coordinator"),
    ("min_transition_minutes", "30", "Minimum buffer minutes between consecutive same-venue events"),
    ("budget_warning_pct", "90", "Budget utilization warning threshold percentage"),
    ("max_concurrent_activities", "3", "Max simultaneous active/upcoming activities per faculty coordinator"),
]


async def seed_all():
    async with AsyncSessionLocal() as db:
        # 1. Departments
        dept_map = {}
        for d in DEPARTMENTS_SEED:
            existing = (await db.execute(select(Department).where(Department.id == d["id"]))).scalar_one_or_none()
            if not existing:
                existing = Department(**d)
                db.add(existing)
            dept_map[d["id"]] = existing
        await db.flush()

        # 2. Link existing users to departments
        users = (await db.execute(select(User))).scalars().all()
        user_by_email = {}
        for u in users:
            user_by_email[u.email.lower()] = u
            if not u.department_id:
                if u.department and "Information Science" in u.department:
                    u.department_id = "DEPT-ISE"
                else:
                    u.department_id = "DEPT-CSE"
        await db.flush()

        # 3. Faculty & HODs
        faculty_by_email = {}
        for f in FACULTY_SEED:
            existing = (await db.execute(select(Faculty).where(Faculty.employee_id == f["employee_id"]))).scalar_one_or_none()
            linked_user = user_by_email.get(f["email"].lower()) if f.get("email") else None
            if not existing:
                existing = Faculty(**f, user_id=linked_user.id if linked_user else None)
                db.add(existing)
            else:
                existing.name = f["name"]
                existing.designation = f["designation"]
                existing.is_hod = f["is_hod"]
                existing.department_id = f["department_id"]
                if f.get("email"):
                    existing.email = f["email"]
                if linked_user:
                    existing.user_id = linked_user.id
            if f.get("email"):
                faculty_by_email[f["email"].lower()] = existing
        await db.flush()

        # 4. Administrators
        for a in ADMINS_SEED:
            existing = (await db.execute(select(Administrator).where(Administrator.employee_id == a["employee_id"]))).scalar_one_or_none()
            if not existing:
                linked_user = user_by_email.get(a["email"].lower())
                db.add(Administrator(**a, user_id=linked_user.id if linked_user else None))
        await db.flush()

        # 5. Students (from existing User STUDENT accounts + verified_70_entries.json + student coordinators)
        student_by_usn = {}
        student_by_email = {}
        existing_students = (await db.execute(select(Student))).scalars().all()
        for st in existing_students:
            student_by_usn[st.usn.strip().upper()] = st
            if st.email:
                student_by_email[st.email.strip().lower()] = st

        # Ensure auth STUDENT users exist in students table
        for u in users:
            if u.role == UserRole.STUDENT:
                usn = (u.usn_or_employee_id or f"SD-{str(u.id)[:8]}").strip().upper()
                if usn not in student_by_usn and u.email.lower() not in student_by_email:
                    st = Student(
                        user_id=u.id,
                        department_id=u.department_id or "DEPT-CSE",
                        usn=usn,
                        name=u.name,
                        email=u.email.lower(),
                        academic_year="4th Year",
                        semester="Semester 7",
                        activity_points=340,
                        points_required=400,
                    )
                    db.add(st)
                    student_by_usn[usn] = st
                    student_by_email[u.email.lower()] = st

        # Ensure all 66 unique real CSE Deepavali students are in students table
        if os.path.exists(DATA_JSON):
            with open(DATA_JSON, "r", encoding="utf-8") as fp:
                entries = json.load(fp)
            for row in entries:
                usn = str(row.get("usn", "")).strip().upper()
                email = str(row.get("email", "")).strip().lower()
                if not usn:
                    continue
                if usn not in student_by_usn and email not in student_by_email:
                    linked_u = user_by_email.get(email)
                    st = Student(
                        user_id=linked_u.id if linked_u else None,
                        department_id="DEPT-CSE",
                        usn=usn,
                        name=str(row.get("name", "")).strip(),
                        email=email or None,
                        phone=str(row.get("phone", "")).strip() or None,
                        academic_year=str(row.get("year", "")).strip() or "CSE",
                        activity_points=50,
                        points_required=400,
                    )
                    db.add(st)
                    student_by_usn[usn] = st
                    if email:
                        student_by_email[email] = st
        await db.flush()

        # 6. Link existing event_participants to students.id
        participants = (await db.execute(select(EventParticipant))).scalars().all()
        for p in participants:
            if not p.student_id:
                usn_key = (p.usn or "").strip().upper()
                email_key = (p.email or "").strip().lower()
                matched = student_by_usn.get(usn_key) or student_by_email.get(email_key)
                if matched:
                    p.student_id = matched.id
        await db.flush()

        # 7. Enrich ACT-2026-DEEPAVALI & its 4 events with full relational metadata
        deepavali = (await db.execute(select(Activity).where(Activity.id == "ACT-2026-DEEPAVALI"))).scalar_one_or_none()
        indira = faculty_by_email.get("indira.umarji@gmail.com")
        if deepavali:
            deepavali.subtitle = deepavali.subtitle or "Diwali Utsav 2026 • The Rules • The Vibe • The Game"
            deepavali.tagline = deepavali.tagline or "CSE, it's time to show up, show out, and bring your A-game!"
            deepavali.parent_category = deepavali.parent_category or "Extracurricular Activities"
            deepavali.department_id = deepavali.department_id or "DEPT-CSE"
            deepavali.coordinator = "Prof. Indira Umarji & Student Coordinators"
            deepavali.coordinator_email = "indira.umarji@gmail.com"
            deepavali.coordinator_role = "Assistant Professor, CSE Department"
            deepavali.coordinator_faculty_id = indira.id if indira else None
            deepavali.hod_name = "Dr. S. M. Joshi"
            deepavali.hod_designation = "Professor, HOD & NAAC Coordinator"
            deepavali.student_coordinators = json.dumps(["Sharadhi", "Chaitanya"])
            deepavali.eligibility = deepavali.eligibility or "Open to all B.Tech students of Computer Science and Engineering Department."
            deepavali.spent_budget = deepavali.spent_budget or 21800
            deepavali.funding_source = deepavali.funding_source or "CSE Department Student Welfare & Cultural Activity Fund"
            deepavali.required_room = deepavali.required_room or "CSE Seminar Hall 1, Department Quadrangle, Innovation Hub & Lab Areas"
            deepavali.equipment = deepavali.equipment or "Sound System, Microphones, Display Projector, Lantern display stands, Rangoli layout grids"
            deepavali.other_resources = deepavali.other_resources or "Prizes, mementos, refreshments, newspapers and glue for lanterns, certificates"
            deepavali.points_value = 50
            if deepavali.feedback_score_override is None:
                deepavali.feedback_score_override = 4.96
            if deepavali.feedback_responses_override is None:
                deepavali.feedback_responses_override = 68
            if not deepavali.feedback_breakdown_json:
                deepavali.feedback_breakdown_json = json.dumps([
                    {"rating": "5 Stars", "percentage": 96},
                    {"rating": "4 Stars", "percentage": 4},
                    {"rating": "3 Stars", "percentage": 0},
                    {"rating": "2 Stars", "percentage": 0},
                    {"rating": "1 Star", "percentage": 0},
                ])

            # Enrich Deepavali 4 events time & venue
            evt_meta = {
                "EVT-DMG": ("10:00 AM - 01:00 PM", "CSE Department"),
                "EVT-OLT": ("02:00 PM - 05:30 PM", "CSE Department"),
                "EVT-RRD": ("10:00 AM - 01:00 PM", "CSE Department"),
                "EVT-LOL": ("02:00 PM - 05:00 PM", "CSE Department"),
            }
            evts = (await db.execute(select(DepartmentEvent).where(DepartmentEvent.activity_id == "ACT-2026-DEEPAVALI"))).scalars().all()
            for ev in evts:
                if ev.id in evt_meta:
                    ev.time = ev.time or evt_meta[ev.id][0]
                    ev.venue = ev.venue or evt_meta[ev.id][1]

            # Deepavali Milestones (if empty)
            if not (await db.execute(select(ActivityMilestone).where(ActivityMilestone.activity_id == "ACT-2026-DEEPAVALI"))).first():
                for idx, m in enumerate([
                    ("Oct 20, 2026", "11:00 AM", "Diwali Utsav 2026 Proposed", "Prof. Indira Umarji"),
                    ("Oct 22, 2026", "02:15 PM", "HOD Clearance & Budget Approved", "Dr. S. M. Joshi (HOD)"),
                    ("Oct 27, 2026", "11:58 AM", "Google Forms Registration Opened", "Sharadhi & Chaitanya (Student Coordinators)"),
                    ("Oct 29, 2026", "05:30 PM", "66 Students Confirmed (84 Event Registrations)", "SmartDept Engine"),
                    ("Oct 29, 2026", "06:00 PM", "Celebration Successfully Concluded", "CSE Department"),
                ]):
                    db.add(ActivityMilestone(
                        activity_id="ACT-2026-DEEPAVALI",
                        date_label=m[0], time_label=m[1], title=m[2], recorded_by=m[3], order_index=idx + 1,
                    ))

            # Deepavali Budget Items (if empty)
            if not (await db.execute(select(ActivityBudgetItem).where(ActivityBudgetItem.activity_id == "ACT-2026-DEEPAVALI"))).first():
                for b in [
                    ("Decorations, Diyas & Cultural Supplies", 8000, 7200, "Settled"),
                    ("Prizes, Trophies & Certificates", 7000, 6500, "Settled"),
                    ("Refreshments & Sweets for Participants", 6000, 5400, "Settled"),
                    ("Newspapers, Glue & Sound Setup", 4000, 2700, "Settled"),
                ]:
                    db.add(ActivityBudgetItem(
                        activity_id="ACT-2026-DEEPAVALI", category=b[0], allocated=b[1], spent=b[2], status=b[3]
                    ))

            # Deepavali Documents & Reports (if empty)
            if not (await db.execute(select(ActivityDocument).where(ActivityDocument.activity_id == "ACT-2026-DEEPAVALI"))).first():
                for doc_item in [
                    ("Diwali_Utsav_2026_Event_Circular.pdf", "Circular", "1.2 MB", "Oct 22, 2026", None, False),
                    ("Deepavali_Celebration_Rules_and_Schedule.pdf", "Schedule", "850 KB", "Oct 25, 2026", None, False),
                    ("Participant_Registrations_Ledger.xlsx", "Participant Data", "450 KB", "Oct 29, 2026", None, False),
                    ("CSE_Deepavali_Expense_Vouchers_Settlement.pdf", "Expense Settlement", "2.1 MB", "Oct 30, 2026", None, False),
                    ("NBA Criteria 4 Activity Digest - Diwali Utsav 2026", "Accreditation Report", "2.4 MB PDF", "Oct 30, 2026", "NBA-C4-ACT-2026-DPV", True),
                    ("NAAC Metric 3.3.2 Extracurricular Activity Report", "Compliance Report", "1.9 MB PDF", "Oct 30, 2026", "NAAC-3.3.2-DPV-2026", True),
                    ("CSE Department Cultural Activity Outcomes Dossier", "Department Dossier", "3.1 MB PDF", "Oct 30, 2026", "NIRF-CSE-ACT-DPV", True),
                ]:
                    db.add(ActivityDocument(
                        activity_id="ACT-2026-DEEPAVALI",
                        department_id="DEPT-CSE",
                        name=doc_item[0], doc_type=doc_item[1], size=doc_item[2],
                        date_label=doc_item[3], code=doc_item[4], is_report=doc_item[5],
                    ))

            # Deepavali Feedback Reviews (if empty)
            if not (await db.execute(select(ActivityFeedback).where(ActivityFeedback.activity_id == "ACT-2026-DEEPAVALI"))).first():
                for fb in [
                    ("Ananya H.", "3rd Year CSE", 5, "The Treasure Hunt was thrilling and brilliantly organized! Cracking clues across the department labs was unforgettable.", "Oct 29, 2026"),
                    ("Varad Patil", "1st Year CSE", 5, "Guess Madu Guru created the best festive atmosphere in the quadrangle. Amazing team bonding for freshers!", "Oct 29, 2026"),
                    ("Roopa Kogilgeri", "3rd Year CSE", 5, "The Rangoli and Lantern competitions really brought out our cultural creativity. Kudos to CSE coordinators.", "Oct 30, 2026"),
                ]:
                    db.add(ActivityFeedback(
                        activity_id="ACT-2026-DEEPAVALI",
                        reviewer_name=fb[0], academic_year=fb[1], rating=fb[2], comment=fb[3], submitted_at_label=fb[4]
                    ))

            # Deepavali Attendance Sessions (if empty)
            if not (await db.execute(select(AttendanceSession).where(AttendanceSession.activity_id == "ACT-2026-DEEPAVALI"))).first():
                s1 = AttendanceSession(
                    activity_id="ACT-2026-DEEPAVALI",
                    session_name="Session Day 1 (Morning Inauguration & Guess Challenge)",
                    session_date="Oct 28, 2026",
                    session_time="09:30 AM",
                    venue="CSE Department Quadrangle",
                    capture_mode="SmartDept QR Scanner",
                    total_registered=70,
                    present_count=68,
                    notes="Attendance verified across Guess Madu Guru & Operation: Lakshmi's Treasure",
                )
                s2 = AttendanceSession(
                    activity_id="ACT-2026-DEEPAVALI",
                    session_name="Session Day 2 (Rangoli Radiance & Lanterns Exhibition)",
                    session_date="Oct 29, 2026",
                    session_time="02:00 PM",
                    venue="CSE Seminar Hall & Quadrangle",
                    capture_mode="SmartDept QR Scanner",
                    total_registered=70,
                    present_count=67,
                    notes="Attendance verified across Rangoli Radiance & Lanterns of Light",
                )
                db.add_all([s1, s2])
                await db.flush()
                for p in participants:
                    db.add(AttendanceRecord(
                        session_id=s1.id,
                        participant_id=p.id,
                        student_id=p.student_id,
                        status="Present" if p.status in ("Confirmed", "Checked In", "Attended", "Present") else "Absent",
                        marked_by="SmartDept QR Sync",
                    ))

        # 8. Seed additional real department activities (replacing mock SAMPLE_ACTIVITIES)
        other_activities = [
            {
                "id": "ACT-2026-001",
                "title": "International AI & Robotics Summit 2026",
                "description": "3-day international symposium featuring keynote sessions from industry AI leads, hands-on ROS2 & LLM workshops, and student research poster demos.",
                "category": "Workshop",
                "department": "Computer Science and Engineering",
                "department_id": "DEPT-CSE",
                "academic_year": "2026-2027",
                "semester": "Semester 7 (Fall)",
                "date": "2026-09-12 to 2026-09-14",
                "start_time": "09:00 AM",
                "end_time": "05:00 PM",
                "venue": "Main Auditorium A",
                "coordinator": "Dr. U. P. Kulkarni",
                "coordinator_email": "faculty1@gmail.com",
                "coordinator_role": "Professor, CSE",
                "hod_name": "Dr. S. M. Joshi",
                "hod_designation": "Professor, HOD & NAAC Coordinator",
                "status": "Scheduled",
                "lifecycle_stage": "scheduled",
                "target_students": "3rd & 4th Year CSE Students",
                "eligibility": "Open to 3rd and 4th year students with core AI interest.",
                "max_participants": 350,
                "enrolled_count": 320,
                "estimated_budget": 18500,
                "spent_budget": 14200,
                "funding_source": "Department Innovation Grant & IEEE Chapter",
                "required_room": "Main Auditorium A & Robotics Lab 3",
                "equipment": "4K Dual Projector, 32 GPU Workstations, High-Speed Wi-Fi 6",
                "points_value": 40,
                "has_external_speaker": True,
                "feedback_score_override": 4.88,
                "feedback_responses_override": 274,
            },
            {
                "id": "ACT-2026-002",
                "title": "Hands-on Cloud Infrastructure Bootcamp (AWS & Kubernetes)",
                "description": "Practical 2-day hands-on cloud deployment, container orchestration, and serverless architectures.",
                "category": "Training Program",
                "department": "Computer Science and Engineering",
                "department_id": "DEPT-CSE",
                "academic_year": "2026-2027",
                "semester": "Semester 5 (Fall)",
                "date": "2026-09-02 to 2026-09-03",
                "start_time": "10:00 AM",
                "end_time": "04:30 PM",
                "venue": "Computer Lab 4 (Cloud Systems Lab)",
                "coordinator": "Prof. Jayateerth V. Vadavi",
                "coordinator_email": "faculty2@gmail.com",
                "coordinator_role": "Associate Professor & Dean SW",
                "hod_name": "Dr. S. M. Joshi",
                "hod_designation": "Professor, HOD & NAAC Coordinator",
                "status": "Approved",
                "lifecycle_stage": "approved",
                "target_students": "3rd Year CSE & ISE Students",
                "eligibility": "Completed Data Structures & Algorithms, Basic Docker familiarity.",
                "max_participants": 90,
                "enrolled_count": 85,
                "estimated_budget": 4200,
                "spent_budget": 3800,
                "funding_source": "Department Innovation Fund",
                "required_room": "Tech Lab 4 (90 Workstations)",
                "points_value": 30,
                "feedback_score_override": 4.92,
                "feedback_responses_override": 80,
            },
            {
                "id": "ACT-2026-003",
                "title": "HackSmart 2026: 24-Hour Generative AI Hackathon",
                "description": "Annual 24-hour inter-college hackathon building decentralized & generative AI enterprise tools.",
                "category": "Hackathon",
                "department": "Computer Science and Engineering",
                "department_id": "DEPT-CSE",
                "academic_year": "2026-2027",
                "semester": "Semester 7 (Fall)",
                "date": "2026-09-20 to 2026-09-21",
                "start_time": "08:00 AM",
                "end_time": "08:00 AM (Next Day)",
                "venue": "Innovation Hub Arena",
                "coordinator": "Dr. Raghavendra G. S.",
                "coordinator_email": None,
                "coordinator_role": "Associate Professor & MIS Officer",
                "hod_name": "Dr. S. M. Joshi",
                "hod_designation": "Professor, HOD & NAAC Coordinator",
                "status": "Ongoing",
                "lifecycle_stage": "ongoing",
                "target_students": "All Engineering UG & PG Students",
                "eligibility": "Team of 2-4 members. Valid college ID card required.",
                "max_participants": 250,
                "enrolled_count": 240,
                "estimated_budget": 12000,
                "spent_budget": 9800,
                "funding_source": "Corporate Sponsorship & Registration",
                "required_room": "Innovation Hub 24x7 Arena",
                "points_value": 40,
                "feedback_score_override": 4.95,
                "feedback_responses_override": 210,
            },
            {
                "id": "ACT-2026-004",
                "title": "Industry Visit to Supercomputing Center & Quantum Lab",
                "description": "Field visit to National Supercomputing Center for high-performance computing demonstrations.",
                "category": "Industrial Visit",
                "department": "Computer Science and Engineering",
                "department_id": "DEPT-CSE",
                "academic_year": "2026-2027",
                "semester": "Semester 7 (Fall)",
                "date": "2026-08-16",
                "start_time": "08:30 AM",
                "end_time": "05:00 PM",
                "venue": "National Supercomputing Complex (Off-Campus)",
                "coordinator": "Dr. S. B. Kulkarni",
                "coordinator_email": None,
                "coordinator_role": "Associate Professor and Dean IPD",
                "hod_name": "Dr. S. M. Joshi",
                "hod_designation": "Professor, HOD & NAAC Coordinator",
                "status": "Completed",
                "lifecycle_stage": "report_generated",
                "target_students": "4th Year CSE Students",
                "eligibility": "Cleared High Performance Computing theory course.",
                "max_participants": 60,
                "enrolled_count": 58,
                "estimated_budget": 3500,
                "spent_budget": 3200,
                "funding_source": "Department Travel Fund",
                "required_room": "N/A (Off-campus Visit)",
                "points_value": 25,
                "is_external_venue": True,
                "feedback_score_override": 4.96,
                "feedback_responses_override": 58,
            },
            {
                "id": "ACT-2026-005",
                "title": "Department Curriculum & NBA Criteria 3 Review Meeting",
                "description": "Bi-annual department faculty meeting to review CO-PO mapping and assessment metrics.",
                "category": "Department Meeting",
                "department": "Computer Science and Engineering",
                "department_id": "DEPT-CSE",
                "academic_year": "2026-2027",
                "semester": "Semester 7 (Fall)",
                "date": "2026-09-08",
                "start_time": "02:00 PM",
                "end_time": "04:30 PM",
                "venue": "Department Conference Room 1",
                "coordinator": "Dr. S. M. Joshi",
                "coordinator_email": "hod@gmail.com",
                "coordinator_role": "Professor, HOD & NAAC Coordinator",
                "hod_name": "Dr. S. M. Joshi",
                "hod_designation": "Professor, HOD & NAAC Coordinator",
                "status": "Pending Approval",
                "lifecycle_stage": "under_review",
                "target_students": "Faculty Members & Board of Studies Invitees",
                "eligibility": "All CSE Faculty Members",
                "max_participants": 35,
                "enrolled_count": 32,
                "estimated_budget": 600,
                "spent_budget": 450,
                "funding_source": "Department Operational Fund",
                "required_room": "Conference Room 1",
                "points_value": 15,
            },
        ]

        for act_data in other_activities:
            existing_act = (await db.execute(select(Activity).where(Activity.id == act_data["id"]))).scalar_one_or_none()
            if not existing_act:
                coord_fac = faculty_by_email.get((act_data.get("coordinator_email") or "").lower())
                act_obj = Activity(**act_data, coordinator_faculty_id=coord_fac.id if coord_fac else None)
                db.add(act_obj)
                await db.flush()
                db.add(ActivityMilestone(
                    activity_id=act_obj.id,
                    date_label=act_data["date"].split(" ")[0],
                    time_label=act_data["start_time"],
                    title=f"{act_data['title']} Created",
                    recorded_by=act_data["coordinator"],
                    order_index=1,
                ))
                db.add(ActivityBudgetItem(
                    activity_id=act_obj.id,
                    category="Core Event Logistics & Materials",
                    allocated=act_data["estimated_budget"],
                    spent=act_data["spent_budget"],
                    status="Settled" if act_data["status"] == "Completed" else "Committed",
                ))
                db.add(ActivityDocument(
                    activity_id=act_obj.id,
                    department_id=act_data["department_id"],
                    name=f"{act_data['id']}_Proposal.pdf",
                    doc_type="Proposal",
                    size="1.4 MB",
                    date_label="Aug 2026",
                    is_report=False,
                ))
                db.add(AttendanceSession(
                    activity_id=act_obj.id,
                    session_name=f"{act_data['title']} - Primary Session",
                    session_date=act_data["date"].split(" ")[0],
                    session_time=act_data["start_time"],
                    venue=act_data["venue"],
                    capture_mode="QR Scan",
                    total_registered=act_data["enrolled_count"],
                    present_count=max(0, act_data["enrolled_count"] - 2),
                ))

        await db.flush()

        # 9. Approval Requests & History
        approval_seeds = [
            {
                "req": {
                    "id": "REQ-2026-DEEPAVALI",
                    "activity_id": "ACT-2026-DEEPAVALI",
                    "department_id": "DEPT-CSE",
                    "title": "Deepavali Celebration (Diwali Utsav 2026)",
                    "category": "Cultural Activities",
                    "requester_name": "Prof. Indira Umarji",
                    "requester_role": "Assistant Professor, CSE",
                    "requester_department": "Computer Science and Engineering",
                    "requester_email": "indira.umarji@gmail.com",
                    "budget": 25000,
                    "funding_source": "CSE Department Student Welfare & Cultural Activity Fund",
                    "dates": "Oct 28 - Oct 29, 2026",
                    "venue": "CSE Department Grounds & Seminar Halls",
                    "description": "Annual CSE Department Deepavali Celebration featuring 4 flagship competitions.",
                    "priority": "Medium",
                    "request_type": "Cultural Activity",
                    "status": "Approved",
                    "current_step_index": 2,
                    "documents_json": json.dumps([
                        {"name": "Diwali_Utsav_2026_Event_Circular.pdf", "size": "1.2 MB", "type": "Circular"},
                    ]),
                },
                "history": [
                    (1, "Faculty Coordinator", "Prof. Indira Umarji", "Assistant Professor", "Approved", "APPROVED", "Oct 21, 2026 - 10:30 AM", "Event schedule, venue allocation, and safety guidelines verified."),
                    (2, "Head of Department (HOD)", "Dr. S. M. Joshi", "Professor, HOD & NAAC Coordinator", "Approved", "APPROVED", "Oct 22, 2026 - 02:15 PM", "Approved. Deepavali Celebration sanctioned with ₹25,000 budget."),
                ],
            },
            {
                "req": {
                    "id": "REQ-2026-801",
                    "activity_id": "ACT-2026-001",
                    "department_id": "DEPT-CSE",
                    "title": "International AI & Robotics Summit 2026",
                    "category": "Workshop",
                    "requester_name": "Dr. U. P. Kulkarni",
                    "requester_role": "Professor",
                    "requester_department": "Computer Science and Engineering",
                    "requester_email": "faculty1@gmail.com",
                    "budget": 18500,
                    "funding_source": "Department Innovation Grant & IEEE Chapter",
                    "dates": "Sep 12 - Sep 14, 2026",
                    "venue": "Main Auditorium A & Robotics Lab 3",
                    "has_external_speaker": True,
                    "external_speaker_name": "Dr. Michael Thorne (MIT AI Lab)",
                    "description": "Flagship 3-day summit featuring international keynote talks, GPU-accelerated ROS2 workshops, and student project showcases.",
                    "priority": "High",
                    "request_type": "Equipment & Summit",
                    "status": "Pending",
                    "current_step_index": 1,
                    "documents_json": json.dumps([
                        {"name": "AI_Robotics_Summit_Proposal_v3.pdf", "size": "3.4 MB", "type": "Proposal"},
                        {"name": "Auditorium_A_Reservation_Clearance.pdf", "size": "1.1 MB", "type": "Venue Clearance"},
                    ]),
                },
                "history": [
                    (1, "Faculty Coordinator", "Dr. U. P. Kulkarni", "Professor", "Approved", "SUBMITTED", "Aug 10, 2026 - 11:20 AM", "Curriculum alignment verified. 32 GPU workstations reserved."),
                    (2, "Head of Department (HOD)", "Dr. S. M. Joshi", "Professor, HOD & NAAC Coordinator", "Pending", None, "Awaiting Action", ""),
                    (3, "Principal / Admin", "Prof. R. Radhakrishnan", "Dean of Academic Affairs", "Queued", None, "Pending HOD Clearance", ""),
                    (4, "Finance & Accounts", "CA Rajesh Sharma", "Chief Financial Officer", "Queued", None, "Pending Admin Clearance", ""),
                ],
            },
            {
                "req": {
                    "id": "REQ-2026-802",
                    "activity_id": "ACT-2026-004",
                    "department_id": "DEPT-CSE",
                    "title": "Industry Visit to National Supercomputing Center",
                    "category": "Industrial Visit",
                    "requester_name": "Dr. S. B. Kulkarni",
                    "requester_role": "Associate Professor and Dean IPD",
                    "requester_department": "Computer Science and Engineering",
                    "requester_email": None,
                    "budget": 4200,
                    "funding_source": "Department Travel Fund",
                    "dates": "Sep 24, 2026 (08:30 AM - 05:00 PM)",
                    "venue": "National Supercomputing Complex (Off-Campus)",
                    "is_external_venue": True,
                    "description": "Educational field visit for 60 final-year students to inspect petascale supercomputing racks and cryogenic quantum testbeds.",
                    "priority": "High",
                    "request_type": "Travel",
                    "status": "Pending",
                    "current_step_index": 1,
                    "documents_json": json.dumps([
                        {"name": "Supercomputing_Center_Security_Pass.pdf", "size": "1.2 MB", "type": "Entry Permit"},
                        {"name": "Student_Consent_and_Insurance_List.pdf", "size": "4.8 MB", "type": "Parent Consent"},
                    ]),
                },
                "history": [
                    (1, "Faculty Coordinator", "Dr. S. B. Kulkarni", "Associate Professor and Dean IPD", "Approved", "SUBMITTED", "Aug 21, 2026 - 02:15 PM", "Parent consent forms collected for all 60 students."),
                    (2, "Head of Department (HOD)", "Dr. S. M. Joshi", "Professor, HOD & NAAC Coordinator", "Pending", None, "Awaiting Action", ""),
                    (3, "Transport & Safety Officer", "Col. M. Singh", "Chief Transport Officer", "Queued", None, "Pending HOD Clearance", ""),
                    (4, "Principal / Admin", "Prof. R. Radhakrishnan", "Principal / Dean", "Queued", None, "Pending Transport Clearance", ""),
                ],
            },
            {
                "req": {
                    "id": "REQ-2026-803",
                    "activity_id": "ACT-2026-002",
                    "department_id": "DEPT-CSE",
                    "title": "Cloud Infrastructure & Kubernetes Lab Bootcamp",
                    "category": "Workshop",
                    "requester_name": "Prof. Jayateerth V. Vadavi",
                    "requester_role": "Associate Professor & Dean SW",
                    "requester_department": "Computer Science and Engineering",
                    "requester_email": "faculty2@gmail.com",
                    "budget": 3500,
                    "funding_source": "Department Innovation Pool",
                    "dates": "Sep 02 - Sep 03, 2026",
                    "venue": "Computer Lab 4 (Cloud Systems Lab)",
                    "description": "Hands-on weekend bootcamp covering microservices, containerization, and AWS cloud deployment for 85 students.",
                    "priority": "Normal",
                    "request_type": "Workshop",
                    "status": "Approved",
                    "current_step_index": 2,
                    "documents_json": json.dumps([
                        {"name": "Cloud_Lab_Syllabus_and_License_List.pdf", "size": "1.4 MB", "type": "Curriculum"},
                    ]),
                },
                "history": [
                    (1, "Faculty Coordinator", "Prof. Jayateerth V. Vadavi", "Associate Professor & Dean SW", "Approved", "SUBMITTED", "Aug 14, 2026 - 10:00 AM", "Lab 4 verified with 90 working dual-monitor terminals."),
                    (2, "Head of Department (HOD)", "Dr. S. M. Joshi", "Professor, HOD & NAAC Coordinator", "Approved", "APPROVED", "Aug 18, 2026 - 11:30 AM", "Approved. AWS educational credits sanctioned."),
                ],
            },
        ]

        for entry in approval_seeds:
            rdata = entry["req"]
            existing_req = (await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == rdata["id"]))).scalar_one_or_none()
            if not existing_req:
                req_user = user_by_email.get((rdata.get("requester_email") or "").lower())
                req_obj = ApprovalRequest(**rdata, requester_user_id=req_user.id if req_user else None)
                db.add(req_obj)
                await db.flush()
                for h in entry["history"]:
                    db.add(ApprovalHistory(
                        request_id=req_obj.id,
                        activity_id=rdata["activity_id"],
                        step_order=h[0],
                        role=h[1],
                        approver_name=h[2],
                        approver_title=h[3],
                        status=h[4],
                        action_taken=h[5],
                        timestamp_label=h[6],
                        comments=h[7],
                    ))

        # 10. Workflow Rules
        for r in WORKFLOW_RULES_SEED:
            if not (await db.execute(select(WorkflowRule).where(WorkflowRule.id == r["id"]))).scalar_one_or_none():
                db.add(WorkflowRule(**r))

        # 11. Resources
        for res in RESOURCES_SEED:
            if not (await db.execute(select(DepartmentResource).where(DepartmentResource.name == res["name"]))).scalar_one_or_none():
                db.add(DepartmentResource(**res))

        # 12. Department-level documents & certificates
        if not (await db.execute(select(ActivityDocument).where(ActivityDocument.activity_id.is_(None)))).first():
            for ddoc in [
                ("SmartDept_Academic_Policy_2026.pdf", "Policy", "3.2 MB", "Aug 2026", None, False),
                ("Activity_Requisition_Template_v4.docx", "Template", "420 KB", "Jul 2026", None, False),
                ("NBA_Tier_1_Self_Assessment_Report.pdf", "Accreditation", "12.4 MB", "Aug 2026", "NBA-TIER1", True),
                ("Faculty_Workload_Guidelines_Fall26.pdf", "Guidelines", "1.1 MB", "Aug 2026", None, False),
            ]:
                db.add(ActivityDocument(
                    activity_id=None, department_id="DEPT-CSE",
                    name=ddoc[0], doc_type=ddoc[1], size=ddoc[2],
                    date_label=ddoc[3], code=ddoc[4], is_report=ddoc[5],
                ))

        # Student certificates for primary student user
        first_student = student_by_email.get("student1@gmail.com")
        if first_student and not (await db.execute(select(StudentCertificate).where(StudentCertificate.student_id == first_student.id))).first():
            for cert in [
                ("ACT-2026-DEEPAVALI", "Deepavali Celebration – Diwali Utsav 2026", "SD-2026-DPV-01", "Oct 2026"),
                ("ACT-2026-002", "Hands-on Cloud Infrastructure Bootcamp", "SD-88910-CA", "Aug 2026"),
                ("ACT-2026-001", "AI & Robotics Summit Participation", "SD-77120-DL", "Jul 2026"),
                ("ACT-2026-004", "National Supercomputing Industrial Visit", "SD-55201-DO", "Jun 2026"),
            ]:
                db.add(StudentCertificate(
                    student_id=first_student.id,
                    activity_id=cert[0],
                    title=cert[1],
                    credential_id=cert[2],
                    issued_date=cert[3],
                ))

        # 13. Notifications
        if not (await db.execute(select(Notification))).first():
            for n in [
                (None, "Workflow Engine Rule Triggered", "REQ-2026-801 routed to HOD, Dean & Finance per Rule-002", "info", "5m ago"),
                ("HOD", "High Priority Approval Required", "Dr. U. P. Kulkarni submitted AI & Robotics Summit proposal", "warning", "10m ago"),
                (None, "Deepavali Celebration Archived", "66 CSE students across 4 events synced with PostgreSQL", "success", "1h ago"),
                ("STUDENT", "Certificate Ready", "Your certificate for Deepavali Celebration is verified in Vault", "success", "2h ago"),
            ]:
                db.add(Notification(target_role=n[0], title=n[1], message=n[2], notif_type=n[3], time_label=n[4]))

        # 14. Audit Logs
        if not (await db.execute(select(AuditLog))).first():
            for al in [
                ("LOG-881", "admin@gmail.com", "Policy Update", "Configured PostgreSQL workflow thresholds and role permissions", "127.0.0.1", "Approved", "Just now"),
                ("LOG-882", "hod@gmail.com", "Activity Sanction", "Approved Deepavali Celebration (Diwali Utsav 2026) under CSE Department", "127.0.0.1", "Completed", "2 hours ago"),
                ("LOG-883", "faculty1@gmail.com", "Proposal Submitted", "Submitted International AI & Robotics Summit 2026 for HOD review", "127.0.0.1", "Approved", "Yesterday"),
            ]:
                db.add(AuditLog(
                    log_code=al[0], actor_email=al[1], action=al[2],
                    details=al[3], ip_address=al[4], status=al[5], time_label=al[6]
                ))

        # 15. System Settings
        for key, val, desc in SETTINGS_SEED:
            if not (await db.execute(select(SystemSetting).where(SystemSetting.key == key))).scalar_one_or_none():
                db.add(SystemSetting(key=key, value=val, description=desc))

        await db.commit()
        print("PostgreSQL seed_all completed successfully.")


if __name__ == "__main__":
    asyncio.run(seed_all())
