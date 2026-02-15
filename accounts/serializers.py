from rest_framework import serializers
from django.utils import timezone
from decimal import Decimal

from core.models import Company, CompanyFeatureSettings, CompanySettings, CompanySubscription, Currency, PaymentTerm, QuotePaymentConfig
from .models import (
    CompanyOnboardingRequest,
    ResellerCompanyLink,
    ResellerPartner,
    User,
    UserCompanyMembership,
)
from core.subscriptions import DEFAULT_PLAN_PRICING, normalize_plan_code, resolve_monthly_fee

REGISTRATION_PLAN_CHOICES = [code for code in sorted(DEFAULT_PLAN_PRICING.keys()) if code != "platform_admin"]


class PublicCompanyOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name", "country", "subscription_status", "is_locked")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    company_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        write_only=True,
        allow_empty=False,
        help_text="One or more company IDs to request access to.",
    )
    default_company_id = serializers.IntegerField(write_only=True, required=False, min_value=1)

    class Meta:
        model = User
        fields = ("email", "full_name", "password", "company_ids", "default_company_id")

    def validate_company_ids(self, value):
        ids = sorted(set(int(v) for v in value))
        companies = list(Company.objects.filter(id__in=ids))
        if len(companies) != len(ids):
            raise serializers.ValidationError("One or more selected companies do not exist.")
        return ids

    def validate(self, attrs):
        company_ids = attrs.get("company_ids") or []
        default_company_id = attrs.get("default_company_id")
        if default_company_id and default_company_id not in company_ids:
            raise serializers.ValidationError({"default_company_id": "Default company must be part of company_ids."})
        return attrs

    def create(self, validated_data):
        company_ids = validated_data.pop("company_ids", [])
        default_company_id = validated_data.pop("default_company_id", None) or company_ids[0]
        password = validated_data.pop("password")
        user = User.objects.create_user(
            password=password,
            role="staff",
            is_active=False,
            is_staff=False,
            **validated_data,
        )
        user.company_id = default_company_id
        user.save(update_fields=["company"])

        for company_id in company_ids:
            UserCompanyMembership.objects.create(
                user=user,
                company_id=company_id,
                role="staff",
                is_active=False,
                is_default=(company_id == default_company_id),
            )
        return user


class CompanyRegistrationSerializer(serializers.Serializer):
    owner_email = serializers.EmailField()
    owner_full_name = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True, min_length=8)
    company_name = serializers.CharField(max_length=200)
    country = serializers.CharField(max_length=100, required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    reseller_partner_id = serializers.IntegerField(required=False, min_value=1)
    plan_code = serializers.ChoiceField(choices=REGISTRATION_PLAN_CHOICES, default="starter")
    monthly_fee = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    billing_contact_email = serializers.EmailField(required=False, allow_blank=True)
    auto_invoicing_enabled = serializers.BooleanField(required=False, default=False)
    auto_payment_enabled = serializers.BooleanField(required=False, default=False)
    payment_method_token = serializers.CharField(required=False, allow_blank=True, write_only=True, max_length=255)
    payment_method_brand = serializers.CharField(required=False, allow_blank=True, max_length=40)
    payment_method_last4 = serializers.CharField(required=False, allow_blank=True, max_length=4)

    def validate_owner_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    def validate(self, attrs):
        auto_payment_enabled = bool(attrs.get("auto_payment_enabled", False))
        token = (attrs.get("payment_method_token") or "").strip()
        last4 = (attrs.get("payment_method_last4") or "").strip()
        if auto_payment_enabled and not token:
            raise serializers.ValidationError({"payment_method_token": "Payment method token is required for auto payment."})
        if last4 and (len(last4) != 4 or not last4.isdigit()):
            raise serializers.ValidationError({"payment_method_last4": "Last 4 must be exactly four digits."})
        reseller_partner_id = attrs.get("reseller_partner_id")
        if reseller_partner_id:
            exists = ResellerPartner.objects.filter(id=reseller_partner_id, status="approved").exists()
            if not exists:
                raise serializers.ValidationError({"reseller_partner_id": "Approved reseller partner not found."})
        return attrs

    def create(self, validated_data):
        owner_email = validated_data["owner_email"].lower()
        owner_full_name = validated_data["owner_full_name"]
        password = validated_data["password"]
        company_name = validated_data["company_name"]
        country = validated_data.get("country", "")
        notes = validated_data.get("notes", "")
        plan_code = normalize_plan_code(validated_data.get("plan_code", "starter"))
        monthly_fee = validated_data.get("monthly_fee")
        resolved_monthly_fee = resolve_monthly_fee(plan_code, explicit_fee=monthly_fee if monthly_fee is not None else None)
        billing_contact_email = (validated_data.get("billing_contact_email") or owner_email).strip().lower()
        auto_invoicing_enabled = bool(validated_data.get("auto_invoicing_enabled", False))
        auto_payment_enabled = bool(validated_data.get("auto_payment_enabled", False))
        payment_method_token = (validated_data.get("payment_method_token") or "").strip()
        payment_method_brand = (validated_data.get("payment_method_brand") or "").strip()
        payment_method_last4 = (validated_data.get("payment_method_last4") or "").strip()
        reseller_partner_id = validated_data.get("reseller_partner_id")

        user = User.objects.create_user(
            email=owner_email,
            full_name=owner_full_name,
            password=password,
            role="owner",
            is_active=False,
            is_staff=False,
        )
        request = CompanyOnboardingRequest.objects.create(
            company_name=company_name,
            country=country,
            notes=notes,
            subscription_request={
                "plan_code": plan_code,
                "monthly_fee": str(resolved_monthly_fee.quantize(Decimal("0.01"))),
                "billing_contact_email": billing_contact_email,
                "auto_invoicing_enabled": auto_invoicing_enabled,
                "auto_payment_enabled": auto_payment_enabled,
                "payment_method_token": payment_method_token,
                "payment_method_brand": payment_method_brand,
                "payment_method_last4": payment_method_last4,
                "reseller_partner_id": reseller_partner_id,
            },
            requested_by=user,
            status="pending",
        )
        return request


class ResellerRegistrationSerializer(serializers.Serializer):
    owner_email = serializers.EmailField()
    owner_full_name = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True, min_length=8)
    partner_name = serializers.CharField(max_length=200)
    support_email = serializers.EmailField()
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_owner_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value.lower()

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data["owner_email"].lower(),
            full_name=validated_data["owner_full_name"],
            password=validated_data["password"],
            role="admin",
            is_active=False,
            is_staff=True,
        )
        partner = ResellerPartner.objects.create(
            user=user,
            partner_name=validated_data["partner_name"],
            support_email=validated_data["support_email"],
            notes=validated_data.get("notes", ""),
            status="pending",
        )
        return partner


class MembershipLiteSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = UserCompanyMembership
        fields = ("id", "company", "company_name", "role", "is_active", "is_default", "created_at")
        read_only_fields = ("id", "company_name", "created_at")


class UserMaintenanceSerializer(serializers.ModelSerializer):
    memberships = MembershipLiteSerializer(many=True, read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "company",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
            "date_joined",
            "memberships",
        )
        read_only_fields = ("id", "email", "date_joined", "memberships")


class CompanyMaintenanceSerializer(serializers.ModelSerializer):
    operational_status = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = (
            "id",
            "name",
            "country",
            "is_platform_owner",
            "subscription_status",
            "is_locked",
            "locked_at",
            "lock_reason",
            "created_at",
            "operational_status",
        )
        read_only_fields = ("id", "created_at", "operational_status")

    def get_operational_status(self, obj):
        if obj.is_platform_owner:
            return "platform_owner"
        if obj.is_locked and obj.subscription_status == "past_due":
            return "on_hold_non_payment"
        if obj.subscription_status == "past_due":
            return "on_hold_non_payment"
        if obj.is_locked and obj.subscription_status == "locked":
            return "locked"
        if obj.subscription_status == "canceled":
            return "canceled"
        return "active"


class AccessRequestSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    company_name = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = UserCompanyMembership
        fields = (
            "id",
            "user",
            "user_email",
            "user_name",
            "company",
            "company_name",
            "role",
            "is_active",
            "is_default",
            "created_at",
        )
        read_only_fields = fields


class CompanyOnboardingRequestSerializer(serializers.ModelSerializer):
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True)
    reviewed_by_email = serializers.CharField(source="reviewed_by.email", read_only=True)
    company_name_resolved = serializers.CharField(source="company.name", read_only=True)

    class Meta:
        model = CompanyOnboardingRequest
        fields = (
            "id",
            "company_name",
            "country",
            "notes",
            "subscription_request",
            "status",
            "requested_by",
            "requested_by_email",
            "company",
            "company_name_resolved",
            "reviewed_by",
            "reviewed_by_email",
            "reviewed_at",
            "decision_notes",
            "created_at",
            "updated_at",
        )


class ResellerPartnerSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = ResellerPartner
        fields = (
            "id",
            "user",
            "user_email",
            "user_name",
            "partner_name",
            "support_email",
            "status",
            "notes",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "user",
            "user_email",
            "user_name",
            "status",
            "approved_by",
            "approved_at",
            "created_at",
            "updated_at",
        )


class ResellerCompanyLinkSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True)
    reseller_name = serializers.CharField(source="reseller_partner.partner_name", read_only=True)

    class Meta:
        model = ResellerCompanyLink
        fields = (
            "id",
            "reseller_partner",
            "reseller_name",
            "company",
            "company_name",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "reseller_name", "company_name", "created_at", "updated_at")


