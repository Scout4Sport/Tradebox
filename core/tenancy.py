from __future__ import annotations

from typing import Optional

from django.core.exceptions import PermissionDenied

from accounts.models import UserCompanyMembership
from core.models import Company


COMPANY_HEADER = "HTTP_X_COMPANY_ID"
COMPANY_SESSION_KEY = "active_company_id"


def parse_company_id(raw_value) -> Optional[int]:
    if raw_value in (None, "", "null"):
        return None
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def ensure_membership_from_legacy_company(user):
    """
    Backward compatibility: if a user has `user.company` but no membership row,
    create a default active membership automatically.
    """
    if not getattr(user, "id", None) or not getattr(user, "company_id", None):
        return
    if UserCompanyMembership.objects.filter(user_id=user.id, company_id=user.company_id).exists():
        return
    UserCompanyMembership.objects.create(
        user=user,
        company_id=user.company_id,
        role=getattr(user, "role", "") or "",
        is_active=True,
        is_default=True,
    )


def _is_company_accessible_for_user(company: Optional[Company]) -> bool:
    if not company:
        return False
    if company.is_locked:
        return False
    subscription = getattr(company, "subscription", None)
    if subscription and not subscription.can_write and subscription.status in {"past_due", "paused", "canceled"}:
        return False
    return True


def get_user_accessible_companies(user):
    if getattr(user, "is_superuser", False):
        return Company.objects.all().order_by("name")
    if not getattr(user, "is_authenticated", False):
        return Company.objects.none()
    ensure_membership_from_legacy_company(user)
    memberships = (
        UserCompanyMembership.objects.select_related("company", "company__subscription")
        .filter(user=user, is_active=True)
        .order_by("-is_default", "company__name")
    )
    accessible_ids = [membership.company_id for membership in memberships if _is_company_accessible_for_user(membership.company)]
    if not accessible_ids:
        return Company.objects.none()
    return Company.objects.filter(id__in=accessible_ids).order_by("name")


def get_requested_company_id(request) -> Optional[int]:
    """
    Resolution order:
    1) explicit header/query/body
    2) session
    3) user's active company
    """
    header_value = parse_company_id(request.META.get(COMPANY_HEADER))
    if header_value:
        return header_value

    query_value = parse_company_id(request.GET.get("company_id"))
    if query_value:
        return query_value

    body_company_id = None
    if request.method in {"POST", "PUT", "PATCH"}:
        try:
            body_company_id = parse_company_id(getattr(request, "data", {}).get("company_id"))
        except Exception:
            body_company_id = None
    if body_company_id:
        return body_company_id

    session_value = parse_company_id(getattr(request, "session", {}).get(COMPANY_SESSION_KEY))
    if session_value:
        return session_value

    return parse_company_id(getattr(request.user, "company_id", None))


def set_active_company_on_request(request, company: Optional[Company], company_role: Optional[str] = None):
    request.active_company = company
    request.company_role = company_role
    if not company:
        return

    user = request.user
    if getattr(user, "id", None) and user.company_id != company.id:
        user.company_id = company.id
        user.save(update_fields=["company"])
    if hasattr(request, "session"):
        request.session[COMPANY_SESSION_KEY] = company.id


def get_active_company(request, required=True, allow_superuser=True) -> Optional[Company]:
    user = getattr(request, "user", None)
    if not user or not getattr(user, "is_authenticated", False):
        if required:
            raise PermissionDenied("Authentication required.")
        return None

    if user.is_superuser and allow_superuser:
        requested_company_id = get_requested_company_id(request)
        if requested_company_id:
            company = Company.objects.filter(id=requested_company_id).first()
            if not company:
                raise PermissionDenied("Requested company was not found.")
            set_active_company_on_request(request, company, company_role="owner")
            return company
        company = Company.objects.filter(id=user.company_id).first() if user.company_id else Company.objects.order_by("id").first()
        if not company and required:
            raise PermissionDenied("No company context available.")
        set_active_company_on_request(request, company, company_role="owner")
        return company

    ensure_membership_from_legacy_company(user)
    memberships = (
        UserCompanyMembership.objects.select_related("company")
        .filter(user=user, is_active=True)
        .order_by("-is_default", "company__name")
    )
    if not memberships.exists():
        if required:
            raise PermissionDenied("User is not linked to any active company.")
        return None

    requested_company_id = get_requested_company_id(request)
    membership = None
    if requested_company_id:
        membership = memberships.filter(company_id=requested_company_id).first()
        if not membership:
            raise PermissionDenied("User is not linked to the requested company.")
        if not _is_company_accessible_for_user(membership.company):
            if required:
                raise PermissionDenied("Company access is suspended due to subscription status.")
            return None
    else:
        membership = memberships.filter(company_id=user.company_id).first() if user.company_id else None
        if not membership:
            membership = memberships.filter(is_default=True).first() or memberships.first()
        if membership and not _is_company_accessible_for_user(membership.company):
            membership = next((item for item in memberships if _is_company_accessible_for_user(item.company)), None)
            if not membership:
                if required:
                    raise PermissionDenied("No accessible company is available for this user.")
                return None

    company = membership.company if membership else None
    if not company and required:
        raise PermissionDenied("No active company context found.")

    set_active_company_on_request(request, company, company_role=membership.effective_role if membership else user.role)
    return company


def user_has_company_access(user, company_id) -> bool:
    company_id = parse_company_id(company_id)
    if not company_id:
        return False
    if getattr(user, "is_superuser", False):
        return True
    if not getattr(user, "is_authenticated", False):
        return False
    ensure_membership_from_legacy_company(user)
    return UserCompanyMembership.objects.filter(
        user_id=user.id,
        company_id=company_id,
        is_active=True,
    ).exists()


def get_request_company_role(request, default=None):
    role = getattr(request, "company_role", None)
    if role:
        return role
    return getattr(request.user, "role", default)
