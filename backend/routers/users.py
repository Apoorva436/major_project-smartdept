"""
SMARTDEPT Backend - Users Router (Admin-only user management)
Synchronizes core User accounts with Student, Faculty, Administrator, and AuditLog tables.
"""
import csv
import io
import random
import re
from typing import Annotated, Dict, List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import require_roles
from models import Administrator, AuditLog, Department, Faculty, Student, User, UserRole
from schemas import (
    DirectoryFacultyEmailUpdate,
    DirectoryStudentEmailUpdate,
    UserCreate,
    UserPublic,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["Users"])


def _to_public(u: User) -> UserPublic:
    return UserPublic(
        id=str(u.id),
        name=u.name,
        email=u.email,
        role=u.role,
        department=u.department,
        department_id=u.department_id,
        usn_or_employee_id=u.usn_or_employee_id,
        is_verified=u.is_verified,
        is_active=u.is_active,
        last_login=u.last_login,
    )


@router.get("/", response_model=List[UserPublic], summary="List all users (Admin only)")
async def list_users(
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return [_to_public(u) for u in result.scalars().all()]


@router.post("/", response_model=UserPublic, status_code=201, summary="Create user (Admin only)")
async def create_user(
    body: UserCreate,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    existing = await db.execute(select(User).where(User.email == body.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A user with this email already exists.")

    dept_name = body.department or "Computer Science and Engineering"
    dept = (await db.execute(select(Department).where(Department.name.ilike(f"%{dept_name.split('&')[0].strip()}%")))).scalars().first()
    dept_id = dept.id if dept else "DEPT-CSE"

    user = User(
        name=body.name,
        email=body.email.lower(),
        role=body.role,
        department=dept.name if dept else dept_name,
        department_id=dept_id,
        usn_or_employee_id=body.usn_or_employee_id,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate email or USN/Employee ID.")

    ident = body.usn_or_employee_id or f"ID-{str(user.id)[:8].upper()}"
    if body.role == UserRole.STUDENT:
        db.add(Student(
            user_id=user.id, department_id=dept_id, usn=ident,
            name=user.name, email=user.email, academic_year="3rd Year",
        ))
    elif body.role in (UserRole.FACULTY, UserRole.HOD):
        db.add(Faculty(
            user_id=user.id, department_id=dept_id, employee_id=ident,
            name=user.name, email=user.email,
            designation="Head of Department (HOD)" if body.role == UserRole.HOD else "Assistant Professor",
            is_hod=(body.role == UserRole.HOD),
        ))
    elif body.role == UserRole.ADMIN:
        db.add(Administrator(
            user_id=user.id, department_id=dept_id, employee_id=ident,
            name=user.name, email=user.email, role_title="Administrator", access_level="DEPT_ADMIN",
        ))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=admin_user.id,
        actor_email=admin_user.email,
        action="User Created",
        details=f"Created {body.role.value} account for {user.name} ({user.email})",
        ip_address="127.0.0.1",
        status="Approved",
        time_label="Just now",
    ))

    await db.commit()
    await db.refresh(user)
    return _to_public(user)


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


async def _ensure_email_unique(
    db: AsyncSession,
    email_clean: str,
    exclude_student_id=None,
    exclude_faculty_id=None,
    exclude_user_id=None,
):
    """Prevent duplicate email mappings across students, faculty, and users."""
    stu_hit = (
        await db.execute(select(Student).where(func.lower(Student.email) == email_clean))
    ).scalar_one_or_none()
    if stu_hit and stu_hit.id != exclude_student_id:
        raise HTTPException(
            status_code=409,
            detail=f"Email '{email_clean}' is already mapped to student {stu_hit.name} ({stu_hit.usn}).",
        )

    fac_hit = (
        await db.execute(select(Faculty).where(func.lower(Faculty.email) == email_clean))
    ).scalar_one_or_none()
    if fac_hit and fac_hit.id != exclude_faculty_id:
        raise HTTPException(
            status_code=409,
            detail=f"Email '{email_clean}' is already mapped to faculty {fac_hit.name} ({fac_hit.employee_id}).",
        )

    usr_hit = (
        await db.execute(select(User).where(func.lower(User.email) == email_clean))
    ).scalar_one_or_none()
    if usr_hit and usr_hit.id != exclude_user_id:
        raise HTTPException(
            status_code=409,
            detail=f"Email '{email_clean}' is already assigned to user account '{usr_hit.name}' ({usr_hit.role.value}).",
        )


@router.get("/directory-accounts", summary="View student & faculty directory records and OTP eligibility (Admin only)")
async def get_directory_accounts(
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
    search: Optional[str] = Query(None),
    filter_type: str = Query("ALL", description="ALL | MISSING_EMAIL | DUPLICATE_EMAIL | OTP_ELIGIBLE | INACTIVE"),
):
    depts = {d.id: d for d in (await db.execute(select(Department))).scalars().all()}
    students = (await db.execute(select(Student).order_by(Student.usn))).scalars().all()
    faculty_rows = (await db.execute(select(Faculty).order_by(Faculty.employee_id))).scalars().all()
    users = (await db.execute(select(User))).scalars().all()

    user_by_id = {u.id: u for u in users}
    user_by_email = {u.email.lower(): u for u in users if u.email}

    # Count occurrences across both students & faculty
    email_counts: Dict[str, int] = {}
    for row in [*students, *faculty_rows]:
        if row.email:
            em = row.email.strip().lower()
            email_counts[em] = email_counts.get(em, 0) + 1

    q_low = (search or "").strip().lower()
    ft = (filter_type or "ALL").strip().upper()

    def _matches(text_parts: List[Optional[str]], missing: bool, dup: bool, eligible: bool, active: bool) -> bool:
        if q_low:
            hay = " ".join(str(p or "") for p in text_parts).lower()
            if q_low not in hay:
                return False
        if ft == "MISSING_EMAIL":
            return missing
        if ft == "DUPLICATE_EMAIL":
            return dup
        if ft == "OTP_ELIGIBLE":
            return eligible
        if ft == "INACTIVE":
            return not active
        return True

    students_out = []
    for s in students:
        em = s.email.strip().lower() if s.email else None
        linked_u = user_by_id.get(s.user_id) or (user_by_email.get(em) if em else None)
        missing = not bool(em)
        dup = bool(em and email_counts.get(em, 0) > 1)
        active = bool(s.is_active) and (linked_u.is_active if linked_u else True)
        eligible = bool(em and active and not dup)
        dept_obj = depts.get(s.department_id)
        if not _matches([s.name, s.usn, em, s.academic_year, dept_obj.code if dept_obj else s.department_id], missing, dup, eligible, active):
            continue
        students_out.append({
            "id": str(s.id),
            "usn": s.usn,
            "name": s.name,
            "email": em,
            "department_id": s.department_id,
            "department": dept_obj.name if dept_obj else s.department_id,
            "academic_year": s.academic_year,
            "semester": s.semester,
            "is_active": bool(s.is_active),
            "user_linked": bool(linked_u),
            "is_verified": bool(linked_u.is_verified) if linked_u else False,
            "otp_eligible": eligible,
            "missing_email": missing,
            "duplicate_email": dup,
        })

    faculty_out = []
    for f in faculty_rows:
        em = f.email.strip().lower() if f.email else None
        linked_u = user_by_id.get(f.user_id) or (user_by_email.get(em) if em else None)
        missing = not bool(em)
        dup = bool(em and email_counts.get(em, 0) > 1)
        active = bool(f.is_active) and (linked_u.is_active if linked_u else True)
        eligible = bool(em and active and not dup)
        dept_obj = depts.get(f.department_id)
        if not _matches([f.name, f.employee_id, f.designation, em, dept_obj.code if dept_obj else f.department_id], missing, dup, eligible, active):
            continue
        faculty_out.append({
            "id": str(f.id),
            "employee_id": f.employee_id,
            "name": f.name,
            "designation": f.designation,
            "email": em,
            "department_id": f.department_id,
            "department": dept_obj.name if dept_obj else f.department_id,
            "is_hod": bool(f.is_hod),
            "is_active": bool(f.is_active),
            "user_linked": bool(linked_u),
            "is_verified": bool(linked_u.is_verified) if linked_u else False,
            "otp_eligible": eligible,
            "missing_email": missing,
            "duplicate_email": dup,
        })

    dup_emails = sorted([em for em, cnt in email_counts.items() if cnt > 1])
    return {
        "students": students_out,
        "faculty": faculty_out,
        "diagnostics": {
            "students_total": len(students),
            "students_otp_eligible": sum(1 for s in students if s.email and s.is_active and email_counts.get(s.email.lower(), 0) == 1),
            "students_missing_email": sum(1 for s in students if not s.email),
            "students_inactive": sum(1 for s in students if not s.is_active),
            "faculty_total": len(faculty_rows),
            "faculty_otp_eligible": sum(1 for f in faculty_rows if f.email and f.is_active and email_counts.get(f.email.lower(), 0) == 1),
            "faculty_missing_email": sum(1 for f in faculty_rows if not f.email),
            "faculty_inactive": sum(1 for f in faculty_rows if not f.is_active),
            "duplicate_emails": dup_emails,
        },
    }


@router.patch("/directory-accounts/student/{student_id}", summary="Map email or toggle activation for a student record (Admin only)")
async def update_directory_student(
    student_id: str,
    body: DirectoryStudentEmailUpdate,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    stu = (await db.execute(select(Student).where(Student.id == student_id))).scalar_one_or_none()
    if not stu:
        raise HTTPException(status_code=404, detail="Student record not found.")

    old_email = stu.email
    linked_u = None
    if stu.user_id:
        linked_u = (await db.execute(select(User).where(User.id == stu.user_id))).scalar_one_or_none()
    elif old_email:
        linked_u = (await db.execute(select(User).where(func.lower(User.email) == old_email.lower()))).scalar_one_or_none()

    if body.email is not None:
        em_clean = body.email.strip().lower()
        await _ensure_email_unique(
            db,
            em_clean,
            exclude_student_id=stu.id,
            exclude_user_id=linked_u.id if linked_u else None,
        )
        stu.email = em_clean
        dept = (await db.execute(select(Department).where(Department.id == stu.department_id))).scalar_one_or_none()
        if linked_u:
            linked_u.email = em_clean
            linked_u.name = stu.name
            linked_u.usn_or_employee_id = stu.usn
            linked_u.department_id = stu.department_id
            linked_u.department = dept.name if dept else linked_u.department
        else:
            new_u = User(
                name=stu.name,
                email=em_clean,
                role=UserRole.STUDENT,
                department=dept.name if dept else "Computer Science and Engineering",
                department_id=stu.department_id,
                usn_or_employee_id=stu.usn,
                is_verified=False,
                is_active=bool(stu.is_active),
            )
            db.add(new_u)
            await db.flush()
            stu.user_id = new_u.id
            linked_u = new_u

    if body.is_active is not None:
        stu.is_active = body.is_active
        if linked_u:
            linked_u.is_active = body.is_active
    if body.academic_year is not None:
        stu.academic_year = body.academic_year
    if body.semester is not None:
        stu.semester = body.semester

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=admin_user.id,
        actor_email=admin_user.email,
        action="Student Account Mapping Updated",
        details=f"Updated student {stu.usn} ({stu.name}): email={old_email} -> {stu.email}, active={stu.is_active}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(stu)
    return {
        "id": str(stu.id),
        "usn": stu.usn,
        "name": stu.name,
        "email": stu.email,
        "is_active": stu.is_active,
        "otp_eligible": bool(stu.email and stu.is_active),
    }


@router.patch("/directory-accounts/faculty/{faculty_id}", summary="Map email or toggle activation for a faculty record (Admin only)")
async def update_directory_faculty(
    faculty_id: str,
    body: DirectoryFacultyEmailUpdate,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    try:
        import uuid as _uuid
        _uuid.UUID(faculty_id)
        fac = (await db.execute(select(Faculty).where(Faculty.id == faculty_id))).scalar_one_or_none()
    except Exception:
        fac = (await db.execute(select(Faculty).where(Faculty.employee_id == faculty_id))).scalar_one_or_none()

    if not fac:
        raise HTTPException(status_code=404, detail="Faculty record not found.")

    old_email = fac.email
    linked_u = None
    if fac.user_id:
        linked_u = (await db.execute(select(User).where(User.id == fac.user_id))).scalar_one_or_none()
    elif old_email:
        linked_u = (await db.execute(select(User).where(func.lower(User.email) == old_email.lower()))).scalar_one_or_none()

    if body.email is not None:
        em_clean = body.email.strip().lower()
        await _ensure_email_unique(
            db,
            em_clean,
            exclude_faculty_id=fac.id,
            exclude_user_id=linked_u.id if linked_u else None,
        )
        fac.email = em_clean
        dept = (await db.execute(select(Department).where(Department.id == fac.department_id))).scalar_one_or_none()
        target_role = UserRole.HOD if fac.is_hod else UserRole.FACULTY
        if linked_u:
            linked_u.email = em_clean
            linked_u.name = fac.name
            linked_u.role = target_role
            linked_u.usn_or_employee_id = fac.employee_id
            linked_u.department_id = fac.department_id
            linked_u.department = dept.name if dept else linked_u.department
        else:
            new_u = User(
                name=fac.name,
                email=em_clean,
                role=target_role,
                department=dept.name if dept else "Computer Science and Engineering",
                department_id=fac.department_id,
                usn_or_employee_id=fac.employee_id,
                is_verified=False,
                is_active=bool(fac.is_active),
            )
            db.add(new_u)
            await db.flush()
            fac.user_id = new_u.id
            linked_u = new_u
        if fac.is_hod and dept:
            dept.hod_name = fac.name
            dept.hod_email = em_clean

    if body.is_active is not None:
        fac.is_active = body.is_active
        if linked_u:
            linked_u.is_active = body.is_active
    if body.designation is not None:
        fac.designation = body.designation

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=admin_user.id,
        actor_email=admin_user.email,
        action="Faculty Account Mapping Updated",
        details=f"Updated faculty {fac.employee_id} ({fac.name}): email={old_email} -> {fac.email}, active={fac.is_active}",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(fac)
    return {
        "id": str(fac.id),
        "employee_id": fac.employee_id,
        "name": fac.name,
        "designation": fac.designation,
        "email": fac.email,
        "is_hod": fac.is_hod,
        "is_active": fac.is_active,
        "otp_eligible": bool(fac.email and fac.is_active),
    }


@router.post("/directory-accounts/import-csv", summary="Bulk import student/faculty email mappings from CSV (Admin only)")
async def import_directory_emails_csv(
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
    dry_run: bool = Query(True, description="Preview validation without committing changes"),
):
    raw_bytes = await file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="CSV file exceeds 5 MB limit.")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file contains no header row.")

    students = {s.usn.strip().upper(): s for s in (await db.execute(select(Student))).scalars().all()}
    faculty = {f.employee_id.strip().upper(): f for f in (await db.execute(select(Faculty))).scalars().all()}
    users = (await db.execute(select(User))).scalars().all()
    user_by_email = {u.email.lower(): u for u in users if u.email}
    depts = {d.id: d for d in (await db.execute(select(Department))).scalars().all()}

    # Existing email owners for collision checks
    email_owners: Dict[str, str] = {}
    for s in students.values():
        if s.email:
            email_owners[s.email.lower()] = f"STUDENT:{s.usn}"
    for f in faculty.values():
        if f.email:
            email_owners[f.email.lower()] = f"FACULTY:{f.employee_id}"

    seen_in_csv = set()
    valid_updates = []
    duplicates = []
    unmatched = []
    errors = []

    for row_idx, row in enumerate(reader, start=2):
        norm = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
        ident = (
            norm.get("usn")
            or norm.get("faculty_id")
            or norm.get("employee_id")
            or norm.get("identifier")
            or norm.get("usn_or_employee_id")
            or norm.get("id")
            or ""
        ).upper()
        email_val = (norm.get("email") or norm.get("email_id") or "").lower()
        row_type = (norm.get("type") or norm.get("role") or "").upper()

        if not ident:
            errors.append({"row": row_idx, "reason": "Missing USN or Faculty/Employee ID."})
            continue
        if not email_val or not EMAIL_REGEX.match(email_val):
            errors.append({"row": row_idx, "identifier": ident, "reason": f"Invalid email format '{email_val}'."})
            continue

        target_kind = None
        target_obj = None
        if row_type in ("FACULTY", "HOD") or ident in faculty:
            if ident in faculty:
                target_kind = "FACULTY"
                target_obj = faculty[ident]
        if target_obj is None and ident in students:
            target_kind = "STUDENT"
            target_obj = students[ident]

        if target_obj is None:
            unmatched.append({"row": row_idx, "identifier": ident, "email": email_val, "reason": "USN / Faculty ID not found in PostgreSQL directory."})
            continue

        owner_tag = f"{target_kind}:{ident}"
        if email_val in seen_in_csv or (email_val in email_owners and email_owners[email_val] != owner_tag):
            duplicates.append({
                "row": row_idx,
                "identifier": ident,
                "email": email_val,
                "reason": f"Duplicate email already used by {email_owners.get(email_val, 'another row in CSV')}.",
            })
            continue

        seen_in_csv.add(email_val)
        email_owners[email_val] = owner_tag
        valid_updates.append({
            "row": row_idx,
            "type": target_kind,
            "identifier": ident,
            "name": target_obj.name,
            "old_email": target_obj.email,
            "new_email": email_val,
        })

        if not dry_run:
            old_em_low = (target_obj.email or "").lower()
            linked_u = user_by_email.get(old_em_low)
            if target_obj.user_id:
                linked_u = next((u for u in users if u.id == target_obj.user_id), linked_u)
            target_obj.email = email_val
            dept = depts.get(target_obj.department_id)
            if linked_u:
                linked_u.email = email_val
                linked_u.name = target_obj.name
            else:
                u_role = (UserRole.HOD if getattr(target_obj, "is_hod", False) else UserRole.FACULTY) if target_kind == "FACULTY" else UserRole.STUDENT
                new_u = User(
                    name=target_obj.name,
                    email=email_val,
                    role=u_role,
                    department=dept.name if dept else "Computer Science and Engineering",
                    department_id=target_obj.department_id,
                    usn_or_employee_id=ident,
                    is_verified=False,
                    is_active=bool(target_obj.is_active),
                )
                db.add(new_u)
                await db.flush()
                target_obj.user_id = new_u.id
                users.append(new_u)

    if not dry_run and valid_updates:
        db.add(AuditLog(
            log_code=f"LOG-{random.randint(1000, 9999)}",
            actor_user_id=admin_user.id,
            actor_email=admin_user.email,
            action="CSV Email Mapping Imported",
            details=f"Applied {len(valid_updates)} email mappings from '{file.filename}'",
            ip_address="127.0.0.1",
            status="Approved",
            time_label="Just now",
        ))
        await db.commit()

    return {
        "dry_run": dry_run,
        "filename": file.filename,
        "valid_count": len(valid_updates),
        "duplicate_count": len(duplicates),
        "unmatched_count": len(unmatched),
        "error_count": len(errors),
        "valid_updates": valid_updates,
        "duplicates": duplicates,
        "unmatched": unmatched,
        "errors": errors,
    }


@router.patch("/{user_id}", response_model=UserPublic, summary="Update user (Admin only)")
async def update_user(
    user_id: str,
    body: UserUpdate,
    admin_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if body.name is not None:
        user.name = body.name
    if body.department is not None:
        user.department = body.department
    if body.role is not None:
        user.role = body.role
    if body.is_active is not None:
        user.is_active = body.is_active

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=admin_user.id,
        actor_email=admin_user.email,
        action="User Updated",
        details=f"Updated account {user.email} (active={user.is_active}, role={user.role.value})",
        ip_address="127.0.0.1",
        status="Completed",
        time_label="Just now",
    ))

    await db.commit()
    await db.refresh(user)
    return _to_public(user)

