from django.contrib import admin
from .models import StockCategory, StockItem, StockMovement, QuoteLineItemStock


@admin.register(StockCategory)
class StockCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "created_at"]
    list_filter = ["company", "created_at"]
    search_fields = ["name"]


@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "quantity_on_hand", "available_quantity", "unit_of_measure", "last_received_date", "needs_reorder", "is_active"]
    list_filter = ["company", "category", "unit_of_measure", "is_active", "last_received_date"]
    search_fields = ["sku", "name"]
    readonly_fields = ["created_at", "quantity_on_hand", "available_quantity"]
    fieldsets = (
        ("Item Information", {
            "fields": ("company", "category", "sku", "name", "description", "unit_of_measure")
        }),
        ("Inventory", {
            "fields": ("quantity_on_hand", "quantity_reserved", "reorder_level", "available_quantity")
        }),
        ("Purchase History", {
            "fields": ("last_purchase_date", "last_purchase_po_number", "last_received_date")
        }),
        ("Costs", {
            "fields": ("cost_per_unit", "last_purchase_price")
        }),
        ("Status", {
            "fields": ("is_active", "created_at")
        }),
    )


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ["stock_item", "movement_type", "quantity", "job", "created_by", "created_at"]
    list_filter = ["company", "movement_type", "created_at"]
    search_fields = ["stock_item__name", "stock_item__sku"]
    readonly_fields = ["created_at"]


@admin.register(QuoteLineItemStock)
class QuoteLineItemStockAdmin(admin.ModelAdmin):
    list_display = ["quote_line_item", "stock_item", "quantity_needed", "quantity_in_stock", "quantity_to_purchase"]
    list_filter = ["created_at"]
    search_fields = ["stock_item__name", "quote_line_item__description"]
    readonly_fields = ["created_at"]