def activate_onboarding_request(onboarding_request, reviewer, decision_notes=""):
    if onboarding_request.status != "pending":
        raise ValueError("Only pending requests can be approved.")
    sub_req = onboarding_request.subscription_request or {}
    plan_code = normalize_plan_code(sub_req.get("plan_code", "starter"))
    monthly_fee_raw = sub_req.get("monthly_fee")
    explicit_fee = None
    if monthly_fee_raw not in (None, "", "null"):
        try:
            explicit_fee = Decimal(str(monthly_fee_raw))
        except Exception:
            explicit_fee = None
    monthly_fee = resolve_monthly_fee(plan_code, explicit_fee=explicit_fee)
    billing_contact_email = (sub_req.get("billing_contact_email") or onboarding_request.requested_by.email or "").strip().lower()
    auto_invoicing_enabled = bool(sub_req.get("auto_invoicing_enabled", False))
    auto_payment_enabled = bool(sub_req.get("auto_payment_enabled", False))
    payment_method_token = (sub_req.get("payment_method_token") or "").strip()
    payment_method_brand = (sub_req.get("payment_method_brand") or "").strip()
    payment_method_last4 = (sub_req.get("payment_method_last4") or "").strip()
    reseller_partner_id = sub_req.get("reseller_partner_id")
    if auto_payment_enabled and not payment_method_token:
        auto_payment_enabled = False

    company = Company.objects.create(
        name=onboarding_request.company_name,
        country=onboarding_request.country,
        subscription_status="active",
        is_locked=False,
        lock_reason="",
    )
    default_currency = Currency.objects.filter(code="USD").first() or Currency.objects.first()
    CompanySettings.objects.get_or_create(company=company, defaults={"default_currency": default_currency})
    QuotePaymentConfig.objects.get_or_create(company=company)
    CompanyFeatureSettings.objects.get_or_create(company=company)
    CompanySubscription.objects.get_or_create(
        company=company,
        defaults={
            "status": "active",
            "plan_code": plan_code,
            "monthly_fee": monthly_fee,
            "currency": (default_currency.code if default_currency else "USD"),
            "billing_provider": "manual",
            "billing_contact_email": billing_contact_email,
            "auto_invoicing_enabled": auto_invoicing_enabled,
            "auto_payment_enabled": auto_payment_enabled,
            "payment_method_token": payment_method_token,
            "payment_method_brand": payment_method_brand,
            "payment_method_last4": payment_method_last4,
        },
    )
    for name, days in [("COD", 0), ("Net 7", 7), ("Net 30", 30)]:
        PaymentTerm.objects.get_or_create(name=name, defaults={"days": days})

    user = onboarding_request.requested_by
    membership, _ = UserCompanyMembership.objects.update_or_create(
        user=user,
        company=company,
        defaults={"role": "owner", "is_active": True, "is_default": True},
    )
    user.company = company
    user.role = "owner"
    user.is_active = True
    user.is_staff = True
    user.save(update_fields=["company", "role", "is_active", "is_staff"])

    if reseller_partner_id:
        reseller_partner = ResellerPartner.objects.filter(id=reseller_partner_id, status="approved").first()
        if reseller_partner:
            ResellerCompanyLink.objects.update_or_create(
                reseller_partner=reseller_partner,
                company=company,
                defaults={"is_active": True},
            )
            has_active = UserCompanyMembership.objects.filter(user=reseller_partner.user, is_active=True).exists()
            UserCompanyMembership.objects.update_or_create(
                user=reseller_partner.user,
                company=company,
                defaults={
                    "role": "admin",
                    "is_active": True,
                    "is_default": not has_active,
                },
            )
            if not reseller_partner.user.company_id:
                reseller_partner.user.company_id = company.id
                reseller_partner.user.save(update_fields=["company"])

    onboarding_request.status = "approved"
    onboarding_request.company = company
    onboarding_request.reviewed_by = reviewer
    onboarding_request.reviewed_at = timezone.now()
    onboarding_request.decision_notes = decision_notes
    onboarding_request.save(
        update_fields=["status", "company", "reviewed_by", "reviewed_at", "decision_notes", "updated_at"]
    )
    return company, membership


def activate_reseller_partner(partner, reviewer, decision_notes=""):
    if partner.status != "pending":
        raise ValueError("Only pending reseller requests can be approved.")
    user = partner.user
    user.is_active = True
    user.is_staff = True
    user.role = "admin"
    user.save(update_fields=["is_active", "is_staff", "role"])

    partner.status = "approved"
    partner.notes = (partner.notes or "") + (f"\nApproval notes: {decision_notes}" if decision_notes else "")
    partner.approved_by = reviewer
    partner.approved_at = timezone.now()
    partner.save(update_fields=["status", "notes", "approved_by", "approved_at", "updated_at"])
    return partner
