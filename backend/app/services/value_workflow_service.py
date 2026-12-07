"""
Value-based procurement workflow service for IRIS.

Implements NIT Trichy official value-based procurement committee workflow:
- Dynamic value category selection based on amount + procurement method
- Committee nomination based on category definitions
- Technical Sub-Committee (TSC) management
- Estate Maintenance special workflow
- Government Student Welfare Grant fund tracking
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from uuid import uuid4

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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
from app.models.purchase_request import PurchaseRequest, PurchaseRequestItem, RequestStatus
from app.models.user import User, RoleManager
from app.models.budget import BudgetMaster, SourceOfFund, ProcurementManager
from app.core.security import get_password_hash


class ValueWorkflowService:
    """Service for value-based procurement workflow management."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ── 1. Value Category Selection ──
    async def determine_value_category(
        self,
        amount: float,
        procurement_id: Optional[int] = None,
        is_gem: bool = False,
        source_of_fund_id: Optional[int] = None,
        purchase_type: Optional[str] = None,
        department_id: Optional[int] = None,
    ) -> Optional[ProcurementValueCategory]:
        """
        Dynamically determine the value category for a Purchase Request.

        Selection logic:
        - Match amount against value category thresholds (min_amount <= amount <= max_amount)
        - Match procurement method (if specified)
        - Match GeM/Non-GeM flag
        - Prefer source-of-fund-specific rules if configured, else institution-wide
        """
        stmt = select(ProcurementValueCategory).where(
            ProcurementValueCategory.is_active == True,
            ProcurementValueCategory.min_amount <= amount,
            ProcurementValueCategory.max_amount >= amount,
        )

        if procurement_id is not None:
            stmt = stmt.where(
                or_(
                    ProcurementValueCategory.procurement_id == procurement_id,
                    ProcurementValueCategory.procurement_id.is_(None),
                )
            )

        if is_gem is not None:
            stmt = stmt.where(ProcurementValueCategory.is_gem == is_gem)

        # Prefer source-of-fund-specific rules, then institution-wide
        stmt = stmt.order_by(
            ProcurementValueCategory.is_institution_wide.asc(),  # SOF-specific first
            ProcurementValueCategory.min_amount.desc(),  # Most specific threshold first
        )

        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_value_category_by_code(self, category_code: str) -> Optional[ProcurementValueCategory]:
        result = await self.db.execute(
            select(ProcurementValueCategory).where(
                ProcurementValueCategory.category_code == category_code,
                ProcurementValueCategory.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    # ── 2. Committee Nomination ──
    async def get_committee_definitions(
        self, value_category_id: int
    ) -> List[CommitteeDefinition]:
        result = await self.db.execute(
            select(CommitteeDefinition).where(
                CommitteeDefinition.value_category_id == value_category_id,
                CommitteeDefinition.is_active == True,
            ).order_by(CommitteeDefinition.serial_number)
        )
        return result.scalars().all()

    async def create_committee_nominations(
        self,
        purchase_request: PurchaseRequest,
        nominated_by_id: Optional[int] = None,
    ) -> List[CommitteeNomination]:
        """
        Create committee nominations for a Purchase Request based on its value category.
        Does not auto-assign users - creates placeholder nominations that must be
        confirmed by the competent authority.
        """
        if not purchase_request.value_category_id:
            raise ValueError("Purchase Request has no value category assigned")

        definitions = await self.get_committee_definitions(purchase_request.value_category_id)
        if not definitions:
            return []

        nominations = []
        for definition in definitions:
            nomination = CommitteeNomination(
                purchase_request_id=purchase_request.id,
                definition_id=definition.id,
                user_id=None,  # Not auto-assigned; must be nominated
                nominated_by_id=nominated_by_id,
                nomination_date=datetime.now(timezone.utc),
                is_confirmed=False,
                is_replaced=False,
            )
            self.db.add(nomination)
            nominations.append(nomination)

        await self.db.flush()
        purchase_request.committee_selected_at = datetime.now(timezone.utc)
        await self.db.commit()
        return nominations

    async def nominate_committee_member(
        self,
        nomination_id: int,
        user_id: int,
        nominated_by_id: int,
    ) -> CommitteeNomination:
        """Assign a specific user to a committee nomination."""
        result = await self.db.execute(
            select(CommitteeNomination).where(CommitteeNomination.id == nomination_id)
        )
        nomination = result.scalar_one_or_none()
        if not nomination:
            raise ValueError("Committee nomination not found")

        nomination.user_id = user_id
        nomination.nominated_by_id = nominated_by_id
        nomination.nomination_date = datetime.now(timezone.utc)
        await self.db.commit()
        return nomination

    async def confirm_committee_member(
        self,
        nomination_id: int,
        confirmed_by_id: int,
    ) -> CommitteeNomination:
        """Competent authority confirms a committee member nomination."""
        result = await self.db.execute(
            select(CommitteeNomination).where(CommitteeNomination.id == nomination_id)
        )
        nomination = result.scalar_one_or_none()
        if not nomination:
            raise ValueError("Committee nomination not found")

        nomination.is_confirmed = True
        nomination.confirmed_at = datetime.now(timezone.utc)
        nomination.confirmed_by_id = confirmed_by_id
        await self.db.commit()
        return nomination

    async def replace_committee_member(
        self,
        nomination_id: int,
        new_user_id: int,
        replaced_by_id: int,
        reason: Optional[str] = None,
    ) -> CommitteeNomination:
        """Replace a committee member (with audit trail)."""
        result = await self.db.execute(
            select(CommitteeNomination).where(CommitteeNomination.id == nomination_id)
        )
        nomination = result.scalar_one_or_none()
        if not nomination:
            raise ValueError("Committee nomination not found")

        nomination.is_replaced = True
        nomination.replaced_by_id = replaced_by_id
        nomination.replacement_reason = reason

        # Create new nomination for the replacement
        new_nomination = CommitteeNomination(
            purchase_request_id=nomination.purchase_request_id,
            definition_id=nomination.definition_id,
            user_id=new_user_id,
            nominated_by_id=replaced_by_id,
            nomination_date=datetime.now(timezone.utc),
            is_confirmed=False,
            is_replaced=False,
        )
        self.db.add(new_nomination)
        await self.db.commit()
        return new_nomination

    # ── 3. Committee Actions ──
    async def record_committee_action(
        self,
        purchase_request_id: int,
        user_id: int,
        action: str,  # approved, rejected, sent_back
        phase: str,  # TE, FS, etc.
        step_order: Optional[int] = None,
        remarks: Optional[str] = None,
        nomination_id: Optional[int] = None,
    ) -> CommitteeAction:
        """Record an individual committee member's action."""
        # Prevent duplicate signatures for the same phase+step
        existing = await self.db.execute(
            select(CommitteeAction).where(
                CommitteeAction.purchase_request_id == purchase_request_id,
                CommitteeAction.user_id == user_id,
                CommitteeAction.phase == phase,
                CommitteeAction.step_order == step_order,
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError(
                f"User has already performed a {phase} action (step {step_order}) on this PR"
            )

        user = await self.db.execute(
            select(User).options(selectinload(User.role)).where(User.id == user_id)
        )
        user = user.scalar_one_or_none()

        action_record = CommitteeAction(
            purchase_request_id=purchase_request_id,
            nomination_id=nomination_id,
            user_id=user_id,
            action=action,
            phase=phase,
            step_order=step_order,
            remarks=remarks,
            acted_at=datetime.now(timezone.utc),
            frozen_actor_name=user.name if user else None,
            frozen_role=user.role.group_key if user and user.role else None,
        )
        self.db.add(action_record)
        await self.db.commit()
        return action_record

    async def get_committee_actions(
        self, purchase_request_id: int
    ) -> List[CommitteeAction]:
        result = await self.db.execute(
            select(CommitteeAction).where(
                CommitteeAction.purchase_request_id == purchase_request_id
            ).order_by(CommitteeAction.acted_at.desc())
        )
        return result.scalars().all()

    async def get_committee_nominations_with_details(
        self, purchase_request_id: int
    ) -> List[Dict[str, Any]]:
        """Get full committee nominations with user and definition details."""
        result = await self.db.execute(
            select(CommitteeNomination)
            .options(
                selectinload(CommitteeNomination.user).selectinload(User.role),
                selectinload(CommitteeNomination.definition),
            )
            .join(CommitteeDefinition, CommitteeNomination.definition_id == CommitteeDefinition.id)
            .where(
                CommitteeNomination.purchase_request_id == purchase_request_id,
                CommitteeNomination.is_replaced == False,
            )
            .order_by(CommitteeDefinition.serial_number)
        )
        nominations = result.scalars().all()
        return [
            {
                "id": n.id,
                "definition_id": n.definition_id,
                "serial_number": n.definition.serial_number,
                "role_label": n.definition.role_label,
                "group_key": n.definition.group_key,
                "is_mandatory": n.definition.is_mandatory,
                "is_tsc_member": n.definition.is_tsc_member,
                "user_id": n.user_id,
                "user_name": n.user.name if n.user else None,
                "user_email": n.user.email if n.user else None,
                "user_role": n.user.role.group_key if n.user and n.user.role else None,
                "is_confirmed": n.is_confirmed,
                "confirmed_at": n.confirmed_at.isoformat() if n.confirmed_at else None,
                "is_replaced": n.is_replaced,
                "nomination_date": n.nomination_date.isoformat() if n.nomination_date else None,
            }
            for n in nominations
        ]

    async def get_pending_committee_members(
        self, purchase_request_id: int
    ) -> List[Dict[str, Any]]:
        """Get committee members who have not yet acted."""
        result = await self.db.execute(
            select(CommitteeNomination)
            .options(
                selectinload(CommitteeNomination.user),
                selectinload(CommitteeNomination.definition),
            ).where(
                CommitteeNomination.purchase_request_id == purchase_request_id,
                CommitteeNomination.is_replaced == False,
            )
        )
        nominations = result.scalars().all()

        # Get all actions for this PR
        actions = await self.get_committee_actions(purchase_request_id)
        acted_user_ids = {a.user_id for a in actions}

        pending = []
        for nom in nominations:
            if nom.user_id and nom.user_id not in acted_user_ids:
                pending.append({
                    "nomination_id": nom.id,
                    "serial_number": nom.definition.serial_number,
                    "role_label": nom.definition.role_label,
                    "group_key": nom.definition.group_key,
                    "user_id": nom.user_id,
                    "user_name": nom.user.name if nom.user else None,
                    "user_email": nom.user.email if nom.user else None,
                    "is_confirmed": nom.is_confirmed,
                    "is_tsc_member": nom.definition.is_tsc_member,
                    "is_mandatory": nom.definition.is_mandatory,
                })
        return pending

    async def get_committee_status(
        self, purchase_request_id: int
    ) -> Dict[str, Any]:
        """Get overall committee status for a PR."""
        nominations = await self.db.execute(
            select(CommitteeNomination)
            .options(
                selectinload(CommitteeNomination.user),
                selectinload(CommitteeNomination.definition),
            )
            .join(CommitteeDefinition, CommitteeNomination.definition_id == CommitteeDefinition.id)
            .where(
                CommitteeNomination.purchase_request_id == purchase_request_id,
                CommitteeNomination.is_replaced == False,
            )
            .order_by(CommitteeDefinition.serial_number)
        )
        nominations = nominations.scalars().all()

        actions = await self.get_committee_actions(purchase_request_id)
        acted_user_ids = {a.user_id for a in actions}

        total = len(nominations)
        completed = 0
        pending = []
        rejected = False
        sent_back = False

        for nom in nominations:
            user_actions = [a for a in actions if a.user_id == nom.user_id]
            if user_actions:
                completed += 1
                for a in user_actions:
                    if a.action == "rejected":
                        rejected = True
                    if a.action == "sent_back":
                        sent_back = True
            elif nom.user_id:
                pending.append({
                    "serial_number": nom.definition.serial_number,
                    "role_label": nom.definition.role_label,
                    "user_name": nom.user.name if nom.user else None,
                    "is_tsc_member": nom.definition.is_tsc_member,
                })
            else:
                pending.append({
                    "serial_number": nom.definition.serial_number,
                    "role_label": nom.definition.role_label,
                    "user_name": None,
                    "is_nominated": False,
                    "is_tsc_member": nom.definition.is_tsc_member,
                })

        return {
            "total_members": total,
            "completed": completed,
            "pending_count": len(pending),
            "pending": pending,
            "rejected": rejected,
            "sent_back": sent_back,
            "all_complete": completed == total and total > 0,
        }

    # ── 4. TSC (Technical Sub-Committee) ──
    async def get_tsc_members(
        self, purchase_request_id: int
    ) -> List[CommitteeNomination]:
        """Get TSC members (serial numbers 1-5) for a PR."""
        result = await self.db.execute(
            select(CommitteeNomination)
            .options(
                selectinload(CommitteeNomination.user),
                selectinload(CommitteeNomination.definition),
            )
            .join(CommitteeDefinition, CommitteeNomination.definition_id == CommitteeDefinition.id)
            .where(
                CommitteeNomination.purchase_request_id == purchase_request_id,
                CommitteeNomination.is_replaced == False,
                CommitteeDefinition.is_tsc_member == True,
            )
            .order_by(CommitteeDefinition.serial_number)
        )
        return result.scalars().all()

    async def freeze_tsc_specifications(
        self, purchase_request_id: int, user_id: int, remarks: Optional[str] = None
    ) -> PurchaseRequest:
        """Mark TSC specifications as frozen."""
        result = await self.db.execute(
            select(PurchaseRequest).where(PurchaseRequest.id == purchase_request_id)
        )
        pr = result.scalar_one_or_none()
        if not pr:
            raise ValueError("Purchase Request not found")

        pr.tsc_frozen_at = datetime.now(timezone.utc)
        await self.db.commit()
        return pr

    async def complete_tsc_evaluation(
        self, purchase_request_id: int
    ) -> bool:
        """Check if TSC evaluation is complete (all TSC members have acted)."""
        tsc_members = await self.get_tsc_members(purchase_request_id)
        if not tsc_members:
            return False

        actions = await self.get_committee_actions(purchase_request_id)
        acted_user_ids = {a.user_id for a in actions}

        for member in tsc_members:
            if member.user_id and member.user_id not in acted_user_ids:
                return False
        return True

    # ── 5. Estate Maintenance Committee ──
    async def create_estate_maintenance_committee(
        self,
        name: str,
        proposed_by_id: int,
        member_ids: List[int],
        purchase_request_id: Optional[int] = None,
    ) -> EstateMaintenanceCommittee:
        """Create an Estate Maintenance committee proposal."""
        emc = EstateMaintenanceCommittee(
            name=name,
            proposed_by_id=proposed_by_id,
            purchase_request_id=purchase_request_id,
            member_ids=member_ids,
            is_approved=False,
            constitution_date=datetime.now(timezone.utc),
        )
        self.db.add(emc)
        await self.db.commit()
        return emc

    async def approve_estate_maintenance_committee(
        self,
        committee_id: int,
        approved_by_id: int,
    ) -> EstateMaintenanceCommittee:
        """Competent Authority approves an Estate Maintenance committee."""
        result = await self.db.execute(
            select(EstateMaintenanceCommittee).where(EstateMaintenanceCommittee.id == committee_id)
        )
        emc = result.scalar_one_or_none()
        if not emc:
            raise ValueError("Estate Maintenance committee not found")

        emc.is_approved = True
        emc.approved_by_id = approved_by_id
        emc.approved_at = datetime.now(timezone.utc)
        await self.db.commit()
        return emc

    # ── 6. Budget Fund Tracking ──
    async def record_fund_transaction(
        self,
        budget_file_id: int,
        transaction_type: str,  # lock, commit, deduct, release, adjust
        amount: float,
        purchase_request_id: Optional[int] = None,
        purchase_order_id: Optional[int] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[int] = None,
        remarks: Optional[str] = None,
        created_by_id: Optional[int] = None,
    ) -> BudgetFundTransaction:
        """Record a budget fund transaction."""
        txn = BudgetFundTransaction(
            budget_file_id=budget_file_id,
            transaction_type=transaction_type,
            amount=amount,
            purchase_request_id=purchase_request_id,
            purchase_order_id=purchase_order_id,
            reference_type=reference_type,
            reference_id=reference_id,
            remarks=remarks,
            created_by_id=created_by_id,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(txn)
        await self.db.commit()
        return txn

    async def get_grant_status(self) -> Optional[GovernmentStudentWelfareGrant]:
        """Get the Government Student Welfare Grant status."""
        result = await self.db.execute(
            select(GovernmentStudentWelfareGrant).where(
                GovernmentStudentWelfareGrant.is_active == True
            )
        )
        return result.scalar_one_or_none()

    async def validate_budget_available(
        self, budget_file_id: int, amount: float
    ) -> bool:
        """Validate that budget has sufficient available amount."""
        result = await self.db.execute(
            select(BudgetMaster).where(BudgetMaster.id == budget_file_id)
        )
        budget = result.scalar_one_or_none()
        if not budget:
            return False

        available = (budget.total_allocation or 0) - (budget.committed_amount or 0) - (budget.utilized_amount or 0)
        return available >= amount

    async def lock_budget_amount(
        self,
        budget_file_id: int,
        amount: float,
        purchase_request_id: int,
        created_by_id: Optional[int] = None,
    ) -> bool:
        """Lock (commit) budget amount on PR submission."""
        if not await self.validate_budget_available(budget_file_id, amount):
            return False

        await self.record_fund_transaction(
            budget_file_id=budget_file_id,
            transaction_type="lock",
            amount=amount,
            purchase_request_id=purchase_request_id,
            reference_type="pr_submission",
            reference_id=purchase_request_id,
            remarks="Budget locked on PR submission",
            created_by_id=created_by_id,
        )

        result = await self.db.execute(
            select(BudgetMaster).where(BudgetMaster.id == budget_file_id)
        )
        budget = result.scalar_one_or_none()
        if budget:
            budget.committed_amount = (budget.committed_amount or 0) + amount
            await self.db.commit()
        return True

    async def deduct_budget_amount(
        self,
        budget_file_id: int,
        amount: float,
        purchase_order_id: int,
        created_by_id: Optional[int] = None,
    ) -> bool:
        """Deduct budget amount at PO-issued stage."""
        result = await self.db.execute(
            select(BudgetMaster).where(BudgetMaster.id == budget_file_id)
        )
        budget = result.scalar_one_or_none()
        if not budget:
            return False

        committed = budget.committed_amount or 0
        if committed < amount:
            return False

        await self.record_fund_transaction(
            budget_file_id=budget_file_id,
            transaction_type="deduct",
            amount=amount,
            purchase_order_id=purchase_order_id,
            reference_type="po_issued",
            reference_id=purchase_order_id,
            remarks="Budget deducted at PO issuance",
            created_by_id=created_by_id,
        )

        budget.committed_amount = committed - amount
        budget.utilized_amount = (budget.utilized_amount or 0) + amount
        await self.db.commit()
        return True
