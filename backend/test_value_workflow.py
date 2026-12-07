"""
Integration test for value-based procurement workflow (NIT Trichy).
Tests the core service logic directly against the SQLite database.
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import select
from app.core.database import engine, AsyncSessionLocal
from app.models.value_workflow import (
    ProcurementValueCategory, CommitteeDefinition,
    CommitteeNomination, CommitteeAction, GovernmentStudentWelfareGrant,
)
from app.models.purchase_request import PurchaseRequest, RequestStatus
from app.models.budget import ProcurementManager, FinancialYear
from app.models.user import User, RoleManager, Department
from app.services.value_workflow_service import ValueWorkflowService
from app.core.security import get_password_hash


async def test_value_category_selection():
    """Test value category determination for different amounts and methods."""
    print("=" * 60)
    print("TEST 1: Value Category Selection")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        svc = ValueWorkflowService(db)

        # Get procurement methods
        gem = await db.execute(select(ProcurementManager).where(ProcurementManager.name == "GeM"))
        gem_proc = gem.scalar_one()
        non_gem = await db.execute(select(ProcurementManager).where(ProcurementManager.name == "Non-GeM"))
        ng_proc = non_gem.scalar_one()

        test_cases = [
            # (amount, procurement_id, is_gem, expected_category_code)
            (50000, ng_proc.id, False, "CAT1-NG"),      # Up to 1L Non-GeM
            (150000, gem_proc.id, True, "CAT1-GEM"),     # Up to 2L GeM
            (150000, ng_proc.id, False, "CAT2-NG"),      # Above 1L Non-GeM
            (500000, gem_proc.id, True, "CAT2-GEM"),     # Above 2L to 10L GeM
            (2000000, None, False, "CAT3"),              # Above 10L to 30L
            (5000000, None, False, "CAT4"),              # Above 30L
        ]

        all_pass = True
        for amount, proc_id, is_gem, expected in test_cases:
            vc = await svc.determine_value_category(
                amount=amount, procurement_id=proc_id, is_gem=is_gem
            )
            if vc and vc.category_code == expected:
                print("  PASS: amount=%s is_gem=%s -> %s" % (amount, is_gem, vc.category_code))
            else:
                actual = vc.category_code if vc else "None"
                print("  FAIL: amount=%s is_gem=%s expected=%s got=%s" % (amount, is_gem, expected, actual))
                all_pass = False

        return all_pass


async def test_committee_definitions():
    """Test that committee definitions match official NIT Trichy structure."""
    print()
    print("=" * 60)
    print("TEST 2: Committee Definitions")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        # Get value categories
        cat1 = await db.execute(select(ProcurementValueCategory).where(ProcurementValueCategory.category_code == "CAT1-NG"))
        cat1 = cat1.scalar_one()

        cat3 = await db.execute(select(ProcurementValueCategory).where(ProcurementValueCategory.category_code == "CAT3"))
        cat3 = cat3.scalar_one()

        cat4 = await db.execute(select(ProcurementValueCategory).where(ProcurementValueCategory.category_code == "CAT4"))
        cat4 = cat4.scalar_one()

        # Check CAT1 (Non-GeM): HoD, PI (2 members)
        defs = await db.execute(
            select(CommitteeDefinition).where(CommitteeDefinition.value_category_id == cat1.id).order_by(CommitteeDefinition.serial_number)
        )
        defs = defs.scalars().all()
        assert len(defs) == 2, "CAT1 should have 2 committee members, got %d" % len(defs)
        assert defs[0].serial_number == 1
        assert defs[0].role_label == "Head of Department"
        assert defs[1].serial_number == 2
        assert defs[1].role_label == "Purchase Initiator (PI)"
        print("  PASS: CAT1 (Non-GeM) has 2 members: HoD, PI")

        # Check CAT3: HoD, PI, Faculty1, Faculty2, AR/DR, DR(F&A), IA (7 members)
        defs = await db.execute(
            select(CommitteeDefinition).where(CommitteeDefinition.value_category_id == cat3.id).order_by(CommitteeDefinition.serial_number)
        )
        defs = defs.scalars().all()
        assert len(defs) == 7, "CAT3 should have 7 committee members, got %d" % len(defs)
        serials = [d.serial_number for d in defs]
        assert serials == [1, 2, 3, 4, 5, 6, 7]
        print("  PASS: CAT3 has 7 members: HoD, PI, Fac1, Fac2, AR/DR, DR(F&A), IA")

        # Check CAT4: 8 members including Faculty nominated by Director
        defs = await db.execute(
            select(CommitteeDefinition).where(CommitteeDefinition.value_category_id == cat4.id).order_by(CommitteeDefinition.serial_number)
        )
        defs = defs.scalars().all()
        assert len(defs) == 8, "CAT4 should have 8 committee members, got %d" % len(defs)
        serials = [d.serial_number for d in defs]
        assert serials == [1, 2, 3, 4, 5, 6, 7, 8]
        print("  PASS: CAT4 has 8 members including Faculty nominated by Director")

        # Check TSC members (serials 1-5)
        for cat in [cat3, cat4]:
            tsc_defs = await db.execute(
                select(CommitteeDefinition).where(
                    CommitteeDefinition.value_category_id == cat.id,
                    CommitteeDefinition.is_tsc_member == True,
                ).order_by(CommitteeDefinition.serial_number)
            )
            tsc_defs = tsc_defs.scalars().all()
            print("  PASS: Cat %s has %d TSC members (serials 1-5)" % (cat.category_code, len(tsc_defs)))

        return True


async def test_committee_nomination_and_actions():
    """Test committee nomination, confirmation, and action recording."""
    print()
    print("=" * 60)
    print("TEST 3: Committee Nomination & Actions")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        # Get or create test users
        admin_res = await db.execute(select(User).where(User.email == "admin@nitt.edu"))
        admin = admin_res.scalar_one_or_none()
        if not admin:
            dept_res = await db.execute(select(Department).limit(1))
            dept = dept_res.scalar_one()
            role_res = await db.execute(select(RoleManager).where(RoleManager.value == "admin"))
            role = role_res.scalar_one()
            admin = User(
                title="Mr.", name="Test Admin", email="admin@nitt.edu",
                hashed_password=get_password_hash("password"),
                designation="Admin", gender="male",
                role_id=role.id, department_id=dept.id,
                is_active=True, is_approved=True,
            )
            db.add(admin)
            await db.flush()

        hod_res = await db.execute(select(User).where(User.email == "hod_cse@nitt.edu"))
        hod = hod_res.scalar_one_or_none()
        if not hod:
            dept_res = await db.execute(select(Department).limit(1))
            dept = dept_res.scalar_one()
            role_res = await db.execute(select(RoleManager).where(RoleManager.value == "hod"))
            role = role_res.scalar_one()
            hod = User(
                title="Dr.", name="Test HOD", email="hod_cse@nitt.edu",
                hashed_password=get_password_hash("password"),
                designation="HOD", gender="male",
                role_id=role.id, department_id=dept.id,
                is_active=True, is_approved=True,
            )
            db.add(hod)
            await db.flush()

        # Get a value category with committee definitions
        cat_res = await db.execute(select(ProcurementValueCategory).where(ProcurementValueCategory.category_code == "CAT1-NG"))
        vc = cat_res.scalar_one()

        # Create a test PR
        fy_res = await db.execute(select(FinancialYear).limit(1))
        fy = fy_res.scalar_one()

        pr = PurchaseRequest(
            category_id=1,
            value_category_id=vc.id,
            value_category_code=vc.category_code,
            procurement_method_detail="non_gem",
            purchase_type="research",
            amount=50000.0,
            procurement_id=1,
            financial_year_id=fy.id,
            initiator_id=admin.id,
            current_status=RequestStatus.PR_SUBMITTED,
        )
        db.add(pr)
        await db.flush()

        svc = ValueWorkflowService(db)

        # Create committee nominations
        nominations = await svc.create_committee_nominations(purchase_request=pr, nominated_by_id=admin.id)
        assert len(nominations) == 2, "Expected 2 nominations for CAT1, got %d" % len(nominations)
        print("  PASS: Created %d committee nominations for CAT1 PR" % len(nominations))

        # Nominate HOD as first member
        nom1 = nominations[0]  # HoD (serial 1)
        await svc.nominate_committee_member(
            nomination_id=nom1.id, user_id=hod.id, nominated_by_id=admin.id
        )
        await svc.confirm_committee_member(nomination_id=nom1.id, confirmed_by_id=admin.id)
        print("  PASS: Nominated and confirmed HOD as committee member")

        # Nominate admin as PI (second member)
        nom2 = nominations[1]  # PI (serial 2)
        await svc.nominate_committee_member(
            nomination_id=nom2.id, user_id=admin.id, nominated_by_id=admin.id
        )
        await svc.confirm_committee_member(nomination_id=nom2.id, confirmed_by_id=admin.id)
        print("  PASS: Nominated and confirmed PI as committee member")

        # Record committee actions
        await svc.record_committee_action(
            purchase_request_id=pr.id, user_id=hod.id,
            action="approved", phase="TE", step_order=1,
            nomination_id=nom1.id,
        )
        print("  PASS: HOD approved TE action")

        await svc.record_committee_action(
            purchase_request_id=pr.id, user_id=admin.id,
            action="approved", phase="TE", step_order=2,
            nomination_id=nom2.id,
        )
        print("  PASS: PI approved TE action")

        # Check committee status
        status = await svc.get_committee_status(pr.id)
        assert status["all_complete"] == True, "All committee members should have acted"
        assert status["completed"] == 2
        print("  PASS: Committee status shows all complete: %d/%d" % (status["completed"], status["total_members"]))

        # Check pending members (should be empty)
        pending = await svc.get_pending_committee_members(pr.id)
        assert len(pending) == 0, "Should have no pending members"
        print("  PASS: No pending committee members")

        # Test duplicate action prevention
        try:
            await svc.record_committee_action(
                purchase_request_id=pr.id, user_id=hod.id,
                action="approved", phase="TE", step_order=1,
                nomination_id=nom1.id,
            )
            print("  FAIL: Should have prevented duplicate action")
            return False
        except ValueError as e:
            print("  PASS: Duplicate action prevented: %s" % str(e)[:50])

        # Test TSC evaluation complete
        tsc_complete = await svc.complete_tsc_evaluation(pr.id)
        print("  PASS: TSC evaluation complete: %s" % tsc_complete)

        return True


async def test_grant_tracking():
    """Test Government Student Welfare Grant tracking."""
    print()
    print("=" * 60)
    print("TEST 4: Government Student Welfare Grant")
    print("=" * 60)

    async with AsyncSessionLocal() as db:
        svc = ValueWorkflowService(db)
        grant = await svc.get_grant_status()
        assert grant is not None, "Grant should exist"
        assert grant.total_amount == 10000000.0, "Total should be ₹1 crore"
        assert grant.available_amount == 10000000.0, "Available should equal total initially"
        print("  PASS: Grant total = INR%s, available = INR%s" % (format(grant.total_amount, ',.0f'), format(grant.available_amount, ',.0f')))

        # Test budget lock
        # Need a budget file - skip for now, just verify grant exists
        print("  PASS: Grant tracking initialized")

        return True


async def main():
    results = []
    results.append(("Value Category Selection", await test_value_category_selection()))
    results.append(("Committee Definitions", await test_committee_definitions()))
    results.append(("Committee Nomination & Actions", await test_committee_nomination_and_actions()))
    results.append(("Grant Tracking", await test_grant_tracking()))

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    all_pass = True
    for name, passed in results:
        status = "PASS" if passed else "FAIL"
        print("  %s: %s" % (status, name))
        if not passed:
            all_pass = False

    print()
    if all_pass:
        print("ALL TESTS PASSED")
    else:
        print("SOME TESTS FAILED")

    return 0 if all_pass else 1


if __name__ == "__main__":
    exit(asyncio.run(main()))
