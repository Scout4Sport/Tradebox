from decimal import Decimal
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.utils import timezone

from accounts.models import ResellerCompanyLink, ResellerPartner, UserCompanyMembership
from core.models import (
    BankAccount,
    CommunicationTemplate,
    Company,
    CompanyFeatureSettings,
    CompanySettings,
    CompanySubscription,
    Currency,
    Customer,
    CustomerWorkRequest,
    EnhancementRequest,
    GoodReceiving,
    GoodReceivingLineItem,
    Invoice,
    InvoiceLineItem,
    Job,
    JobCard,
    JobCardEntry,
    JobCardLineItem,
    JobPhase,
    Payment,
    PaymentTerm,
    PurchaseOrder,
    PurchaseOrderLineItem,
    Quote,
    QuoteLineItem,
    QuotePaymentConfig,
    RoadmapItem,
    SupportTicket,
    SupportTicketMessage,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
    SupplierPaymentAllocation,
    UnitOfMeasure,
)
from stock.models import StockCategory, StockItem
from core.subscriptions import ensure_platform_admin_company

DEMO_COMPANY_ELECTRICAL = "TradeBox Demo Electrical Install & Repair"
DEMO_COMPANY_PLUMBING = "TradeBox Demo Plumbing Services"
LEGACY_DEMO_COMPANY_ELECTRICAL = "TradeBox Demo Electrical"
LEGACY_DEMO_COMPANY_PLUMBING = "TradeBox Demo Plumbing"
DEMO_COMPANY_NAMES = (
    DEMO_COMPANY_ELECTRICAL,
    DEMO_COMPANY_PLUMBING,
    LEGACY_DEMO_COMPANY_ELECTRICAL,
    LEGACY_DEMO_COMPANY_PLUMBING,
)
DEMO_USER_EMAILS = (
    "admin@tradebox.demo",
    "owner.electrical@tradebox.demo",
    "staff.electrical@tradebox.demo",
    "owner.plumbing@tradebox.demo",
    "staff.plumbing@tradebox.demo",
    "ops@tradebox.demo",
    "reseller.partner@tradebox.demo",
    "reseller.pending@tradebox.demo",
)


def _refresh_demo_scope(stdout):
    User = get_user_model()
    demo_company_qs = Company.objects.filter(name__in=DEMO_COMPANY_NAMES)
    demo_company_count = demo_company_qs.count()
    if demo_company_count:
        demo_company_qs.delete()

    demo_user_qs = User.objects.filter(email__in=DEMO_USER_EMAILS)
    demo_user_count = demo_user_qs.count()
    if demo_user_count:
        demo_user_qs.delete()

    stdout.write(
        f"Demo refresh scope cleared: {demo_company_count} company record(s), {demo_user_count} user record(s)."
    )


def _create_user(email, password, *, full_name, role, is_staff=False, is_superuser=False):
    User = get_user_model()
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            "full_name": full_name,
            "role": role,
            "is_staff": is_staff or is_superuser,
            "is_superuser": is_superuser,
            "is_active": True,
        },
    )
    user.full_name = full_name
    user.role = role
    user.is_staff = is_staff or is_superuser
    user.is_superuser = is_superuser
    user.is_active = True
    user.set_password(password)
    user.save(update_fields=["full_name", "role", "is_staff", "is_superuser", "is_active", "password"])
    return user


def _ensure_membership(user, company, *, role, is_default=False, set_active=False):
    membership, _ = UserCompanyMembership.objects.update_or_create(
        user=user,
        company=company,
        defaults={
            "role": role,
            "is_active": True,
            "is_default": is_default,
        },
    )
    if set_active:
        user.company = company
        user.role = role
        user.save(update_fields=["company", "role"])
    elif not user.company_id:
        user.company = company
        user.save(update_fields=["company"])
    return membership


