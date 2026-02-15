from datetime import datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import (
    ApiRequestLog,
    BankAccount,
    CommunicationDelivery,
    CommunicationTemplate,
    CompanyFeatureSettings,
    CompanySettings,
    CompanySubscription,
    Currency,
    Customer,
    CustomerWorkRequest,
    EnhancementRequest,
    GoodReceiving,
    GoodReceivingLineItem,
    Invoice,
    InvoiceLineItem,
    Job,
    JobCard,
    JobCardEntry,
    JobCardLineItem,
    JobEvidenceAttachment,
    JobLineItem,
    JobEvent,
    JobPhase,
    MobileSyncBatch,
    MobileSyncOperation,
    PaymentTerm,
    PurchaseOrder,
    PurchaseOrderLineItem,
    Quote,
    QuoteLineItem,
    RoadmapItem,
    SupportTicket,
    SupportTicketMessage,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
    TenantAuditEvent,
    UnitOfMeasure,
)
from .permissions import IsCompanyActiveOrReadOnly
from .pdf import generate_purchase_order_pdf
from .tenancy import get_active_company, get_request_company_role, user_has_company_access
from .communications import deliver_communication, queue_delivery
from .subscriptions import enforce_company_subscription_access
from accounts.models import ResellerCompanyLink
from .serializers_docs import InvoiceSerializer, QuoteSerializer
from .serializers_v2 import (
    ApiRequestLogSerializer,
    BankAccountSerializer,
    CommunicationDeliverySerializer,
    CommunicationTemplateSerializer,
    CompanyFeatureSettingsSerializer,
    CompanySettingsSerializer,
    CompanySubscriptionSerializer,
    CurrencySerializer,
    CustomerSerializer,
    CustomerWorkRequestCreateSerializer,
    CustomerWorkRequestSerializer,
    EnhancementRequestSerializer,
    GoodReceivingCreateSerializer,
    GoodReceivingLineItemSerializer,
    GoodReceivingSerializer,
    JobCardLineItemSerializer,
    JobLineItemSerializer,
    JobCardSerializer,
    JobCardEntrySerializer,
    JobCreateSerializer,
    JobEvidenceAttachmentSerializer,
    JobEventSerializer,
    JobPhaseSerializer,
    JobSerializer,
    MobileSyncBatchSerializer,
    MobileSyncOperationSerializer,
    PaymentTermSerializer,
    PurchaseOrderCreateSerializer,
    PurchaseOrderLineItemSerializer,
    PurchaseOrderSerializer,
    QuoteFromWorkRequestSerializer,
    RoadmapItemSerializer,
    SupportTicketMessageSerializer,
    SupportTicketSerializer,
    SupplierInvoiceSerializer,
    SupplierSerializer,
    SupplierPaymentSerializer,
    TenantAuditEventSerializer,
    UnitOfMeasureSerializer,
)


