"""
Seed script for SQLite local development.
Creates phases, procurement methods, purchase categories, value-based workflow
categories, committee definitions, roles, users, and the Govt Student Welfare Grant.
"""
import asyncio
import sys
import os
from datetime import date

from sqlalchemy import select

sys.path.insert(0, os.path.dirname(__file__))

from app.core.database import engine, AsyncSessionLocal, Base
from app.core.security import get_password_hash
from app.models.budget import (
    PhaseManager, ProcurementManager, PurchaseCategory, SourceOfFund, FinancialYear,
    BudgetMaster,
)
from app.models.value_workflow import (
    ProcurementValueCategory, CommitteeDefinition,
    GovernmentStudentWelfareGrant,
)
from app.models.user import User, RoleManager, Department
from app.models.purchase_request import WorkFlowHierarchy, PurchaseRequest


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # ── Financial Year ──
        fy = await db.execute(select(FinancialYear).where(FinancialYear.label == "2026-27"))
        fy = fy.scalar_one_or_none()
        if not fy:
            fy = FinancialYear(
                label="2026-27",
                start_date=date(2026, 4, 1),
                end_date=date(2027, 3, 31),
                is_active=True,
                is_closed=False,
            )
            db.add(fy)
            await db.flush()
        print(f"Financial Year: {fy.label} (id={fy.id})")

        # ── Department ──
        dept = await db.execute(select(Department).where(Department.short_code == "CSE"))
        dept = dept.scalar_one_or_none()
        if not dept:
            dept = Department(name="Computer Science Engineering", short_code="CSE")
            db.add(dept)
            await db.flush()
        print(f"Department: {dept.name} (id={dept.id})")

        # ── Roles ──
        roles_spec = [
            ("Admin", "admin", "admin"),
            ("Head of Department", "hod", "hod"),
            ("Faculty", "faculty", "faculty"),
            ("Dean P&D", "dean_pd", "dean_approver"),
            ("Associate Dean P&D", "adpd", "verifier_general"),
            ("Verifier S&P", "verifier_sp", "verifier_sp"),
            ("Dealing Assistant", "dealing_assistant", "verifier_da"),
            ("Superintendent S&P", "superintendent", "verifier_sp"),
            ("Consultant S&P", "consultant_sp", "verifier_sp"),
            ("Assistant Registrar", "assistant_registrar", "verifier_sp"),
            ("Deputy Registrar", "deputy_registrar", "verifier_sp"),
            ("Director", "director", "apex_approver"),
            ("Registrar", "registrar", "apex_approver"),
            ("Internal Auditor", "ia", "internal_audit"),
        ]
        roles = {}
        for name, value, group_key in roles_spec:
            r = await db.execute(select(RoleManager).where(RoleManager.value == value))
            r = r.scalar_one_or_none()
            if not r:
                r = RoleManager(name=name, value=value, group_key=group_key)
                db.add(r)
                await db.flush()
            roles[value] = r
        print(f"Roles: {len(roles)} created")

        # ── Procurement Methods ──
        procs_spec = [
            ("GeM", "gem", None),
            ("Non-GeM", "non_gem", None),
            ("Limited Tender", "limited_tender", None),
            ("Open Tender / CPPP", "cppp", None),
            ("Proprietary Purchase", "proprietary_purchase", None),
            ("Direct Purchase (GFR 154)", "direct_purchase", None),
        ]
        procs = {}
        for name, value, max_amt in procs_spec:
            p = await db.execute(select(ProcurementManager).where(ProcurementManager.name == name))
            p = p.scalar_one_or_none()
            if not p:
                p = ProcurementManager(name=name, description=value, max_amount=max_amt)
                db.add(p)
                await db.flush()
            procs[value] = p
        print(f"Procurement methods: {len(procs)} created")

        # ── Source of Funds ──
        sof_spec = [
            "CAPEX (OH-35)", "REVEX (OH-31)", "HOSTEL", "NIMCET", "ID",
            "PMRF", "SEED-GRANT", "HEFA", "STUDENT-WELFARE", "R&C",
        ]
        for name in sof_spec:
            s = await db.execute(select(SourceOfFund).where(SourceOfFund.name == name))
            s = s.scalar_one_or_none()
            if not s:
                s = SourceOfFund(name=name, is_active=True)
                db.add(s)
        await db.flush()
        print(f"Source of Funds: {len(sof_spec)} created")

        # ── Phases ──
        phases_spec = [
            ("Indent and Detailed Tech Specification", 1),
            ("Administrative Approval", 2),
            ("Tendering", 3),
            ("Technical Evaluation", 4),
            ("Financial Sanction", 5),
            ("Purchase Order", 6),
            ("Delivery", 7),
            ("GRN / Inventory", 8),
        ]
        phases = {}
        for name, order in phases_spec:
            ph = await db.execute(select(PhaseManager).where(PhaseManager.phase_name == name))
            ph = ph.scalar_one_or_none()
            if not ph:
                ph = PhaseManager(phase_name=name, phase_order=order)
                db.add(ph)
                await db.flush()
            phases[name] = ph
        print(f"Phases: {len(phases)} created")

        # ── Procurement Value Categories (official NIT Trichy thresholds) ──
        value_cats_spec = [
            # (name, code, description, procurement_key, min, max, is_gem)
            ("Category 1 - Up to ₹1L Non-GeM / ₹2L GeM", "CAT1-NG",
             "Up to ₹1 lakh (Non-GeM) / Up to ₹2 lakh (GeM)",
             "non_gem", 0, 100000, False),
            ("Category 1 - Up to ₹2L GeM", "CAT1-GEM",
             "Up to ₹2 lakh (GeM)",
             "gem", 0, 200000, True),
            ("Category 2 - Above ₹1L to ₹10L Non-GeM / Above ₹2L to ₹10L GeM", "CAT2-NG",
             "Above ₹1 lakh to ₹10 lakh (Non-GeM) / Above ₹2 lakh to ₹10 lakh (GeM)",
             "non_gem", 100000, 1000000, False),
            ("Category 2 - Above ₹2L to ₹10L GeM", "CAT2-GEM",
             "Above ₹2 lakh to ₹10 lakh (GeM)",
             "gem", 200000, 1000000, True),
            ("Category 3 - Above ₹10L to ₹30L", "CAT3",
             "Above ₹10 lakh to ₹30 lakh",
             "non_gem", 1000000, 3000000, False),
            ("Category 4 - Above ₹30L", "CAT4",
             "Above ₹30 lakh",
             "non_gem", 3000000, 999999999, False),
        ]

        value_categories = {}
        for name, code, desc, proc_key, min_amt, max_amt, is_gem in value_cats_spec:
            proc_id = procs[proc_key].id if proc_key else None
            vc = await db.execute(
                select(ProcurementValueCategory).where(
                    ProcurementValueCategory.category_code == code,
                    ProcurementValueCategory.procurement_id == proc_id
                )
            )
            vc = vc.scalar_one_or_none()
            if not vc:
                vc = ProcurementValueCategory(
                    name=name,
                    category_code=code,
                    description=desc,
                    procurement_id=proc_id,
                    min_amount=float(min_amt),
                    max_amount=float(max_amt),
                    is_gem=is_gem,
                    is_active=True,
                    is_institution_wide=True,
                )
                db.add(vc)
                await db.flush()
            value_categories[(code, proc_key)] = vc
        print(f"Value categories: {len(value_categories)} created")

        # ── Committee Definitions (official NIT Trichy structure) ──
        committee_specs = {
            "CAT1-NG": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
            ],
            "CAT1-GEM": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
            ],
            "CAT2-NG": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
                (3, "Department Faculty 1 / Technical Expert", "faculty", True, True, False, False, 3),
                (4, "AR (S&P) / DR (R&C)", "verifier_sp", True, False, False, False, 4),
            ],
            "CAT2-GEM": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
                (3, "Department Faculty 1 / Technical Expert", "faculty", True, True, False, False, 3),
                (4, "AR (S&P) / DR (R&C)", "verifier_sp", True, False, False, False, 4),
            ],
            "CAT3": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
                (3, "Department Faculty 1 / Technical Expert (HOD Nominee)", "faculty", True, True, False, False, 3),
                (4, "Department Faculty 2 / Technical Expert (HOD Nominee)", "faculty", True, True, False, False, 4),
                (5, "AR (S&P) / DR (R&C)", "verifier_sp", True, False, False, False, 5),
                (6, "DR (F&A)", "verifier_sp", True, False, False, False, 6),
                (7, "Internal Auditor", "ia", True, False, False, False, 7),
            ],
            "CAT4": [
                (1, "Head of Department", "hod", True, False, False, False, 1),
                (2, "Purchase Initiator (PI)", "faculty", True, True, False, False, 2),
                (3, "Department Faculty 1 / Technical Expert (HOD Nominee)", "faculty", True, True, False, False, 3),
                (4, "Department Faculty 2 / Technical Expert (HOD Nominee)", "faculty", True, True, False, False, 4),
                (5, "Faculty Nominated by Director", "faculty", True, True, False, False, 5),
                (6, "AR (S&P) / DR (R&C)", "verifier_sp", True, False, False, False, 6),
                (7, "DR (F&A)", "verifier_sp", True, False, False, False, 7),
                (8, "Internal Auditor", "ia", True, False, False, False, 8),
            ],
        }

        for code, specs in committee_specs.items():
            vc = None
            for (cat_code, proc_key), cat_obj in value_categories.items():
                if cat_code == code:
                    vc = cat_obj
                    break

            existing = await db.execute(
                select(CommitteeDefinition).where(
                    CommitteeDefinition.value_category_id == vc.id
                )
            )
            if existing.scalar_one_or_none():
                continue

            for serial, label, group_key, mandatory, tsc, rc_only, rc_excluded, order in specs:
                cd = CommitteeDefinition(
                    value_category_id=vc.id,
                    serial_number=serial,
                    role_label=label,
                    group_key=group_key,
                    is_mandatory=mandatory,
                    is_tsc_member=tsc,
                    is_rc_only=rc_only,
                    is_rc_excluded=rc_excluded,
                    display_order=order,
                    is_active=True,
                )
                db.add(cd)
            await db.flush()
        print("Committee definitions created")

        # ── Government Student Welfare Grant (₹1 crore) ──
        gswg = await db.execute(
            select(GovernmentStudentWelfareGrant).where(
                GovernmentStudentWelfareGrant.grant_name == "Government Student Welfare Grant"
            )
        )
        gswg = gswg.scalar_one_or_none()
        if not gswg:
            gswg = GovernmentStudentWelfareGrant(
                grant_name="Government Student Welfare Grant",
                total_amount=10000000.0,  # ₹1 crore
                allocated_amount=0.0,
                committed_amount=0.0,
                utilized_amount=0.0,
                financial_year_id=fy.id,
                is_active=True,
            )
            db.add(gswg)
            await db.flush()
        print(f"Govt Student Welfare Grant: INR{gswg.total_amount:,.0f} (id={gswg.id})")

        # ── Demo Users ──
        users_spec = [
            ("admin@nitt.edu", "password", "Mr.", "System Administrator", "System Administrator", "male", "admin", dept.id, True, True),
            ("dean_pd@nitt.edu", "password", "Dr.", "Dean Planning & Development", "Dean P&D (Budget)", "male", "dean_pd", dept.id, True, True),
            ("hod_cse@nitt.edu", "password", "Dr.", "HOD CSE", "Head of Department", "male", "hod", dept.id, True, True),
            ("faculty1@nitt.edu", "password", "Dr.", "Faculty Expert 1", "Associate Professor", "male", "faculty", dept.id, True, True),
            ("faculty2@nitt.edu", "password", "Dr.", "Faculty Expert 2", "Assistant Professor", "female", "faculty", dept.id, True, True),
            ("pi@nitt.edu", "password", "Dr.", "Purchase Initiator", "Professor", "male", "faculty", dept.id, True, True),
            ("ar_sp@nitt.edu", "password", "Mr.", "AR S&P", "Assistant Registrar", "male", "verifier_sp", dept.id, True, True),
            ("dr_rc@nitt.edu", "password", "Mr.", "DR R&C", "Deputy Registrar", "male", "verifier_sp", dept.id, True, True),
            ("dr_fa@nitt.edu", "password", "Mr.", "DR F&A", "Deputy Registrar", "male", "verifier_sp", dept.id, True, True),
            ("ia@nitt.edu", "password", "Mr.", "Internal Auditor", "Internal Auditor", "male", "ia", dept.id, True, True),
            ("da@nitt.edu", "password", "Mr.", "Dealing Assistant", "Dealing Assistant", "male", "dealing_assistant", dept.id, True, True),
            ("superintendent@nitt.edu", "password", "Mr.", "Superintendent S&P", "Superintendent", "male", "superintendent", dept.id, True, True),
            ("director@nitt.edu", "password", "Dr.", "Director NITT", "Director", "male", "director", dept.id, True, True),
        ]

        for email, pwd, title, name, designation, gender, role_val, dept_id, is_active, is_approved in users_spec:
            u = await db.execute(select(User).where(User.email == email))
            u = u.scalar_one_or_none()
            if not u:
                u = User(
                    title=title,
                    name=name,
                    email=email,
                    hashed_password=get_password_hash(pwd),
                    designation=designation,
                    gender=gender,
                    role_id=roles[role_val].id,
                    department_id=dept_id,
                    is_active=is_active,
                    is_approved=is_approved,
                )
                db.add(u)
        await db.flush()
        print(f"Demo users: {len(users_spec)} created")

        await db.commit()
        print("\nSeed complete!")


if __name__ == "__main__":
    asyncio.run(seed())
