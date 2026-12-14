"""
SMARTDEPT Backend - Complete Relational Database Models (SQLAlchemy ORM / PostgreSQL)
Covers:
  - Departments
  - User Authentication & Roles (users, otp_records)
  - Students, Faculty (incl. HODs), and Administrators
  - Activities, Department Events, and Event Participants
  - Attendance Sessions & Attendance Records
  - Activity Feedback
  - Approvals & Approval History
  - Milestones, Budget Items, Documents, Workflow Rules, Resources,
    Student Certificates, Notifications, Audit Logs, and System Settings
"""
import enum
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    FACULTY = "FACULTY"
    HOD = "HOD"
    ADMIN = "ADMIN"


# ── Departments ──────────────────────────────────────────────

class Department(Base):
    """Academic departments within the institution (CSE, ISE, ECE, etc.)."""
    __tablename__ = "departments"

    id = Column(String(50), primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(255), unique=True, nullable=False)
    hod_name = Column(String(255), nullable=True)
    hod_email = Column(String(255), nullable=True)
    annual_budget = Column(Integer, default=200000, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    users = relationship("User", back_populates="department_ref")
    students = relationship("Student", back_populates="department_ref")
    faculty_members = relationship("Faculty", back_populates="department_ref")
    activities = relationship("Activity", back_populates="department_ref")
    resources = relationship("DepartmentResource", back_populates="department_ref")


# ── Authentication & Core Users ──────────────────────────────

class User(Base):
    """Core authenticated user table - roles come ONLY from this table."""
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    role = Column(SAEnum(UserRole, name="userrole"), nullable=False, default=UserRole.STUDENT)
    department = Column(String(255), nullable=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    usn_or_employee_id = Column(String(100), nullable=True, unique=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_login = Column(DateTime(timezone=True), nullable=True)

    department_ref = relationship("Department", back_populates="users")
    student_profile = relationship("Student", back_populates="user", uselist=False)
    faculty_profile = relationship("Faculty", back_populates="user", uselist=False)
    admin_profile = relationship("Administrator", back_populates="user", uselist=False)


class OTPRecord(Base):
    """
    Stores HASHED OTPs with expiry.
    - Never stores plaintext OTPs.
    - Invalidated after successful use.
    """
    __tablename__ = "otp_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, index=True)
    otp_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)
    last_sent_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ── Role-Specific Profile Tables ─────────────────────────────

class Student(Base):
    """Student directory & academic credit profile."""
    __tablename__ = "students"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    usn = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=True, index=True)
    phone = Column(String(50), nullable=True)
    academic_year = Column(String(50), nullable=True)
    semester = Column(String(50), nullable=True)
    activity_points = Column(Integer, default=0, nullable=False)
    points_required = Column(Integer, default=400, nullable=False)
    is_active = Column(Boolean, default=True, server_default="true", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="student_profile")
    department_ref = relationship("Department", back_populates="students")
    registrations = relationship("EventParticipant", back_populates="student")
    activity_registrations = relationship("ActivityRegistration", back_populates="student", cascade="all, delete-orphan")
    certificates = relationship("StudentCertificate", back_populates="student", cascade="all, delete-orphan")


class Faculty(Base):
    """Faculty and Head of Department (HOD) directory & workload tracking."""
    __tablename__ = "faculty"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True)
    employee_id = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=True, index=True)
    designation = Column(String(150), nullable=False, default="Assistant Professor")
    is_hod = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, server_default="true", nullable=False)
    weekly_hours = Column(Integer, default=36, nullable=False)
    max_weekly_hours = Column(Integer, default=42, nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)
    unavailable_dates = Column(Text, nullable=True)  # JSON-serialized list of unavailable YYYY-MM-DD dates
    specialization = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user = relationship("User", back_populates="faculty_profile")
    department_ref = relationship("Department", back_populates="faculty_members")
    coordinated_activities = relationship("Activity", back_populates="coordinator_faculty")


class Administrator(Base):
    """Institutional administrators & executive approvers (Admin, Dean, Finance, Transport)."""
    __tablename__ = "administrators"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    employee_id = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=True, index=True)
    role_title = Column(String(150), nullable=False)
    access_level = Column(String(50), nullable=False, default="DEPT_ADMIN")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", back_populates="admin_profile")


# ── Activity & Event Management Models ────────────────────────

