from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    PermissionsMixin,
    BaseUserManager,
)
from django.utils import timezone
from django.db import transaction


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=200, blank=True)

    # Active company context for the current session.
    # Access is validated through UserCompanyMembership.
    company = models.ForeignKey(
        "core.Company",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="users",
    )
    role = models.CharField(
        max_length=20,
        default="owner",
        choices=[
            ("owner", "Owner"),
            ("admin", "Admin"),
            ("staff", "Staff"),
            ("readonly", "Read-only"),
        ],
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    # Email verification
    email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email

    def has_company_access(self, company):
        if not company:
            return False
        company_id = getattr(company, "id", company)
        if not company_id:
            return False
        if self.is_superuser:
            return True
        return self.memberships.filter(company_id=company_id, is_active=True).exists()

    def set_active_company(self, company):
        """
        Switch active company if the user has membership access.
        """
        company_id = getattr(company, "id", company)
        if company_id and not self.has_company_access(company_id):
            raise ValueError("User is not linked to the requested company.")
        self.company_id = company_id
        self.save(update_fields=["company"])
        return self.company


class UserCompanyMembership(models.Model):
    ROLE_CHOICES = [
        ("owner", "Owner"),
        ("admin", "Admin"),
        ("staff", "Staff"),
        ("readonly", "Read-only"),
    ]

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="memberships")
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="user_memberships")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "company")]
        indexes = [
            models.Index(fields=["user", "company"]),
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["company", "is_active"]),
        ]

    @property
    def effective_role(self):
        return self.role or self.user.role

    def __str__(self):
        return f"{self.user.email} -> {self.company.name}"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_default:
                (
                    UserCompanyMembership.objects.filter(user=self.user)
                    .exclude(id=self.id)
                    .update(is_default=False)
                )
            if not self.user.company_id:
                self.user.company_id = self.company_id
                self.user.save(update_fields=["company"])


class CompanyOnboardingRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    company_name = models.CharField(max_length=200)
    country = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    subscription_request = models.JSONField(
        default=dict,
        blank=True,
        help_text="Requested subscription setup captured at company registration.",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    requested_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="company_onboarding_requests",
    )
    company = models.ForeignKey(
        "core.Company",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="onboarding_requests",
    )
    reviewed_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="company_onboarding_reviews",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["requested_by", "status"]),
            models.Index(fields=["company_name"]),
        ]

    def __str__(self):
        return f"{self.company_name} ({self.status})"


class ResellerPartner(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="reseller_partner",
    )
    partner_name = models.CharField(max_length=200)
    support_email = models.EmailField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    notes = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reseller_partners_reviewed",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["partner_name"]),
            models.Index(fields=["support_email"]),
        ]

    def __str__(self):
        return f"{self.partner_name} ({self.status})"


class ResellerCompanyLink(models.Model):
    reseller_partner = models.ForeignKey(
        "accounts.ResellerPartner",
        on_delete=models.CASCADE,
        related_name="company_links",
    )
    company = models.ForeignKey(
        "core.Company",
        on_delete=models.CASCADE,
        related_name="reseller_links",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("reseller_partner", "company")]
        indexes = [
            models.Index(fields=["reseller_partner", "is_active"]),
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        return f"{self.reseller_partner.partner_name} -> {self.company.name}"

