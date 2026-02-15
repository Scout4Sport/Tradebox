from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Dict, Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.models import UserCompanyMembership

from .communications import deliver_communication, queue_delivery
from .models import (
    BankAccount,
    Company,
    CompanyFeatureSettings,
    CompanySettings,
    CompanySubscription,
    Currency,
    Customer,
    Invoice,
    InvoiceLineItem,
    Job,
    QuotePaymentConfig,
    SubscriptionCharge,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
    SupplierPaymentAllocation,
)


DEFAULT_PLAN_PRICING: Dict[str, Decimal] = {
    "starter": Decimal("49.00"),
    "growth": Decimal("99.00"),
    "enterprise": Decimal("199.00"),
    "platform_admin": Decimal("0.00"),
}


def month_anchor(value: date) -> date:
    return value.replace(day=1)


def last_day_of_month(value: date) -> date:
    next_month = value.replace(day=28) + timedelta(days=4)
    return next_month - timedelta(days=next_month.day)


def is_last_day_of_month(value: date) -> bool:
    return value == last_day_of_month(value)


def normalize_plan_code(plan_code: str) -> str:
    code = (plan_code or "starter").strip().lower()
    return code if code in DEFAULT_PLAN_PRICING else "starter"


def resolve_monthly_fee(plan_code: str, explicit_fee: Optional[Decimal] = None) -> Decimal:
    if explicit_fee is not None and explicit_fee > Decimal("0.00"):
        return explicit_fee.quantize(Decimal("0.01"))
    code = normalize_plan_code(plan_code)
    return DEFAULT_PLAN_PRICING.get(code, DEFAULT_PLAN_PRICING["starter"])


def _default_currency_code() -> str:
    currency = Currency.objects.filter(code="USD").first() or Currency.objects.first()
    if currency:
        return currency.code
    currency = Currency.objects.create(code="USD", name="US Dollar", symbol="$")
    return currency.code


@transaction.atomic
def ensure_platform_admin_company() -> Company:
    platform_name = (getattr(settings, "PLATFORM_ADMIN_COMPANY_NAME", "") or "TradeBox Platform Admin").strip()
    company, created = Company.objects.get_or_create(
        name=platform_name,
        defaults={
            "country": "",
            "is_platform_owner": True,
            "subscription_status": "active",
            "is_locked": False,
            "lock_reason": "",
        },
    )

    updates = []
    if not company.is_platform_owner:
        company.is_platform_owner = True
        updates.append("is_platform_owner")
    if company.is_locked:
        company.is_locked = False
        company.lock_reason = ""
        company.locked_at = None
        updates.extend(["is_locked", "lock_reason", "locked_at"])
    if company.subscription_status != "active":
        company.subscription_status = "active"
        updates.append("subscription_status")
    if updates:
        company.save(update_fields=sorted(set(updates)))

    currency_code = _default_currency_code()
    currency = Currency.objects.filter(code=currency_code).first()
    CompanySettings.objects.get_or_create(
        company=company,
        defaults={"default_currency": currency},
    )
    QuotePaymentConfig.objects.get_or_create(company=company)
    CompanyFeatureSettings.objects.get_or_create(company=company)
    CompanySubscription.objects.get_or_create(
        company=company,
        defaults={
            "plan_code": "platform_admin",
            "status": "active",
            "monthly_fee": Decimal("0.00"),
            "currency": currency_code,
            "billing_provider": "internal",
            "auto_invoicing_enabled": False,
            "auto_payment_enabled": False,
        },
    )
    BankAccount.objects.get_or_create(
        company=company,
        name="Platform Subscription Collections",
        defaults={
            "bank_name": "TradeBox Platform",
            "account_number": "PLATFORM-COLLECTIONS",
            "balance": Decimal("0.00"),
        },
    )
    return company


def get_company_owner_contact(company: Company) -> str:
    membership = (
        UserCompanyMembership.objects.filter(company=company, is_active=True)
        .select_related("user")
        .order_by("-is_default", "created_at")
        .first()
    )
    if membership and membership.user and membership.user.email:
        return membership.user.email
    user = company.users.order_by("id").first()
    return user.email if user and user.email else ""


def ensure_company_subscription_defaults(subscription: CompanySubscription) -> CompanySubscription:
    changed = []
    if not subscription.currency:
        subscription.currency = _default_currency_code()
        changed.append("currency")
    if not subscription.billing_contact_email:
        contact = get_company_owner_contact(subscription.company)
        if contact:
            subscription.billing_contact_email = contact
            changed.append("billing_contact_email")
    if subscription.monthly_fee is None:
        subscription.monthly_fee = resolve_monthly_fee(subscription.plan_code)
        changed.append("monthly_fee")
    if changed:
        subscription.save(update_fields=changed + ["updated_at"])
    return subscription


