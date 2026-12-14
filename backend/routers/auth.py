"""
SMARTDEPT Backend - Authentication Router
Full OTP flow with security requirements:
- Hashed OTP storage (bcrypt)
- OTP expiry
- Max attempt limiting
- Resend cooldown
- OTP invalidation after use
- Role fetched from DB only
"""
from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db
from dependencies import get_current_user
from email_service import send_otp_email
from models import Department, Faculty, OTPRecord, Student, User, UserRole
from schemas import (
    RequestOTPRequest, RequestOTPResponse,
    TokenResponse, UserPublic, VerifyOTPRequest,
)
from security import (
    create_access_token,
    generate_otp,
    hash_otp,
    verify_otp_hash,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def _validate_email_domain(email: str) -> None:
    """Raise 400 if email domain is not in the allowed list."""
    domain = email.split("@")[-1].lower()
    if domain not in settings.allowed_domains_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email domain '{domain}' is not authorized for SmartDept. "
                   f"Please use your registered institutional or college email.",
            headers={"X-Error-Code": "DOMAIN_NOT_ALLOWED"},
        )


async def _resolve_registered_login_account(db: AsyncSession, email: str) -> User:
    """
    Resolve an email to a trusted PostgreSQL User account bound to a verified
    Student, Faculty, HOD, or Admin record.
    - Never permits role selection from frontend.
    - Never creates accounts for arbitrary unmapped emails.
    """
    user = (await db.execute(select(User).where(func.lower(User.email) == email))).scalar_one_or_none()
    fac = (await db.execute(select(Faculty).where(func.lower(Faculty.email) == email))).scalar_one_or_none()
    stu = (await db.execute(select(Student).where(func.lower(Student.email) == email))).scalar_one_or_none()

    if user is None:
        # Check domain only when email is not mapped in DB; mapped institutional emails work too
        if fac is None and stu is None:
            _validate_email_domain(email)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No registered SmartDept account found for this email. "
                       "Contact your department administrator to map your email.",
                headers={"X-Error-Code": "USER_NOT_FOUND"},
            )

        if fac is not None:
            if not fac.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Your faculty account has been deactivated. Contact admin.",
                )
            dept = (await db.execute(select(Department).where(Department.id == fac.department_id))).scalar_one_or_none()
            user = User(
                name=fac.name,
                email=email,
                role=UserRole.HOD if fac.is_hod else UserRole.FACULTY,
                department=dept.name if dept else "Computer Science and Engineering",
                department_id=fac.department_id,
                usn_or_employee_id=fac.employee_id,
                is_verified=False,
                is_active=True,
            )
            db.add(user)
            await db.flush()
            fac.user_id = user.id
            await db.flush()
            return user

        # stu is not None
        if not stu.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your student account has been deactivated. Contact admin.",
            )
        dept = (await db.execute(select(Department).where(Department.id == stu.department_id))).scalar_one_or_none()
        user = User(
            name=stu.name,
            email=email,
            role=UserRole.STUDENT,
            department=dept.name if dept else "Computer Science and Engineering",
            department_id=stu.department_id,
            usn_or_employee_id=stu.usn,
            is_verified=False,
            is_active=True,
        )
        db.add(user)
        await db.flush()
        stu.user_id = user.id
        await db.flush()
        return user

    # User already exists -> enforce active status and synchronize authoritative profile link
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact admin.",
        )

    if fac is not None:
        if not fac.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your faculty account has been deactivated. Contact admin.",
            )
        user.name = fac.name
        user.usn_or_employee_id = fac.employee_id
        user.department_id = fac.department_id
        user.role = UserRole.HOD if fac.is_hod else UserRole.FACULTY
        if fac.user_id != user.id:
            fac.user_id = user.id
        await db.flush()
    elif stu is not None:
        if not stu.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your student account has been deactivated. Contact admin.",
            )
        user.name = stu.name
        user.usn_or_employee_id = stu.usn
        user.department_id = stu.department_id
        if stu.user_id != user.id:
            stu.user_id = user.id
        await db.flush()

    return user


async def _build_user_public(db: AsyncSession, user: User) -> UserPublic:
    fac = (
        await db.execute(
            select(Faculty).where((Faculty.user_id == user.id) | (func.lower(Faculty.email) == user.email.lower()))
        )
    ).scalar_one_or_none()
    stu = (
        await db.execute(
            select(Student).where((Student.user_id == user.id) | (func.lower(Student.email) == user.email.lower()))
        )
    ).scalar_one_or_none()
    return UserPublic(
        id=str(user.id),
        name=fac.name if fac else (stu.name if stu else user.name),
        email=user.email,
        role=user.role,
        department=user.department,
        department_id=user.department_id,
        usn_or_employee_id=fac.employee_id if fac else (stu.usn if stu else user.usn_or_employee_id),
        is_verified=user.is_verified,
        is_active=user.is_active,
        designation=fac.designation if fac else ("Administrator" if user.role == UserRole.ADMIN else None),
        academic_year=stu.academic_year if stu else None,
        semester=stu.semester if stu else None,
        faculty_id=fac.employee_id if fac else None,
        student_id=str(stu.id) if stu else None,
        last_login=user.last_login,
    )


