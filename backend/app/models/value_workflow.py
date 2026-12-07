from __future__ import annotations
from datetime import datetime, date
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Integer, DateTime, Date, Boolean, Float, ForeignKey, func, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.budget import PurchaseCategory, ProcurementManager, SourceOfFund, PhaseManager
    from app.models.purchase_request import PurchaseRequest


class ProcurementValueCategory(Base):
    """Configurable value-based procurement thresholds per procurement method.

    Implements NIT Trichy official value categories:
    1. Up to ₹1 lakh (Non-GeM) / ₹2 lakh (GeM)
    2. Above ₹1 lakh (Non-GeM) / above ₹2 lakh to ₹10 lakh
    3. Above ₹10 lakh to ₹30 lakh
    4. Above ₹30 lakh
    """
    __tablename__ = "procurement_value_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "Category 1", "Category 2"
    category_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # "CAT1", "CAT2", "CAT3", "CAT4"
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Procurement method this threshold applies to
    procurement_id: Mapped[Optional[int]] = mapped_column(ForeignKey("procurement_managers.id", ondelete="CASCADE"), nullable=True)

    # Value thresholds (in INR)
    min_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Whether this is a GeM-specific threshold
    is_gem: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_institution_wide: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    procurement: Mapped["ProcurementManager"] = relationship("ProcurementManager")
    committee_definitions: Mapped[List["CommitteeDefinition"]] = relationship("CommitteeDefinition", back_populates="value_category", cascade="all, delete-orphan")


class CommitteeDefinition(Base):
    """Defines committee composition for a value category.

    Serial numbers map to official NIT Trichy document positions.
    """
    __tablename__ = "committee_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    value_category_id: Mapped[int] = mapped_column(ForeignKey("procurement_value_categories.id", ondelete="CASCADE"), nullable=False)

    # Serial number from official document (1-8)
    serial_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Role label from official document
    role_label: Mapped[str] = mapped_column(String(255), nullable=False)

    # Group key (hod, faculty, verifier_sp, verifier_da, dean_approver, apex_approver, etc.)
    group_key: Mapped[str] = mapped_column(String(50), nullable=False)

    # Whether this position is mandatory
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Whether this is part of the Technical Sub-Committee (serials 1-5)
    is_tsc_member: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Whether this position applies only to R&C cases
    is_rc_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Whether this position applies only to non-R&C cases
    is_rc_excluded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Order within the committee
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    value_category: Mapped["ProcurementValueCategory"] = relationship("ProcurementValueCategory", back_populates="committee_definitions")
    nominations: Mapped[List["CommitteeNomination"]] = relationship("CommitteeNomination", back_populates="definition", cascade="all, delete-orphan")


class CommitteeNomination(Base):
    """Nominated committee members for a specific Purchase Request."""
    __tablename__ = "committee_nominations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False)
    definition_id: Mapped[int] = mapped_column(ForeignKey("committee_definitions.id", ondelete="CASCADE"), nullable=False)

    # Nominated user
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Who nominated this member
    nominated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    nomination_date: Mapped[Optional[datetime]] = mapped_column(DateTime, default=func.now())

    is_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    confirmed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Rejection/send-back tracking
    is_replaced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    replaced_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    replacement_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    purchase_request: Mapped["PurchaseRequest"] = relationship("PurchaseRequest", overlaps="committee_nomination_records")
    definition: Mapped["CommitteeDefinition"] = relationship("CommitteeDefinition")
    user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])
    nominated_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[nominated_by_id])


class CommitteeAction(Base):
    """Individual committee member approval/rejection actions."""
    __tablename__ = "committee_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    purchase_request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False)
    nomination_id: Mapped[Optional[int]] = mapped_column(ForeignKey("committee_nominations.id", ondelete="SET NULL"), nullable=True)

    # The acting member
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # Action type: approved, rejected, sent_back
    action: Mapped[str] = mapped_column(String(50), nullable=False)

    # Phase this action applies to (TE, FS, etc.)
    phase: Mapped[str] = mapped_column(String(50), nullable=False)

    # Step order within phase
    step_order: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    acted_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    # Frozen snapshot for audit
    frozen_actor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    frozen_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    purchase_request: Mapped["PurchaseRequest"] = relationship("PurchaseRequest", overlaps="committee_action_records")
    nomination: Mapped[Optional["CommitteeNomination"]] = relationship("CommitteeNomination")
    user: Mapped["User"] = relationship("User")


