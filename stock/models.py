"""
Stock management, materials, and purchase tracking models.
"""
from decimal import Decimal
from django.db import models
from django.utils import timezone


class StockCategory(models.Model):
    """Categories for organizing stock items (e.g., Hardware, Electrical, Plumbing)."""
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="stock_categories")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("company", "name")]
        indexes = [models.Index(fields=["company", "name"])]

    def __str__(self):
        return f"{self.name} ({self.company_id})"


class StockItem(models.Model):
    """Individual stock items that can be used in quotes/jobs."""
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="stock_items")
    category = models.ForeignKey(StockCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name="items")

    sku = models.CharField(max_length=50)  # e.g., "HW-001"
    name = models.CharField(max_length=200)  # e.g., "Stainless Steel Hinge 2-inch"
    description = models.TextField(blank=True)
    
    # Unit of measure - can be different buying vs using
    # e.g., buy in boxes but use/allocate as pieces
    unit_of_measure = models.ForeignKey(
        "core.UnitOfMeasure",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stock_items",
        help_text="Default unit for this stock item"
    )

    # Inventory tracking
    quantity_on_hand = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    quantity_reserved = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))  # Reserved for jobs
    reorder_level = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("5.00"))

    # Cost tracking (internal, not shown to customers)
    # Note: cost_per_unit should match last_purchase_price; can be updated manually if needed
    cost_per_unit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Cost per unit (defaults to last purchase price)"
    )
    last_purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Price paid on last purchase"
    )
    
    def update_cost_from_last_purchase(self):
        """Update cost_per_unit from last_purchase_price."""
        if self.last_purchase_price is not None:
            self.cost_per_unit = self.last_purchase_price
            return True
        return False
    
    # Purchase history tracking
    last_purchase_date = models.DateField(null=True, blank=True)
    last_purchase_po_number = models.CharField(max_length=30, blank=True, help_text="PO number of last purchase")
    last_received_date = models.DateField(null=True, blank=True)

    # Status
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("company", "sku")]
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "sku"]),
            models.Index(fields=["company", "quantity_on_hand"]),
        ]

    @property
    def available_quantity(self):
        """Quantity available for allocation (on hand minus reserved)."""
        return self.quantity_on_hand - self.quantity_reserved

    @property
    def needs_reorder(self):
        """Check if inventory is below reorder level."""
        return self.available_quantity <= self.reorder_level

    def __str__(self):
        return f"{self.name} ({self.sku})"


class StockMovement(models.Model):
    """Audit trail for all stock movements (receipt, usage, return, etc.)."""
    MOVEMENT_TYPES = [
        ("purchase", "Purchase Received"),
        ("usage", "Used in Job"),
        ("return", "Returned to Stock"),
        ("adjustment", "Inventory Adjustment"),
        ("damage", "Damaged/Lost"),
        ("reserved", "Reserved for Job"),
        ("unreserved", "Unreserved"),
    ]

    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="stock_movements")
    stock_item = models.ForeignKey(StockItem, on_delete=models.CASCADE, related_name="movements")
    job = models.ForeignKey("core.Job", null=True, blank=True, on_delete=models.SET_NULL, related_name="stock_movements")

    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPES)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)  # Positive or negative
    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stock_movements_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "created_at"]),
            models.Index(fields=["stock_item", "movement_type"]),
        ]

    def __str__(self):
        return f"{self.movement_type}: {self.quantity} of {self.stock_item_id}"


class QuoteLineItemStock(models.Model):
    """Maps quote line items to stock items with quantities needed."""
    quote_line_item = models.OneToOneField(
        "core.QuoteLineItem", on_delete=models.CASCADE, related_name="stock_details"
    )
    stock_item = models.ForeignKey(StockItem, on_delete=models.CASCADE, related_name="quote_line_items")

    quantity_needed = models.DecimalField(max_digits=10, decimal_places=2)
    quantity_in_stock = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    quantity_to_purchase = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    estimated_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["quote_line_item", "stock_item"])]

    def __str__(self):
        return f"{self.quote_line_item.description} - {self.stock_item.sku}"
