"""
Public-facing quote and invoice views for unauthenticated customer access.
Allows customers to view quotes/invoices, make payments, and submit comments via secure tokens.
"""
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.utils.dateparse import parse_date
from decimal import Decimal

from .models import Company, Customer, CustomerWorkRequest, Quote, Invoice, Payment, QuoteComment, QuotePaymentConfig
from accounts.models import UserCompanyMembership
from .serializers_docs import QuoteSerializer, InvoiceSerializer
from .serializers_payments import (
    PaymentSerializer,
    PaymentCreateSerializer,
    QuoteCommentSerializer,
    QuoteCommentCreateSerializer,
    QuotePaymentConfigSerializer,
)
from .pdf import generate_quote_pdf, generate_invoice_pdf
from .tenancy import get_active_company, get_request_company_role
import os


# Legacy simple public views
class PublicQuoteView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, token: str):
        quote = Quote.objects.filter(public_token=token, public_enabled=True).first()
        if not quote:
            return Response({"detail": "Not found"}, status=404)
        
        # Check expiry
        if hasattr(quote.company, "quote_payment_config"):
            expiry_days = quote.company.quote_payment_config.public_link_expiry_days
            if quote.public_enabled_at:
                days_since_enabled = (timezone.now() - quote.public_enabled_at).days
                if days_since_enabled > expiry_days:
                    return Response({"detail": "Link expired"}, status=403)
        
        return Response({"quote": QuoteSerializer(quote).data})


class PublicInvoiceView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, token: str):
        invoice = Invoice.objects.filter(public_token=token, public_enabled=True).first()
        if not invoice:
            return Response({"detail": "Not found"}, status=404)
        return Response({"invoice": InvoiceSerializer(invoice).data})