class Activity(Base):
    """Departmental activity entity (e.g. Deepavali Celebration, Summits, Workshops)."""
    __tablename__ = "activities"

    id = Column(String(100), primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    subtitle = Column(String(255), nullable=True)
    tagline = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=False, default="Cultural Activities")
    parent_category = Column(String(100), nullable=True)
    department = Column(String(255), nullable=False, default="Computer Science and Engineering")
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    academic_year = Column(String(50), nullable=True, default="2026-2027")
    semester = Column(String(50), nullable=True)
    date = Column(String(100), nullable=True)
    start_time = Column(String(50), nullable=True)
    end_time = Column(String(50), nullable=True)
    venue = Column(String(255), nullable=True)
    coordinator = Column(String(255), nullable=True)
    coordinator_email = Column(String(255), nullable=True)
    coordinator_role = Column(String(255), nullable=True)
    coordinator_faculty_id = Column(UUID(as_uuid=True), ForeignKey("faculty.id", ondelete="SET NULL"), nullable=True)
    hod_name = Column(String(255), nullable=True)
    hod_designation = Column(String(255), nullable=True)
    student_coordinators = Column(Text, nullable=True)  # JSON-serialized list of student coordinator names
    status = Column(String(50), nullable=False, default="Scheduled")
    lifecycle_stage = Column(String(50), nullable=False, default="scheduled")
    target_students = Column(String(255), nullable=True)
    eligibility = Column(Text, nullable=True)
    max_participants = Column(Integer, default=0)
    enrolled_count = Column(Integer, default=0)
    registration_deadline = Column(DateTime(timezone=True), nullable=True)
    registration_open = Column(Boolean, default=True, server_default="true", nullable=False)
    cancellation_allowed = Column(Boolean, default=True, server_default="true", nullable=False)
    estimated_budget = Column(Integer, default=0)
    spent_budget = Column(Integer, default=0, nullable=False)
    funding_source = Column(String(255), nullable=True)
    required_room = Column(String(255), nullable=True)
    equipment = Column(Text, nullable=True)
    transport = Column(Text, nullable=True)
    other_resources = Column(Text, nullable=True)
    points_value = Column(Integer, default=30, nullable=False)
    has_external_speaker = Column(Boolean, default=False, nullable=False)
    is_external_venue = Column(Boolean, default=False, nullable=False)
    feedback_score_override = Column(Float, nullable=True)
    feedback_responses_override = Column(Integer, nullable=True)
    feedback_breakdown_json = Column(Text, nullable=True)
    objectives = Column(Text, nullable=True)
    organizing_committee = Column(Text, nullable=True)
    achievements_outcomes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    department_ref = relationship("Department", back_populates="activities")
    coordinator_faculty = relationship("Faculty", back_populates="coordinated_activities")
    events = relationship("DepartmentEvent", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    milestones = relationship("ActivityMilestone", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    budget_items = relationship("ActivityBudgetItem", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    documents = relationship("ActivityDocument", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    feedback_items = relationship("ActivityFeedback", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    attendance_sessions = relationship("AttendanceSession", back_populates="activity", cascade="all, delete-orphan", lazy="selectin")
    approval_requests = relationship("ApprovalRequest", back_populates="activity", cascade="all, delete-orphan")
    student_registrations = relationship("ActivityRegistration", back_populates="activity", cascade="all, delete-orphan")


class DepartmentEvent(Base):
    """Sub-event belonging to a departmental activity."""
    __tablename__ = "department_events"

    id = Column(String(100), primary_key=True, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=True)
    date = Column(String(100), nullable=True)
    time = Column(String(100), nullable=True)
    venue = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    rules = Column(Text, nullable=True)  # JSON-serialized list of rules
    team_size_info = Column(String(100), nullable=True)
    order_index = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="events")
    participants = relationship("EventParticipant", back_populates="event", cascade="all, delete-orphan", lazy="selectin")


class EventParticipant(Base):
    """Individual student registration for a specific departmental event."""
    __tablename__ = "event_participants"
    __table_args__ = (
        UniqueConstraint("event_id", "student_id", name="uq_event_participant_student"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    event_id = Column(String(100), ForeignKey("department_events.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True)
    registration_id = Column(Integer, nullable=True)
    name = Column(String(255), nullable=False)
    usn = Column(String(100), nullable=True, index=True)
    academic_year = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    team_name = Column(String(255), nullable=True)
    team_members = Column(Text, nullable=True)
    timestamp = Column(String(100), nullable=True)
    status = Column(String(50), default="Confirmed", nullable=False)
    participant_source = Column(String(50), default="MANUAL_ENTRY", server_default="MANUAL_ENTRY", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    event = relationship("DepartmentEvent", back_populates="participants")
    student = relationship("Student", back_populates="registrations")


class ActivityRegistration(Base):
    """Direct student-to-activity registration ledger with PostgreSQL-enforced uniqueness."""
    __tablename__ = "activity_registrations"
    __table_args__ = (
        UniqueConstraint("activity_id", "student_id", name="uq_activity_registration_student"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    registration_code = Column(String(60), unique=True, nullable=False, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(50), default="Registered", nullable=False)  # Registered | Cancelled
    registered_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)

    activity = relationship("Activity", back_populates="student_registrations")
    student = relationship("Student", back_populates="activity_registrations")


# ── Attendance Tracking ──────────────────────────────────────

class AttendanceSession(Base):
    """Attendance checkpoint / session for an activity or sub-event."""
    __tablename__ = "attendance_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    event_id = Column(String(100), ForeignKey("department_events.id", ondelete="SET NULL"), nullable=True)
    session_name = Column(String(255), nullable=False)
    session_date = Column(String(100), nullable=False)
    session_time = Column(String(100), nullable=True)
    venue = Column(String(255), nullable=True)
    capture_mode = Column(String(100), default="SmartDept QR Scanner", nullable=False)
    total_registered = Column(Integer, default=0, nullable=False)
    present_count = Column(Integer, default=0, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="attendance_sessions")
    records = relationship("AttendanceRecord", back_populates="session", cascade="all, delete-orphan", lazy="selectin")


class AttendanceRecord(Base):
    """Per-student attendance check-in record for a session."""
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("session_id", "participant_id", name="uq_attendance_session_participant"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    session_id = Column(UUID(as_uuid=True), ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    participant_id = Column(UUID(as_uuid=True), ForeignKey("event_participants.id", ondelete="CASCADE"), nullable=True, index=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True)
    status = Column(String(50), default="Present", nullable=False)
    marked_by = Column(String(255), nullable=True)
    marked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("AttendanceSession", back_populates="records")


# ── Feedback ─────────────────────────────────────────────────

class ActivityFeedback(Base):
    """Student & participant feedback ratings and comments."""
    __tablename__ = "activity_feedback"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_activity_feedback_rating"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="SET NULL"), nullable=True)
    reviewer_name = Column(String(255), nullable=False)
    academic_year = Column(String(100), nullable=True)
    rating = Column(Integer, nullable=False)
    comment = Column(Text, nullable=False)
    submitted_at_label = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="feedback_items")


# ── Approvals & Approval History ─────────────────────────────

class ApprovalRequest(Base):
    """Multi-tier workflow approval request linked to an activity."""
    __tablename__ = "approval_requests"

    id = Column(String(100), primary_key=True, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=True, index=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    requester_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    category = Column(String(100), nullable=False)
    requester_name = Column(String(255), nullable=False)
    requester_role = Column(String(150), nullable=True)
    requester_department = Column(String(255), nullable=True)
    requester_email = Column(String(255), nullable=True)
    budget = Column(Integer, default=0, nullable=False)
    funding_source = Column(String(255), nullable=True)
    dates = Column(String(150), nullable=True)
    venue = Column(String(255), nullable=True)
    has_external_speaker = Column(Boolean, default=False, nullable=False)
    is_external_venue = Column(Boolean, default=False, nullable=False)
    external_speaker_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    priority = Column(String(50), default="Medium", nullable=False)
    request_type = Column(String(100), default="Activity Proposal", nullable=False)
    status = Column(String(50), default="Pending", nullable=False)
    current_step_index = Column(Integer, default=0, nullable=False)
    documents_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="approval_requests")
    history = relationship(
        "ApprovalHistory",
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="ApprovalHistory.step_order",
        lazy="selectin",
    )


class ApprovalHistory(Base):
    """Step-by-step approval chain & immutable audit log of approval decisions."""
    __tablename__ = "approval_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    request_id = Column(String(100), ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=True, index=True)
    step_order = Column(Integer, nullable=False)
    role = Column(String(150), nullable=False)
    approver_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approver_name = Column(String(255), nullable=False)
    approver_title = Column(String(255), nullable=True)
    status = Column(String(50), nullable=False, default="Pending")
    action_taken = Column(String(50), nullable=True)
    timestamp_label = Column(String(100), nullable=True)
    comments = Column(Text, nullable=True)
    acted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    request = relationship("ApprovalRequest", back_populates="history")


# ── Activity Supporting Modules ──────────────────────────────

class ActivityMilestone(Base):
    """Lifecycle timeline milestones for an activity."""
    __tablename__ = "activity_milestones"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    date_label = Column(String(100), nullable=False)
    time_label = Column(String(100), nullable=False)
    recorded_by = Column(String(255), nullable=False)
    milestone_type = Column(String(50), default="completed", nullable=False)
    order_index = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="milestones")


class ActivityBudgetItem(Base):
    """Budget allocation and expense ledger entries for an activity."""
    __tablename__ = "activity_budget_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(255), nullable=False)
    allocated = Column(Integer, default=0, nullable=False)
    spent = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="Estimated", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="budget_items")


class ActivityDocument(Base):
    """Documents, circulars, uploaded evidence files, and generated accreditation reports."""
    __tablename__ = "activity_documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=True, index=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(255), nullable=False)
    doc_type = Column(String(100), nullable=False)
    category = Column(String(80), default="Supporting", server_default="Supporting", nullable=False)
    size = Column(String(50), nullable=False)
    size_bytes = Column(Integer, nullable=True)
    file_ext = Column(String(20), nullable=True)
    mime_type = Column(String(150), nullable=True)
    storage_key = Column(String(500), nullable=True)  # Server-private relative key; never exposed in public responses
    uploaded_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploaded_by_email = Column(String(255), nullable=True)
    extraction_status = Column(String(50), default="NotExtracted", server_default="NotExtracted", nullable=False)
    approval_status = Column(String(50), default="PendingReview", server_default="PendingReview", nullable=False)
    caption = Column(Text, nullable=True)
    date_label = Column(String(100), nullable=False)
    code = Column(String(100), nullable=True)
    is_report = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    activity = relationship("Activity", back_populates="documents")
    extractions = relationship("DocumentExtractionRecord", back_populates="document", cascade="all, delete-orphan")


class DocumentExtractionRecord(Base):
    """Parsed preview & human-approved structured extraction linked to an uploaded ActivityDocument."""
    __tablename__ = "document_extraction_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("activity_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    parser_used = Column(String(100), nullable=False)
    detected_entity_type = Column(String(80), default="document_text", nullable=False)
    raw_extracted_json = Column(Text, nullable=False)
    approved_payload_json = Column(Text, nullable=True)
    status = Column(String(50), default="PendingReview", nullable=False)  # PendingReview | Approved | Rejected
    reviewed_by_email = Column(String(255), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    document = relationship("ActivityDocument", back_populates="extractions")


class ActivityReportHistory(Base):
    """Persistent ledger of generated intelligent event PDF reports."""
    __tablename__ = "activity_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    report_code = Column(String(60), unique=True, nullable=False, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type = Column(String(80), nullable=False)
    title = Column(String(255), nullable=False)
    sections_config_json = Column(Text, nullable=True)
    edited_content_json = Column(Text, nullable=True)
    selected_photo_ids_json = Column(Text, nullable=True)
    missing_sections_json = Column(Text, nullable=True)
    generated_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_by_email = Column(String(255), nullable=True)
    storage_key = Column(String(500), nullable=False)
    generated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ── Workflow Rules, Resources, Certificates, Notifications, Audit ──

class WorkflowRule(Base):
    """Configurable approval workflow automation rules."""
    __tablename__ = "workflow_rules"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    enabled = Column(Boolean, default=True, nullable=False)
    condition_type = Column(String(50), nullable=False)
    threshold = Column(Integer, nullable=True)
    flag_field = Column(String(100), nullable=True)
    activity_type = Column(String(100), nullable=True)
    required_approvers = Column(Text, nullable=False)  # JSON-serialized list
    risk_level = Column(String(50), default="Low", nullable=False)
    priority = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class DepartmentResource(Base):
    """Institutional venues, computer labs, and equipment pool."""
    __tablename__ = "department_resources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    department_id = Column(String(50), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(255), unique=True, nullable=False)
    resource_type = Column(String(100), nullable=False)
    capacity = Column(String(100), nullable=False)
    capacity_count = Column(Integer, nullable=True)
    quantity_available = Column(Integer, default=1, nullable=False)
    status = Column(String(50), default="Available", nullable=False)
    manager_name = Column(String(255), nullable=True)
    schedule_note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    department_ref = relationship("Department", back_populates="resources")
    allocations = relationship("ResourceAllocation", back_populates="resource", cascade="all, delete-orphan")


class ResourceAllocation(Base):
    """Tracks physical equipment/venue allocations to activities with quantities & time windows."""
    __tablename__ = "resource_allocations"
    __table_args__ = (
        UniqueConstraint("activity_id", "resource_id", name="uq_resource_allocation_act_res"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_id = Column(UUID(as_uuid=True), ForeignKey("department_resources.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_requested = Column(Integer, default=1, nullable=False)
    allocation_date = Column(String(100), nullable=True)
    start_time = Column(String(50), nullable=True)
    end_time = Column(String(50), nullable=True)
    status = Column(String(50), default="Allocated", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    resource = relationship("DepartmentResource", back_populates="allocations")
    activity = relationship("Activity")


class ConflictRecord(Base):
    """Persistent operational conflict records detected by the SMARTDEPT rule engine."""
    __tablename__ = "conflict_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    conflict_code = Column(String(50), unique=True, nullable=False, index=True)
    conflict_key = Column(String(255), nullable=False, index=True)
    conflict_type = Column(String(50), nullable=False, index=True)  # VENUE, FACULTY, SCHEDULING, RESOURCE, BUDGET, APPROVAL, PARTICIPATION
    severity = Column(String(20), nullable=False, index=True)       # CRITICAL, HIGH, MEDIUM, LOW
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    affected_activity_ids = Column(Text, nullable=False)          # JSON-serialized list of activity IDs
    affected_entity_type = Column(String(50), nullable=True)
    affected_entity_id = Column(String(255), nullable=True)
    affected_entity_name = Column(String(255), nullable=True)
    affected_faculty_id = Column(UUID(as_uuid=True), ForeignKey("faculty.id", ondelete="SET NULL"), nullable=True, index=True)
    detection_source = Column(String(100), nullable=False, default="Rule Engine")
    recommended_action = Column(Text, nullable=False)
    explanation = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="Open", index=True)  # Open, Acknowledged, Resolved, Dismissed
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    detected_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_checked_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class StudentCertificate(Base):
    """Digitally issued student activity certificates."""
    __tablename__ = "student_certificates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    student_id = Column(UUID(as_uuid=True), ForeignKey("students.id", ondelete="CASCADE"), nullable=True, index=True)
    activity_id = Column(String(100), ForeignKey("activities.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    credential_id = Column(String(100), unique=True, nullable=False)
    issued_date = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    student = relationship("Student", back_populates="certificates")


class Notification(Base):
    """Persistent user & role-targeted notifications linked to activities & conflicts."""
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    target_role = Column(String(50), nullable=True, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notif_type = Column(String(50), default="info", nullable=False)
    severity = Column(String(20), default="INFO", nullable=False)
    category = Column(String(50), default="SYSTEM", nullable=False)
    related_activity_id = Column(String(100), ForeignKey("activities.id", ondelete="CASCADE"), nullable=True, index=True)
    related_conflict_id = Column(UUID(as_uuid=True), ForeignKey("conflict_records.id", ondelete="CASCADE"), nullable=True, index=True)
    action_destination = Column(String(100), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    time_label = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    recipients = relationship("NotificationRecipient", back_populates="notification", cascade="all, delete-orphan")


class NotificationRecipient(Base):
    """Per-user notification delivery and independent read/unread tracking."""
    __tablename__ = "notification_recipients"
    __table_args__ = (
        UniqueConstraint("notification_id", "user_id", name="uq_notification_recipient_user"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    notification_id = Column(UUID(as_uuid=True), ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    notification = relationship("Notification", back_populates="recipients")


class AuditLog(Base):
    """Immutable security & administrative audit log."""
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    log_code = Column(String(50), unique=True, nullable=False)
    actor_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_email = Column(String(255), nullable=False)
    action = Column(String(255), nullable=False)
    details = Column(Text, nullable=False)
    ip_address = Column(String(100), nullable=True)
    status = Column(String(50), default="Completed", nullable=False)
    time_label = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SystemSetting(Base):
    """Persistent department & system configuration key-value store."""
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
