from rest_framework.permissions import BasePermission, SAFE_METHODS
from django.core.exceptions import PermissionDenied

from .tenancy import get_active_company


class IsCompanyActiveOrReadOnly(BasePermission):
    """
    If the user's company is locked, allow read-only access, deny writes.
    """
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True

        try:
            company = get_active_company(request, required=False, allow_superuser=True)
        except PermissionDenied:
            return False

        if company is None:
            return bool(getattr(request.user, "is_superuser", False))

        subscription = getattr(company, "subscription", None)
        if subscription and not subscription.can_write:
            return False
        return not company.is_locked
