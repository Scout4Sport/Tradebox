from rest_framework import serializers
from .models import StockCategory, StockItem, StockMovement, QuoteLineItemStock


class StockCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = StockCategory
        fields = ["id", "name", "description", "created_at"]
        read_only_fields = ["created_at"]


class StockItemSerializer(serializers.ModelSerializer):
    available_quantity = serializers.DecimalField(read_only=True, max_digits=12, decimal_places=2)
    needs_reorder = serializers.BooleanField(read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    unit_of_measure_code = serializers.CharField(source="unit_of_measure.code", read_only=True)

    class Meta:
        model = StockItem
        fields = [
            "id",
            "sku",
            "name",
            "description",
            "unit_of_measure",
            "unit_of_measure_code",
            "category",
            "category_name",
            "quantity_on_hand",
            "quantity_reserved",
            "available_quantity",
            "reorder_level",
            "needs_reorder",
            "cost_per_unit",
            "last_purchase_price",
            "last_purchase_date",
            "last_purchase_po_number",
            "last_received_date",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["created_at"]


class StockMovementSerializer(serializers.ModelSerializer):
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "stock_item",
            "stock_item_name",
            "job",
            "movement_type",
            "quantity",
            "notes",
            "created_by",
            "created_by_email",
            "created_at",
        ]
        read_only_fields = ["created_at"]


class QuoteLineItemStockSerializer(serializers.ModelSerializer):
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    stock_item_sku = serializers.CharField(source="stock_item.sku", read_only=True)
    stock_item_cost = serializers.DecimalField(
        source="stock_item.cost_per_unit", read_only=True, max_digits=12, decimal_places=2
    )

    class Meta:
        model = QuoteLineItemStock
        fields = [
            "id",
            "quote_line_item",
            "stock_item",
            "stock_item_name",
            "stock_item_sku",
            "stock_item_cost",
            "quantity_needed",
            "quantity_in_stock",
            "quantity_to_purchase",
            "estimated_purchase_cost",
            "notes",
            "created_at",
        ]
        read_only_fields = ["created_at"]
