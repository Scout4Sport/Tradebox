from datetime import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from core.models import Company, CompanySubscription
from core.subscriptions import extend_subscription_grace_week, process_subscription_cycle
from core.serializers import CompanySerializer
from core.tenancy import get_active_company, get_request_company_role
from .models import CompanyOnboardingRequest, User, UserCompanyMembership
from .models import ResellerCompanyLink, ResellerPartner
from .serializers import (
    AccessRequestSerializer,
    CompanyMaintenanceSerializer,
    CompanyOnboardingRequestSerializer,
    CompanyRegistrationSerializer,
    PublicCompanyOptionSerializer,
    ResellerCompanyLinkSerializer,
    ResellerPartnerSerializer,
    ResellerRegistrationSerializer,
    UserMaintenanceSerializer,
    activate_onboarding_request,
    activate_reseller_partner,
)

def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    raise ValidationError("Expected boolean value.")


def _parse_int(value, field_name):
    try:
        return int(value)
    except Exception:
        raise ValidationError({field_name: f"{field_name} must be an integer."})


class PublicCompanyListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicCompanyOptionSerializer

    def get_queryset(self):
        return Company.objects.exclude(subscription_status="canceled").filter(is_platform_owner=False).order_by("name")


class RegisterCompanyView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CompanyRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = serializer.save()
        return Response(
            {
                "detail": "Company registration request submitted. Await superuser approval.",
                "request_id": req.id,
                "status": req.status,
                "requested_by": req.requested_by.email,
            },
            status=status.HTTP_201_CREATED,
        )


class RegisterResellerView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = ResellerRegistrationSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partner = serializer.save()
        return Response(
            {
                "detail": "Reseller partner registration submitted. Await superuser approval.",
                "partner_id": partner.id,
                "status": partner.status,
                "requested_by": partner.user.email,
            },
            status=status.HTTP_201_CREATED,
        )


class AccessRequestViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = AccessRequestSerializer

    def _scoped_queryset(self):
        qs = (
            UserCompanyMembership.objects.filter(is_active=False)
            .select_related("user", "company")
            .order_by("-created_at")
        )
        if self.request.user.is_superuser:
            return qs
        company = get_active_company(self.request, required=True, allow_superuser=False)
        role = get_request_company_role(self.request, default=self.request.user.role)
        if role not in {"owner", "admin"}:
            raise PermissionDenied("Only owners/admins can manage access requests.")
        return qs.filter(company=company)

    def get_queryset(self):
        return self._scoped_queryset()

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        membership = self._scoped_queryset().filter(id=pk).first()
        if not membership:
            return Response({"detail": "Access request not found."}, status=404)

        if membership.is_active:
            return Response({"detail": "Access request already approved."}, status=400)

        membership.is_active = True
        membership.save(update_fields=["is_active", "updated_at"])

        user = membership.user
        if membership.is_default or not user.company_id or not user.has_company_access(user.company_id):
            user.company_id = membership.company_id
        if not user.is_active:
            user.is_active = True
        if membership.role and user.role != membership.role:
            user.role = membership.role
        user.save(update_fields=["company", "is_active", "role"])

        return Response(
            {
                "detail": "Access request approved.",
                "membership": AccessRequestSerializer(membership).data,
            }
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        membership = self._scoped_queryset().filter(id=pk).first()
        if not membership:
            return Response({"detail": "Access request not found."}, status=404)

        user = membership.user
        membership.delete()
        if not user.memberships.filter(is_active=True).exists():
            user.is_active = False
            user.company = None
            user.save(update_fields=["is_active", "company"])

        return Response({"detail": "Access request rejected."})

    @action(detail=True, methods=["post"], url_path="update")
    def update_request(self, request, pk=None):
        membership = self._scoped_queryset().filter(id=pk).first()
        if not membership:
            return Response({"detail": "Access request not found."}, status=404)
        if membership.is_active:
            return Response({"detail": "Only pending access requests can be edited."}, status=400)

        valid_roles = {choice[0] for choice in UserCompanyMembership.ROLE_CHOICES}
        update_fields = []

        if "role" in request.data:
            role = (request.data.get("role") or "").strip()
            if role and role not in valid_roles:
                raise ValidationError({"role": f"Role must be one of: {', '.join(sorted(valid_roles))}."})
            membership.role = role
            update_fields.append("role")

        if "is_default" in request.data:
            membership.is_default = _parse_bool(request.data.get("is_default"))
            update_fields.append("is_default")

        if not update_fields:
            raise ValidationError("No editable fields were supplied.")

        membership.save(update_fields=list(dict.fromkeys(update_fields + ["updated_at"])))
        return Response(
            {
                "detail": "Access request updated.",
                "membership": AccessRequestSerializer(membership).data,
            }
        )


class CompanyOnboardingRequestViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompanyOnboardingRequestSerializer

    def get_queryset(self):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can manage company onboarding requests.")
        return CompanyOnboardingRequest.objects.select_related("requested_by", "reviewed_by", "company").order_by("-created_at")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can approve onboarding requests.")
        req = self.get_queryset().filter(id=pk).first()
        if not req:
            return Response({"detail": "Onboarding request not found."}, status=404)
        if req.status != "pending":
            return Response({"detail": "Request is already processed."}, status=400)

        decision_notes = (request.data.get("decision_notes") or "").strip()
        company, _ = activate_onboarding_request(req, reviewer=request.user, decision_notes=decision_notes)
        return Response(
            {
                "detail": "Company onboarding approved.",
                "company": CompanySerializer(company).data,
                "request": CompanyOnboardingRequestSerializer(req).data,
            }
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can reject onboarding requests.")
        req = self.get_queryset().filter(id=pk).first()
        if not req:
            return Response({"detail": "Onboarding request not found."}, status=404)
        if req.status != "pending":
            return Response({"detail": "Request is already processed."}, status=400)

        req.status = "rejected"
        req.reviewed_by = request.user
        req.reviewed_at = timezone.now()
        req.decision_notes = (request.data.get("decision_notes") or "").strip()
        req.save(update_fields=["status", "reviewed_by", "reviewed_at", "decision_notes", "updated_at"])
        req.requested_by.is_active = False
        req.requested_by.save(update_fields=["is_active"])

        return Response({"detail": "Company onboarding rejected.", "request": CompanyOnboardingRequestSerializer(req).data})

    @action(detail=True, methods=["post"], url_path="update")
    def update_request(self, request, pk=None):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can edit onboarding requests.")
        req = self.get_queryset().filter(id=pk).first()
        if not req:
            return Response({"detail": "Onboarding request not found."}, status=404)
        if req.status != "pending":
            return Response({"detail": "Only pending requests can be edited."}, status=400)

        update_fields = []
        for field in ("company_name", "country", "notes"):
            if field in request.data:
                setattr(req, field, (request.data.get(field) or "").strip())
                update_fields.append(field)

        if "subscription_request" in request.data:
            incoming = request.data.get("subscription_request")
            if incoming in (None, ""):
                incoming = {}
            if not isinstance(incoming, dict):
                raise ValidationError({"subscription_request": "subscription_request must be an object."})
            allowed_subscription_fields = {
                "plan_code",
                "monthly_fee",
                "billing_contact_email",
                "auto_invoicing_enabled",
                "auto_payment_enabled",
                "payment_method_token",
                "payment_method_brand",
                "payment_method_last4",
                "reseller_partner_id",
            }
            next_subscription = dict(req.subscription_request or {})
            for key, value in incoming.items():
                if key not in allowed_subscription_fields:
                    continue
                next_subscription[key] = value
            req.subscription_request = next_subscription
            update_fields.append("subscription_request")

        if not update_fields:
            raise ValidationError("No editable fields were supplied.")

        req.save(update_fields=list(dict.fromkeys(update_fields + ["updated_at"])))
        return Response(
            {
                "detail": "Onboarding request updated.",
                "request": CompanyOnboardingRequestSerializer(req).data,
            }
        )


class PlatformCompanyViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompanyMaintenanceSerializer
    queryset = Company.objects.all().order_by("name")

    def get_queryset(self):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can manage companies.")
        return Company.objects.all().order_by("name")

    @action(detail=False, methods=["get"], url_path="combined")
    def combined(self, request):
        companies = CompanyMaintenanceSerializer(self.get_queryset(), many=True).data
        pending_requests = (
            CompanyOnboardingRequest.objects.filter(status="pending")
            .select_related("requested_by")
            .order_by("-created_at")
        )
        pending_rows = [
            {
                "id": f"request-{req.id}",
                "name": req.company_name,
                "country": req.country,
                "is_platform_owner": False,
                "subscription_status": "pending",
                "is_locked": True,
                "locked_at": None,
                "lock_reason": "",
                "created_at": req.created_at,
                "operational_status": "pending_approval",
                "request_id": req.id,
                "requested_by_email": req.requested_by.email,
            }
            for req in pending_requests
        ]
        return Response({"companies": companies, "pending_requests": pending_rows})

    @action(detail=True, methods=["post"], url_path="extend-subscription-week")
    def extend_subscription_week(self, request, pk=None):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can extend subscription grace.")
        company = self.get_object()
        if company.is_platform_owner:
            return Response({"detail": "Platform owner company cannot use grace extensions."}, status=400)
        subscription, _ = CompanySubscription.objects.get_or_create(company=company)
        extend_subscription_grace_week(subscription)
        return Response(
            {
                "detail": "Subscription grace extended by 7 days.",
                "company_id": company.id,
                "company_name": company.name,
                "subscription_status": subscription.status,
                "manual_grace_extended_until": subscription.manual_grace_extended_until,
            }
        )

    @action(detail=False, methods=["post"], url_path="process-subscription-billing")
    def process_subscription_billing(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied("Only superusers can run subscription billing.")
        run_date_raw = (request.data.get("run_date") or "").strip()
        force_generate = str(request.data.get("force_generate", "")).strip().lower() in {"1", "true", "yes", "on"}
        skip_payments = str(request.data.get("skip_payments", "")).strip().lower() in {"1", "true", "yes", "on"}
        run_date = None
        if run_date_raw:
            try:
                run_date = datetime.strptime(run_date_raw, "%Y-%m-%d").date()
            except Exception:
                raise ValidationError("run_date must be in YYYY-MM-DD format.")

        result = process_subscription_cycle(
            run_date=run_date,
            force_generate=force_generate,
            process_payments=not skip_payments,
            dry_run=False,
            requested_by=request.user,
        )
        return Response({"detail": "Subscription billing cycle processed.", "result": result})


class PlatformUserViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserMaintenanceSerializer
    queryset = User.objects.all().order_by("email")

    def get_queryset(self):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can manage users.")
        return User.objects.all().prefetch_related("memberships", "memberships__company").order_by("email")

    @action(detail=True, methods=["post"], url_path="set-default-company")
    def set_default_company(self, request, pk=None):
        user = self.get_object()
        company_id = request.data.get("company_id")
        if not company_id:
            raise ValidationError("company_id is required.")
        membership = user.memberships.filter(company_id=company_id).first()
        if not membership:
            raise ValidationError("User is not linked to the selected company.")
        if not membership.is_active:
            raise ValidationError("Default company must be an active company membership.")
        membership.is_default = True
        membership.save(update_fields=["is_default", "updated_at"])
        user.company_id = membership.company_id
        user.save(update_fields=["company"])
        return Response(self.get_serializer(user).data)

    @action(detail=True, methods=["post"], url_path="sync-memberships")
    def sync_memberships(self, request, pk=None):
        user = self.get_object()
        rows = request.data.get("memberships")
        if rows is None:
            rows = []
        if not isinstance(rows, list):
            raise ValidationError({"memberships": "memberships must be a list."})

        role_choices = {choice[0] for choice in UserCompanyMembership.ROLE_CHOICES}
        normalized = []
        company_ids = set()
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValidationError({"memberships": f"memberships[{index}] must be an object."})
            company_raw = row.get("company_id", row.get("company"))
            if company_raw in (None, ""):
                raise ValidationError({"memberships": f"memberships[{index}].company_id is required."})
            company_id = _parse_int(company_raw, "company_id")
            if company_id in company_ids:
                raise ValidationError({"memberships": f"Duplicate company_id {company_id} supplied."})
            company_ids.add(company_id)
            role = (row.get("role") or "").strip() or "staff"
            if role not in role_choices:
                raise ValidationError({"memberships": f"Invalid role '{role}' for company_id {company_id}."})
            is_active = _parse_bool(row.get("is_active", True))
            if is_active is None:
                is_active = True
            is_default = _parse_bool(row.get("is_default", False))
            normalized.append(
                {
                    "company_id": company_id,
                    "role": role,
                    "is_active": bool(is_active),
                    "is_default": bool(is_default),
                }
            )

        found_company_ids = set(Company.objects.filter(id__in=company_ids).values_list("id", flat=True))
        missing_ids = sorted(company_ids - found_company_ids)
        if missing_ids:
            raise ValidationError({"memberships": f"Unknown company ids: {missing_ids}"})

        for row in normalized:
            if not row["is_active"]:
                row["is_default"] = False
        active_rows = [row for row in normalized if row["is_active"]]
        default_rows = [row for row in active_rows if row["is_default"]]
        if len(default_rows) > 1:
            raise ValidationError({"memberships": "Only one active company can be set as default."})
        if active_rows and not default_rows:
            active_rows[0]["is_default"] = True

        with transaction.atomic():
            existing = {
                membership.company_id: membership
                for membership in user.memberships.select_for_update().all()
            }
            default_company_id = None

            for row in normalized:
                company_id = row["company_id"]
                membership = existing.get(company_id)
                if membership:
                    changed = False
                    if membership.role != row["role"]:
                        membership.role = row["role"]
                        changed = True
                    if membership.is_active != row["is_active"]:
                        membership.is_active = row["is_active"]
                        changed = True
                    if membership.is_default:
                        membership.is_default = False
                        changed = True
                    if changed:
                        membership.save(update_fields=["role", "is_active", "is_default", "updated_at"])
                else:
                    UserCompanyMembership.objects.create(
                        user=user,
                        company_id=company_id,
                        role=row["role"],
                        is_active=row["is_active"],
                        is_default=False,
                    )
                if row["is_active"] and row["is_default"]:
                    default_company_id = company_id

            selected_default = None
            if default_company_id:
                selected_default = (
                    UserCompanyMembership.objects.select_for_update()
                    .filter(user=user, company_id=default_company_id, is_active=True)
                    .first()
                )
                if selected_default and not selected_default.is_default:
                    selected_default.is_default = True
                    selected_default.save(update_fields=["is_default", "updated_at"])

            active_memberships = list(
                UserCompanyMembership.objects.filter(user=user, is_active=True).order_by("id")
            )
            if not selected_default and active_memberships:
                selected_default = next((m for m in active_memberships if m.is_default), None) or active_memberships[0]
                if not selected_default.is_default:
                    selected_default.is_default = True
                    selected_default.save(update_fields=["is_default", "updated_at"])

            user_fields = []
            if selected_default:
                if user.company_id != selected_default.company_id:
                    user.company_id = selected_default.company_id
                    user_fields.append("company")
            else:
                if user.company_id is not None:
                    user.company = None
                    user_fields.append("company")
                if not user.is_superuser and user.is_active:
                    user.is_active = False
                    user_fields.append("is_active")

            if user_fields:
                user.save(update_fields=list(dict.fromkeys(user_fields)))

        user.refresh_from_db()
        return Response(
            {
                "detail": "User company access updated.",
                "user": self.get_serializer(user).data,
            }
        )


class ResellerPartnerViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ResellerPartnerSerializer
    queryset = ResellerPartner.objects.all().select_related("user", "approved_by")

    def get_queryset(self):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can manage reseller partners.")
        return ResellerPartner.objects.all().select_related("user", "approved_by").order_by("-created_at")

    def _company_link_payload(self, partner):
        links = {
            link.company_id: link
            for link in ResellerCompanyLink.objects.filter(reseller_partner=partner).select_related("company")
        }
        memberships = {
            membership.company_id: membership
            for membership in UserCompanyMembership.objects.filter(user=partner.user).select_related("company")
        }
        companies = Company.objects.filter(is_platform_owner=False).order_by("name")

        rows = []
        for company in companies:
            link = links.get(company.id)
            membership = memberships.get(company.id)
            rows.append(
                {
                    "company_id": company.id,
                    "company_name": company.name,
                    "country": company.country or "",
                    "linked": bool(link and link.is_active),
                    "link_id": link.id if link else None,
                    "membership_active": bool(membership and membership.is_active),
                    "membership_role": membership.role if membership else "",
                    "membership_default": bool(membership and membership.is_active and membership.is_default),
                }
            )
        default_membership = (
            UserCompanyMembership.objects.filter(user=partner.user, is_active=True, is_default=True).first()
        )
        return {
            "partner_id": partner.id,
            "companies": rows,
            "default_company_id": default_membership.company_id if default_membership else None,
        }

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        partner = self.get_object()
        if partner.status != "pending":
            return Response({"detail": "Partner request is already processed."}, status=400)
        notes = (request.data.get("decision_notes") or "").strip()
        activate_reseller_partner(partner, reviewer=request.user, decision_notes=notes)
        return Response({"detail": "Reseller partner approved.", "partner": self.get_serializer(partner).data})

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        partner = self.get_object()
        if partner.status != "pending":
            return Response({"detail": "Partner request is already processed."}, status=400)
        partner.status = "rejected"
        partner.notes = (partner.notes or "") + (
            f"\nRejection notes: {(request.data.get('decision_notes') or '').strip()}"
            if request.data.get("decision_notes")
            else ""
        )
        partner.approved_by = request.user
        partner.approved_at = timezone.now()
        partner.save(update_fields=["status", "notes", "approved_by", "approved_at", "updated_at"])
        partner.user.is_active = False
        partner.user.save(update_fields=["is_active"])
        return Response({"detail": "Reseller partner rejected.", "partner": self.get_serializer(partner).data})

    @action(detail=True, methods=["get"], url_path="company-links")
    def company_links(self, request, pk=None):
        partner = self.get_object()
        return Response(self._company_link_payload(partner))

    @action(detail=True, methods=["post"], url_path="link-company")
    def link_company(self, request, pk=None):
        partner = self.get_object()
        if partner.status != "approved":
            raise ValidationError("Only approved reseller partners can be linked to companies.")
        company_id = request.data.get("company_id")
        if not company_id:
            raise ValidationError("company_id is required.")
        company = Company.objects.filter(id=company_id).first()
        if not company:
            raise ValidationError("Company not found.")

        link, _ = ResellerCompanyLink.objects.update_or_create(
            reseller_partner=partner,
            company=company,
            defaults={"is_active": True},
        )
        has_active = UserCompanyMembership.objects.filter(user=partner.user, is_active=True).exists()
        UserCompanyMembership.objects.update_or_create(
            user=partner.user,
            company=company,
            defaults={
                "role": "admin",
                "is_active": True,
                "is_default": not has_active,
            },
        )
        if not partner.user.company_id:
            partner.user.company_id = company.id
            partner.user.save(update_fields=["company"])
        return Response(
            {
                "detail": "Reseller linked to company.",
                "link": ResellerCompanyLinkSerializer(link).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="unlink-company")
    def unlink_company(self, request, pk=None):
        partner = self.get_object()
        company_id = request.data.get("company_id")
        if not company_id:
            raise ValidationError("company_id is required.")
        link = ResellerCompanyLink.objects.filter(reseller_partner=partner, company_id=company_id).first()
        if not link:
            return Response({"detail": "Link not found."}, status=404)
        link.is_active = False
        link.save(update_fields=["is_active", "updated_at"])
        UserCompanyMembership.objects.filter(user=partner.user, company_id=company_id).update(is_active=False)
        return Response({"detail": "Reseller unlinked from company."})

    @action(detail=True, methods=["post"], url_path="sync-company-links")
    def sync_company_links(self, request, pk=None):
        partner = self.get_object()
        if partner.status != "approved":
            raise ValidationError("Only approved reseller partners can be linked to companies.")

        company_ids_raw = request.data.get("company_ids")
        if company_ids_raw is None:
            company_ids_raw = []
        if not isinstance(company_ids_raw, list):
            raise ValidationError({"company_ids": "company_ids must be a list."})

        desired_company_ids = []
        seen = set()
        for raw in company_ids_raw:
            company_id = _parse_int(raw, "company_ids")
            if company_id in seen:
                continue
            seen.add(company_id)
            desired_company_ids.append(company_id)
        desired_set = set(desired_company_ids)

        default_company_id = request.data.get("default_company_id")
        if default_company_id in ("", None):
            default_company_id = None
        else:
            default_company_id = _parse_int(default_company_id, "default_company_id")
            if default_company_id not in desired_set:
                raise ValidationError({"default_company_id": "default_company_id must be one of company_ids."})

        valid_company_ids = set(
            Company.objects.filter(id__in=desired_set, is_platform_owner=False).values_list("id", flat=True)
        )
        missing_ids = sorted(desired_set - valid_company_ids)
        if missing_ids:
            raise ValidationError({"company_ids": f"Unknown or invalid company ids: {missing_ids}"})

        with transaction.atomic():
            links = {
                link.company_id: link
                for link in ResellerCompanyLink.objects.select_for_update().filter(reseller_partner=partner)
            }

            for company_id in desired_company_ids:
                link = links.get(company_id)
                if link:
                    if not link.is_active:
                        link.is_active = True
                        link.save(update_fields=["is_active", "updated_at"])
                else:
                    ResellerCompanyLink.objects.create(
                        reseller_partner=partner,
                        company_id=company_id,
                        is_active=True,
                    )

            for company_id, link in links.items():
                if company_id in desired_set:
                    continue
                if link.is_active:
                    link.is_active = False
                    link.save(update_fields=["is_active", "updated_at"])

            memberships = {
                membership.company_id: membership
                for membership in UserCompanyMembership.objects.select_for_update().filter(user=partner.user)
            }

            for company_id in desired_company_ids:
                membership = memberships.get(company_id)
                if membership:
                    changed = False
                    if membership.role != "admin":
                        membership.role = "admin"
                        changed = True
                    if not membership.is_active:
                        membership.is_active = True
                        changed = True
                    if membership.is_default:
                        membership.is_default = False
                        changed = True
                    if changed:
                        membership.save(update_fields=["role", "is_active", "is_default", "updated_at"])
                else:
                    UserCompanyMembership.objects.create(
                        user=partner.user,
                        company_id=company_id,
                        role="admin",
                        is_active=True,
                        is_default=False,
                    )

            for company_id, membership in memberships.items():
                if company_id in desired_set:
                    continue
                changed = False
                if membership.is_active:
                    membership.is_active = False
                    changed = True
                if membership.is_default:
                    membership.is_default = False
                    changed = True
                if changed:
                    membership.save(update_fields=["is_active", "is_default", "updated_at"])

            active_memberships = list(
                UserCompanyMembership.objects.filter(user=partner.user, is_active=True, company_id__in=desired_set).order_by("id")
            )
            selected_default = None
            if default_company_id:
                selected_default = next((m for m in active_memberships if m.company_id == default_company_id), None)
            if not selected_default:
                selected_default = next((m for m in active_memberships if m.is_default), None)
            if not selected_default and active_memberships:
                selected_default = active_memberships[0]

            for membership in active_memberships:
                should_default = bool(selected_default and membership.id == selected_default.id)
                if membership.is_default != should_default:
                    membership.is_default = should_default
                    membership.save(update_fields=["is_default", "updated_at"])

            user_fields = []
            if selected_default:
                if partner.user.company_id != selected_default.company_id:
                    partner.user.company_id = selected_default.company_id
                    user_fields.append("company")
                if not partner.user.is_active:
                    partner.user.is_active = True
                    user_fields.append("is_active")
            else:
                if partner.user.company_id is not None:
                    partner.user.company = None
                    user_fields.append("company")
                if not partner.user.is_superuser and partner.user.is_active:
                    partner.user.is_active = False
                    user_fields.append("is_active")
            if user_fields:
                partner.user.save(update_fields=list(dict.fromkeys(user_fields)))

        partner.refresh_from_db()
        return Response(
            {
                "detail": "Reseller company links updated.",
                "partner": self.get_serializer(partner).data,
                "links": self._company_link_payload(partner),
            }
        )
