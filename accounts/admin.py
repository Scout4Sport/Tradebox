from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import (
    CompanyOnboardingRequest,
    ResellerCompanyLink,
    ResellerPartner,
    User,
    UserCompanyMembership,
)


class UserCompanyMembershipInline(admin.TabularInline):
    model = UserCompanyMembership
    extra = 0
    fields = ("company", "role", "is_active", "is_default", "created_at")
    readonly_fields = ("created_at",)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "full_name", "company", "role", "is_staff", "is_active")
    search_fields = ("email", "full_name")
    list_filter = ("is_staff", "is_active", "role")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "company", "role")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "full_name", "password1", "password2", "is_staff", "is_active"),
        }),
    )

    readonly_fields = ("date_joined",)
    inlines = [UserCompanyMembershipInline]


@admin.register(UserCompanyMembership)
class UserCompanyMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "company", "role", "is_active", "is_default", "created_at")
    list_filter = ("is_active", "is_default", "role")
    search_fields = ("user__email", "company__name")


@admin.register(CompanyOnboardingRequest)
class CompanyOnboardingRequestAdmin(admin.ModelAdmin):
    list_display = ("company_name", "status", "requested_by", "company", "reviewed_by", "created_at")
    list_filter = ("status", "country")
    search_fields = ("company_name", "requested_by__email")
    readonly_fields = ("subscription_request",)


@admin.register(ResellerPartner)
class ResellerPartnerAdmin(admin.ModelAdmin):
    list_display = ("partner_name", "support_email", "user", "status", "approved_by", "approved_at", "created_at")
    list_filter = ("status",)
    search_fields = ("partner_name", "support_email", "user__email")


@admin.register(ResellerCompanyLink)
class ResellerCompanyLinkAdmin(admin.ModelAdmin):
    list_display = ("reseller_partner", "company", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("reseller_partner__partner_name", "company__name")