def _due_datetime(due_date: date):
    naive = datetime.combine(due_date, time(23, 59, 59))
    if timezone.is_naive(naive):
        return timezone.make_aware(naive)
    return naive


def _ensure_platform_customer_and_job(
    platform_company: Company,
    tenant_company: Company,
    contact_email: str,
) -> Tuple[Customer, Job]:
    customer, _ = Customer.objects.get_or_create(
        company=platform_company,
        name=tenant_company.name,
        defaults={
            "email": contact_email or "",
            "payment_terms": "cod",
        },
    )
    if contact_email and customer.email != contact_email:
        customer.email = contact_email
        customer.save(update_fields=["email"])

    job_title = f"Subscription - {tenant_company.name}"
    job, _ = Job.objects.get_or_create(
        company=platform_company,
        customer=customer,
        title=job_title,
        defaults={
            "description": "TradeBox monthly subscription billing job.",
            "status": "booked",
        },
    )
    if job.customer_id != customer.id:
        job.customer = customer
        job.save(update_fields=["customer"])
    return customer, job


def _ensure_tenant_platform_supplier(tenant_company: Company, platform_company: Company) -> Supplier:
    tenant_currency = None
    try:
        tenant_currency = tenant_company.settings.default_currency
    except Exception:
        tenant_currency = None
    tenant_currency = tenant_currency or Currency.objects.filter(code="USD").first() or Currency.objects.first()
    supplier, _ = Supplier.objects.get_or_create(
        company=tenant_company,
        name=platform_company.name,
        defaults={
            "email": getattr(settings, "PLATFORM_SUPPORT_EMAIL", "support@tradebox.local"),
            "currency": tenant_currency,
        },
    )
    if tenant_currency and supplier.currency_id != tenant_currency.code:
        supplier.currency = tenant_currency
        supplier.save(update_fields=["currency"])
    return supplier


@transaction.atomic
def create_or_get_monthly_charge(
    subscription: CompanySubscription,
    platform_company: Company,
    billing_day: date,
) -> Tuple[SubscriptionCharge, bool]:
    period = month_anchor(billing_day)
    due_day = last_day_of_month(billing_day)
    charge, created = SubscriptionCharge.objects.get_or_create(
        subscription=subscription,
        billing_period=period,
        defaults={
            "company": subscription.company,
            "platform_company": platform_company,
            "due_date": due_day,
            "currency": subscription.currency or _default_currency_code(),
            "amount": subscription.monthly_fee or resolve_monthly_fee(subscription.plan_code),
            "status": "pending",
            "auto_invoicing_enabled": bool(subscription.auto_invoicing_enabled),
            "auto_payment_enabled": bool(subscription.auto_payment_enabled),
        },
    )
    if not created:
        updates = []
        expected_amount = subscription.monthly_fee or resolve_monthly_fee(subscription.plan_code)
        expected_currency = subscription.currency or _default_currency_code()
        if charge.amount != expected_amount:
            charge.amount = expected_amount
            updates.append("amount")
        if charge.currency != expected_currency:
            charge.currency = expected_currency
            updates.append("currency")
        if charge.auto_invoicing_enabled != bool(subscription.auto_invoicing_enabled):
            charge.auto_invoicing_enabled = bool(subscription.auto_invoicing_enabled)
            updates.append("auto_invoicing_enabled")
        if charge.auto_payment_enabled != bool(subscription.auto_payment_enabled):
            charge.auto_payment_enabled = bool(subscription.auto_payment_enabled)
            updates.append("auto_payment_enabled")
        if updates:
            charge.save(update_fields=updates + ["updated_at"])
    return charge, created


