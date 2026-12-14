"""
SMARTDEPT Backend - Workflow Rules & Multi-Tier Approvals Router
Replaces localStorage/mock workflowEngineData with real PostgreSQL persistence.
"""
from datetime import datetime, timezone
import json
import random
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database import get_db
from dependencies import get_current_user, get_optional_user, require_roles
from models import (
    Activity,
    ActivityMilestone,
    ApprovalHistory,
    ApprovalRequest,
    AuditLog,
    Notification,
    User,
    UserRole,
    WorkflowRule,
)
from schemas import (
    ApprovalActionBody,
    WorkflowRuleCreate,
    WorkflowRulePublic,
    WorkflowRuleUpdate,
)
from services.conflict_engine import run_conflict_scan
from services.notification_service import dispatch_activity_event_notification

router = APIRouter(prefix="/workflow", tags=["Workflow & Approvals"])


def _rule_to_public(r: WorkflowRule) -> WorkflowRulePublic:
    try:
        apprs = json.loads(r.required_approvers) if r.required_approvers else []
    except Exception:
        apprs = []
    return WorkflowRulePublic(
        id=r.id,
        name=r.name,
        description=r.description,
        enabled=r.enabled,
        conditionType=r.condition_type,
        threshold=r.threshold,
        flagField=r.flag_field,
        activityType=r.activity_type,
        requiredApprovers=apprs,
        riskLevel=r.risk_level,
        priority=r.priority,
    )


def _request_to_dict(req: ApprovalRequest) -> dict:
    try:
        docs = json.loads(req.documents_json) if req.documents_json else []
    except Exception:
        docs = []
    timeline = [
        {
            "id": str(h.id),
            "step": h.step_order,
            "role": h.role,
            "approverName": h.approver_name,
            "title": h.approver_title or h.role,
            "status": h.status,
            "actionTaken": h.action_taken,
            "timestamp": h.timestamp_label or "Queued",
            "comments": h.comments or "",
        }
        for h in sorted(req.history, key=lambda x: x.step_order)
    ]
    return {
        "id": req.id,
        "activityId": req.activity_id,
        "title": req.title,
        "category": req.category,
        "requester": {
            "name": req.requester_name,
            "role": req.requester_role or "Faculty Coordinator",
            "department": req.requester_department or "Computer Science & Engineering",
            "email": req.requester_email or "",
            "avatar": (req.requester_name or "U").split()[0],
        },
        "budget": req.budget,
        "fundingSource": req.funding_source or "Department Fund",
        "dates": req.dates or "",
        "venue": req.venue or "",
        "hasExternalSpeaker": req.has_external_speaker,
        "isExternalVenue": req.is_external_venue,
        "externalSpeakerName": req.external_speaker_name,
        "description": req.description or "",
        "priority": req.priority,
        "type": req.request_type,
        "documents": docs,
        "status": req.status,
        "currentStepIndex": req.current_step_index,
        "timeline": timeline,
    }


@router.get("/rules", response_model=List[WorkflowRulePublic], summary="List workflow rules from PostgreSQL")
async def list_rules(db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (await db.execute(select(WorkflowRule).order_by(WorkflowRule.priority))).scalars().all()
    return [_rule_to_public(r) for r in rows]


@router.post("/rules", response_model=WorkflowRulePublic, status_code=201, summary="Create workflow rule in PostgreSQL")
async def create_rule(
    body: WorkflowRuleCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.HOD))],
):
    existing_count = len((await db.execute(select(WorkflowRule))).scalars().all())
    rule_id = f"RULE-{random.randint(100, 999)}"
    while (await db.execute(select(WorkflowRule).where(WorkflowRule.id == rule_id))).scalar_one_or_none():
        rule_id = f"RULE-{random.randint(100, 999)}"

    rule = WorkflowRule(
        id=rule_id,
        name=body.name,
        description=body.description,
        enabled=True,
        condition_type=body.conditionType,
        threshold=body.threshold,
        flag_field=body.flagField,
        activity_type=body.activityType,
        required_approvers=json.dumps(body.requiredApprovers),
        risk_level=body.riskLevel,
        priority=existing_count + 1,
    )
    db.add(rule)
    db.add(Notification(
        title="Workflow Rule Added",
        message=f'New rule "{rule.name}" activated by {current_user.name}.',
        notif_type="info",
        time_label="Just now",
    ))
    await db.commit()
    await db.refresh(rule)
    return _rule_to_public(rule)


