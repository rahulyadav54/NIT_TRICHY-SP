"""
API routes for value-based procurement workflow (NIT Trichy).

Endpoints:
- Value category configuration (admin)
- Committee definition configuration (admin)
- Committee nomination & confirmation
- Committee actions (approve/reject/send_back)
- TSC management
- Estate Maintenance committee
- Budget fund tracking
- Govt Student Welfare Grant
"""
from __future__ import annotations

from typing import Optional, List, Dict, Any
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.value_workflow import (
    ProcurementValueCategory,
    CommitteeDefinition,
    CommitteeNomination,
    CommitteeAction,
    WorkflowVersion,
    EstateMaintenanceCommittee,
    BudgetFundTransaction,
    GovernmentStudentWelfareGrant,
)
from app.models.purchase_request import PurchaseRequest, RequestStatus
from app.models.budget import BudgetMaster, ProcurementManager, SourceOfFund
from app.services.value_workflow_service import ValueWorkflowService

AdminDep = Depends(require_roles("admin"))

router = APIRouter(prefix="/api/value-workflow", tags=["value-workflow"])


# ─────────────────────────────────────────────────────────────────────────────
# VALUE CATEGORY CONFIGURATION (Admin)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/value-categories")
async def list_value_categories(
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    result = await db.execute(
        select(ProcurementValueCategory)
        .options(selectinload(ProcurementValueCategory.procurement))
        .order_by(ProcurementValueCategory.category_code, ProcurementValueCategory.procurement_id)
    )
    cats = result.scalars().all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "category_code": c.category_code,
            "description": c.description,
            "procurement_id": c.procurement_id,
            "procurement_name": c.procurement.name if c.procurement else None,
            "min_amount": c.min_amount,
            "max_amount": c.max_amount,
            "is_gem": c.is_gem,
            "is_active": c.is_active,
            "is_institution_wide": c.is_institution_wide,
        }
        for c in cats
    ]


