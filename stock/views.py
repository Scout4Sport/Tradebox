from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db import models
from django.db.models import Sum

from .models import StockCategory, StockItem, StockMovement, QuoteLineItemStock
from .serializers import (
    StockCategorySerializer,
    StockItemSerializer,
    StockMovementSerializer,
    QuoteLineItemStockSerializer,
)
from core.permissions import IsCompanyActiveOrReadOnly
from core.tenancy import get_active_company


class TenantScopedViewSet(viewsets.ModelViewSet):
    """Base viewset that scopes all queries to the requesting user's company."""
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_company(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        return company

    def get_queryset(self):
        """Override in subclass to add company filter."""
        company = self.get_company()
        return self.queryset.filter(company=company)

    def perform_create(self, serializer):
        """Automatically set company when creating."""
        company = self.get_company()
        serializer.save(company=company)


class StockCategoryViewSet(TenantScopedViewSet):
    serializer_class = StockCategorySerializer
    queryset = StockCategory.objects.all()

    def get_queryset(self):
        company = self.get_company()
        return StockCategory.objects.filter(company=company).order_by("name")


class StockItemViewSet(TenantScopedViewSet):
    serializer_class = StockItemSerializer
    queryset = StockItem.objects.all()
    filterset_fields = ["category", "is_active"]
    search_fields = ["sku", "name"]
    ordering_fields = ["name", "sku", "quantity_on_hand", "reorder_level"]
    ordering = ["name"]

    def get_queryset(self):
        company = self.get_company()
        return StockItem.objects.filter(company=company)

    @action(detail=True, methods=["get"], url_path="visibility")
    def visibility(self, request, pk=None):
        stock_item = self.get_object()
        company = self.get_company()

        from core.models import Invoice, PurchaseOrderLineItem, QuoteLineItem

        movements = (
            StockMovement.objects.filter(company=company, stock_item=stock_item)
            .select_related("job", "created_by")
            .order_by("-created_at")[:200]
        )
        movement_summary = (
            StockMovement.objects.filter(company=company, stock_item=stock_item)
            .values("movement_type")
            .annotate(total_qty=Sum("quantity"), movement_count=models.Count("id"))
            .order_by("movement_type")
        )

        open_po_lines = (
            PurchaseOrderLineItem.objects.filter(
                company=company,
                stock_item=stock_item,
                purchase_order__status__in=["draft", "sent", "confirmed", "partial"],
            )
            .select_related("purchase_order", "purchase_order__supplier", "purchase_order__job")
            .order_by("-created_at")
        )

        quote_lines = (
            QuoteLineItem.objects.filter(company=company, stock_item=stock_item)
            .select_related("quote", "quote__customer", "quote__job")
            .order_by("-created_at")
        )
        invoice_refs = (
            Invoice.objects.filter(company=company, quote__line_items__stock_item=stock_item)
            .select_related("job", "quote")
            .distinct()
            .order_by("-created_at")
        )

        return Response(
            {
                "stock_item": StockItemSerializer(stock_item).data,
                "movement_summary": list(movement_summary),
                "movements": [
                    {
                        "id": mv.id,
                        "movement_type": mv.movement_type,
                        "quantity": mv.quantity,
                        "job_id": mv.job_id,
                        "job_title": mv.job.title if mv.job_id else "",
                        "notes": mv.notes,
                        "created_by_email": mv.created_by.email if mv.created_by_id else "",
                        "created_at": mv.created_at,
                    }
                    for mv in movements
                ],
                "open_purchase_order_lines": [
                    {
                        "id": line.id,
                        "po_id": line.purchase_order_id,
                        "po_number": line.purchase_order.po_number,
                        "po_status": line.purchase_order.status,
                        "supplier_name": line.purchase_order.supplier.name if line.purchase_order.supplier_id else "",
                        "job_title": line.purchase_order.job.title if line.purchase_order.job_id else "",
                        "ordered_qty": line.quantity,
                        "received_qty": line.quantity_received,
                        "outstanding_qty": line.still_outstanding,
                        "unit_price": line.unit_price,
                        "line_total": line.total,
                    }
                    for line in open_po_lines
                ],
                "quote_lines": [
                    {
                        "id": line.id,
                        "quote_id": line.quote_id,
                        "quote_number": line.quote.number,
                        "quote_status": line.quote.status,
                        "customer_name": line.quote.customer.name if line.quote.customer_id else "",
                        "job_title": line.quote.job.title if line.quote.job_id else "",
                        "quantity": line.quantity,
                        "unit_price": line.unit_price,
                        "line_total": line.total,
                        "created_at": line.created_at,
                    }
                    for line in quote_lines
                ],
                "invoice_refs": [
                    {
                        "id": inv.id,
                        "invoice_number": inv.number,
                        "status": inv.status,
                        "job_title": inv.job.title if inv.job_id else "",
                        "quote_number": inv.quote.number if inv.quote_id else "",
                        "total": inv.total,
                        "issued_at": inv.issued_at,
                        "created_at": inv.created_at,
                    }
                    for inv in invoice_refs
                ],
            }
        )

    @action(detail=True, methods=["post"])
    def adjust_stock(self, request, pk=None):
        """Adjust stock quantity with movement tracking."""
        stock_item = self.get_object()
        
        quantity = request.data.get("quantity")
        movement_type = request.data.get("movement_type", "adjustment")
        notes = request.data.get("notes", "")
        job_id = request.data.get("job_id")

        if quantity is None:
            raise ValidationError({"quantity": "This field is required."})

        try:
            from decimal import Decimal
            quantity = Decimal(str(quantity))
        except:
            raise ValidationError({"quantity": "Must be a valid decimal number."})

        # Update stock
        stock_item.quantity_on_hand += quantity
        stock_item.save(update_fields=["quantity_on_hand"])

        # Create movement record
        movement_kwargs = {
            "company": self.get_company(),
            "stock_item": stock_item,
            "movement_type": movement_type,
            "quantity": quantity,
            "notes": notes,
            "created_by": request.user,
        }
        if job_id:
            from core.models import Job
            try:
                movement_kwargs["job"] = Job.objects.get(id=job_id, company=self.get_company())
            except Job.DoesNotExist:
                pass

        movement = StockMovement.objects.create(**movement_kwargs)

        return Response(
            {
                "status": "success",
                "stock_item": StockItemSerializer(stock_item).data,
                "movement": StockMovementSerializer(movement).data,
            }
        )

    @action(detail=False, methods=["get"])
    def low_stock(self, request):
        """Get items that are below reorder level."""
        company = self.get_company()
        low_stock_items = StockItem.objects.filter(
            company=company, is_active=True
        ).filter(quantity_on_hand__lte=models.F("reorder_level"))

        serializer = self.get_serializer(low_stock_items, many=True)
        return Response(serializer.data)


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    """View-only for stock movements (audit trail)."""
    serializer_class = StockMovementSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        return StockMovement.objects.filter(company=company).order_by("-created_at")


class QuoteLineItemStockViewSet(viewsets.ModelViewSet):
    """Manage stock allocation for quote line items."""
    serializer_class = QuoteLineItemStockSerializer
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        # Only show if user's company owns the quote
        return QuoteLineItemStock.objects.filter(
            quote_line_item__quote__company=company
        )

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=True, methods=["post"])
    def allocate_from_stock(self, request, pk=None):
        """Allocate stock items to a quote line item."""
        quote_line_item_stock = self.get_object()
        allocation = request.data.get("allocation")  # Which items to allocate

        if not allocation:
            raise ValidationError({"allocation": "Required."})

        # Logic to allocate stock and update quantities
        quote_line_item_stock.quantity_in_stock = allocation.get("from_stock", 0)
        quote_line_item_stock.quantity_to_purchase = allocation.get("to_purchase", 0)
        quote_line_item_stock.save()

        return Response(
            {
                "status": "success",
                "data": QuoteLineItemStockSerializer(quote_line_item_stock).data,
            }
        )

