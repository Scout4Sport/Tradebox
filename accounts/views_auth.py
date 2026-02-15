from django.contrib.auth import authenticate, login, logout
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from core.tenancy import ensure_membership_from_legacy_company
from accounts.models import UserCompanyMembership


class SessionLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        """
        Body:
        {
          "email": "info@scribbletech.de",
          "password": "Password123!"
        }
        """
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response(
                {"detail": "email and password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, email=email, password=password)
        if not user:
            return Response(
                {"detail": "Invalid credentials"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        login(request, user)
        ensure_membership_from_legacy_company(user)
        memberships = list(
            UserCompanyMembership.objects.filter(user=user, is_active=True)
            .select_related("company", "company__subscription")
            .order_by("-is_default", "company__name")
        )
        membership = None
        for item in memberships:
            subscription = getattr(item.company, "subscription", None)
            if item.company.is_locked:
                continue
            if subscription and not subscription.can_write and subscription.status in {"past_due", "paused", "canceled"}:
                continue
            membership = item
            break
        if membership:
            request.session["active_company_id"] = membership.company_id
            if user.company_id != membership.company_id:
                user.company_id = membership.company_id
                user.save(update_fields=["company"])
        elif not user.is_superuser:
            logout(request)
            return Response(
                {"detail": "No active company access is available for this user. Contact platform support."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response({"detail": "Logged in"}, status=status.HTTP_200_OK)


class SessionLogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"detail": "Logged out"}, status=status.HTTP_200_OK)