@transaction.atomic
def issue_subscription_documents(charge: SubscriptionCharge, requested_by=None) -> SubscriptionCharge:
    subscription = charge.subscription
    company = subscription.company
    platform_company = charge.platform_company
    settings_obj, _ = CompanySettings.objects.get_or_create(
        company=platform_company,
        defaults={"default_currency": Currency.objects.filter(code=_default_currency_code()).first()},
    )
    billing_email = subscription.billing_contact_email or get_company_owner_contact(company)
    customer, job = _ensure_platform_customer_and_job(platform_company, company, billing_email)

    if not charge.platform_invoice_id:
        invoice = Invoice.objects.create(
            company=platform_company,
            job=job,
            number=settings_obj.generate_invoice_number(),
            status="issued",
            currency=charge.currency,
            tax_rate=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            due_date=_due_datetime(charge.due_date),
            notes=(
                f"TradeBox monthly subscription charge for {company.name} "
                f"({charge.billing_period.strftime('%Y-%m')})."
            ),
            created_by=requested_by if getattr(requested_by, "is_authenticated", False) else None,
        )
        InvoiceLineItem.objects.create(
            company=platform_company,
            invoice=invoice,
            description=f"TradeBox subscription ({subscription.plan_code}) {charge.billing_period.strftime('%B %Y')}",
            quantity=Decimal("1.00"),
            unit_price=charge.amount,
            unit="MON",
        )
        charge.platform_invoice = invoice
        charge.status = "invoiced"
        charge.save(update_fields=["platform_invoice", "status", "updated_at"])

    if charge.auto_invoicing_enabled and not charge.tenant_supplier_invoice_id:
        supplier = _ensure_tenant_platform_supplier(company, platform_company)
        supplier_invoice = SupplierInvoice.objects.create(
            company=company,
            supplier=supplier,
            invoice_number=charge.platform_invoice.number if charge.platform_invoice_id else "",
            total_amount=charge.amount,
            status="unpaid",
        )
        charge.tenant_supplier_invoice = supplier_invoice
        charge.save(update_fields=["tenant_supplier_invoice", "updated_at"])

    now = timezone.now()
    subscription.last_invoiced_period = charge.billing_period
    subscription.last_invoice_at = now
    subscription.save(update_fields=["last_invoiced_period", "last_invoice_at", "updated_at"])

    if billing_email:
        delivery = queue_delivery(
            company=platform_company,
            channel="email",
            to_address=billing_email,
            to_name=company.name,
            template_key="subscription_invoice_issued",
            subject=f"TradeBox subscription invoice {charge.platform_invoice.number if charge.platform_invoice_id else ''}",
            body=(
                "Company: {company_name}\n"
                "Billing period: {billing_period}\n"
                "Amount: {amount} {currency}\n"
                "Invoice: {invoice_number}\n"
                "Due date: {due_date}"
            ),
            context={
                "company_name": company.name,
                "billing_period": charge.billing_period.strftime("%Y-%m"),
                "amount": str(charge.amount),
                "currency": charge.currency,
                "invoice_number": charge.platform_invoice.number if charge.platform_invoice_id else "",
                "due_date": str(charge.due_date),
            },
            related_model="subscription_charge",
            related_id=str(charge.id),
            requested_by=requested_by if getattr(requested_by, "is_authenticated", False) else None,
        )
        deliver_communication(delivery)

    return charge


def _simulate_gateway_payment(subscription: CompanySubscription, amount: Decimal) -> Tuple[bool, str, str]:
    if not subscription.auto_payment_enabled:
        return False, "", "Auto-payment is disabled."
    token = (subscription.payment_method_token or "").strip()
    if not token:
        return False, "", "No payment method token is configured."
    lower_token = token.lower()
    if "fail" in lower_token:
        return False, "", "Payment gateway declined the transaction."
    ref = f"mockgw-{subscription.company_id}-{int(timezone.now().timestamp())}"
    if amount <= Decimal("0.00"):
        return False, "", "Invalid payment amount."
    return True, ref, ""