def _seed_company_dataset(
    *,
    company,
    owner,
    staff,
    currency,
    payment_terms,
    trade,
    sku_prefix,
    stock_category_name,
    stock_item_name,
    secondary_customer_name,
    secondary_job_title,
    secondary_work_request_title,
    supplier_name,
    customer_name,
    work_request_title,
):
    settings, _ = CompanySettings.objects.get_or_create(
        company=company,
        defaults={
            "default_currency": currency,
            "po_number_prefix": "PO",
            "po_number_next": 1,
            "quote_number_prefix": "Q",
            "quote_number_next": 1,
            "invoice_number_prefix": "I",
            "invoice_number_next": 1,
        },
    )
    QuotePaymentConfig.objects.get_or_create(company=company)
    CompanyFeatureSettings.objects.get_or_create(
        company=company,
        defaults={
            "enable_project_phases": True,
            "enable_procurement": True,
            "enable_stock": True,
            "enable_supplier_management": True,
            "enable_banking": True,
        },
    )
    CompanySubscription.objects.get_or_create(
        company=company,
        defaults={
            "plan_code": "growth",
            "status": "active",
            "billing_provider": "manual",
            "seats": 10,
        },
    )

    ea, _ = UnitOfMeasure.objects.get_or_create(
        company=company,
        code="EA",
        defaults={"name": "Each", "conversion_factor": Decimal("1.00")},
    )
    box, _ = UnitOfMeasure.objects.get_or_create(
        company=company,
        code="BOX",
        defaults={"name": "Box", "base_unit": ea, "conversion_factor": Decimal("10.00")},
    )

    customer, _ = Customer.objects.get_or_create(
        company=company,
        name=customer_name,
        defaults={
            "email": f"accounts-{company.id}@example.com",
            "phone": "555-0100",
            "payment_terms": "30_days",
            "currency": currency,
        },
    )
    job, _ = Job.objects.get_or_create(
        company=company,
        customer=customer,
        title=f"{customer_name} - Primary Job",
        defaults={
            "description": "Seeded operational job.",
            "status": "booked",
            "scheduled_start": timezone.now(),
            "scheduled_end": timezone.now() + timedelta(days=2),
            "created_by": owner,
            "assigned_to": staff,
        },
    )
    work_request, _ = CustomerWorkRequest.objects.get_or_create(
        company=company,
        customer=customer,
        title=work_request_title,
        defaults={
            "description": "Customer initiated request from seeded data.",
            "location": "Seed Site",
            "preferred_contact": "phone",
            "status": "job_created",
            "assigned_to": staff,
            "job": job,
            "acknowledged_at": timezone.now(),
        },
    )
    JobPhase.objects.get_or_create(
        company=company,
        job=job,
        name="Execution",
        defaults={
            "trade": trade,
            "status": "in_progress",
            "assigned_to": staff,
            "notes": "Seeded execution phase.",
        },
    )

    supplier, _ = Supplier.objects.get_or_create(
        company=company,
        name=supplier_name,
        defaults={
            "contact_person": "Supplier Contact",
            "email": f"orders-{company.id}@example.com",
            "payment_terms": payment_terms,
            "currency": currency,
        },
    )
    category, _ = StockCategory.objects.get_or_create(
        company=company,
        name=stock_category_name,
        defaults={"description": f"Seeded {trade} stock category"},
    )
    stock_item, _ = StockItem.objects.get_or_create(
        company=company,
        sku=f"{sku_prefix}-001",
        defaults={
            "name": stock_item_name,
            "description": f"Primary seeded {trade} stock item",
            "category": category,
            "unit_of_measure": ea,
            "quantity_on_hand": Decimal("40.00"),
            "cost_per_unit": Decimal("12.50"),
            "reorder_level": Decimal("8.00"),
        },
    )
    StockItem.objects.get_or_create(
        company=company,
        sku=f"{sku_prefix}-002",
        defaults={
            "name": f"{stock_item_name} - Repair Pack",
            "description": f"Secondary seeded {trade} stock item",
            "category": category,
            "unit_of_measure": ea,
            "quantity_on_hand": Decimal("18.00"),
            "cost_per_unit": Decimal("22.00"),
            "reorder_level": Decimal("4.00"),
        },
    )

    secondary_customer, _ = Customer.objects.get_or_create(
        company=company,
        name=secondary_customer_name,
        defaults={
            "email": f"dispatch-{company.id}@example.com",
            "phone": "555-0101",
            "payment_terms": "14_days",
            "currency": currency,
        },
    )
    secondary_job, _ = Job.objects.get_or_create(
        company=company,
        customer=secondary_customer,
        title=secondary_job_title,
        defaults={
            "description": f"Seeded secondary {trade} scenario.",
            "status": "in_progress",
            "scheduled_start": timezone.now() - timedelta(days=1),
            "scheduled_end": timezone.now() + timedelta(days=1),
            "created_by": owner,
            "assigned_to": staff,
        },
    )
    CustomerWorkRequest.objects.get_or_create(
        company=company,
        customer=secondary_customer,
        title=secondary_work_request_title,
        defaults={
            "description": f"Secondary seeded {trade} customer request.",
            "location": "Secondary Seed Site",
            "preferred_contact": "phone",
            "status": "job_created",
            "assigned_to": staff,
            "job": secondary_job,
            "acknowledged_at": timezone.now(),
        },
    )

    po = PurchaseOrder.objects.create(
        company=company,
        supplier=supplier,
        status="confirmed",
        currency=currency,
        expected_delivery_date=timezone.now().date(),
        job=job,
        created_by=owner,
    )
    po_line_stock = PurchaseOrderLineItem.objects.create(
        purchase_order=po,
        stock_item=stock_item,
        quantity=Decimal("20.00"),
        unit_of_measure=box,
        unit_price=Decimal("13.00"),
    )
    PurchaseOrderLineItem.objects.create(
        purchase_order=po,
        description="Service Labour Supply",
        quantity=Decimal("5.00"),
        unit_price=Decimal("95.00"),
        line_type="service",
    )

    receiving = GoodReceiving.objects.create(
        receipt_type="po",
        purchase_order=po,
        captured_by=owner,
        status="completed",
        po_complete=False,
    )
    GoodReceivingLineItem.objects.create(
        good_receiving=receiving,
        purchase_order_line=po_line_stock,
        quantity_received=Decimal("10.00"),
        notes="Initial partial receipt",
    )

    quote = Quote.objects.create(
        company=company,
        job=job,
        customer=customer,
        work_request=work_request,
        number=settings.generate_quote_number(),
        status="sent",
        currency=currency.code,
        tax_rate=Decimal("10.00"),
        markup_type="percent",
        markup_value=Decimal("15.00"),
        notes="Seeded quote",
        public_enabled=True,
        public_enabled_at=timezone.now(),
        created_by=owner,
    )
    QuoteLineItem.objects.create(
        company=company,
        quote=quote,
        line_type="service",
        description="Seed service line",
        quantity=Decimal("2.00"),
        unit_price=Decimal("150.00"),
        unit="HR",
    )
    QuoteLineItem.objects.create(
        company=company,
        quote=quote,
        line_type="stock",
        stock_item=stock_item,
        description=stock_item.description or stock_item.name,
        quantity=Decimal("3.00"),
        unit_price=Decimal("25.00"),
        unit="EA",
    )

    job_card, _ = JobCard.objects.get_or_create(
        company=company,
        job=job,
        defaults={
            "assigned_to": staff,
            "status": "sent",
            "sent_at": timezone.now(),
            "created_by": owner,
        },
    )
    JobCardLineItem.objects.get_or_create(
        company=company,
        job_card=job_card,
        line_type="service",
        description="On-site service task",
        defaults={
            "quantity": Decimal("1.50"),
            "unit": "HR",
            "unit_cost": Decimal("75.00"),
            "markup_percent": Decimal("25.00"),
            "billable": True,
            "created_by": staff,
        },
    )
    JobCardLineItem.objects.get_or_create(
        company=company,
        job_card=job_card,
        stock_item=stock_item,
        line_type="material",
        description="Material usage",
        defaults={
            "quantity": Decimal("2.00"),
            "unit": "EA",
            "unit_cost": Decimal("12.50"),
            "markup_percent": Decimal("20.00"),
            "billable": True,
            "created_by": staff,
        },
    )
    JobCardEntry.objects.get_or_create(
        company=company,
        job=job,
        entry_type="progress",
        message="Seeded progress update.",
        created_by=staff,
    )

    invoice = Invoice.objects.create(
        company=company,
        job=job,
        quote=quote,
        number=settings.generate_invoice_number(),
        status="issued",
        currency=currency.code,
        tax_rate=Decimal("10.00"),
        due_date=timezone.now(),
        created_by=owner,
    )
    InvoiceLineItem.objects.create(
        company=company,
        invoice=invoice,
        description="Seeded invoice line",
        quantity=Decimal("1.00"),
        unit_price=Decimal("875.00"),
        unit="EA",
    )
    Payment.objects.update_or_create(
        transaction_id=f"seed-{company.id}-deposit",
        defaults={
            "company": company,
            "quote": quote,
            "invoice": invoice,
            "amount": Decimal("200.00"),
            "payment_type": "deposit",
            "status": "pending",
            "payment_method": "bank_transfer",
            "customer_email": customer.email,
            "customer_name": customer.name,
        },
    )

    bank = BankAccount.objects.create(
        company=company,
        name="Main Operating",
        bank_name="Seed Bank",
        account_number=f"{company.id:04d}0001",
        balance=Decimal("12000.00"),
    )
    supplier_invoice_1 = SupplierInvoice.objects.create(
        company=company,
        supplier=supplier,
        good_receiving=receiving,
        job=job,
        invoice_number=f"SUP-{company.id}-001",
        total_amount=Decimal("130.00"),
        status="unpaid",
    )
    supplier_invoice_2 = SupplierInvoice.objects.create(
        company=company,
        supplier=supplier,
        job=job,
        invoice_number=f"SUP-{company.id}-002",
        total_amount=Decimal("95.00"),
        status="unpaid",
    )
    supplier_payment = SupplierPayment.objects.create(
        company=company,
        payment_type="supplier",
        bank_account=bank,
        amount=Decimal("225.00"),
        created_by=owner,
        notes="Seed supplier payment",
    )
    SupplierPaymentAllocation.objects.create(
        payment=supplier_payment,
        supplier_invoice=supplier_invoice_1,
        amount=Decimal("130.00"),
    )
    SupplierPaymentAllocation.objects.create(
        payment=supplier_payment,
        supplier_invoice=supplier_invoice_2,
        amount=Decimal("95.00"),
    )
    supplier_payment.verify(user=owner)

    return {
        "customer": customer,
        "secondary_customer": secondary_customer,
        "job": job,
        "secondary_job": secondary_job,
        "supplier": supplier,
        "stock_item": stock_item,
        "po": po,
        "quote": quote,
        "invoice": invoice,
    }