@router.patch("/rules/{rule_id}", response_model=WorkflowRulePublic, summary="Toggle or update workflow rule in PostgreSQL")
async def update_rule(
    rule_id: str,
    body: WorkflowRuleUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.HOD))],
):
    rule = (await db.execute(select(WorkflowRule).where(WorkflowRule.id == rule_id))).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Workflow rule not found.")
    if body.enabled is not None:
        rule.enabled = body.enabled
    if body.name is not None:
        rule.name = body.name
    if body.description is not None:
        rule.description = body.description
    if body.riskLevel is not None:
        rule.risk_level = body.riskLevel
    await db.commit()
    await db.refresh(rule)
    return _rule_to_public(rule)


@router.delete("/rules/{rule_id}", status_code=204, summary="Delete workflow rule from PostgreSQL")
async def delete_rule(
    rule_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.HOD))],
):
    rule = (await db.execute(select(WorkflowRule).where(WorkflowRule.id == rule_id))).scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Workflow rule not found.")
    await db.delete(rule)
    await db.commit()


@router.post("/rules/reset", response_model=List[WorkflowRulePublic], summary="Reset default workflow rules in PostgreSQL")
async def reset_rules(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.HOD))],
):
    from seed_all import WORKFLOW_RULES_SEED

    await db.execute(delete(WorkflowRule))
    await db.flush()
    for r in WORKFLOW_RULES_SEED:
        db.add(WorkflowRule(**r))
    await db.commit()
    rows = (await db.execute(select(WorkflowRule).order_by(WorkflowRule.priority))).scalars().all()
    return [_rule_to_public(r) for r in rows]