@transaction.atomic
def apply_successful_subscription_payment(
    charge: SubscriptionCharge,
    gateway_reference: str,
    requested_by=None,
):
    subscription = charge.subscription
    company = subscription.company
    platform_invoice = charge.platform_invoice
    if not platform_invoice:
        raise ValueError("Platform invoice is required before applying payment.")

    platform_company = charge.platform_company
    platform_bank = BankAccount.objects.filter(company=platform_company).order_by("id").first()
    if not platform_bank:
        platform_bank = BankAccount.objects.create(
            company=platform_company,
            name="Platform Subscription Collections",
            bank_name="TradeBox Platform",
            account_number="PLATFORM-COLLECTIONS",
            balance=Decimal("0.00"),
        )
    platform_customer = platform_invoice.job.customer
    platform_payment = SupplierPayment.objects.create(
        company=platform_company,
        payment_type="customer",
        customer=platform_customer,
        bank_account=platform_bank,
        amount=charge.amount,
        payment_reference=gateway_reference,
        created_by=requested_by if getattr(requested_by, "is_authenticated", False) else None,
        notes=f"Subscription auto-payment for {company.name}",
    )
    SupplierPaymentAllocation.objects.create(
        payment=platform_payment,
        customer_invoice=platform_invoice,
        amount=charge.amount,
    )
    platform_payment.verify(user=requested_by if getattr(requested_by, "is_authenticated", False) else None)

    if charge.tenant_supplier_invoice_id:
        tenant_payment = SupplierPayment.objects.create(
            company=company,
            payment_type="supplier",
            supplier_invoice=charge.tenant_supplier_invoice,
            amount=charge.amount,
            payment_reference=gateway_reference,
            created_by=requested_by if getattr(requested_by, "is_authenticated", False) else None,
            notes="Subscription supplier invoice settlement via auto-payment.",
        )
        tenant_payment.verify(user=requested_by if getattr(requested_by, "is_authenticated", False) else None)

    now = timezone.now()
    charge.status = "paid"
    charge.payment_attempts = (charge.payment_attempts or 0) + 1
    charge.last_payment_attempt_at = now
    charge.last_payment_reference = gateway_reference or ""
    charge.last_payment_error = ""
    charge.save(
        update_fields=[
            "status",
            "payment_attempts",
            "last_payment_attempt_at",
            "last_payment_reference",
            "last_payment_error",
            "updated_at",
        ]
    )

    subscription.status = "active"
    subscription.failed_payment_attempts = 0
    subscription.last_payment_at = now
    subscription.last_payment_failure_at = None
    subscription.last_payment_failure_reason = ""
    subscription.write_access_grace_until = None
    subscription.manual_grace_extended_until = None
    subscription.save(
        update_fields=[
            "status",
            "failed_payment_attempts",
            "last_payment_at",
            "last_payment_failure_at",
            "last_payment_failure_reason",
            "write_access_grace_until",
            "manual_grace_extended_until",
            "updated_at",
        ]
    )

    company.is_locked = False
    company.subscription_status = "active"
    company.lock_reason = ""
    company.locked_at = None
    company.save(update_fields=["is_locked", "subscription_status", "lock_reason", "locked_at"])


@transaction.atomic
def apply_failed_subscription_payment(
    charge: SubscriptionCharge,
    reason: str,
    requested_by=None,
):
    subscription = charge.subscription
    company = subscription.company
    now = timezone.now()

    charge.payment_attempts = (charge.payment_attempts or 0) + 1
    charge.last_payment_attempt_at = now
    charge.last_payment_error = (reason or "Payment failed").strip()
    charge.status = "failed" if charge.due_date > timezone.localdate() else "past_due"
    charge.save(
        update_fields=[
            "payment_attempts",
            "last_payment_attempt_at",
            "last_payment_error",
            "status",
            "updated_at",
        ]
    )

    subscription.status = "past_due"
    subscription.failed_payment_attempts = (subscription.failed_payment_attempts or 0) + 1
    subscription.last_payment_failure_at = now
    subscription.last_payment_failure_reason = charge.last_payment_error
    subscription.save(
        update_fields=[
            "status",
            "failed_payment_attempts",
            "last_payment_failure_at",
            "last_payment_failure_reason",
            "updated_at",
        ]
    )

    enforce_company_subscription_access(subscription)

    billing_email = subscription.billing_contact_email or get_company_owner_contact(company)
    if billing_email:
        delivery = queue_delivery(
            company=charge.platform_company,
            channel="email",
            to_address=billing_email,
            to_name=company.name,
            template_key="subscription_payment_failed",
            subject=f"TradeBox subscription payment failed for {company.name}",
            body=(
                "Company: {company_name}\n"
                "Billing period: {billing_period}\n"
                "Amount: {amount} {currency}\n"
                "Reason: {reason}\n"
                "Please complete payment to avoid access interruption."
            ),
            context={
                "company_name": company.name,
                "billing_period": charge.billing_period.strftime("%Y-%m"),
                "amount": str(charge.amount),
                "currency": charge.currency,
                "reason": charge.last_payment_error,
            },
            related_model="subscription_charge",
            related_id=str(charge.id),
            requested_by=requested_by if getattr(requested_by, "is_authenticated", False) else None,
        )
        deliver_communication(delivery)