# ── POST /auth/request-otp ──────────────────────────────────

@router.post(
    "/request-otp",
    response_model=RequestOTPResponse,
    summary="Request a one-time passcode for login",
)
async def request_otp(
    body: RequestOTPRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    email = body.email.lower().strip()

    # 1 & 2. Resolve & verify registered Student / Faculty / HOD / Admin record in PostgreSQL
    user = await _resolve_registered_login_account(db, email)

    # 3. Check resend cooldown (prevent OTP spam)
    existing_result = await db.execute(
        select(OTPRecord)
        .where(OTPRecord.email == email, OTPRecord.is_used == False)
        .order_by(OTPRecord.created_at.desc())
    )
    existing_otp = existing_result.scalar_one_or_none()

    cooldown_remaining = 0
    if existing_otp:
        elapsed = (datetime.now(timezone.utc) - existing_otp.last_sent_at.replace(tzinfo=timezone.utc)).total_seconds()
        if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
            cooldown_remaining = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {cooldown_remaining} seconds before requesting a new OTP.",
                headers={"X-Cooldown-Remaining": str(cooldown_remaining)},
            )

        # Delete old unused OTPs for this email before issuing new one
        await db.execute(
            delete(OTPRecord).where(OTPRecord.email == email)
        )

    # 4. Generate secure OTP — NEVER stored in plaintext, NEVER returned in response
    raw_otp = generate_otp(settings.OTP_LENGTH)
    otp_hash = hash_otp(raw_otp)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    # 5. Store hashed OTP
    otp_record = OTPRecord(
        email=email,
        otp_hash=otp_hash,
        expires_at=expires_at,
        attempts=0,
        is_used=False,
    )
    db.add(otp_record)
    await db.flush()

    # 6. Send OTP via email
    await send_otp_email(
        recipient_email=email,
        otp=raw_otp,        # raw OTP sent only over email, never in API response
        user_name=user.name,
    )

    # 7. After email is sent, discard raw_otp from memory
    del raw_otp

    return RequestOTPResponse(
        message=f"A 6-digit OTP has been sent to {email}. "
                f"It expires in {settings.OTP_EXPIRE_MINUTES} minutes.",
        cooldown_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
    )


# ── POST /auth/verify-otp ──────────────────────────────────

@router.post(
    "/verify-otp",
    response_model=TokenResponse,
    summary="Verify OTP and receive JWT access token",
)
async def verify_otp(
    body: VerifyOTPRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    email = body.email.lower().strip()

    # 1. Fetch the latest valid (unused) OTP record
    result = await db.execute(
        select(OTPRecord)
        .where(OTPRecord.email == email, OTPRecord.is_used == False)
        .order_by(OTPRecord.created_at.desc())
    )
    otp_record = result.scalar_one_or_none()

    # Generic error to avoid user enumeration
    _invalid_exc = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired OTP. Please request a new one.",
        headers={"X-Error-Code": "OTP_INVALID"},
    )

    if otp_record is None:
        raise _invalid_exc

    # 2. Check expiry
    if datetime.now(timezone.utc) > otp_record.expires_at.replace(tzinfo=timezone.utc):
        await db.execute(delete(OTPRecord).where(OTPRecord.email == email))
        raise _invalid_exc

    # 3. Enforce max verification attempts
    if otp_record.attempts >= settings.OTP_MAX_ATTEMPTS:
        await db.execute(delete(OTPRecord).where(OTPRecord.email == email))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Please request a new OTP.",
            headers={"X-Error-Code": "OTP_MAX_ATTEMPTS"},
        )

    # 4. Verify OTP against stored hash
    if not verify_otp_hash(body.otp, otp_record.otp_hash):
        # Increment attempt counter
        otp_record.attempts += 1
        remaining = settings.OTP_MAX_ATTEMPTS - otp_record.attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incorrect OTP. {remaining} attempt(s) remaining.",
            headers={"X-Error-Code": "OTP_WRONG"},
        )

    # 5. OTP is valid → invalidate it immediately (one-time use)
    otp_record.is_used = True
    await db.flush()

    # 6. Fetch & synchronize user from PostgreSQL — role comes ONLY from DB
    user = await _resolve_registered_login_account(db, email)

    # 7. Mark user as verified on first login
    if not user.is_verified:
        user.is_verified = True

    # 8. Update last login timestamp
    user.last_login = datetime.now(timezone.utc)
    await db.flush()

    user_public = await _build_user_public(db, user)

    # 9. Issue JWT — role comes from DB user object, NOT from request
    token = create_access_token(
        subject=str(user.id),
        role=user.role.value,
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_public,
    )


# ── GET /auth/me ────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserPublic,
    summary="Get current authenticated user (validates token + fetches from DB)",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Returns the authenticated user's profile.
    Role is always from the database — validated on every request.
    """
    return await _build_user_public(db, current_user)


# ── POST /auth/logout ───────────────────────────────────────

@router.post("/logout", summary="Logout (client-side token discard)")
async def logout(
    current_user: Annotated[User, Depends(get_current_user)],
):
    """
    Server acknowledges logout. The client must delete the token.
    For stateless JWT, the token is effectively invalidated client-side.
    """
    return {"message": "Logged out successfully. Please clear your local token."}