@router.post("/value-categories")
async def create_value_category(
    body: dict,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    proc_id = body.get("procurement_id")
    c = ProcurementValueCategory(
        name=body["name"],
        category_code=body["category_code"],
        description=body.get("description"),
        procurement_id=proc_id,
        min_amount=float(body["min_amount"]),
        max_amount=float(body["max_amount"]),
        is_gem=body.get("is_gem", False),
        is_active=body.get("is_active", True),
        is_institution_wide=body.get("is_institution_wide", True),
    )
    db.add(c)
    await db.commit()
    return {"message": "Value category created", "id": c.id}


@router.put("/value-categories/{cat_id}")
async def update_value_category(
    cat_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    result = await db.execute(
        select(ProcurementValueCategory).where(ProcurementValueCategory.id == cat_id)
    )
    c = result.scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Value category not found")

    for field in ["name", "category_code", "description", "min_amount", "max_amount",
                  "is_gem", "is_active", "is_institution_wide"]:
        if field in body:
            setattr(c, field, body[field])
    if "procurement_id" in body:
        c.procurement_id = body["procurement_id"]

    await db.commit()
    return {"message": "Value category updated"}


@router.delete("/value-categories/{cat_id}")
async def delete_value_category(
    cat_id: int,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    result = await db.execute(
        select(ProcurementValueCategory).where(ProcurementValueCategory.id == cat_id)
    )
    c = result.scalar_one_or_none()
    if c:
        await db.delete(c)
        await db.commit()
    return {"message": "Value category deleted"}


# ─────────────────────────────────────────────────────────────────────────────
# COMMITTEE DEFINITION CONFIGURATION (Admin)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/committee-definitions")
async def list_committee_definitions(
    value_category_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    stmt = select(CommitteeDefinition).order_by(
        CommitteeDefinition.value_category_id,
        CommitteeDefinition.serial_number,
    )
    if value_category_id is not None:
        stmt = stmt.where(CommitteeDefinition.value_category_id == value_category_id)
    result = await db.execute(stmt)
    defs = result.scalars().all()
    return [
        {
            "id": d.id,
            "value_category_id": d.value_category_id,
            "serial_number": d.serial_number,
            "role_label": d.role_label,
            "group_key": d.group_key,
            "is_mandatory": d.is_mandatory,
            "is_tsc_member": d.is_tsc_member,
            "is_rc_only": d.is_rc_only,
            "is_rc_excluded": d.is_rc_excluded,
            "display_order": d.display_order,
            "is_active": d.is_active,
        }
        for d in defs
    ]


@router.post("/committee-definitions")
async def create_committee_definition(
    body: dict,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    d = CommitteeDefinition(
        value_category_id=body["value_category_id"],
        serial_number=body["serial_number"],
        role_label=body["role_label"],
        group_key=body["group_key"],
        is_mandatory=body.get("is_mandatory", True),
        is_tsc_member=body.get("is_tsc_member", False),
        is_rc_only=body.get("is_rc_only", False),
        is_rc_excluded=body.get("is_rc_excluded", False),
        display_order=body.get("display_order", 0),
        is_active=body.get("is_active", True),
    )
    db.add(d)
    await db.commit()
    return {"message": "Committee definition created", "id": d.id}


@router.put("/committee-definitions/{def_id}")
async def update_committee_definition(
    def_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    result = await db.execute(
        select(CommitteeDefinition).where(CommitteeDefinition.id == def_id)
    )
    d = result.scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=404, detail="Committee definition not found")

    for field in ["serial_number", "role_label", "group_key", "is_mandatory",
                  "is_tsc_member", "is_rc_only", "is_rc_excluded",
                  "display_order", "is_active"]:
        if field in body:
            setattr(d, field, body[field])

    await db.commit()
    return {"message": "Committee definition updated"}


@router.delete("/committee-definitions/{def_id}")
async def delete_committee_definition(
    def_id: int,
    db: AsyncSession = Depends(get_db),
    _=AdminDep,
):
    result = await db.execute(
        select(CommitteeDefinition).where(CommitteeDefinition.id == def_id)
    )
    d = result.scalar_one_or_none()
    if d:
        await db.delete(d)
        await db.commit()
    return {"message": "Committee definition deleted"}


# ─────────────────────────────────────────────────────────────────────────────
# COMMITTEE NOMINATION (for PRs)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/prs/{pr_id}/committee/nominate")
async def nominate_committee_members(
    pr_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Nominate committee members for a PR (HOD or PI action)."""
    result = await db.execute(select(PurchaseRequest).where(PurchaseRequest.id == pr_id))
    pr = result.scalar_one_or_none()
    if not pr:
        raise HTTPException(status_code=404, detail="Purchase Request not found")

    service = ValueWorkflowService(db)
    nominations = await service.create_committee_nominations(
        purchase_request=pr,
        nominated_by_id=current_user.id,
    )
    return {
        "message": "Committee nominations created",
        "nominations": [
            {
                "id": n.id,
                "serial_number": n.definition.serial_number,
                "role_label": n.definition.role_label,
                "group_key": n.definition.group_key,
                "is_tsc_member": n.definition.is_tsc_member,
                "is_confirmed": n.is_confirmed,
            }
            for n in nominations
        ],
    }


@router.post("/committee-nominations/{nomination_id}/nominate")
async def nominate_specific_member(
    nomination_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Assign a specific user to a committee nomination."""
    service = ValueWorkflowService(db)
    nomination = await service.nominate_committee_member(
        nomination_id=nomination_id,
        user_id=body["user_id"],
        nominated_by_id=current_user.id,
    )
    return {
        "message": "Member nominated",
        "nomination_id": nomination.id,
        "user_id": nomination.user_id,
    }


@router.post("/committee-nominations/{nomination_id}/confirm")
async def confirm_committee_member(
    nomination_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Competent Authority confirms a committee member."""
    service = ValueWorkflowService(db)
    nomination = await service.confirm_committee_member(
        nomination_id=nomination_id,
        confirmed_by_id=current_user.id,
    )
    return {"message": "Committee member confirmed", "nomination_id": nomination.id}


@router.post("/committee-nominations/{nomination_id}/replace")
async def replace_committee_member(
    nomination_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Replace a committee member."""
    service = ValueWorkflowService(db)
    new_nom = await service.replace_committee_member(
        nomination_id=nomination_id,
        new_user_id=body["new_user_id"],
        replaced_by_id=current_user.id,
        reason=body.get("reason"),
    )
    return {
        "message": "Committee member replaced",
        "new_nomination_id": new_nom.id,
    }


# ─────────────────────────────────────────────────────────────────────────────
# COMMITTEE ACTIONS (Approve / Reject / Send Back)
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/prs/{pr_id}/committee/action")
async def record_committee_action(
    pr_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record a committee member's approval/rejection/send-back action."""
    service = ValueWorkflowService(db)
    action = await service.record_committee_action(
        purchase_request_id=pr_id,
        user_id=current_user.id,
        action=body["action"],  # approved, rejected, sent_back
        phase=body.get("phase", "TE"),
        step_order=body.get("step_order"),
        remarks=body.get("remarks"),
        nomination_id=body.get("nomination_id"),
    )
    return {
        "message": f"Action recorded: {action.action}",
        "action_id": action.id,
        "acted_at": action.acted_at.isoformat(),
    }


@router.get("/prs/{pr_id}/committee/status")
async def get_committee_status(
    pr_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get committee status for a PR."""
    service = ValueWorkflowService(db)
    status = await service.get_committee_status(pr_id)
    pending = await service.get_pending_committee_members(pr_id)
    status["pending_members"] = pending
    return status


@router.get("/prs/{pr_id}/committee/pending")
async def get_pending_committee_members(
    pr_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get pending committee members for a PR."""
    service = ValueWorkflowService(db)
    pending = await service.get_pending_committee_members(pr_id)
    return {"pending_members": pending}


@router.get("/prs/{pr_id}/committee/details")
async def get_committee_details(
    pr_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get full committee nominations and actions for a PR."""
    service = ValueWorkflowService(db)
    nominations = await service.get_committee_nominations_with_details(pr_id)
    actions = await service.get_committee_actions(pr_id)
    return {
        "nominations": nominations,
        "actions": actions,
    }


# ─────────────────────────────────────────────────────────────────────────────
# TSC (Technical Sub-Committee) MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/prs/{pr_id}/tsc/members")
async def get_tsc_members(
    pr_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get TSC members for a PR."""
    service = ValueWorkflowService(db)
    members = await service.get_tsc_members(pr_id)
    return {
        "tsc_members": [
            {
                "nomination_id": m.id,
                "serial_number": m.definition.serial_number,
                "role_label": m.definition.role_label,
                "user_id": m.user_id,
                "user_name": m.user.name if m.user else None,
                "user_email": m.user.email if m.user else None,
                "is_confirmed": m.is_confirmed,
            }
            for m in members
        ]
    }


@router.post("/prs/{pr_id}/tsc/freeze")
async def freeze_tsc_specifications(
    pr_id: int,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """PI freezes TSC specifications."""
    service = ValueWorkflowService(db)
    pr = await service.freeze_tsc_specifications(
        purchase_request_id=pr_id,
        user_id=current_user.id,
        remarks=body.get("remarks"),
    )
    return {
        "message": "TSC specifications frozen",
        "tsc_frozen_at": pr.tsc_frozen_at.isoformat() if pr.tsc_frozen_at else None,
    }


@router.get("/prs/{pr_id}/tsc/evaluation-complete")
async def check_tsc_evaluation_complete(
    pr_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Check if TSC evaluation is complete."""
    service = ValueWorkflowService(db)
    complete = await service.complete_tsc_evaluation(pr_id)
    return {"tsc_evaluation_complete": complete}


# ─────────────────────────────────────────────────────────────────────────────
# ESTATE MAINTENANCE COMMITTEE
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/estate-maintenance/committees")
async def create_estate_maintenance_committee(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Estate Maintenance Department proposes a committee."""
    service = ValueWorkflowService(db)
    emc = await service.create_estate_maintenance_committee(
        name=body["name"],
        proposed_by_id=current_user.id,
        member_ids=body["member_ids"],
        purchase_request_id=body.get("purchase_request_id"),
    )
    return {
        "message": "Estate Maintenance committee proposed",
        "committee_id": emc.id,
        "is_approved": emc.is_approved,
    }


@router.post("/estate-maintenance/committees/{committee_id}/approve")
async def approve_estate_maintenance_committee(
    committee_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Competent Authority approves an Estate Maintenance committee."""
    service = ValueWorkflowService(db)
    emc = await service.approve_estate_maintenance_committee(
        committee_id=committee_id,
        approved_by_id=current_user.id,
    )
    return {
        "message": "Estate Maintenance committee approved",
        "committee_id": emc.id,
        "approved_at": emc.approved_at.isoformat() if emc.approved_at else None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# BUDGET FUND TRACKING
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/fund-transactions/{budget_file_id}")
async def get_fund_transactions(
    budget_file_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get fund transaction history for a budget file."""
    result = await db.execute(
        select(BudgetFundTransaction)
        .where(BudgetFundTransaction.budget_file_id == budget_file_id)
        .order_by(BudgetFundTransaction.created_at.desc())
    )
    txns = result.scalars().all()
    return [
        {
            "id": t.id,
            "transaction_type": t.transaction_type,
            "amount": t.amount,
            "reference_type": t.reference_type,
            "reference_id": t.reference_id,
            "remarks": t.remarks,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in txns
    ]


@router.post("/budget/lock")
async def lock_budget(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lock budget amount on PR submission."""
    service = ValueWorkflowService(db)
    success = await service.lock_budget_amount(
        budget_file_id=body["budget_file_id"],
        amount=float(body["amount"]),
        purchase_request_id=body["purchase_request_id"],
        created_by_id=current_user.id,
    )
    if not success:
        raise HTTPException(status_code=400, detail="Insufficient budget available")
    return {"message": "Budget locked"}


@router.post("/budget/deduct")
async def deduct_budget(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deduct budget amount at PO issuance."""
    service = ValueWorkflowService(db)
    success = await service.deduct_budget_amount(
        budget_file_id=body["budget_file_id"],
        amount=float(body["amount"]),
        purchase_order_id=body["purchase_order_id"],
        created_by_id=current_user.id,
    )
    if not success:
        raise HTTPException(status_code=400, detail="Insufficient committed budget")
    return {"message": "Budget deducted"}


# ─────────────────────────────────────────────────────────────────────────────
# GOVERNMENT STUDENT WELFARE GRANT
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/grants/student-welfare")
async def get_student_welfare_grant(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get Government Student Welfare Grant status."""
    service = ValueWorkflowService(db)
    grant = await service.get_grant_status()
    if not grant:
        raise HTTPException(status_code=404, detail="Grant not found")
    return {
        "id": grant.id,
        "grant_name": grant.grant_name,
        "total_amount": grant.total_amount,
        "allocated_amount": grant.allocated_amount,
        "committed_amount": grant.committed_amount,
        "utilized_amount": grant.utilized_amount,
        "available_amount": grant.available_amount,
        "is_active": grant.is_active,
        "financial_year_id": grant.financial_year_id,
    }