def enforce_company_subscription_access(subscription: CompanySubscription):
    company = subscription.company
    if company.is_platform_owner:
        if company.is_locked or company.subscription_status != "active":
            company.is_locked = False
            company.subscription_status = "active"
            company.lock_reason = ""
            company.locked_at = None
            company.save(update_fields=["is_locked", "subscription_status", "lock_reason", "locked_at"])
        return

    now = timezone.now()
    if subscription.status in {"active", "trialing"}:
        company.is_locked = False
        company.subscription_status = "active"
        company.lock_reason = ""
        company.locked_at = None
        company.save(update_fields=["is_locked", "subscription_status", "lock_reason", "locked_at"])
        return

    if subscription.status == "past_due" and subscription.can_write:
        company.is_locked = False
        company.subscription_status = "past_due"
        company.lock_reason = f"Grace access ends {subscription.effective_grace_until.strftime('%Y-%m-%d %H:%M')}"
        company.locked_at = None
        company.save(update_fields=["is_locked", "subscription_status", "lock_reason", "locked_at"])
        return

    company.is_locked = True
    if subscription.status == "past_due":
        company.subscription_status = "past_due"
    elif subscription.status == "canceled":
        company.subscription_status = "canceled"
    else:
        company.subscription_status = "locked"
    company.lock_reason = "Subscription payment outstanding."
    if not company.locked_at:
        company.locked_at = now
    company.save(update_fields=["is_locked", "subscription_status", "lock_reason", "locked_at"])


@transaction.atomic
def extend_subscription_grace_week(subscription: CompanySubscription) -> CompanySubscription:
    now = timezone.now()
    base = now
    if subscription.manual_grace_extended_until and subscription.manual_grace_extended_until > now:
        base = subscription.manual_grace_extended_until
    subscription.manual_grace_extended_until = base + timedelta(days=7)
    if subscription.status not in {"active", "trialing"}:
        subscription.status = "past_due"
    subscription.save(update_fields=["manual_grace_extended_until", "status", "updated_at"])
    enforce_company_subscription_access(subscription)
    return subscription


def process_subscription_cycle(
    *,
    run_date: Optional[date] = None,
    force_generate: bool = False,
    process_payments: bool = True,
    dry_run: bool = False,
    requested_by=None,
):
    billing_day = run_date or timezone.localdate()
    platform_company = ensure_platform_admin_company()
    can_generate = force_generate or is_last_day_of_month(billing_day)

    subscriptions = (
        CompanySubscription.objects.select_related("company")
        .exclude(company__is_platform_owner=True)
        .exclude(status="canceled")
        .order_by("company__id")
    )

    summary = {
        "billing_day": str(billing_day),
        "subscriptions_scanned": 0,
        "charges_created": 0,
        "documents_issued": 0,
        "payments_succeeded": 0,
        "payments_failed": 0,
        "locked_companies": 0,
        "grace_companies": 0,
        "active_companies": 0,
    }

    for subscription in subscriptions:
        summary["subscriptions_scanned"] += 1
        ensure_company_subscription_defaults(subscription)

        charge = None
        if can_generate and subscription.status in {"trialing", "active", "past_due"}:
            if dry_run:
                preview_period = month_anchor(billing_day)
                charge = subscription.charges.filter(billing_period=preview_period).first()
                created = charge is None
                if created:
                    summary["charges_created"] += 1
            else:
                charge, created = create_or_get_monthly_charge(subscription, platform_company, billing_day)
                if created:
                    summary["charges_created"] += 1
                if created or not charge.platform_invoice_id:
                    issue_subscription_documents(charge, requested_by=requested_by)
                    summary["documents_issued"] += 1

        if process_payments and not dry_run:
            open_charges = (
                subscription.charges.filter(
                    due_date__lte=billing_day,
                    status__in=["pending", "invoiced", "payment_processing", "failed", "past_due"],
                )
                .order_by("due_date", "id")
            )
            for open_charge in open_charges:
                if open_charge.status == "paid":
                    continue
                if not open_charge.platform_invoice_id:
                    issue_subscription_documents(open_charge, requested_by=requested_by)

                if subscription.auto_payment_enabled:
                    success, reference, error = _simulate_gateway_payment(subscription, open_charge.amount)
                    if success:
                        apply_successful_subscription_payment(open_charge, reference, requested_by=requested_by)
                        summary["payments_succeeded"] += 1
                    else:
                        apply_failed_subscription_payment(open_charge, error, requested_by=requested_by)
                        summary["payments_failed"] += 1
                else:
                    if subscription.status != "past_due":
                        subscription.status = "past_due"
                        subscription.save(update_fields=["status", "updated_at"])
                    if open_charge.status not in {"past_due", "failed"}:
                        open_charge.status = "past_due"
                        open_charge.save(update_fields=["status", "updated_at"])

        if not dry_run:
            enforce_company_subscription_access(subscription)
        company = subscription.company
        if company.is_locked:
            summary["locked_companies"] += 1
        elif company.subscription_status == "past_due":
            summary["grace_companies"] += 1
        else:
            summary["active_companies"] += 1

    return summary
