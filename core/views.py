from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import (
    Company,
    CompanyFeatureSettings,
    CompanySettings,
    CompanySubscription,
    Currency,
    PaymentTerm,
    PurchaseOrderLineItem,
    QuotePaymentConfig,
)
from .serializers import CompanySerializer, CompanyCreateSerializer
from accounts.models import UserCompanyMembership
from .tenancy import (
    get_active_company,
    get_user_accessible_companies,
    parse_company_id,
    user_has_company_access,
)


@login_required
@require_GET
def ajax_get_po_lines(request):
    """AJAX endpoint to get PO lines for a given PurchaseOrder ID"""
    po_id = request.GET.get('po_id')
    if not po_id:
        return JsonResponse({'error': 'po_id required'}, status=400)
    
    try:
        user_company = get_active_company(request, required=not request.user.is_superuser, allow_superuser=True)
        if not request.user.is_superuser and not user_company:
            return JsonResponse({"error": "User is not linked to a company"}, status=403)

        lines = list(
            PurchaseOrderLineItem.objects.filter(
                purchase_order_id=po_id,
                **({} if request.user.is_superuser else {"company": user_company})
            ).values('id', 'description', 'line_type', 'quantity', 'unit_price')
        )
        return JsonResponse({'lines': lines})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@login_required
@require_GET
def ajax_get_stock_item(request):
    """AJAX endpoint to get stock item details for admin auto-population."""
    stock_item_id = request.GET.get("stock_item_id")
    if not stock_item_id:
        return JsonResponse({"error": "stock_item_id required"}, status=400)

    try:
        from stock.models import StockItem

        user_company = get_active_company(request, required=not request.user.is_superuser, allow_superuser=True)
        if not request.user.is_superuser and not user_company:
            return JsonResponse({"error": "User is not linked to a company"}, status=403)

        qs = StockItem.objects.filter(id=stock_item_id)
        if not request.user.is_superuser:
            qs = qs.filter(company=user_company)

        item = qs.values("id", "name", "description").first()
        if not item:
            return JsonResponse({"error": "Stock item not found"}, status=404)

        return JsonResponse({"item": item})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


def home(request):
    return JsonResponse({
        "status": "ok",
        "endpoints": [
            "/app/login/",
            "/app/",
            "/admin/",
            "/api/accounts/register/",
            "/api/company/me/",
            "/api/company/memberships/",
            "/api/company/switch/",
            "/api/company/create/",
        ]
    })


class MyCompanyView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        company = get_active_company(request, required=False, allow_superuser=True)
        companies = get_user_accessible_companies(request.user)
        if not company and not request.user.is_superuser and not companies.exists():
            return Response(
                {"detail": "Company access is suspended due to subscription status."},
                status=403,
            )
        memberships = (
            UserCompanyMembership.objects.filter(user=request.user, is_active=True)
            .select_related("company")
            .order_by("-is_default", "company__name")
        )
        payload = {
            "company": CompanySerializer(company).data if company else None,
            "active_company_id": company.id if company else None,
            "user": {
                "id": request.user.id,
                "email": request.user.email,
                "role": request.user.role,
                "is_superuser": request.user.is_superuser,
                "is_staff": request.user.is_staff,
                "is_active": request.user.is_active,
            },
            "companies": CompanySerializer(companies, many=True).data,
            "memberships": [
                {
                    "id": membership.id,
                    "company_id": membership.company_id,
                    "company_name": membership.company.name,
                    "role": membership.effective_role,
                    "is_default": membership.is_default,
                    "is_active": membership.is_active,
                }
                for membership in memberships
            ],
        }
        return Response(payload)


class CreateCompanyView(generics.CreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CompanyCreateSerializer

    def perform_create(self, serializer):
        user = self.request.user
        company = serializer.save()
        first_membership = not UserCompanyMembership.objects.filter(user=user, is_active=True).exists()
        UserCompanyMembership.objects.create(
            user=user,
            company=company,
            role="owner",
            is_active=True,
            is_default=first_membership,
        )
        user.company = company
        user.role = "owner"
        user.save(update_fields=["company", "role"])

        default_currency = Currency.objects.filter(code="USD").first() or Currency.objects.first()
        CompanySettings.objects.get_or_create(
            company=company,
            defaults={"default_currency": default_currency},
        )
        QuotePaymentConfig.objects.get_or_create(company=company)
        CompanyFeatureSettings.objects.get_or_create(company=company)
        CompanySubscription.objects.get_or_create(company=company, defaults={"status": "trialing"})
        for name, days in [("COD", 0), ("Net 7", 7), ("Net 30", 30)]:
            PaymentTerm.objects.get_or_create(name=name, defaults={"days": days})


class CompanyMembershipsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        memberships = (
            UserCompanyMembership.objects.filter(user=request.user, is_active=True)
            .select_related("company")
            .order_by("-is_default", "company__name")
        )
        return Response(
            [
                {
                    "id": membership.id,
                    "company_id": membership.company_id,
                    "company_name": membership.company.name,
                    "role": membership.effective_role,
                    "is_default": membership.is_default,
                    "is_active": membership.is_active,
                }
                for membership in memberships
            ]
        )


class CompanySwitchView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        company_id = parse_company_id(request.data.get("company_id"))
        if not company_id:
            return Response({"detail": "company_id is required."}, status=400)
        if not user_has_company_access(request.user, company_id) and not request.user.is_superuser:
            raise PermissionDenied("User is not linked to the requested company.")
        company = Company.objects.filter(id=company_id).first()
        if not company:
            return Response({"detail": "Requested company was not found."}, status=404)
        if not request.user.is_superuser:
            subscription = getattr(company, "subscription", None)
            if company.is_locked or (subscription and not subscription.can_write):
                return Response({"detail": "Company access is suspended due to subscription status."}, status=403)

        request.session["active_company_id"] = company.id
        if request.user.company_id != company.id:
            request.user.company_id = company.id
            request.user.save(update_fields=["company"])
        return Response(
            {
                "detail": "Active company switched.",
                "company": CompanySerializer(company).data,
            }
        )