@router.get("/requests", summary="List all approval requests and history from PostgreSQL")
async def list_approval_requests(db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (
        await db.execute(
            select(ApprovalRequest)
            .options(selectinload(ApprovalRequest.history))
            .order_by(ApprovalRequest.created_at.desc())
        )
    ).scalars().all()
    return [_request_to_dict(r) for r in rows]


@router.post("/requests/{request_id}/action", summary="Approve, reject, or request changes on an approval request in PostgreSQL")
async def perform_approval_action(
    request_id: str,
    body: ApprovalActionBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN))],
):
    req = (
        await db.execute(
            select(ApprovalRequest)
            .where(ApprovalRequest.id == request_id)
            .options(selectinload(ApprovalRequest.history))
        )
    ).scalar_one_or_none()

    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found.")

    steps = sorted(req.history, key=lambda s: s.step_order)
    idx = req.current_step_index
    if idx < 0 or idx >= len(steps):
        # Find first Pending step as fallback
        idx = next((i for i, s in enumerate(steps) if s.status == "Pending"), max(0, len(steps) - 1))

    now_label = datetime.now().strftime("%b %d, %Y - %I:%M %p")
    approver_label = f"{current_user.name} ({current_user.role.value})"
    current_step = steps[idx] if steps else None

    if body.action == "approve":
        if current_step:
            current_step.status = "Approved"
            current_step.action_taken = "APPROVED"
            current_step.approver_user_id = current_user.id
            current_step.approver_name = approver_label
            current_step.timestamp_label = now_label
            current_step.comments = body.comments or "Approved without additional reservations."
            current_step.acted_at = datetime.now(timezone.utc)

        next_idx = idx + 1
        is_fully_approved = next_idx >= len(steps)
        req.current_step_index = next_idx

        if not is_fully_approved:
            steps[next_idx].status = "Pending"
            steps[next_idx].timestamp_label = "Awaiting Action"
            req.status = "Pending"
            notif_title = "Approval Stage Cleared"
            notif_msg = f'"{req.title}" approved by {approver_label} and routed to {steps[next_idx].role}.'
            notif_type = "info"
        else:
            req.status = "Approved"
            notif_title = "Activity Fully Approved!"
            notif_msg = f'"{req.title}" received all clearances and is now Approved.'
            notif_type = "success"

        if req.activity_id:
            act = (await db.execute(select(Activity).where(Activity.id == req.activity_id))).scalar_one_or_none()
            if act:
                act.status = "Approved" if is_fully_approved else "Pending Approval"
                act.lifecycle_stage = "approved" if is_fully_approved else "under_review"
                db.add(ActivityMilestone(
                    activity_id=act.id,
                    title=f"{current_step.role if current_step else 'Approver'} Clearance Approved",
                    date_label=datetime.now().strftime("%b %d, %Y"),
                    time_label=datetime.now().strftime("%I:%M %p"),
                    recorded_by=approver_label,
                    order_index=99,
                ))

    elif body.action == "reject":
        if current_step:
            current_step.status = "Rejected"
            current_step.action_taken = "REJECTED"
            current_step.approver_user_id = current_user.id
            current_step.approver_name = approver_label
            current_step.timestamp_label = now_label
            current_step.comments = body.comments or "Request rejected."
            current_step.acted_at = datetime.now(timezone.utc)
        req.status = "Rejected"
        notif_title = "Activity Request Rejected"
        notif_msg = f'"{req.title}" was declined by {approver_label}.'
        notif_type = "danger"

        if req.activity_id:
            act = (await db.execute(select(Activity).where(Activity.id == req.activity_id))).scalar_one_or_none()
            if act:
                act.status = "Rejected"

    else:  # changes
        if current_step:
            current_step.status = "Changes Requested"
            current_step.action_taken = "CHANGES_REQUESTED"
            current_step.approver_user_id = current_user.id
            current_step.approver_name = approver_label
            current_step.timestamp_label = now_label
            current_step.comments = body.comments or "Modifications requested by approver."
            current_step.acted_at = datetime.now(timezone.utc)
        req.status = "Changes Requested"
        notif_title = "Modifications Requested"
        notif_msg = f'{approver_label} requested revisions on "{req.title}".'
        notif_type = "warning"

        if req.activity_id:
            act = (await db.execute(select(Activity).where(Activity.id == req.activity_id))).scalar_one_or_none()
            if act:
                act.status = "Under Revision"

    db.add(Notification(
        title=notif_title,
        message=notif_msg,
        notif_type=notif_type,
        time_label="Just now",
    ))

    db.add(AuditLog(
        log_code=f"LOG-{random.randint(1000, 9999)}",
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action=f"Approval {body.action.title()}",
        details=f"{body.action.upper()} on {req.id} ({req.title})",
        ip_address="127.0.0.1",
        status="Approved" if body.action == "approve" else "Completed",
        time_label="Just now",
    ))

    if req.activity_id:
        act_obj = (await db.execute(select(Activity).where(Activity.id == req.activity_id))).scalar_one_or_none()
        if act_obj:
            await dispatch_activity_event_notification(
                db=db,
                activity=act_obj,
                title=notif_title,
                message=notif_msg,
                severity="HIGH" if body.action == "reject" else ("MEDIUM" if body.action == "changes" else "INFO"),
                category="APPROVAL",
                include_students=False,
            )

    await db.flush()
    await run_conflict_scan(db, source="Save Trigger")
    await db.commit()
    refreshed = (
        await db.execute(
            select(ApprovalRequest)
            .where(ApprovalRequest.id == request_id)
            .options(selectinload(ApprovalRequest.history))
        )
    ).scalar_one()
    return _request_to_dict(refreshed)
