"""
SMARTDEPT Backend - Pydantic Schemas for API I/O Validation
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import json
from pydantic import BaseModel, EmailStr, Field, field_validator
from models import UserRole


# ── Auth Schemas ────────────────────────────────────────────

class RequestOTPRequest(BaseModel):
    email: EmailStr = Field(..., description="User's college email address")


class RequestOTPResponse(BaseModel):
    message: str
    cooldown_seconds: int = 0


class VerifyOTPRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserPublic"


# ── User & Directory Schemas ────────────────────────────────

class UserPublic(BaseModel):
    """Safe user data sent to the frontend - NEVER includes role from request."""
    id: str
    name: str
    email: str
    role: UserRole
    department: Optional[str] = None
    department_id: Optional[str] = None
    usn_or_employee_id: Optional[str] = None
    is_verified: bool
    is_active: bool = True
    designation: Optional[str] = None
    academic_year: Optional[str] = None
    semester: Optional[str] = None
    faculty_id: Optional[str] = None
    student_id: Optional[str] = None
    last_login: Optional[datetime] = None

    model_config = {"from_attributes": True}


class DirectoryStudentEmailUpdate(BaseModel):
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    academic_year: Optional[str] = None
    semester: Optional[str] = None


class DirectoryFacultyEmailUpdate(BaseModel):
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    designation: Optional[str] = None


class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    role: UserRole
    department: Optional[str] = None
    usn_or_employee_id: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class DepartmentPublic(BaseModel):
    id: str
    code: str
    name: str
    hod_name: Optional[str] = None
    hod_email: Optional[str] = None
    annual_budget: int = 200000
    student_count: int = 0
    faculty_count: int = 0
    activity_count: int = 0


class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=255)
    hod_name: Optional[str] = None
    hod_email: Optional[str] = None
    annual_budget: int = 200000


class FacultyPublic(BaseModel):
    id: str
    employee_id: str
    name: str
    email: Optional[str] = None
    department_id: str
    designation: str
    is_hod: bool
    weekly_hours: int
    max_weekly_hours: int = 42
    is_available: bool = True
    specialization: Optional[str] = None


class StudentPublic(BaseModel):
    id: str
    usn: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    department_id: str
    academic_year: Optional[str] = None
    semester: Optional[str] = None
    activity_points: int = 0
    points_required: int = 400


# ── Activity & Event Schemas ─────────────────────────────────

class EventParticipantPublic(BaseModel):
    id: str
    student_id: Optional[str] = None
    registration_id: Optional[int] = None
    sl_no: Optional[int] = None
    slNo: Optional[int] = None
    name: str
    usn: Optional[str] = None
    academic_year: Optional[str] = None
    academicYear: Optional[str] = None
    sem: Optional[str] = None
    branch: Optional[str] = "CSE"
    email: Optional[str] = None
    phone: Optional[str] = None
    team_name: Optional[str] = None
    team_members: Optional[str] = None
    team: Optional[str] = None
    timestamp: Optional[str] = None
    date: Optional[str] = None
    status: str = "Confirmed"
    participant_source: str = "MANUAL_ENTRY"
    participantSource: str = "MANUAL_ENTRY"

    model_config = {"from_attributes": True}


class DepartmentEventPublic(BaseModel):
    id: str
    name: str
    category: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    venue: Optional[str] = None
    description: Optional[str] = None
    rules: List[str] = []
    team_size_info: Optional[str] = None
    teamSizeInfo: Optional[str] = None
    order_index: int = 0
    orderIndex: int = 0
    participants_count: int = 0
    participants: List[EventParticipantPublic] = []

    model_config = {"from_attributes": True}

    @field_validator("rules", mode="before")
    @classmethod
    def parse_rules(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return [v]
        elif isinstance(v, list):
            return v
        return []


class FeedbackReviewPublic(BaseModel):
    id: str
    name: str
    year: Optional[str] = None
    rating: int
    comment: str
    date: Optional[str] = None


class ActivityPublic(BaseModel):
    id: str
    title: str
    subtitle: Optional[str] = None
    tagline: Optional[str] = None
    description: Optional[str] = None
    category: str
    parent_category: Optional[str] = None
    parentCategory: Optional[str] = None
    department: str
    department_id: Optional[str] = None
    academic_year: Optional[str] = None
    academicYear: Optional[str] = None
    semester: Optional[str] = None
    date: Optional[str] = None
    start_time: Optional[str] = None
    startTime: Optional[str] = None
    end_time: Optional[str] = None
    endTime: Optional[str] = None
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    coordinator_email: Optional[str] = None
    coordinatorEmail: Optional[str] = None
    coordinator_role: Optional[str] = None
    coordinatorRole: Optional[str] = None
    hod_name: Optional[str] = None
    hodName: Optional[str] = None
    hod_designation: Optional[str] = None
    hodDesignation: Optional[str] = None
    student_coordinators: List[str] = []
    studentCoordinators: List[str] = []
    status: str
    lifecycle_stage: str
    lifecycleStage: Optional[str] = None
    target_students: Optional[str] = None
    targetStudents: Optional[str] = None
    eligibility: Optional[str] = None
    max_participants: int = 0
    maxParticipants: Optional[int] = None
    enrolled_count: int = 0
    enrolledCount: Optional[int] = None
    registration_deadline: Optional[str] = None
    registration_open: bool = True
    cancellation_allowed: bool = True
    total_registrations: Optional[int] = None
    totalRegistrations: Optional[int] = None
    estimated_budget: int = 0
    estimatedBudget: Optional[int] = None
    spent_budget: Optional[int] = 0
    spentBudget: Optional[int] = 0
    funding_source: Optional[str] = None
    fundingSource: Optional[str] = None
    required_room: Optional[str] = None
    requiredRoom: Optional[str] = None
    equipment: Optional[str] = None
    transport: Optional[str] = None
    other_resources: Optional[str] = None
    otherResources: Optional[str] = None
    points_value: int = 30
    timeline: List[Dict[str, Any]] = []
    approvals: List[Dict[str, Any]] = []
    participants_list: List[Dict[str, Any]] = []
    participantsList: List[Dict[str, Any]] = []
    attendance_stats: Optional[Dict[str, Any]] = None
    attendanceStats: Optional[Dict[str, Any]] = None
    attendance_sessions: List[Dict[str, Any]] = []
    budget_items: List[Dict[str, Any]] = []
    budgetItems: List[Dict[str, Any]] = []
    documents: List[Dict[str, Any]] = []
    feedback_score: Optional[float] = None
    feedbackScore: Optional[float] = None
    feedback_responses: Optional[int] = None
    feedbackResponses: Optional[int] = None
    feedback_breakdown: List[Dict[str, Any]] = []
    feedbackBreakdown: List[Dict[str, Any]] = []
    feedback_reviews: List[FeedbackReviewPublic] = []
    reports_available: List[Dict[str, Any]] = []
    reportsAvailable: List[Dict[str, Any]] = []
    events: List[DepartmentEventPublic] = []
    objectives: Optional[str] = None
    organizing_committee: Optional[str] = None
    achievements_outcomes: Optional[str] = None

    model_config = {"from_attributes": True}


class ActivityCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    category: str = "Workshop"
    department: str = "Computer Science and Engineering"
    academicYear: Optional[str] = "2026-2027"
    semester: Optional[str] = "Semester 7 (Fall)"
    date: Optional[str] = None
    startTime: Optional[str] = "09:30 AM"
    endTime: Optional[str] = "04:30 PM"
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    coordinatorEmail: Optional[str] = None
    coordinatorRole: Optional[str] = None
    targetStudents: Optional[str] = None
    maxParticipants: int = 100
    eligibility: Optional[str] = None
    estimatedBudget: int = 0
    fundingSource: Optional[str] = None
    requiredRoom: Optional[str] = None
    equipment: Optional[str] = None
    transport: Optional[str] = None
    otherResources: Optional[str] = None
    proposalFile: Optional[str] = None
    permissionLetter: Optional[str] = None
    supportingDocs: Optional[str] = None
    hasExternalSpeaker: bool = False
    isExternalVenue: bool = False
    endDate: Optional[str] = None
    registrationDeadline: Optional[str] = None
    registrationOpen: bool = True
    cancellationAllowed: bool = True
    allow_conflict_override: bool = False


class ActivityUpdate(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    lifecycle_stage: Optional[str] = None
    lifecycleStage: Optional[str] = None
    date: Optional[str] = None
    end_date: Optional[str] = None
    endDate: Optional[str] = None
    start_time: Optional[str] = None
    startTime: Optional[str] = None
    end_time: Optional[str] = None
    endTime: Optional[str] = None
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    coordinator_email: Optional[str] = None
    coordinatorEmail: Optional[str] = None
    student_coordinators: Optional[List[str]] = None
    description: Optional[str] = None
    objectives: Optional[str] = None
    organizing_committee: Optional[str] = None
    achievements_outcomes: Optional[str] = None
    max_participants: Optional[int] = None
    maxParticipants: Optional[int] = None
    registration_deadline: Optional[str] = None
    registration_open: Optional[bool] = None
    cancellation_allowed: Optional[bool] = None
    estimated_budget: Optional[int] = None
    spent_budget: Optional[int] = None
    allow_conflict_override: bool = False
    timeline: Optional[List[Dict[str, Any]]] = None
    approvals: Optional[List[Dict[str, Any]]] = None
    budget_items: Optional[List[Dict[str, Any]]] = None
    documents: Optional[List[Dict[str, Any]]] = None
    attendance_stats: Optional[Dict[str, Any]] = None
    feedback_score: Optional[float] = None
    feedback_responses: Optional[int] = None


class ResourceAllocationCreate(BaseModel):
    resource_id: str
    quantity: int = Field(1, ge=1)
    notes: Optional[str] = None


class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    user: str = "CSE Department"
    date: Optional[str] = None
    time: Optional[str] = None


class BudgetItemCreate(BaseModel):
    category: str = Field(..., min_length=2, max_length=255)
    allocated: int = Field(..., ge=0)
    spent: int = Field(..., ge=0)
    status: str = "Settled"


class DocumentCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    type: str = "Supporting Document"
    size: str = "1.2 MB"
    date: Optional[str] = None


class FeedbackCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    year: Optional[str] = "2nd Year CSE"
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(..., min_length=2)


class ParticipantRegisterCreate(BaseModel):
    event_id: str
    name: str
    usn: str
    academic_year: Optional[str] = "3rd Year"
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    team_members: Optional[str] = None


# ── Workflow & Approval Schemas ──────────────────────────────

class WorkflowRulePublic(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    enabled: bool
    conditionType: str
    threshold: Optional[int] = None
    flagField: Optional[str] = None
    activityType: Optional[str] = None
    requiredApprovers: List[str] = []
    riskLevel: str
    priority: int


class WorkflowRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    description: Optional[str] = None
    conditionType: str = "budget_gt"
    threshold: Optional[int] = 10000
    flagField: Optional[str] = None
    activityType: Optional[str] = None
    requiredApprovers: List[str] = ["Faculty Coordinator", "Head of Department (HOD)"]
    riskLevel: str = "Medium"


class WorkflowRuleUpdate(BaseModel):
    enabled: Optional[bool] = None
    name: Optional[str] = None
    description: Optional[str] = None
    riskLevel: Optional[str] = None


class ApprovalActionBody(BaseModel):
    action: str = Field(..., pattern=r"^(approve|reject|changes)$")
    comments: Optional[str] = ""


# ── Student Activity Registration Schemas ───────────────────

class StudentAvailableActivityPublic(BaseModel):
    id: str
    title: str
    subtitle: Optional[str] = None
    description: Optional[str] = None
    category: str
    department: str
    department_id: Optional[str] = None
    academic_year: Optional[str] = None
    date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    coordinator_email: Optional[str] = None
    eligibility: Optional[str] = None
    target_students: Optional[str] = None
    max_participants: int = 0
    enrolled_count: int = 0
    available_seats: Optional[int] = None
    points_value: int = 30
    status: str
    registration_deadline: Optional[str] = None
    registration_open: bool = True
    cancellation_allowed: bool = True
    registration_status: str  # Open | Closed | Full
    is_registered: bool = False
    my_registration_id: Optional[str] = None
    my_registration_code: Optional[str] = None
    my_registration_status: Optional[str] = None
    registered_at: Optional[str] = None
    can_register: bool = False
    cannot_register_reason: Optional[str] = None
    can_cancel: bool = False
    events: List[DepartmentEventPublic] = []


class StudentRegistrationPublic(BaseModel):
    id: str
    registration_code: str
    activity_id: str
    student_id: str
    student_name: str
    student_usn: str
    student_email: Optional[str] = None
    student_department: Optional[str] = None
    student_academic_year: Optional[str] = None
    activity_title: str
    activity_category: str
    activity_description: Optional[str] = None
    activity_department: str
    activity_date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None
    coordinator: Optional[str] = None
    coordinator_email: Optional[str] = None
    points_value: int = 30
    activity_status: str
    registration_deadline: Optional[str] = None
    cancellation_allowed: bool = True
    can_cancel: bool = False
    status: str
    registered_at: str
    cancelled_at: Optional[str] = None


# ── Error Schemas ────────────────────────────────────────────

class ErrorResponse(BaseModel):
    detail: str
    code: Optional[str] = None