def as_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class TenantScopedMixin:
    """
    Ensures everything is filtered to request.user.company.
    """

    def get_company(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        return company

    def ensure_feature_enabled(self, feature_name, message):
        company = self.get_company()
        settings, _ = CompanyFeatureSettings.objects.get_or_create(company=company)
        if not getattr(settings, feature_name, False):
            raise PermissionDenied(message)


class CurrencyViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CurrencySerializer
    queryset = Currency.objects.all().order_by("code")


class PaymentTermViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PaymentTermSerializer
    queryset = PaymentTerm.objects.all().order_by("days", "name")


class CompanySettingsViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CompanySettingsSerializer

    def get_queryset(self):
        company = self.get_company()
        return CompanySettings.objects.filter(company=company)

    def list(self, request, *args, **kwargs):
        company = self.get_company()
        obj, _ = CompanySettings.objects.get_or_create(company=company)
        return Response(self.get_serializer(obj).data)

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use PATCH on existing company settings."}, status=405)

    def perform_update(self, serializer):
        if get_request_company_role(self.request) not in ["owner", "admin"]:
            raise PermissionDenied("Only owners/admins can update company settings.")
        serializer.save()


class UnitOfMeasureViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = UnitOfMeasureSerializer

    def get_queryset(self):
        company = self.get_company()
        return UnitOfMeasure.objects.filter(company=company).order_by("code")

    def perform_create(self, serializer):
        serializer.save(company=self.get_company())


class CustomerViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CustomerSerializer

    def get_queryset(self):
        company = self.get_company()
        return Customer.objects.filter(company=company).order_by("-created_at")

    def perform_create(self, serializer):
        company = self.get_company()
        serializer.save(company=company)

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        customer = self.get_object()
        jobs = customer.jobs.all()
        invoices = customer.company.invoices.filter(job__customer=customer).exclude(status="void")
        total_invoice = sum((inv.total for inv in invoices), Decimal("0.00"))
        paid_invoice = sum((inv.total for inv in invoices if inv.status == "paid"), Decimal("0.00"))
        return Response(
            {
                "customer_id": customer.id,
                "job_count": jobs.count(),
                "invoice_count": invoices.count(),
                "invoiced_total": total_invoice,
                "paid_total": paid_invoice,
                "outstanding_total": total_invoice - paid_invoice,
            }
        )

    @action(detail=True, methods=["get"], url_path="visibility")
    def visibility(self, request, pk=None):
        customer = self.get_object()
        company = customer.company

        jobs_qs = customer.jobs.order_by("-created_at")
        work_requests_qs = customer.work_requests.select_related("assigned_to", "job").order_by("-created_at")
        quotes_qs = (
            Quote.objects.filter(company=company, customer=customer)
            .select_related("job", "customer", "work_request")
            .prefetch_related("line_items")
            .order_by("-created_at")
        )
        invoices_qs = (
            Invoice.objects.filter(company=company, job__customer=customer)
            .select_related("job", "quote")
            .prefetch_related("line_items")
            .order_by("-created_at")
        )

        return Response(
            {
                "customer": CustomerSerializer(customer).data,
                "jobs": JobSerializer(jobs_qs, many=True).data,
                "work_requests": CustomerWorkRequestSerializer(work_requests_qs, many=True).data,
                "quotes": QuoteSerializer(quotes_qs, many=True).data,
                "invoices": InvoiceSerializer(invoices_qs, many=True).data,
            }
        )


class SupplierViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = SupplierSerializer

    def get_queryset(self):
        company = self.get_company()
        return Supplier.objects.filter(company=company).order_by("name")

    def perform_create(self, serializer):
        serializer.save(company=self.get_company())

    @action(detail=True, methods=["get"], url_path="visibility")
    def visibility(self, request, pk=None):
        supplier = self.get_object()
        company = supplier.company

        purchase_orders_qs = (
            supplier.purchase_orders.select_related("job", "currency", "created_by")
            .prefetch_related("line_items")
            .order_by("-created_at")
        )
        receivings_qs = (
            supplier.good_receivings.select_related("purchase_order", "job", "captured_by")
            .prefetch_related("line_items")
            .order_by("-captured_at")
        )
        invoices_qs = supplier.invoices.select_related("good_receiving", "job").order_by("-created_at")
        payments_qs = (
            SupplierPayment.objects.filter(company=company)
            .filter(
                Q(supplier_invoice__supplier=supplier)
                | Q(allocations__supplier_invoice__supplier=supplier)
            )
            .select_related("bank_account", "supplier_invoice", "created_by")
            .prefetch_related("allocations")
            .distinct()
            .order_by("-created_at")
        )

        return Response(
            {
                "supplier": SupplierSerializer(supplier).data,
                "purchase_orders": PurchaseOrderSerializer(purchase_orders_qs, many=True).data,
                "receivings": GoodReceivingSerializer(receivings_qs, many=True).data,
                "invoices": SupplierInvoiceSerializer(invoices_qs, many=True).data,
                "payments": SupplierPaymentSerializer(payments_qs, many=True).data,
            }
        )


class PurchaseOrderViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            PurchaseOrder.objects.filter(company=company)
            .select_related("supplier", "job", "currency", "created_by")
            .prefetch_related("line_items")
            .order_by("-created_at")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return PurchaseOrderCreateSerializer
        return PurchaseOrderSerializer

    def perform_create(self, serializer):
        serializer.save(company=self.get_company(), created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def add_line(self, request, pk=None):
        po = self.get_object()
        payload = request.data.copy()
        payload["purchase_order"] = po.id
        ser = PurchaseOrderLineItemSerializer(data=payload)
        ser.is_valid(raise_exception=True)
        line = ser.save(company=po.company, purchase_order=po)
        po.refresh_receiving_status()
        return Response(PurchaseOrderLineItemSerializer(line).data, status=201)

    @action(detail=True, methods=["patch"], url_path=r"line/(?P<line_id>[^/.]+)")
    def update_line(self, request, pk=None, line_id=None):
        po = self.get_object()
        line = po.line_items.filter(id=line_id).first()
        if not line:
            return Response({"detail": "PO line not found."}, status=404)
        serializer = PurchaseOrderLineItemSerializer(line, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        po.refresh_receiving_status()
        return Response(PurchaseOrderLineItemSerializer(updated).data)

    @action(detail=True, methods=["delete"], url_path=r"line/(?P<line_id>[^/.]+)")
    def delete_line(self, request, pk=None, line_id=None):
        po = self.get_object()
        line = po.line_items.filter(id=line_id).first()
        if not line:
            return Response({"detail": "PO line not found."}, status=404)
        if (line.quantity_received or Decimal("0.00")) > Decimal("0.00"):
            return Response({"detail": "Cannot delete a PO line that already has receipts."}, status=400)
        line.delete()
        po.refresh_receiving_status()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        po = self.get_object()
        new_status = (request.data.get("status") or "").strip()
        valid = {choice[0] for choice in PurchaseOrder.STATUS_CHOICES}
        if new_status not in valid:
            return Response({"detail": f"Invalid status. Valid: {sorted(valid)}"}, status=400)
        po.status = new_status
        if new_status == "sent" and not po.sent_at:
            po.sent_at = timezone.now()
        po.save(update_fields=["status", "sent_at"])
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"], url_path="send")
    def send_purchase_order(self, request, pk=None):
        po = self.get_object()
        if not po.line_items.exists():
            return Response({"detail": "Purchase order has no lines to send."}, status=400)
        if po.status != "sent":
            po.status = "sent"
            if not po.sent_at:
                po.sent_at = timezone.now()
            po.save(update_fields=["status", "sent_at"])
        filename, abs_path = generate_purchase_order_pdf(po)
        file_url = request.build_absolute_uri(f"/media/{filename}")
        delivery_payload = None
        if po.supplier and po.supplier.email:
            delivery = queue_delivery(
                company=po.company,
                channel="email",
                to_address=po.supplier.email,
                to_name=po.supplier.name,
                template_key="purchase_order_sent",
                subject=f"Purchase Order {po.po_number}",
                body=(
                    "Purchase order {po_number} has been issued.\n"
                    "Supplier: {supplier_name}\n"
                    "PDF: {pdf_url}\n"
                    "Total: {po_total}"
                ),
                context={
                    "po_number": po.po_number,
                    "supplier_name": po.supplier.name,
                    "pdf_url": file_url,
                    "po_total": str(po.total),
                },
                related_model="purchase_order",
                related_id=str(po.id),
                requested_by=request.user,
            )
            delivery = deliver_communication(delivery)
            delivery_payload = {
                "id": delivery.id,
                "status": delivery.status,
                "channel": delivery.channel,
                "attempts": delivery.attempts,
                "last_error": delivery.last_error,
            }
        return Response(
            {
                "detail": "Purchase order prepared and marked as sent. PDF generated to dev outbox.",
                "purchase_order": PurchaseOrderSerializer(po).data,
                "pdf_filename": filename,
                "pdf_url": file_url,
                "pdf_path": abs_path,
                "delivered_to": po.supplier.email or None,
                "delivery": delivery_payload,
            }
        )

    @action(detail=True, methods=["post"], url_path="print")
    def print_purchase_order(self, request, pk=None):
        po = self.get_object()
        if not po.line_items.exists():
            return Response({"detail": "Purchase order has no lines to print."}, status=400)
        filename, abs_path = generate_purchase_order_pdf(po)
        file_url = request.build_absolute_uri(f"/media/{filename}")
        return Response(
            {
                "detail": "Purchase order PDF generated for print.",
                "purchase_order": PurchaseOrderSerializer(po).data,
                "pdf_filename": filename,
                "pdf_url": file_url,
                "pdf_path": abs_path,
            }
        )


class GoodReceivingViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            GoodReceiving.objects.filter(company=company)
            .select_related("purchase_order", "supplier", "job", "captured_by", "verified_by")
            .prefetch_related("line_items")
            .order_by("-captured_at")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return GoodReceivingCreateSerializer
        return GoodReceivingSerializer

    def perform_create(self, serializer):
        serializer.save(captured_by=self.request.user)

    @action(detail=True, methods=["post"])
    def add_line(self, request, pk=None):
        gr = self.get_object()
        payload = request.data.copy()
        payload["good_receiving"] = gr.id
        ser = GoodReceivingLineItemSerializer(data=payload)
        ser.is_valid(raise_exception=True)
        line = ser.save(good_receiving=gr)
        return Response(GoodReceivingLineItemSerializer(line).data, status=201)

    @action(detail=False, methods=["get"], url_path="outstanding-pos")
    def outstanding_pos(self, request):
        company = self.get_company()
        pos = (
            PurchaseOrder.objects.filter(company=company)
            .exclude(status__in=["received", "cancelled"])
            .prefetch_related("line_items")
            .order_by("-created_at")
        )
        results = []
        for po in pos:
            outstanding = []
            for line in po.line_items.all():
                still = line.still_outstanding
                if still > Decimal("0.00"):
                    outstanding.append(
                        {
                            "id": line.id,
                            "description": line.description,
                            "line_type": line.line_type,
                            "stock_item": line.stock_item_id,
                            "stock_item_sku": getattr(line.stock_item, "sku", ""),
                            "quantity": line.quantity,
                            "quantity_received": line.quantity_received,
                            "still_outstanding": still,
                            "unit_price": line.unit_price,
                        }
                    )
            if outstanding:
                results.append(
                    {
                        "id": po.id,
                        "po_number": po.po_number,
                        "status": po.status,
                        "supplier": po.supplier_id,
                        "supplier_name": po.supplier.name,
                        "job": po.job_id,
                        "line_items": outstanding,
                    }
                )
        return Response(results)

    @action(detail=False, methods=["post"], url_path="create-good-receipt")
    def create_good_receipt(self, request):
        company = self.get_company()
        po_id = request.data.get("purchase_order")
        if not po_id:
            return Response({"detail": "purchase_order is required."}, status=400)
        po = PurchaseOrder.objects.filter(company=company, id=po_id).first()
        if not po:
            return Response({"detail": "Purchase order not found."}, status=404)
        if po.status in {"received", "cancelled"}:
            return Response({"detail": "Cannot receive a completed/cancelled PO."}, status=400)

        receive_all = as_bool(request.data.get("receive_all"), False)
        lines_payload = request.data.get("lines") or []
        outstanding_map = {}
        for line in po.line_items.all():
            still = line.still_outstanding
            if still > Decimal("0.00"):
                outstanding_map[str(line.id)] = line
        if not outstanding_map:
            return Response({"detail": "No outstanding lines available for receipt."}, status=400)

        selected = []
        if receive_all:
            for line in outstanding_map.values():
                selected.append(
                    {
                        "purchase_order_line": line.id,
                        "quantity_received": str(line.still_outstanding),
                        "notes": "",
                    }
                )
        else:
            for item in lines_payload:
                line_id = str(item.get("purchase_order_line") or "")
                line = outstanding_map.get(line_id)
                if not line:
                    continue
                selected.append(
                    {
                        "purchase_order_line": line.id,
                        "quantity_received": item.get("quantity_received"),
                        "notes": item.get("notes", ""),
                    }
                )
        if not selected:
            return Response({"detail": "No valid lines selected for receipt."}, status=400)

        with transaction.atomic():
            gr = GoodReceiving.objects.create(
                receipt_type="po",
                purchase_order=po,
                status=request.data.get("status") or "completed",
                po_complete=as_bool(request.data.get("po_complete"), False),
                notes=request.data.get("notes") or "",
                captured_by=request.user,
            )
            created_lines = []
            for item in selected:
                ser = GoodReceivingLineItemSerializer(
                    data={
                        "good_receiving": gr.id,
                        "purchase_order_line": item["purchase_order_line"],
                        "quantity_received": item["quantity_received"],
                        "notes": item.get("notes", ""),
                    }
                )
                ser.is_valid(raise_exception=True)
                line = ser.save(good_receiving=gr)
                created_lines.append(line.id)
            po.refresh_from_db()
            po.refresh_receiving_status()
            if as_bool(request.data.get("mark_po_complete"), False):
                po.refresh_from_db()
                if po.status != "received":
                    return Response(
                        {
                            "detail": "PO still has outstanding quantities and cannot be marked complete.",
                            "good_receiving": GoodReceivingSerializer(gr).data,
                            "created_line_ids": created_lines,
                        },
                        status=400,
                    )

        payload = GoodReceivingSerializer(gr).data
        payload["created_line_ids"] = created_lines
        return Response(payload, status=201)


class BankAccountViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = BankAccountSerializer

    def get_queryset(self):
        return BankAccount.objects.filter(company=self.get_company()).order_by("name")

    def perform_create(self, serializer):
        serializer.save(company=self.get_company())


class SupplierInvoiceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = SupplierInvoiceSerializer

    def get_queryset(self):
        company = self.get_company()
        return (
            SupplierInvoice.objects.filter(company=company)
            .select_related("supplier", "good_receiving", "job")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        company = self.get_company()
        supplier = serializer.validated_data.get("supplier")
        job = serializer.validated_data.get("job")
        good_receiving = serializer.validated_data.get("good_receiving")
        if supplier and supplier.company_id != company.id:
            raise ValidationError("Supplier does not belong to your company.")
        if job and job.company_id != company.id:
            raise ValidationError("Job does not belong to your company.")
        if good_receiving and good_receiving.company_id != company.id:
            raise ValidationError("Goods receipt does not belong to your company.")
        if good_receiving and supplier and good_receiving.supplier_id and good_receiving.supplier_id != supplier.id:
            raise ValidationError("Goods receipt supplier must match supplier invoice supplier.")
        serializer.save(company=company)


class CustomerWorkRequestViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            CustomerWorkRequest.objects.filter(company=company)
            .select_related("customer", "assigned_to", "job")
            .prefetch_related("quotes")
            .order_by("-created_at")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CustomerWorkRequestCreateSerializer
        return CustomerWorkRequestSerializer

    def perform_create(self, serializer):
        self.ensure_feature_enabled(
            "enable_customer_requests",
            "Customer requests module is disabled for this company.",
        )
        company = self.get_company()
        serializer.save(company=company)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        output = CustomerWorkRequestSerializer(serializer.instance).data
        return Response(output, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def acknowledge(self, request, pk=None):
        work_request = self.get_object()
        notes = (request.data.get("notes") or "").strip()

        if work_request.status == "new":
            work_request.mark_status("acknowledged", user=request.user, notes=notes)
        elif notes:
            work_request.team_notes = (
                f"{work_request.team_notes}\n{notes}".strip()
                if work_request.team_notes else
                notes
            )
            work_request.save(update_fields=["team_notes", "updated_at"])

        return Response(CustomerWorkRequestSerializer(work_request).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        work_request = self.get_object()
        user_id = request.data.get("assigned_to")
        if not user_id:
            return Response({"detail": "assigned_to is required."}, status=400)

        User = get_user_model()
        try:
            assigned_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "Assigned user not found in your company."}, status=400)
        if not user_has_company_access(assigned_user, work_request.company_id):
            return Response({"detail": "Assigned user not found in your company."}, status=400)

        notes = (request.data.get("notes") or "").strip()

        with transaction.atomic():
            if work_request.status == "new":
                work_request.status = "acknowledged"
                work_request.acknowledged_at = timezone.now()
            work_request.assigned_to = assigned_user
            if notes:
                work_request.team_notes = (
                    f"{work_request.team_notes}\n{notes}".strip()
                    if work_request.team_notes else
                    notes
                )
            work_request.save()

            if work_request.job_id:
                JobEvent.objects.create(
                    company=work_request.company,
                    job=work_request.job,
                    event_type="system",
                    message=f"Work request assigned to {assigned_user.email}",
                    created_by=request.user,
                )
                card, _ = JobCard.objects.get_or_create(
                    company=work_request.company,
                    job=work_request.job,
                    defaults={
                        "assigned_to": assigned_user,
                        "created_by": request.user,
                    },
                )
                if card.assigned_to_id != assigned_user.id:
                    card.assigned_to = assigned_user
                    card.save(update_fields=["assigned_to", "updated_at"])

        return Response(CustomerWorkRequestSerializer(work_request).data)

    @action(detail=True, methods=["post"])
    def create_quote(self, request, pk=None):
        self.ensure_feature_enabled(
            "enable_customer_requests",
            "Customer requests module is disabled for this company.",
        )
        work_request = self.get_object()

        if work_request.status in {"cancelled", "completed"}:
            return Response({"detail": "Cannot create quote from closed work request."}, status=400)

        serializer = QuoteFromWorkRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        settings, _ = CompanySettings.objects.get_or_create(company=work_request.company)

        default_currency = "USD"
        if work_request.customer.currency_id:
            default_currency = work_request.customer.currency_id
        else:
            company_currency = getattr(getattr(work_request.company, "settings", None), "default_currency_id", None)
            if company_currency:
                default_currency = company_currency

        with transaction.atomic():
            quote = Quote.objects.create(
                company=work_request.company,
                customer=work_request.customer,
                job=work_request.job,
                work_request=work_request,
                number=settings.generate_quote_number(),
                version=1,
                status="draft",
                currency=data.get("currency") or default_currency,
                tax_rate=data.get("tax_rate", Decimal("0.00")),
                markup_type=data.get("markup_type", "none"),
                markup_value=data.get("markup_value", Decimal("0.00")),
                discount_amount=data.get("discount_amount", Decimal("0.00")),
                notes=data.get("notes") or work_request.description,
                created_by=request.user,
            )

            line_items = data.get("line_items") or []
            if line_items:
                QuoteLineItem.objects.bulk_create(
                    [
                        QuoteLineItem(
                            company=work_request.company,
                            quote=quote,
                            description=item["description"],
                            quantity=item.get("quantity", Decimal("1.00")),
                            unit_price=item.get("unit_price", Decimal("0.00")),
                            unit=item.get("unit", ""),
                        )
                        for item in line_items
                    ]
                )
            else:
                QuoteLineItem.objects.create(
                    company=work_request.company,
                    quote=quote,
                    description=work_request.title,
                    quantity=Decimal("1.00"),
                    unit_price=Decimal("0.00"),
                    unit="EA",
                )

            if work_request.status in {"new", "acknowledged"}:
                work_request.status = "quoted"
                if not work_request.acknowledged_at:
                    work_request.acknowledged_at = timezone.now()
                work_request.save(update_fields=["status", "acknowledged_at", "updated_at"])

            if work_request.job_id:
                JobEvent.objects.create(
                    company=work_request.company,
                    job=work_request.job,
                    event_type="system",
                    message=f"Quote {quote.number} created from work request #{work_request.id}",
                    created_by=request.user,
                )

        return Response(
            {
                "work_request": CustomerWorkRequestSerializer(work_request).data,
                "quote": QuoteSerializer(quote).data,
            },
            status=201,
        )

    @action(detail=True, methods=["post"])
    def create_job(self, request, pk=None):
        work_request = self.get_object()
        if work_request.job_id:
            return Response(
                {
                    "detail": "Job already exists for this work request.",
                    "job": JobSerializer(work_request.job).data,
                },
                status=200,
            )

        scheduled_start = None
        raw_start = request.data.get("scheduled_start")
        if raw_start:
            scheduled_start = parse_datetime(raw_start)
        elif work_request.preferred_start_date:
            naive = datetime.combine(work_request.preferred_start_date, time(hour=8, minute=0))
            scheduled_start = timezone.make_aware(naive, timezone.get_current_timezone())

        with transaction.atomic():
            job = Job.objects.create(
                company=work_request.company,
                customer=work_request.customer,
                title=request.data.get("job_title") or work_request.title,
                description=request.data.get("job_description") or work_request.description,
                status="booked",
                scheduled_start=scheduled_start,
                assigned_to=work_request.assigned_to or request.user,
                created_by=request.user,
            )
            work_request.job = job
            work_request.status = "job_created"
            if not work_request.acknowledged_at:
                work_request.acknowledged_at = timezone.now()
            work_request.save(update_fields=["job", "status", "acknowledged_at", "updated_at"])

            # Keep downstream quote workflow in sync.
            work_request.quotes.filter(job__isnull=True).update(job=job)

            JobEvent.objects.create(
                company=job.company,
                job=job,
                event_type="system",
                message=f"Job created from work request #{work_request.id}",
                created_by=request.user,
            )
            JobCard.objects.get_or_create(
                company=job.company,
                job=job,
                defaults={
                    "assigned_to": job.assigned_to,
                    "created_by": request.user,
                },
            )

        return Response(
            {
                "work_request": CustomerWorkRequestSerializer(work_request).data,
                "job": JobSerializer(job).data,
            },
            status=201,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        work_request = self.get_object()
        if work_request.status in {"completed", "cancelled"}:
            return Response({"detail": "Work request is already closed."}, status=400)

        notes = (request.data.get("notes") or "").strip()
        work_request.team_notes = (
            f"{work_request.team_notes}\nCancelled: {notes}".strip()
            if notes and work_request.team_notes else
            (f"Cancelled: {notes}" if notes else work_request.team_notes)
        )
        work_request.mark_status("cancelled", user=request.user, notes=notes)
        return Response(CustomerWorkRequestSerializer(work_request).data)

    @action(detail=True, methods=["post"])
    def mark_completed(self, request, pk=None):
        work_request = self.get_object()
        if work_request.status in {"completed", "cancelled"}:
            return Response({"detail": "Work request is already closed."}, status=400)

        notes = (request.data.get("notes") or "").strip()
        work_request.mark_status("completed", user=request.user, notes=notes)

        if work_request.job_id and work_request.job.status not in {"done", "invoiced", "paid"}:
            old = work_request.job.status
            work_request.job.status = "done"
            work_request.job.save(update_fields=["status"])
            JobEvent.objects.create(
                company=work_request.job.company,
                job=work_request.job,
                event_type="status",
                message="Work request marked complete",
                old_status=old,
                new_status="done",
                created_by=request.user,
            )

        return Response(CustomerWorkRequestSerializer(work_request).data)


class JobViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            Job.objects.filter(company=company)
            .select_related("customer", "assigned_to", "job_card", "job_card__assigned_to")
            .prefetch_related(
                "events",
                "phases",
                "cost_entries",
                "job_card_entries",
                "job_card__line_items",
                "line_items",
            )
        )

    def get_serializer_class(self):
        if self.action == "create":
            return JobCreateSerializer
        return JobSerializer

    def perform_create(self, serializer):
        company = self.get_company()
        job = serializer.save(company=company, created_by=self.request.user)
        self._ensure_job_card(job, created_by=self.request.user)
        JobEvent.objects.create(
            company=company,
            job=job,
            event_type="system",
            message="Job created",
            created_by=self.request.user,
        )

    def _ensure_job_card(self, job, created_by=None):
        card, created = JobCard.objects.get_or_create(
            company=job.company,
            job=job,
            defaults={
                "assigned_to": job.assigned_to,
                "created_by": created_by or self.request.user,
            },
        )
        if job.assigned_to_id and card.assigned_to_id != job.assigned_to_id:
            card.assigned_to = job.assigned_to
            card.save(update_fields=["assigned_to", "updated_at"])
        return card, created

    def _resolve_job_card_assignee(self, job, user_id):
        if not user_id:
            return job.assigned_to
        User = get_user_model()
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            raise ValidationError("Assigned user not found in your company.")
        if not user_has_company_access(user, job.company_id):
            raise ValidationError("Assigned user not found in your company.")
        return user

    @action(detail=True, methods=["post"])
    def add_note(self, request, pk=None):
        job = self.get_object()
        msg = request.data.get("message", "").strip()
        if not msg:
            return Response({"detail": "message is required"}, status=400)

        ev = JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="note",
            message=msg,
            created_by=request.user,
        )
        return Response(JobEventSerializer(ev).data, status=201)

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        job = self.get_object()
        new_status = request.data.get("status", "").strip()
        valid = {c[0] for c in Job._meta.get_field("status").choices}
        if new_status not in valid:
            return Response({"detail": f"Invalid status. Valid: {sorted(valid)}"}, status=400)

        old = job.status
        if old == new_status:
            return Response({"detail": "Status unchanged"}, status=200)

        job.status = new_status
        job.save(update_fields=["status"])

        ev = JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="status",
            message=f"Status changed: {old} -> {new_status}",
            old_status=old,
            new_status=new_status,
            created_by=request.user,
        )
        return Response({"job_id": job.id, "old": old, "new": new_status, "event": JobEventSerializer(ev).data})

    @action(detail=True, methods=["post"])
    def assign_team(self, request, pk=None):
        job = self.get_object()
        user_id = request.data.get("assigned_to")
        if not user_id:
            return Response({"detail": "assigned_to is required"}, status=400)

        User = get_user_model()
        try:
            assigned_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "Assigned user not found in your company."}, status=400)
        if not user_has_company_access(assigned_user, job.company_id):
            return Response({"detail": "Assigned user not found in your company."}, status=400)

        old_assignee = job.assigned_to.email if job.assigned_to_id else "unassigned"
        job.assigned_to = assigned_user

        raw_start = request.data.get("scheduled_start")
        raw_end = request.data.get("scheduled_end")
        if raw_start:
            parsed = parse_datetime(raw_start)
            if parsed:
                job.scheduled_start = parsed
        if raw_end:
            parsed = parse_datetime(raw_end)
            if parsed:
                job.scheduled_end = parsed

        job.save(update_fields=["assigned_to", "scheduled_start", "scheduled_end"])
        card, _ = self._ensure_job_card(job, created_by=request.user)
        if card.assigned_to_id != assigned_user.id:
            card.assigned_to = assigned_user
            card.save(update_fields=["assigned_to", "updated_at"])
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="system",
            message=f"Team assignment updated: {old_assignee} -> {assigned_user.email}",
            created_by=request.user,
        )
        return Response(JobSerializer(job).data)

    @action(detail=True, methods=["get"], url_path="job-card")
    def job_card(self, request, pk=None):
        job = self.get_object()
        card, _ = self._ensure_job_card(job, created_by=request.user)
        lines_qs = (
            card.line_items.select_related("phase", "stock_item", "created_by", "invoiced_line_item")
            .order_by("created_at", "id")
        )
        lines = JobCardLineItemSerializer(lines_qs, many=True).data

        entries_qs = job.job_card_entries.select_related("phase", "created_by", "invoiced_line_item").order_by("-created_at")
        entries = JobCardEntrySerializer(entries_qs[:100], many=True).data

        uninvoiced_charges = job.job_card_entries.filter(
            entry_type="additional_charge",
            additional_amount__gt=Decimal("0.00"),
            invoiced_line_item__isnull=True,
        )
        outstanding_additional_total = uninvoiced_charges.aggregate(total=Sum("additional_amount"))
        outstanding_total = outstanding_additional_total["total"] if outstanding_additional_total else None
        pending_billable = [line for line in lines_qs if line.billable and not line.invoiced_line_item_id]
        pending_billable_total = sum((line.billable_total for line in pending_billable), Decimal("0.00"))
        material_cost_total = sum(
            (line.total_cost for line in lines_qs if line.line_type == "material"),
            Decimal("0.00"),
        )

        return Response(
            {
                "job": JobSerializer(job).data,
                "job_card": JobCardSerializer(card).data,
                "lines": lines,
                "entries": entries,
                "line_summary": {
                    "total_lines": len(lines),
                    "material_cost_total": material_cost_total,
                    "open_billable_count": len(pending_billable),
                    "open_billable_total": pending_billable_total,
                },
                "additional_charges": {
                    "open_count": uninvoiced_charges.count(),
                    "open_total": outstanding_total or Decimal("0.00"),
                },
            }
        )

    @action(detail=True, methods=["post"], url_path="job-card-send")
    def send_job_card(self, request, pk=None):
        job = self.get_object()
        card, _ = self._ensure_job_card(job, created_by=request.user)

        assigned_user = self._resolve_job_card_assignee(job, request.data.get("assigned_to"))
        updates = []
        if assigned_user and card.assigned_to_id != assigned_user.id:
            card.assigned_to = assigned_user
            updates.append("assigned_to")
        if assigned_user and job.assigned_to_id != assigned_user.id:
            job.assigned_to = assigned_user
            job.save(update_fields=["assigned_to"])

        if card.status != "sent":
            card.status = "sent"
            card.sent_at = timezone.now()
            updates.extend(["status", "sent_at"])
        if updates:
            card.save(update_fields=list(dict.fromkeys(updates + ["updated_at"])))

        assignee = card.assigned_to.email if card.assigned_to_id else "unassigned"
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="system",
            message=f"Job card sent to team: {assignee}",
            created_by=request.user,
        )
        delivery_payload = None
        if card.assigned_to_id and card.assigned_to.email:
            delivery = queue_delivery(
                company=job.company,
                channel="email",
                to_address=card.assigned_to.email,
                to_name=card.assigned_to.full_name or card.assigned_to.email,
                template_key="job_card_sent",
                subject=f"Job Card: {job.job_number or job.id}",
                body=(
                    "You have been assigned to job {job_number}.\n"
                    "Title: {job_title}\n"
                    "Scheduled start: {scheduled_start}\n"
                    "Scheduled end: {scheduled_end}"
                ),
                context={
                    "job_number": job.job_number or str(job.id),
                    "job_title": job.title,
                    "scheduled_start": str(job.scheduled_start or ""),
                    "scheduled_end": str(job.scheduled_end or ""),
                    "customer_name": job.customer.name if job.customer_id else "",
                },
                related_model="job_card",
                related_id=str(card.id),
                requested_by=request.user,
            )
            delivery = deliver_communication(delivery)
            delivery_payload = {
                "id": delivery.id,
                "status": delivery.status,
                "channel": delivery.channel,
                "attempts": delivery.attempts,
                "last_error": delivery.last_error,
            }
        return Response(
            {
                "job": JobSerializer(job).data,
                "job_card": JobCardSerializer(card).data,
                "delivery": delivery_payload,
            }
        )

    @action(detail=True, methods=["post"], url_path="job-card-line")
    def add_job_card_line(self, request, pk=None):
        job = self.get_object()
        card, _ = self._ensure_job_card(job, created_by=request.user)

        payload = request.data.copy()
        payload["job_card"] = card.id
        serializer = JobCardLineItemSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        line = serializer.save(company=job.company, created_by=request.user)

        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="note",
            message=f"Job card line added ({line.line_type}): {line.description or line.id}",
            created_by=request.user,
        )
        return Response(JobCardLineItemSerializer(line).data, status=201)

    @action(detail=True, methods=["get"], url_path="job-lines")
    def job_lines(self, request, pk=None):
        job = self.get_object()
        lines = job.line_items.select_related("stock_item", "source_quote_line", "created_by").order_by("created_at", "id")
        return Response(JobLineItemSerializer(lines, many=True).data)

    @action(detail=True, methods=["post"], url_path="job-line")
    def add_job_line(self, request, pk=None):
        job = self.get_object()
        payload = request.data.copy()
        payload["job"] = job.id
        serializer = JobLineItemSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        line = serializer.save(company=job.company, created_by=request.user)
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="note",
            message=f"Job line added: {line.description or line.id}",
            created_by=request.user,
        )
        return Response(JobLineItemSerializer(line).data, status=201)

    @action(detail=True, methods=["patch"], url_path=r"job-line/(?P<line_id>[^/.]+)")
    def update_job_line(self, request, pk=None, line_id=None):
        job = self.get_object()
        line = JobLineItem.objects.filter(company=job.company, job=job, id=line_id).first()
        if not line:
            return Response({"detail": "Job line not found."}, status=404)
        serializer = JobLineItemSerializer(line, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(JobLineItemSerializer(updated).data)

    @action(detail=True, methods=["delete"], url_path=r"job-line/(?P<line_id>[^/.]+)")
    def delete_job_line(self, request, pk=None, line_id=None):
        job = self.get_object()
        line = JobLineItem.objects.filter(company=job.company, job=job, id=line_id).first()
        if not line:
            return Response({"detail": "Job line not found."}, status=404)
        line.delete()
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="note",
            message=f"Job line deleted: #{line_id}",
            created_by=request.user,
        )
        return Response(status=204)

    @action(detail=True, methods=["post"], url_path="job-card-entry")
    def add_job_card_entry(self, request, pk=None):
        job = self.get_object()
        self._ensure_job_card(job, created_by=request.user)
        payload = request.data.copy()
        payload["job"] = job.id

        serializer = JobCardEntrySerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        entry = serializer.save(company=job.company, created_by=request.user)

        message = entry.message or entry.additional_description or entry.entry_type
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="note",
            message=f"Job card update ({entry.entry_type}): {message}",
            created_by=request.user,
        )

        return Response(JobCardEntrySerializer(entry).data, status=201)

    @action(detail=True, methods=["patch"], url_path=r"job-card-entry/(?P<entry_id>[^/.]+)")
    def update_job_card_entry(self, request, pk=None, entry_id=None):
        job = self.get_object()
        entry = JobCardEntry.objects.filter(company=job.company, job=job, id=entry_id).first()
        if not entry:
            return Response({"detail": "Job card entry not found."}, status=404)
        serializer = JobCardEntrySerializer(entry, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(JobCardEntrySerializer(updated).data)

    @action(detail=True, methods=["delete"], url_path=r"job-card-entry/(?P<entry_id>[^/.]+)")
    def delete_job_card_entry(self, request, pk=None, entry_id=None):
        job = self.get_object()
        entry = JobCardEntry.objects.filter(company=job.company, job=job, id=entry_id).first()
        if not entry:
            return Response({"detail": "Job card entry not found."}, status=404)
        if entry.invoiced_line_item_id:
            return Response({"detail": "Cannot delete an entry already linked to an invoice line."}, status=400)
        entry.delete()
        return Response(status=204)

    @action(detail=True, methods=["get", "post"], url_path="evidence")
    def evidence(self, request, pk=None):
        job = self.get_object()
        if request.method.lower() == "get":
            items = job.evidence.select_related("captured_by", "job_card_entry").order_by("-captured_at")
            return Response(JobEvidenceAttachmentSerializer(items, many=True).data)

        payload = request.data.copy()
        payload["job"] = job.id
        serializer = JobEvidenceAttachmentSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        evidence = serializer.save(company=job.company, captured_by=request.user)
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="photo",
            message=f"Evidence uploaded: {evidence.evidence_type}",
            created_by=request.user,
        )
        return Response(JobEvidenceAttachmentSerializer(evidence).data, status=201)

    @action(detail=True, methods=["delete"], url_path=r"evidence/(?P<evidence_id>[^/.]+)")
    def delete_evidence(self, request, pk=None, evidence_id=None):
        job = self.get_object()
        evidence = JobEvidenceAttachment.objects.filter(company=job.company, job=job, id=evidence_id).first()
        if not evidence:
            return Response({"detail": "Evidence item not found."}, status=404)
        evidence.delete()
        JobEvent.objects.create(
            company=job.company,
            job=job,
            event_type="system",
            message=f"Evidence deleted: #{evidence_id}",
            created_by=request.user,
        )
        return Response(status=204)

    @action(detail=True, methods=["post"], url_path="mobile-checkin")
    def mobile_checkin(self, request, pk=None):
        job = self.get_object()
        card, _ = self._ensure_job_card(job, created_by=request.user)

        entry = JobCardEntry.objects.create(
            company=job.company,
            job=job,
            entry_type="arrival",
            message=(request.data.get("message") or "Team checked in on site.").strip(),
            created_by=request.user,
        )

        old = job.status
        if job.status in {"new", "booked"}:
            job.status = "in_progress"
            job.save(update_fields=["status"])
            JobEvent.objects.create(
                company=job.company,
                job=job,
                event_type="status",
                message="Mobile check-in started work",
                old_status=old,
                new_status="in_progress",
                created_by=request.user,
            )

        card_updates = []
        if card.status in {"draft", "sent"}:
            card.status = "in_progress"
            card_updates.append("status")
        if not card.sent_at:
            card.sent_at = timezone.now()
            card_updates.append("sent_at")
        if card_updates:
            card.save(update_fields=card_updates + ["updated_at"])

        return Response(
            {
                "job": JobSerializer(job).data,
                "job_card": JobCardSerializer(card).data,
                "entry": JobCardEntrySerializer(entry).data,
            }
        )

    def _build_invoice_from_completion(self, request, job):
        company = job.company
        settings, _ = CompanySettings.objects.get_or_create(company=company)

        include_quote_lines = as_bool(request.data.get("include_quote_lines"), True)
        include_job_card_lines = as_bool(request.data.get("include_job_card_lines"), True)
        include_additional_charges = as_bool(request.data.get("include_additional_charges"), True)
        issue_invoice = as_bool(request.data.get("issue_invoice"), True)
        reuse_draft = as_bool(request.data.get("reuse_draft_invoice"), True)
        pricing_mode = (request.data.get("pricing_mode") or "cost_plus").strip().lower()
        if pricing_mode not in {"cost_plus", "at_cost"}:
            raise ValidationError("pricing_mode must be one of: cost_plus, at_cost.")
        try:
            default_markup_percent = Decimal(str(request.data.get("default_markup_percent", "0.00")))
        except Exception:
            raise ValidationError("default_markup_percent must be a valid decimal value.")
        if default_markup_percent < Decimal("0.00"):
            raise ValidationError("default_markup_percent cannot be negative.")

        with transaction.atomic():
            invoice = None
            if reuse_draft:
                invoice = (
                    Invoice.objects.filter(company=company, job=job, status="draft")
                    .select_for_update()
                    .order_by("-created_at")
                    .first()
                )

            if not invoice:
                customer_currency = job.customer.currency_id if job.customer.currency_id else None
                company_currency = getattr(getattr(company, "settings", None), "default_currency_id", None)
                try:
                    tax_rate = Decimal(str(request.data.get("tax_rate", "0.00")))
                    discount_amount = Decimal(str(request.data.get("discount_amount", "0.00")))
                except Exception:
                    raise ValidationError("tax_rate and discount_amount must be valid decimal values.")
                invoice = Invoice.objects.create(
                    company=company,
                    job=job,
                    number=settings.generate_invoice_number(),
                    status="draft",
                    currency=customer_currency or company_currency or "USD",
                    tax_rate=tax_rate,
                    discount_amount=discount_amount,
                    notes=(request.data.get("invoice_notes") or "").strip(),
                    created_by=request.user,
                )

            added_quote_lines = 0
            if include_quote_lines and not invoice.line_items.exists():
                quote = None
                quote_id = request.data.get("quote_id")
                if quote_id:
                    quote = Quote.objects.filter(company=company, job=job, id=quote_id).first()
                if not quote:
                    quote = (
                        Quote.objects.filter(company=company, job=job, status__in=["accepted", "sent", "draft"])
                        .order_by("-accepted_at", "-created_at")
                        .first()
                    )
                if quote:
                    invoice.quote = quote
                    invoice.currency = quote.currency or invoice.currency
                    invoice.tax_rate = quote.tax_rate
                    invoice.discount_amount = quote.discount_amount
                    if not invoice.notes:
                        invoice.notes = quote.notes
                    invoice.save(update_fields=["quote", "currency", "tax_rate", "discount_amount", "notes"])

                    quote_lines = list(
                        quote.line_items.filter(status="accepted", accepted_job=job).order_by("created_at", "id")
                    )
                    if not quote_lines:
                        quote_lines = list(quote.line_items.filter(status="pending").order_by("created_at", "id"))
                    if not quote_lines:
                        quote_lines = list(quote.line_items.all().order_by("created_at", "id"))
                    InvoiceLineItem.objects.bulk_create(
                        [
                            InvoiceLineItem(
                                company=company,
                                invoice=invoice,
                                description=item.description,
                                quantity=item.quantity,
                                unit_price=item.unit_price,
                                unit=item.unit,
                            )
                            for item in quote_lines
                        ]
                    )
                    if quote.markup_amount > Decimal("0.00"):
                        InvoiceLineItem.objects.create(
                            company=company,
                            invoice=invoice,
                            description=(
                                f"Quote Markup ({quote.markup_value}%)"
                                if quote.markup_type == "percent"
                                else "Quote Markup (Fixed)"
                            ),
                            quantity=Decimal("1.00"),
                            unit_price=quote.markup_amount,
                            unit="EA",
                        )
                    added_quote_lines = len(quote_lines)

            added_job_card_lines = 0
            if include_job_card_lines:
                job_card = JobCard.objects.filter(company=company, job=job).first()
                if job_card:
                    pending_lines = list(
                        JobCardLineItem.objects.select_for_update()
                        .filter(
                            company=company,
                            job_card=job_card,
                            billable=True,
                            invoiced_line_item__isnull=True,
                        )
                        .order_by("created_at", "id")
                    )
                    for line in pending_lines:
                        markup = line.markup_percent or Decimal("0.00")
                        if markup <= Decimal("0.00") and default_markup_percent > Decimal("0.00"):
                            markup = default_markup_percent
                        unit_price = line.unit_cost or Decimal("0.00")
                        if pricing_mode == "cost_plus":
                            unit_price = unit_price * (Decimal("1.00") + (markup / Decimal("100.00")))
                        li = InvoiceLineItem.objects.create(
                            company=company,
                            invoice=invoice,
                            description=line.description or f"{line.line_type.capitalize()} line",
                            quantity=line.quantity,
                            unit_price=unit_price,
                            unit=line.unit or "EA",
                        )
                        line.invoiced_line_item = li
                        line.save(update_fields=["invoiced_line_item", "updated_at"])
                        added_job_card_lines += 1

            added_additional_lines = 0
            if include_additional_charges:
                pending_charges = list(
                    JobCardEntry.objects.select_for_update()
                    .filter(
                        company=company,
                        job=job,
                        entry_type="additional_charge",
                        additional_amount__gt=Decimal("0.00"),
                        invoiced_line_item__isnull=True,
                    )
                    .order_by("created_at")
                )
                for entry in pending_charges:
                    li = InvoiceLineItem.objects.create(
                        company=company,
                        invoice=invoice,
                        description=entry.additional_description or entry.message or "Additional charge",
                        quantity=Decimal("1.00"),
                        unit_price=entry.additional_amount,
                        unit="EA",
                    )
                    entry.invoiced_line_item = li
                    entry.save(update_fields=["invoiced_line_item"])
                    added_additional_lines += 1

            if not invoice.line_items.exists():
                raise ValidationError(
                    "Invoice has no line items. Add quote lines, billable job card lines, or additional charges first."
                )

            issued_now = False
            if issue_invoice and invoice.status == "draft":
                invoice.status = "issued"
                invoice.issued_at = timezone.now()
                invoice.save(update_fields=["status", "issued_at"])
                issued_now = True

            JobEvent.objects.create(
                company=company,
                job=job,
                event_type="system",
                message=(
                    f"Completion invoice {'issued' if issued_now else 'prepared'}: {invoice.number} "
                    f"(quote lines: {added_quote_lines}, job card lines: {added_job_card_lines}, "
                    f"additional lines: {added_additional_lines})"
                ),
                created_by=request.user,
            )

            if issued_now and job.status not in {"paid"}:
                old = job.status
                job.status = "invoiced"
                job.save(update_fields=["status"])
                JobEvent.objects.create(
                    company=company,
                    job=job,
                    event_type="status",
                    message=f"Status changed: {old} -> invoiced",
                    old_status=old,
                    new_status="invoiced",
                    created_by=request.user,
                )

        return invoice

    @action(detail=True, methods=["post"], url_path="mobile-complete")
    def mobile_complete(self, request, pk=None):
        job = self.get_object()
        completion_note = (request.data.get("completion_note") or "Job marked complete.").strip()
        card, _ = self._ensure_job_card(job, created_by=request.user)

        with transaction.atomic():
            entry = JobCardEntry.objects.create(
                company=job.company,
                job=job,
                entry_type="completion",
                message=completion_note,
                created_by=request.user,
            )

            old = job.status
            if job.status not in {"done", "invoiced", "paid"}:
                job.status = "done"
                job.save(update_fields=["status"])
                JobEvent.objects.create(
                    company=job.company,
                    job=job,
                    event_type="status",
                    message="Mobile completion marked job done",
                    old_status=old,
                    new_status="done",
                    created_by=request.user,
                )

            card.status = "completed"
            card.completed_at = timezone.now()
            card.completion_notes = completion_note
            card.save(update_fields=["status", "completed_at", "completion_notes", "updated_at"])

        invoice_payload = None
        if as_bool(request.data.get("create_invoice"), True):
            invoice = self._build_invoice_from_completion(request, job)
            invoice_payload = InvoiceSerializer(invoice).data

        if as_bool(request.data.get("complete_work_requests"), True):
            pending_reqs = job.work_requests.exclude(status__in=["completed", "cancelled"])
            for wr in pending_reqs:
                wr.mark_status("completed", user=request.user, notes="Completed from mobile job flow")

        return Response(
            {
                "job": JobSerializer(job).data,
                "job_card": JobCardSerializer(card).data,
                "completion_entry": JobCardEntrySerializer(entry).data,
                "invoice": invoice_payload,
            }
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        job = self.get_object()
        return Response(job.financial_summary())


class JobPhaseViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = JobPhaseSerializer

    def get_queryset(self):
        company = self.get_company()
        return JobPhase.objects.filter(company=company).select_related("job", "assigned_to").order_by("-created_at")

    def perform_create(self, serializer):
        company = self.get_company()
        job = serializer.validated_data["job"]
        if job.company_id != company.id:
            raise PermissionDenied("Job does not belong to your company.")
        serializer.save(company=company)


class CompanyFeatureSettingsViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CompanyFeatureSettingsSerializer

    def get_queryset(self):
        company = self.get_company()
        return CompanyFeatureSettings.objects.filter(company=company)

    def list(self, request, *args, **kwargs):
        company = self.get_company()
        obj, _ = CompanyFeatureSettings.objects.get_or_create(company=company)
        return Response(self.get_serializer(obj).data)

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use PATCH on existing feature settings."}, status=405)

    def perform_update(self, serializer):
        if get_request_company_role(self.request) not in ["owner", "admin"]:
            raise PermissionDenied("Only owners/admins can update feature settings.")
        serializer.save()


class SupplierPaymentViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = SupplierPaymentSerializer

    def get_queryset(self):
        company = self.get_company()
        return (
            SupplierPayment.objects.filter(company=company)
            .select_related("bank_account", "supplier_invoice", "customer", "verified_by", "created_by")
            .prefetch_related("allocations")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        company = self.get_company()
        serializer.save(company=company, created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        payment = self.get_object()
        if get_request_company_role(request) not in ["owner", "admin"]:
            raise PermissionDenied("Only owners/admins can verify payments.")
        try:
            payment.verify(user=request.user)
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or getattr(exc, "messages", None) or str(exc)
            return Response({"detail": detail}, status=400)
        return Response(self.get_serializer(payment).data)


class CommunicationTemplateViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CommunicationTemplateSerializer

    def get_queryset(self):
        company = self.get_company()
        return CommunicationTemplate.objects.filter(
            Q(company=company) | Q(company__isnull=True)
        ).order_by("template_key", "channel", "locale")

    def perform_create(self, serializer):
        if get_request_company_role(self.request) not in {"owner", "admin"}:
            raise PermissionDenied("Only owners/admins can create templates.")
        serializer.save(company=self.get_company())

    def perform_update(self, serializer):
        if get_request_company_role(self.request) not in {"owner", "admin"}:
            raise PermissionDenied("Only owners/admins can update templates.")
        instance = self.get_object()
        if instance.company_id and instance.company_id != self.get_company().id:
            raise PermissionDenied("Template does not belong to your company.")
        serializer.save()

    def perform_destroy(self, instance):
        if get_request_company_role(self.request) not in {"owner", "admin"}:
            raise PermissionDenied("Only owners/admins can delete templates.")
        if instance.company_id and instance.company_id != self.get_company().id:
            raise PermissionDenied("Template does not belong to your company.")
        instance.delete()


class CommunicationDeliveryViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CommunicationDeliverySerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        company = self.get_company()
        return CommunicationDelivery.objects.filter(company=company).order_by("-created_at")

    def create(self, request, *args, **kwargs):
        company = self.get_company()
        channel = (request.data.get("channel") or "email").strip().lower()
        to_address = (request.data.get("to_address") or "").strip()
        if not to_address:
            return Response({"detail": "to_address is required."}, status=400)

        delivery = queue_delivery(
            company=company,
            channel=channel,
            to_address=to_address,
            to_name=(request.data.get("to_name") or "").strip(),
            template_key=(request.data.get("template_key") or "").strip(),
            locale=(request.data.get("locale") or "en").strip(),
            subject=(request.data.get("subject") or "").strip(),
            body=(request.data.get("rendered_body") or request.data.get("body") or "").strip(),
            context=request.data.get("context") if isinstance(request.data.get("context"), dict) else {},
            related_model=(request.data.get("related_model") or "").strip(),
            related_id=(request.data.get("related_id") or "").strip(),
            requested_by=request.user,
        )
        if as_bool(request.data.get("dispatch_now"), True):
            delivery = deliver_communication(delivery)
        return Response(self.get_serializer(delivery).data, status=201)

    @action(detail=True, methods=["post"])
    def retry(self, request, pk=None):
        delivery = self.get_object()
        if delivery.status == "sent":
            return Response({"detail": "Delivery already sent."}, status=400)
        if delivery.attempts >= delivery.max_attempts:
            return Response({"detail": "Retry limit reached."}, status=400)
        delivery.status = "queued"
        delivery.next_retry_at = None
        delivery.save(update_fields=["status", "next_retry_at", "updated_at"])
        if as_bool(request.data.get("dispatch_now"), True):
            delivery = deliver_communication(delivery)
        return Response(self.get_serializer(delivery).data)


class MobileSyncBatchViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = MobileSyncBatchSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        company = self.get_company()
        return (
            MobileSyncBatch.objects.filter(company=company)
            .select_related("user")
            .prefetch_related("operations")
            .order_by("-received_at")
        )

    def _process_operation(self, company, user, op):
        payload = op.payload or {}
        op.status = "processed"
        op.error_message = ""
        op.result = {}

        try:
            if op.operation_type == "job_checkin":
                job = Job.objects.get(company=company, id=payload.get("job_id"))
                JobCardEntry.objects.create(
                    company=company,
                    job=job,
                    entry_type="arrival",
                    message=(payload.get("message") or "Offline check-in sync."),
                    created_by=user,
                )
                if job.status in {"new", "booked"}:
                    old_status = job.status
                    job.status = "in_progress"
                    job.save(update_fields=["status"])
                    JobEvent.objects.create(
                        company=company,
                        job=job,
                        event_type="status",
                        old_status=old_status,
                        new_status="in_progress",
                        message="Status changed by mobile sync check-in.",
                        created_by=user,
                    )
                op.target_job = job
                op.result = {"job_id": job.id, "status": "in_progress"}

            elif op.operation_type == "job_entry":
                job = Job.objects.get(company=company, id=payload.get("job_id"))
                entry = JobCardEntry.objects.create(
                    company=company,
                    job=job,
                    entry_type=payload.get("entry_type") or "note",
                    message=payload.get("message") or "",
                    additional_description=payload.get("additional_description") or "",
                    additional_amount=Decimal(str(payload.get("additional_amount") or "0.00")),
                    created_by=user,
                )
                op.target_job = job
                op.result = {"job_id": job.id, "entry_id": entry.id}

            elif op.operation_type == "job_card_line":
                job = Job.objects.get(company=company, id=payload.get("job_id"))
                card, _ = JobCard.objects.get_or_create(
                    company=company,
                    job=job,
                    defaults={"assigned_to": job.assigned_to, "created_by": user},
                )
                line = JobCardLineItem.objects.create(
                    company=company,
                    job_card=card,
                    line_type=payload.get("line_type") or "service",
                    stock_item_id=payload.get("stock_item"),
                    description=payload.get("description") or "",
                    quantity=Decimal(str(payload.get("quantity") or "1.00")),
                    unit=payload.get("unit") or "EA",
                    unit_cost=Decimal(str(payload.get("unit_cost") or "0.00")),
                    markup_percent=Decimal(str(payload.get("markup_percent") or "0.00")),
                    billable=as_bool(payload.get("billable"), True),
                    notes=payload.get("notes") or "",
                    created_by=user,
                )
                op.target_job = job
                op.result = {"job_id": job.id, "line_id": line.id}

            elif op.operation_type == "job_complete":
                job = Job.objects.get(company=company, id=payload.get("job_id"))
                completion_note = payload.get("completion_note") or "Completed via offline sync."
                JobCardEntry.objects.create(
                    company=company,
                    job=job,
                    entry_type="completion",
                    message=completion_note,
                    created_by=user,
                )
                if job.status not in {"done", "invoiced", "paid"}:
                    old_status = job.status
                    job.status = "done"
                    job.save(update_fields=["status"])
                    JobEvent.objects.create(
                        company=company,
                        job=job,
                        event_type="status",
                        old_status=old_status,
                        new_status="done",
                        message="Status changed by mobile sync completion.",
                        created_by=user,
                    )
                op.target_job = job
                op.result = {"job_id": job.id, "status": "done"}

            elif op.operation_type == "evidence_upload":
                op.result = {"detail": "Use /api/jobs/{id}/evidence/ for file uploads."}

            else:
                op.result = {"detail": "Operation acknowledged."}
        except Exception as exc:
            op.status = "failed"
            op.error_message = str(exc)
            op.result = {}

        op.processed_at = timezone.now()
        op.save(update_fields=["status", "error_message", "result", "processed_at", "target_job"])
        return op.status

    def _process_batch(self, batch):
        statuses = []
        company = batch.company
        user = batch.user
        for op in batch.operations.order_by("created_at", "id"):
            statuses.append(self._process_operation(company, user, op))

        total = len(statuses)
        failed = len([s for s in statuses if s == "failed"])
        processed = total - failed
        if failed == 0:
            batch.status = "processed"
        elif processed == 0:
            batch.status = "failed"
        else:
            batch.status = "partial"
        batch.summary = {
            "total_operations": total,
            "processed_operations": processed,
            "failed_operations": failed,
        }
        batch.error_message = "" if failed == 0 else f"{failed} operations failed."
        batch.save(update_fields=["status", "summary", "error_message"])
        return batch

    def create(self, request, *args, **kwargs):
        company = self.get_company()
        operations = request.data.get("operations")
        if operations is None or not isinstance(operations, list) or not operations:
            return Response({"detail": "operations[] is required."}, status=400)

        with transaction.atomic():
            batch = MobileSyncBatch.objects.create(
                company=company,
                user=request.user,
                device_id=(request.data.get("device_id") or "").strip(),
                app_version=(request.data.get("app_version") or "").strip(),
                client_generated_at=parse_datetime(request.data.get("client_generated_at") or "")
                if request.data.get("client_generated_at")
                else None,
            )
            for item in operations:
                if not isinstance(item, dict):
                    continue
                MobileSyncOperation.objects.create(
                    batch=batch,
                    company=company,
                    user=request.user,
                    client_operation_id=(item.get("client_operation_id") or f"op-{timezone.now().timestamp()}-{batch.id}"),
                    operation_type=(item.get("operation_type") or "generic"),
                    payload=item.get("payload") if isinstance(item.get("payload"), dict) else {},
                    target_job_id=item.get("target_job") or item.get("job_id"),
                )

        if as_bool(request.data.get("process_now"), True):
            self._process_batch(batch)

        return Response(self.get_serializer(batch).data, status=201)

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        batch = self.get_object()
        self._process_batch(batch)
        return Response(self.get_serializer(batch).data)


class RoadmapItemViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = RoadmapItemSerializer
    queryset = RoadmapItem.objects.all().order_by("target_year", "target_quarter", "title")

    def get_queryset(self):
        qs = RoadmapItem.objects.all().order_by("target_year", "target_quarter", "title")
        if self.request.user.is_superuser:
            return qs
        return qs.filter(is_visible_to_owners=True)

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can create roadmap items.")
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can update roadmap items.")
        serializer.save()

    def perform_destroy(self, instance):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only superusers can delete roadmap items.")
        instance.delete()


class EnhancementRequestViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = EnhancementRequestSerializer

    def get_queryset(self):
        company = self.get_company()
        return EnhancementRequest.objects.filter(company=company).select_related(
            "requested_by", "roadmap_item", "reviewed_by"
        ).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(company=self.get_company(), requested_by=self.request.user)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        enhancement = self.get_object()
        if get_request_company_role(request) not in {"owner", "admin"} and not request.user.is_superuser:
            raise PermissionDenied("Only owners/admins can review enhancement requests.")

        enhancement.status = "accepted"
        enhancement.review_notes = (request.data.get("review_notes") or "").strip()
        enhancement.reviewed_by = request.user
        enhancement.reviewed_at = timezone.now()
        enhancement.save(update_fields=["status", "review_notes", "reviewed_by", "reviewed_at", "updated_at"])

        if as_bool(request.data.get("create_roadmap_item"), False):
            item = RoadmapItem.objects.create(
                title=enhancement.title,
                details=enhancement.details,
                status="backlog",
                target_year=request.data.get("target_year") or None,
                target_quarter=(request.data.get("target_quarter") or "").strip(),
                is_visible_to_owners=True,
                created_by=request.user,
            )
            enhancement.roadmap_item = item
            enhancement.status = "planned"
            enhancement.save(update_fields=["roadmap_item", "status", "updated_at"])
        return Response(self.get_serializer(enhancement).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        enhancement = self.get_object()
        if get_request_company_role(request) not in {"owner", "admin"} and not request.user.is_superuser:
            raise PermissionDenied("Only owners/admins can review enhancement requests.")
        enhancement.status = "rejected"
        enhancement.review_notes = (request.data.get("review_notes") or "").strip()
        enhancement.reviewed_by = request.user
        enhancement.reviewed_at = timezone.now()
        enhancement.save(update_fields=["status", "review_notes", "reviewed_by", "reviewed_at", "updated_at"])
        return Response(self.get_serializer(enhancement).data)


class SupportTicketViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = SupportTicketSerializer

    def get_queryset(self):
        company = self.get_company()
        return (
            SupportTicket.objects.filter(company=company)
            .select_related("created_by", "assigned_to", "reseller_partner")
            .prefetch_related("messages", "messages__author")
            .order_by("-created_at")
        )

    def _resolve_support_email(self, company):
        partner_link = (
            ResellerCompanyLink.objects.filter(
                company=company,
                is_active=True,
                reseller_partner__status="approved",
            )
            .select_related("reseller_partner")
            .order_by("created_at")
            .first()
        )
        if partner_link:
            return partner_link.reseller_partner.support_email, partner_link.reseller_partner
        return getattr(settings, "PLATFORM_SUPPORT_EMAIL", "") or "support@tradebox.local", None

    def perform_create(self, serializer):
        company = self.get_company()
        support_email, partner = self._resolve_support_email(company)
        ticket = serializer.save(company=company, created_by=self.request.user, reseller_partner=partner)
        queue_delivery(
            company=company,
            channel="email",
            to_address=support_email,
            subject=f"New support ticket {ticket.ticket_ref}",
            body=(
                f"Company: {company.name}\n"
                f"Ticket: {ticket.ticket_ref}\n"
                f"Subject: {ticket.subject}\n"
                f"Priority: {ticket.priority}\n\n"
                f"{ticket.description}"
            ),
            related_model="support_ticket",
            related_id=str(ticket.id),
            requested_by=self.request.user,
        )

    @action(detail=True, methods=["post"], url_path="messages")
    def add_message(self, request, pk=None):
        ticket = self.get_object()
        message_text = (request.data.get("message") or "").strip()
        if not message_text:
            raise ValidationError({"message": "message is required."})
        is_internal = as_bool(request.data.get("is_internal"), False)
        msg = SupportTicketMessage.objects.create(
            ticket=ticket,
            company=ticket.company,
            author=request.user,
            message=message_text,
            is_internal=is_internal,
        )

        requester_id = ticket.created_by_id
        author_id = request.user.id if request.user and request.user.is_authenticated else None
        if requester_id and author_id == requester_id:
            ticket.status = "waiting_support"
        elif author_id:
            ticket.status = "waiting_customer"
        ticket.save(update_fields=["status", "updated_at"])

        if not is_internal:
            support_email, _partner = self._resolve_support_email(ticket.company)
            if author_id == requester_id:
                queue_delivery(
                    company=ticket.company,
                    channel="email",
                    to_address=support_email,
                    subject=f"Support reply required {ticket.ticket_ref}",
                    body=f"Customer update on {ticket.ticket_ref}:\n\n{message_text}",
                    related_model="support_ticket",
                    related_id=str(ticket.id),
                    requested_by=request.user,
                )
            elif ticket.created_by and ticket.created_by.email:
                queue_delivery(
                    company=ticket.company,
                    channel="email",
                    to_address=ticket.created_by.email,
                    subject=f"Support update {ticket.ticket_ref}",
                    body=f"Support has replied on {ticket.ticket_ref}:\n\n{message_text}",
                    related_model="support_ticket",
                    related_id=str(ticket.id),
                    requested_by=request.user,
                )
        return Response(SupportTicketMessageSerializer(msg).data, status=201)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        ticket = self.get_object()
        if get_request_company_role(request) not in {"owner", "admin"} and not request.user.is_superuser:
            raise PermissionDenied("Only owners/admins can resolve support tickets.")
        ticket.status = "resolved"
        ticket.resolved_at = timezone.now()
        ticket.save(update_fields=["status", "resolved_at", "updated_at"])
        return Response(self.get_serializer(ticket).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        ticket = self.get_object()
        ticket.status = "closed"
        if not ticket.resolved_at:
            ticket.resolved_at = timezone.now()
        ticket.save(update_fields=["status", "resolved_at", "updated_at"])
        return Response(self.get_serializer(ticket).data)


class CompanySubscriptionViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]
    serializer_class = CompanySubscriptionSerializer

    def get_queryset(self):
        company = self.get_company()
        return CompanySubscription.objects.filter(company=company)

    def list(self, request, *args, **kwargs):
        company = self.get_company()
        subscription, _ = CompanySubscription.objects.get_or_create(company=company)
        return Response(self.get_serializer(subscription).data)

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use PATCH on the existing subscription."}, status=405)

    def perform_update(self, serializer):
        if get_request_company_role(self.request) not in {"owner", "admin"}:
            raise PermissionDenied("Only owners/admins can update subscription settings.")
        subscription = serializer.save()
        enforce_company_subscription_access(subscription)


class TenantAuditEventViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TenantAuditEventSerializer

    def get_queryset(self):
        company = self.get_company()
        return TenantAuditEvent.objects.filter(company=company).order_by("-created_at")


class ApiRequestLogViewSet(TenantScopedMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ApiRequestLogSerializer

    def get_queryset(self):
        company = self.get_company()
        return ApiRequestLog.objects.filter(company=company).order_by("-created_at")
