from decimal import Decimal

from django.db.models import Sum
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from stock.models import StockItem, StockMovement

from .models import (
    BankAccount,
    Customer,
    GoodReceiving,
    Invoice,
    Job,
    PurchaseOrder,
    Quote,
    Supplier,
    SupplierPayment,
)
from .serializers_ops import (
    BankAccountOverviewSerializer,
    CustomerOverviewSerializer,
    GoodReceivingOverviewSerializer,
    InvoiceOverviewSerializer,
    JobOverviewSerializer,
    PurchaseOrderOverviewSerializer,
    QuoteOverviewSerializer,
    StockItemOverviewSerializer,
    SupplierOverviewSerializer,
    SupplierPaymentOverviewSerializer,
)
from .tenancy import get_active_company


class TenantScopedReadOnlyMixin:
    permission_classes = [permissions.IsAuthenticated]

    def get_company(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        return company

    def filter_company(self, qs):
        return qs.filter(company=self.get_company())


class SupplierOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = SupplierOverviewSerializer
    queryset = Supplier.objects.all()

    def get_queryset(self):
        return self.filter_company(
            Supplier.objects.all().order_by("name")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        supplier = self.get_object()
        po_qs = supplier.purchase_orders.all()
        invoice_qs = supplier.invoices.all()
        payment_qs = SupplierPayment.objects.filter(
            payment_type="supplier",
            allocations__supplier_invoice__supplier=supplier,
            verified=True,
        )
        return Response(
            {
                "supplier_id": supplier.id,
                "purchase_order_count": po_qs.count(),
                "open_purchase_orders": po_qs.exclude(status__in=["received", "cancelled"]).count(),
                "supplier_invoice_count": invoice_qs.count(),
                "supplier_invoice_total": invoice_qs.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00"),
                "paid_total": payment_qs.aggregate(total=Sum("allocations__amount"))["total"] or Decimal("0.00"),
            }
        )


class CustomerOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = CustomerOverviewSerializer
    queryset = Customer.objects.all()

    def get_queryset(self):
        return self.filter_company(
            Customer.objects.all().order_by("name")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        customer = self.get_object()
        jobs = customer.jobs.all()
        invoices = Invoice.objects.filter(job__customer=customer).exclude(status="void")
        total = sum((inv.total for inv in invoices), Decimal("0.00"))
        paid = sum((inv.total for inv in invoices if inv.status == "paid"), Decimal("0.00"))
        return Response(
            {
                "customer_id": customer.id,
                "job_count": jobs.count(),
                "invoice_count": invoices.count(),
                "invoiced_total": total,
                "paid_total": paid,
                "outstanding_total": total - paid,
            }
        )


class StockItemOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = StockItemOverviewSerializer
    queryset = StockItem.objects.all()

    def get_queryset(self):
        return self.filter_company(
            StockItem.objects.all().order_by("name")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        item = self.get_object()
        recent_movements = list(
            StockMovement.objects.filter(stock_item=item).order_by("-created_at").values(
                "id", "movement_type", "quantity", "notes", "created_at"
            )[:20]
        )
        return Response(
            {
                "stock_item_id": item.id,
                "on_hand": item.quantity_on_hand,
                "reserved": item.quantity_reserved,
                "available": item.available_quantity,
                "inventory_value": (item.quantity_on_hand or Decimal("0.00")) * (item.cost_per_unit or Decimal("0.00")),
                "needs_reorder": item.needs_reorder,
                "recent_movements": recent_movements,
            }
        )


class BankAccountOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = BankAccountOverviewSerializer
    queryset = BankAccount.objects.all()

    def get_queryset(self):
        return self.filter_company(
            BankAccount.objects.all().order_by("name")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        bank = self.get_object()
        payments = SupplierPayment.objects.filter(bank_account=bank).order_by("-created_at")
        return Response(
            {
                "bank_account_id": bank.id,
                "balance": bank.balance,
                "payment_count": payments.count(),
                "verified_payment_total": payments.filter(verified=True).aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
                "unverified_payment_total": payments.filter(verified=False).aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            }
        )


class QuoteOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = QuoteOverviewSerializer
    queryset = Quote.objects.all()

    def get_queryset(self):
        return self.filter_company(
            Quote.objects.all().select_related("job", "customer").order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        quote = self.get_object()
        return Response(
            {
                "quote_id": quote.id,
                "status": quote.status,
                "line_count": quote.line_items.count(),
                "subtotal": quote.subtotal,
                "tax_amount": quote.tax_amount,
                "total": quote.total,
                "public_enabled": quote.public_enabled,
                "job_id": quote.job_id,
                "customer_id": quote.customer_id,
                "work_request_id": quote.work_request_id,
            }
        )


class JobOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = JobOverviewSerializer
    queryset = Job.objects.all()

    def get_queryset(self):
        return self.filter_company(
            Job.objects.all().select_related("customer", "assigned_to").order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        job = self.get_object()
        data = job.financial_summary()
        data.update(
            {
                "job_id": job.id,
                "title": job.title,
                "status": job.status,
                "phase_count": job.phases.count(),
                "event_count": job.events.count(),
            }
        )
        return Response(data)


class PurchaseOrderOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = PurchaseOrderOverviewSerializer
    queryset = PurchaseOrder.objects.all()

    def get_queryset(self):
        return self.filter_company(
            PurchaseOrder.objects.all().select_related("supplier", "job").order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        po = self.get_object()
        received_qty = po.line_items.aggregate(total=Sum("quantity_received"))["total"] or Decimal("0.00")
        ordered_qty = po.line_items.aggregate(total=Sum("quantity"))["total"] or Decimal("0.00")
        return Response(
            {
                "purchase_order_id": po.id,
                "po_number": po.po_number,
                "status": po.status,
                "line_count": po.line_items.count(),
                "ordered_qty": ordered_qty,
                "received_qty": received_qty,
                "subtotal": po.subtotal,
                "tax_amount": po.tax_amount,
                "total": po.total,
            }
        )


class GoodReceivingOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = GoodReceivingOverviewSerializer
    queryset = GoodReceiving.objects.all()

    def get_queryset(self):
        return self.filter_company(
            GoodReceiving.objects.all().select_related("purchase_order", "supplier", "job").order_by("-captured_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        gr = self.get_object()
        total_received = gr.line_items.aggregate(total=Sum("quantity_received"))["total"] or Decimal("0.00")
        return Response(
            {
                "good_receiving_id": gr.id,
                "status": gr.status,
                "line_count": gr.line_items.count(),
                "total_received_qty": total_received,
                "po_complete": gr.po_complete,
                "job_id": gr.job_id,
                "purchase_order_id": gr.purchase_order_id,
            }
        )


class InvoiceOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = InvoiceOverviewSerializer
    queryset = Invoice.objects.all()

    def get_queryset(self):
        return self.filter_company(
            Invoice.objects.all().select_related("job", "quote").order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        inv = self.get_object()
        paid_alloc = inv.payment_allocations.filter(
            payment__verified=True,
            payment__payment_type="customer",
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return Response(
            {
                "invoice_id": inv.id,
                "status": inv.status,
                "subtotal": inv.subtotal,
                "tax_amount": inv.tax_amount,
                "total": inv.total,
                "allocated_payment_total": paid_alloc,
                "outstanding_total": inv.total - paid_alloc,
            }
        )


class SupplierPaymentOverviewViewSet(TenantScopedReadOnlyMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = SupplierPaymentOverviewSerializer
    queryset = SupplierPayment.objects.all()

    def get_queryset(self):
        return self.filter_company(
            SupplierPayment.objects.all()
            .select_related("customer", "bank_account", "supplier_invoice", "verified_by")
            .prefetch_related("allocations")
            .order_by("-created_at")
        )

    @action(detail=True, methods=["get"])
    def summary(self, request, pk=None):
        payment = self.get_object()
        return Response(
            {
                "payment_id": payment.id,
                "payment_type": payment.payment_type,
                "verified": payment.verified,
                "amount": payment.amount,
                "allocated_amount": payment.allocated_amount,
                "unallocated_amount": payment.unallocated_amount,
                "allocation_count": payment.allocations.count(),
                "bank_account_id": payment.bank_account_id,
                "customer_id": payment.customer_id,
                "supplier_invoice_id": payment.supplier_invoice_id,
            }
        )