# Enhanced views with payment and comment support
class PublicQuoteDetailView(generics.RetrieveAPIView):
    """
    Enhanced quote detail view with payment info.
    GET /api/public/quotes/{token}/ - Returns quote with payment requirements
    """
    permission_classes = [permissions.AllowAny]
    queryset = Quote.objects.filter(public_enabled=True)
    serializer_class = QuoteSerializer
    lookup_field = "public_token"
    lookup_url_kwarg = "token"

    def get_object(self):
        token = self.kwargs.get("token")
        try:
            quote = Quote.objects.get(
                public_token=token,
                public_enabled=True,
            )
            # Check if link has expired
            if hasattr(quote.company, "quote_payment_config"):
                expiry_days = quote.company.quote_payment_config.public_link_expiry_days
                if quote.public_enabled_at:
                    days_since_enabled = (timezone.now() - quote.public_enabled_at).days
                    if days_since_enabled > expiry_days:
                        raise PermissionDenied("This quote link has expired.")
            return quote
        except Quote.DoesNotExist:
            raise NotFound("Quote not found or is not publicly accessible.")

    def retrieve(self, request, *args, **kwargs):
        quote = self.get_object()
        serializer = self.get_serializer(quote)
        
        data = serializer.data
        
        # Add payment config and requirements
        if hasattr(quote.company, "quote_payment_config"):
            config = quote.company.quote_payment_config
            data["payment_config"] = {
                "requires_deposit": config.requires_deposit,
                "deposit_percentage": str(config.deposit_percentage),
                "min_deposit_amount": str(config.min_deposit_amount),
                "allow_full_payment": config.allow_full_payment,
                "payment_methods": config.payment_methods.split(","),
                "allow_customer_comments": config.allow_customer_comments,
                "require_customer_acceptance": config.require_customer_acceptance,
            }
            
            # Calculate deposit amount
            if config.requires_deposit:
                deposit = quote.total * (config.deposit_percentage / Decimal("100"))
                data["deposit_amount"] = str(max(deposit, config.min_deposit_amount))
        
        return Response(data)


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def public_quote_pdf(request, token):
    """
    Generate and serve PDF of a quote via public token.
    GET /api/public/quotes/{token}/pdf/
    """
    try:
        quote = Quote.objects.get(public_token=token, public_enabled=True)
    except Quote.DoesNotExist:
        return Response(
            {"detail": "Quote not found or not publicly accessible."},
            status=status.HTTP_404_NOT_FOUND
        )

    # Check expiry
    if hasattr(quote.company, "quote_payment_config"):
        expiry_days = quote.company.quote_payment_config.public_link_expiry_days
        if quote.public_enabled_at:
            days_since_enabled = (timezone.now() - quote.public_enabled_at).days
            if days_since_enabled > expiry_days:
                return Response(
                    {"detail": "This quote link has expired."},
                    status=status.HTTP_403_FORBIDDEN
                )

    # Generate PDF
    filename, file_path = generate_quote_pdf(quote)
    
    # Return file
    from django.http import FileResponse
    try:
        return FileResponse(
            open(file_path, "rb"),
            content_type="application/pdf",
            as_attachment=True,
            filename=filename
        )
    except FileNotFoundError:
        return Response(
            {"detail": "PDF could not be generated."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class PublicQuoteCommentsView(generics.ListCreateAPIView):
    """
    List and create comments on a quote via public token.
    GET /api/public/quotes/{token}/comments/ - List comments
    POST /api/public/quotes/{token}/comments/ - Create comment
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = QuoteCommentSerializer

    def get_queryset(self):
        token = self.kwargs.get("token")
        try:
            quote = Quote.objects.get(public_token=token, public_enabled=True)
            return QuoteComment.objects.filter(quote=quote).order_by("-created_at")
        except Quote.DoesNotExist:
            return QuoteComment.objects.none()

    def get_object_quote(self):
        token = self.kwargs.get("token")
        try:
            return Quote.objects.get(public_token=token, public_enabled=True)
        except Quote.DoesNotExist:
            raise NotFound("Quote not found or not publicly accessible.")

    def create(self, request, *args, **kwargs):
        quote = self.get_object_quote()
        
        # Check if company allows comments
        if hasattr(quote.company, "quote_payment_config"):
            if not quote.company.quote_payment_config.allow_customer_comments:
                raise PermissionDenied("Comments are not allowed for this quote.")
        
        serializer = QuoteCommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Create comment linked to quote
        comment = serializer.save(
            quote=quote,
            company=quote.company,
            comment_type=request.data.get("comment_type", "question"),
            status="new"
        )
        
        # Notify staff
        self._notify_staff_of_comment(quote, comment)
        
        return Response(
            QuoteCommentSerializer(comment).data,
            status=status.HTTP_201_CREATED
        )

    def _notify_staff_of_comment(self, quote, comment):
        """Send notification email to company staff."""
        memberships = UserCompanyMembership.objects.filter(
            company=quote.company,
            is_active=True,
            user__is_active=True,
        ).select_related("user")
        if memberships.exists():
            staff_emails = [
                membership.user.email
                for membership in memberships
                if membership.user.is_staff and membership.user.email
            ]
            if not staff_emails:
                staff_emails = [
                    membership.user.email
                    for membership in memberships
                    if membership.effective_role == "owner" and membership.user.email
                ]
            
            if staff_emails:
                try:
                    subject = f"New comment on Quote {quote.number}"
                    message = f"""
A customer has left a {comment.get_comment_type_display()} on quote {quote.number}:

From: {comment.author_name} ({comment.author_email})
Type: {comment.get_comment_type_display()}
Message: {comment.message}

Please log in to respond.
                    """
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        staff_emails,
                        fail_silently=True
                    )
                except Exception:
                    pass  # Don't fail the request if email fails


class PublicPaymentCreateView(generics.CreateAPIView):
    """
    Create a payment for a quote via public token.
    POST /api/public/quotes/{token}/payments/
    """
    permission_classes = [permissions.AllowAny]
    serializer_class = PaymentCreateSerializer

    def get_quote_from_token(self):
        token = self.kwargs.get("token")
        try:
            return Quote.objects.get(public_token=token, public_enabled=True)
        except Quote.DoesNotExist:
            raise NotFound("Quote not found or not publicly accessible.")

    def create(self, request, *args, **kwargs):
        quote = self.get_quote_from_token()
        
        # Check payment config
        config = quote.company.quote_payment_config if hasattr(quote.company, "quote_payment_config") else None
        
        # Validate payment amount
        payment_type = request.data.get("payment_type", "deposit")
        amount = request.data.get("amount")
        
        if not amount:
            raise ValidationError({"amount": "Payment amount is required."})
        
        try:
            amount = Decimal(str(amount))
        except:
            raise ValidationError({"amount": "Invalid amount."})
        
        # Validate against quote total
        if payment_type == "full" and amount != quote.total:
            raise ValidationError({"amount": f"Full payment must be {quote.total}."})
        elif payment_type == "deposit":
            min_deposit = config.min_deposit_amount if config else Decimal("0.00")
            calculated_deposit = quote.total * (config.deposit_percentage / Decimal("100")) if config else Decimal("0.00")
            min_required = max(min_deposit, calculated_deposit)
            if amount < min_required:
                raise ValidationError({"amount": f"Minimum deposit is {min_required}."})
        
        # Create payment (status pending - actual processing would be done by payment gateway)
        payment = Payment.objects.create(
            company=quote.company,
            quote=quote,
            amount=amount,
            payment_type=payment_type,
            status="pending",
            payment_method=request.data.get("payment_method", ""),
            customer_email=request.data.get("customer_email", ""),
            customer_name=request.data.get("customer_name", ""),
        )
        
        # In real implementation, integrate with Stripe/PayPal/etc here
        # For now, payment stays in pending status
        
        return Response(
            PaymentSerializer(payment).data,
            status=status.HTTP_201_CREATED
        )


class QuotePaymentConfigView(generics.RetrieveUpdateAPIView):
    """
    Get/update quote payment configuration for a company (staff only).
    GET/PUT /api/company/payment-config/
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = QuotePaymentConfigSerializer

    def get_object(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")

        config, created = QuotePaymentConfig.objects.get_or_create(
            company=company
        )
        return config

    def perform_update(self, serializer):
        # Only allow owner/admin to update
        if get_request_company_role(self.request) not in ["owner", "admin"]:
            raise PermissionDenied("Only owners and admins can update payment settings.")
        serializer.save()


class PublicWorkRequestCreateView(APIView):
    """
    Public work-request intake for customer request forms.
    POST /api/public/work-requests/
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        company_id = request.data.get("company_id")
        if not company_id:
            return Response({"detail": "company_id is required."}, status=400)

        try:
            company = Company.objects.get(id=company_id)
        except Company.DoesNotExist:
            return Response({"detail": "Company not found."}, status=404)

        feature_settings = getattr(company, "feature_settings", None)
        if feature_settings and not feature_settings.enable_customer_requests:
            return Response({"detail": "Customer request intake is disabled for this company."}, status=403)

        customer_id = request.data.get("customer_id")
        customer = None
        if customer_id:
            customer = Customer.objects.filter(id=customer_id, company=company).first()
            if not customer:
                return Response({"detail": "customer_id is invalid for this company."}, status=400)
        else:
            customer_name = (request.data.get("customer_name") or "").strip()
            if not customer_name:
                return Response({"detail": "Provide customer_id or customer_name."}, status=400)

            customer_email = (request.data.get("customer_email") or "").strip().lower()
            customer_phone = (request.data.get("customer_phone") or "").strip()
            if customer_email:
                customer = Customer.objects.filter(company=company, email__iexact=customer_email).first()

            if not customer:
                customer = Customer.objects.create(
                    company=company,
                    name=customer_name,
                    email=customer_email,
                    phone=customer_phone,
                )

        title = (request.data.get("title") or "").strip()
        description = (request.data.get("description") or "").strip()
        location = (request.data.get("location") or "").strip()
        if not title or not description or not location:
            return Response({"detail": "title, description, and location are required."}, status=400)

        preferred_start_date = parse_date(request.data.get("preferred_start_date") or "")
        preferred_end_date = parse_date(request.data.get("preferred_end_date") or "")
        preferred_contact = (request.data.get("preferred_contact") or "email").strip().lower()
        if preferred_contact not in {"email", "phone", "sms"}:
            preferred_contact = "email"

        work_request = CustomerWorkRequest.objects.create(
            company=company,
            customer=customer,
            title=title,
            description=description,
            location=location,
            preferred_contact=preferred_contact,
            preferred_start_date=preferred_start_date,
            preferred_end_date=preferred_end_date,
            status="new",
        )

        return Response(
            {
                "id": work_request.id,
                "public_token": work_request.public_token,
                "status": work_request.status,
                "title": work_request.title,
                "customer_id": work_request.customer_id,
                "created_at": work_request.created_at,
            },
            status=201,
        )


class PublicWorkRequestStatusView(APIView):
    """
    Public status tracking for a work request via token.
    GET /api/public/work-requests/{token}/status/
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, token):
        work_request = CustomerWorkRequest.objects.filter(public_token=token).select_related("job").first()
        if not work_request:
            return Response({"detail": "Work request not found."}, status=404)

        latest_quote = work_request.quotes.order_by("-created_at").first()
        return Response(
            {
                "id": work_request.id,
                "status": work_request.status,
                "title": work_request.title,
                "location": work_request.location,
                "preferred_start_date": work_request.preferred_start_date,
                "preferred_end_date": work_request.preferred_end_date,
                "job_id": work_request.job_id,
                "job_status": (work_request.job.status if work_request.job_id else None),
                "latest_quote_id": (latest_quote.id if latest_quote else None),
                "latest_quote_status": (latest_quote.status if latest_quote else None),
                "created_at": work_request.created_at,
                "updated_at": work_request.updated_at,
            }
        )