class Command(BaseCommand):
    help = (
        "Seed deterministic multi-company TradeBox demo data. "
        "By default this refreshes demo tenants only and preserves non-demo tenant data."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Refresh demo scope only (same safe behavior as default execution).",
        )
        parser.add_argument(
            "--reset-all",
            action="store_true",
            help="DANGEROUS: flush all database data before seeding.",
        )
        parser.add_argument(
            "--confirm-reset-all",
            action="store_true",
            help="Required together with --reset-all to acknowledge full data deletion.",
        )

    def handle(self, *args, **options):
        if options["reset_all"] and not options["confirm_reset_all"]:
            raise CommandError("--reset-all requires --confirm-reset-all.")

        if options["reset_all"]:
            self.stdout.write(self.style.WARNING("Flushing database..."))
            call_command("flush", interactive=False, verbosity=0)
        else:
            if options["reset"]:
                self.stdout.write("Refreshing demo scope (--reset) while preserving non-demo tenant data...")
            else:
                self.stdout.write("Refreshing demo scope while preserving non-demo tenant data...")
            _refresh_demo_scope(self.stdout)

        self.stdout.write("Creating currencies and payment terms...")
        usd, _ = Currency.objects.get_or_create(code="USD", defaults={"name": "US Dollar", "symbol": "$"})
        Currency.objects.get_or_create(code="EUR", defaults={"name": "Euro", "symbol": "EUR"})
        PaymentTerm.objects.get_or_create(name="COD", defaults={"days": 0})
        net30, _ = PaymentTerm.objects.get_or_create(name="Net 30", defaults={"days": 30})

        self.stdout.write("Creating companies...")
        company_a, _ = Company.objects.get_or_create(name=DEMO_COMPANY_ELECTRICAL, defaults={"country": "US"})
        company_b, _ = Company.objects.get_or_create(name=DEMO_COMPANY_PLUMBING, defaults={"country": "US"})

        self.stdout.write("Creating users and company memberships...")
        admin_user = _create_user(
            "admin@tradebox.demo",
            "Passw0rd!",
            full_name="Demo Platform Admin",
            role="owner",
            is_staff=True,
            is_superuser=True,
        )
        owner_a = _create_user(
            "owner.electrical@tradebox.demo",
            "Passw0rd!",
            full_name="Electrical Owner",
            role="owner",
            is_staff=True,
        )
        staff_a = _create_user(
            "staff.electrical@tradebox.demo",
            "Passw0rd!",
            full_name="Electrical Staff",
            role="staff",
            is_staff=True,
        )
        owner_b = _create_user(
            "owner.plumbing@tradebox.demo",
            "Passw0rd!",
            full_name="Plumbing Owner",
            role="owner",
            is_staff=True,
        )
        staff_b = _create_user(
            "staff.plumbing@tradebox.demo",
            "Passw0rd!",
            full_name="Plumbing Staff",
            role="staff",
            is_staff=True,
        )
        multi_ops = _create_user(
            "ops@tradebox.demo",
            "Passw0rd!",
            full_name="Multi Company Ops",
            role="admin",
            is_staff=True,
        )
        reseller_user = _create_user(
            "reseller.partner@tradebox.demo",
            "Passw0rd!",
            full_name="Approved Reseller Partner",
            role="admin",
            is_staff=True,
        )
        reseller_pending_user = _create_user(
            "reseller.pending@tradebox.demo",
            "Passw0rd!",
            full_name="Pending Reseller Partner",
            role="admin",
            is_staff=True,
        )
        reseller_pending_user.is_active = False
        reseller_pending_user.save(update_fields=["is_active"])

        _ensure_membership(admin_user, company_a, role="owner", is_default=True, set_active=True)
        _ensure_membership(admin_user, company_b, role="owner", is_default=False, set_active=False)
        _ensure_membership(owner_a, company_a, role="owner", is_default=True, set_active=True)
        _ensure_membership(staff_a, company_a, role="staff", is_default=True, set_active=True)
        _ensure_membership(owner_b, company_b, role="owner", is_default=True, set_active=True)
        _ensure_membership(staff_b, company_b, role="staff", is_default=True, set_active=True)
        _ensure_membership(multi_ops, company_a, role="admin", is_default=True, set_active=True)
        _ensure_membership(multi_ops, company_b, role="admin", is_default=False, set_active=False)
        _ensure_membership(reseller_user, company_a, role="admin", is_default=True, set_active=True)

        reseller_partner, _ = ResellerPartner.objects.update_or_create(
            user=reseller_user,
            defaults={
                "partner_name": "Northfield Trade Support",
                "support_email": "support@northfield-trade.demo",
                "status": "approved",
                "notes": "Seeded approved reseller partner.",
                "approved_by": admin_user,
                "approved_at": timezone.now(),
            },
        )
        ResellerCompanyLink.objects.update_or_create(
            reseller_partner=reseller_partner,
            company=company_a,
            defaults={"is_active": True},
        )
        ResellerPartner.objects.update_or_create(
            user=reseller_pending_user,
            defaults={
                "partner_name": "Pending Reseller Demo",
                "support_email": "pending-support@trade.demo",
                "status": "pending",
                "notes": "Seeded pending reseller request.",
                "approved_by": None,
                "approved_at": None,
            },
        )

        self.stdout.write("Creating communication templates...")
        for channel, key, subject, body in [
            ("email", "quote_sent", "Quote {quote_number}", "Your quote {quote_number} is ready. Total {quote_total}."),
            ("email", "invoice_issued", "Invoice {invoice_number}", "Invoice {invoice_number} issued. Total {invoice_total}."),
            ("email", "purchase_order_sent", "Purchase Order {po_number}", "PO {po_number} issued for {supplier_name}."),
            ("email", "job_card_sent", "Job Card {job_number}", "Job card assigned for {job_title}."),
            ("whatsapp", "job_card_sent", "Job Card {job_number}", "Job card assigned for {job_title}."),
            (
                "email",
                "subscription_invoice_issued",
                "Subscription Invoice {invoice_number}",
                "Subscription invoice {invoice_number} for {company_name} is due {due_date}.",
            ),
            (
                "email",
                "subscription_payment_failed",
                "Subscription Payment Failed",
                "Subscription payment failed for {company_name}. Reason: {reason}",
            ),
        ]:
            CommunicationTemplate.objects.get_or_create(
                company=None,
                template_key=key,
                channel=channel,
                locale="en",
                defaults={"subject": subject, "body_text": body, "is_active": True},
            )

        self.stdout.write("Creating seeded workflows per company...")
        data_a = _seed_company_dataset(
            company=company_a,
            owner=owner_a,
            staff=staff_a,
            currency=usd,
            payment_terms=net30,
            trade="electrical",
            sku_prefix="ELEC",
            stock_category_name="Electrical Install & Repair",
            stock_item_name="LED Panel Light Kit",
            secondary_customer_name="Northgate Logistics",
            secondary_job_title="Switchboard upgrade and safety certification",
            secondary_work_request_title="Urgent electrical repair and compliance check",
            supplier_name="Electric Supply Hub",
            customer_name="Sunrise Construction",
            work_request_title="Commercial lighting installation and rewiring",
        )
        data_b = _seed_company_dataset(
            company=company_b,
            owner=owner_b,
            staff=staff_b,
            currency=usd,
            payment_terms=net30,
            trade="plumbing",
            sku_prefix="PLUM",
            stock_category_name="Plumbing Install & Repair",
            stock_item_name="PEX Pipe Bundle",
            secondary_customer_name="Harborview Apartments",
            secondary_job_title="Hot water system replacement",
            secondary_work_request_title="Plumbing leak repair and pressure reset",
            supplier_name="Plumbing Wholesale Center",
            customer_name="Lakeside Properties",
            work_request_title="Bathroom plumbing installation and commissioning",
        )

        self.stdout.write("Configuring subscription defaults...")
        platform_company = ensure_platform_admin_company()
        CompanySubscription.objects.update_or_create(
            company=company_a,
            defaults={
                "plan_code": "growth",
                "status": "active",
                "monthly_fee": Decimal("99.00"),
                "currency": "USD",
                "billing_provider": "manual",
                "billing_contact_email": owner_a.email,
                "auto_invoicing_enabled": True,
                "auto_payment_enabled": True,
                "payment_method_token": "tok_success_company_a",
                "payment_method_brand": "Visa",
                "payment_method_last4": "4242",
            },
        )
        CompanySubscription.objects.update_or_create(
            company=company_b,
            defaults={
                "plan_code": "starter",
                "status": "active",
                "monthly_fee": Decimal("49.00"),
                "currency": "USD",
                "billing_provider": "manual",
                "billing_contact_email": owner_b.email,
                "auto_invoicing_enabled": False,
                "auto_payment_enabled": False,
            },
        )

        self.stdout.write("Creating roadmap, enhancement, and support demo records...")
        _roadmap_ops, _ = RoadmapItem.objects.get_or_create(
            title="Offline mobile job-card sync with conflict handling",
            defaults={
                "details": "Improve offline queue reliability for field teams with robust conflict resolution.",
                "status": "in_progress",
                "target_year": 2026,
                "target_quarter": "Q2",
                "is_visible_to_owners": True,
                "created_by": admin_user,
            },
        )
        roadmap_finance, _ = RoadmapItem.objects.get_or_create(
            title="Cashflow dashboard forecasting and supplier exposure",
            defaults={
                "details": "Expand dashboard projections for incoming/outgoing cash commitments.",
                "status": "planned",
                "target_year": 2026,
                "target_quarter": "Q3",
                "is_visible_to_owners": True,
                "created_by": admin_user,
            },
        )

        EnhancementRequest.objects.get_or_create(
            company=company_a,
            title="Team time tracking export for payroll",
            defaults={
                "requested_by": owner_a,
                "details": "Need per-team/per-job labor export for payroll integration.",
                "status": "submitted",
            },
        )
        EnhancementRequest.objects.get_or_create(
            company=company_b,
            title="Recurring maintenance job templates",
            defaults={
                "requested_by": owner_b,
                "details": "Allow recurring monthly/quarterly service templates for repeat clients.",
                "status": "planned",
                "roadmap_item": roadmap_finance,
                "review_notes": "Accepted and planned for implementation.",
                "reviewed_by": admin_user,
                "reviewed_at": timezone.now(),
            },
        )

        ticket_a, _ = SupportTicket.objects.get_or_create(
            company=company_a,
            subject="Unable to upload site evidence on weak mobile signal",
            defaults={
                "description": "Team can queue updates but evidence upload fails intermittently in low coverage areas.",
                "priority": "high",
                "status": "waiting_support",
                "created_by": owner_a,
                "reseller_partner": reseller_partner,
            },
        )
        SupportTicketMessage.objects.get_or_create(
            ticket=ticket_a,
            company=company_a,
            author=owner_a,
            message="Issue observed on two different Android devices this week.",
            defaults={"is_internal": False},
        )
        SupportTicketMessage.objects.get_or_create(
            ticket=ticket_a,
            company=company_a,
            author=reseller_user,
            message="Investigating sync logs and attachment size constraints.",
            defaults={"is_internal": False},
        )

        ticket_b, _ = SupportTicket.objects.get_or_create(
            company=company_b,
            subject="Need help configuring operational payments flow",
            defaults={
                "description": "Finance user needs guidance on customer receipts and supplier settlement process.",
                "priority": "normal",
                "status": "open",
                "created_by": owner_b,
            },
        )
        SupportTicketMessage.objects.get_or_create(
            ticket=ticket_b,
            company=company_b,
            author=owner_b,
            message="Requesting walkthrough for finance toggle panels and payment verification.",
            defaults={"is_internal": False},
        )

        self.stdout.write(self.style.SUCCESS("TradeBox multi-company test data seeded successfully."))
        self.stdout.write("Login credentials:")
        self.stdout.write("  admin@tradebox.demo / Passw0rd! (superuser, both companies)")
        self.stdout.write("  owner.electrical@tradebox.demo / Passw0rd! (Company A)")
        self.stdout.write("  staff.electrical@tradebox.demo / Passw0rd! (Company A)")
        self.stdout.write("  owner.plumbing@tradebox.demo / Passw0rd! (Company B)")
        self.stdout.write("  staff.plumbing@tradebox.demo / Passw0rd! (Company B)")
        self.stdout.write("  ops@tradebox.demo / Passw0rd! (Company A + Company B switchable)")
        self.stdout.write("  reseller.partner@tradebox.demo / Passw0rd! (approved reseller, Company A linked)")
        self.stdout.write("  reseller.pending@tradebox.demo / Passw0rd! (pending reseller registration)")
        self.stdout.write(f"Company A: {company_a.name} (id={company_a.id})")
        self.stdout.write(
            f"  PO: {data_a['po'].po_number} | Quote: {data_a['quote'].number} | Invoice: {data_a['invoice'].number}"
        )
        self.stdout.write(f"  Secondary job: {data_a['secondary_job'].title}")
        self.stdout.write(f"Company B: {company_b.name} (id={company_b.id})")
        self.stdout.write(
            f"  PO: {data_b['po'].po_number} | Quote: {data_b['quote'].number} | Invoice: {data_b['invoice'].number}"
        )
        self.stdout.write(f"  Secondary job: {data_b['secondary_job'].title}")
        self.stdout.write(f"Platform Owner Company: {platform_company.name} (id={platform_company.id})")
        self.stdout.write(f"Roadmap items seeded: {RoadmapItem.objects.count()}")
        self.stdout.write(f"Support tickets seeded: {SupportTicket.objects.count()}")
