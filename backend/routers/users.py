"""
SMARTDEPT Backend - Users Router (Admin-only user management)
Synchronizes core User accounts with Student, Faculty, Administrator, and AuditLog tables.
"""
import random
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from dependencies import require_roles
from models import Administrator, AuditLog, Department, Faculty, Student, User, UserRole
from schemas import UserCreate, UserPublic, UserUpdate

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