class WorkflowVersion(Base):
    """Tracks workflow configuration versions for audit."""
    __tablename__ = "workflow_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    creator: Mapped[Optional["User"]] = relationship("User")


class EstateMaintenanceCommittee(Base):
    """Configurable committee for Estate Maintenance tenders and works.

    Separate from standard TSC - Estate Maintenance Department proposes members,
    Competent Authority approves.
    """
    __tablename__ = "estate_maintenance_committees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Associated Purchase Request (optional - can be a template)
    purchase_request_id: Mapped[Optional[int]] = mapped_column(ForeignKey("purchase_requests.id", ondelete="SET NULL"), nullable=True)

    # Proposed by (Estate Maintenance Department)
    proposed_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Approved by (Competent Authority)
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Committee member user IDs (JSON list)
    member_ids: Mapped[Optional[List[int]]] = mapped_column(JSON, nullable=True)

    # Constitution history
    constitution_date: Mapped[Optional[datetime]] = mapped_column(DateTime, default=func.now())

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    purchase_request: Mapped[Optional["PurchaseRequest"]] = relationship("PurchaseRequest")
    proposed_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[proposed_by_id])
    approved_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by_id])


class BudgetFundTransaction(Base):
    """Tracks all fund transactions for budget audit trail."""
    __tablename__ = "budget_fund_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    budget_file_id: Mapped[int] = mapped_column(ForeignKey("budget_master.id", ondelete="CASCADE"), nullable=False)

    transaction_type: Mapped[str] = mapped_column(String(50), nullable=False)  # lock, commit, deduct, release, adjust
    amount: Mapped[float] = mapped_column(Float, nullable=False)

    # Reference to PR or PO
    purchase_request_id: Mapped[Optional[int]] = mapped_column(ForeignKey("purchase_requests.id", ondelete="SET NULL"), nullable=True)
    purchase_order_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    reference_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # pr_submission, po_issued, etc.
    reference_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    budget_file: Mapped["BudgetMaster"] = relationship("BudgetMaster")
    purchase_request: Mapped[Optional["PurchaseRequest"]] = relationship("PurchaseRequest")
    created_by: Mapped[Optional["User"]] = relationship("User")


class GovernmentStudentWelfareGrant(Base):
    """Tracks the Government Student Welfare Grant (₹1 crore total).

    Multiple Purchase Requests can draw from this fund. Each PR independently
    selects its value-based workflow.
    """
    __tablename__ = "government_student_welfare_grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grant_name: Mapped[str] = mapped_column(String(255), nullable=False, default="Government Student Welfare Grant")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False, default=10000000.0)  # ₹1 crore
    allocated_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    committed_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    utilized_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    financial_year_id: Mapped[int] = mapped_column(ForeignKey("financial_years.id", ondelete="CASCADE"), nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    @property
    def available_amount(self) -> float:
        return self.total_amount - self.committed_amount - self.utilized_amount

    financial_year: Mapped["FinancialYear"] = relationship("FinancialYear")


# ============================================================================
# Modified PurchaseRequest fields (added to existing model)
# ============================================================================

# These fields are added to the existing PurchaseRequest model:
# - value_category_id: FK to procurement_value_categories
# - value_category_code: str (CAT1, CAT2, CAT3, CAT4) - denormalized for quick lookup
# - procurement_method_detail: str (gem, non_gem)
# - estate_maintenance: bool
# - rc_applicable: bool (Research & Consultancy)
# - sof_specific_rules: bool (whether SOF-specific workflow rules apply)
# - committee_selected_at: datetime (when committee was selected)
# - committee_confirmed_at: datetime (when committee was confirmed by competent authority)
# - tsc_frozen_at: datetime (when TSC specs were frozen)
# - tsc_evaluation_complete: bool
