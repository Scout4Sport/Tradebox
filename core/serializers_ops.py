from rest_framework import serializers

from stock.models import StockItem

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


class SupplierOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ("id", "name", "email", "phone", "contact_person", "is_active", "created_at")


class CustomerOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ("id", "name", "email", "phone", "city", "payment_terms", "created_at")


class StockItemOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockItem
        fields = (
            "id",
            "sku",
            "name",
            "quantity_on_hand",
            "quantity_reserved",
            "reorder_level",
            "cost_per_unit",
            "last_purchase_price",
            "last_received_date",
            "is_active",
        )


class BankAccountOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankAccount
        fields = ("id", "name", "bank_name", "account_number", "balance", "created_at")


class QuoteOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quote
        fields = ("id", "number", "version", "status", "customer", "work_request", "job", "created_at", "issued_at", "accepted_at")


class JobOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Job
        fields = ("id", "title", "status", "customer", "assigned_to", "scheduled_start", "scheduled_end", "created_at")


class PurchaseOrderOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "po_number",
            "status",
            "supplier",
            "job",
            "currency",
            "expected_delivery_date",
            "actual_delivery_date",
            "created_at",
        )


class GoodReceivingOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoodReceiving
        fields = ("id", "receipt_type", "purchase_order", "job", "supplier", "status", "po_complete", "captured_at")


class InvoiceOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ("id", "number", "status", "job", "quote", "issued_at", "due_date", "paid_at", "created_at")


class SupplierPaymentOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierPayment
        fields = (
            "id",
            "payment_type",
            "customer",
            "bank_account",
            "supplier_invoice",
            "amount",
            "payment_reference",
            "paid_at",
            "verified",
            "verified_at",
            "created_at",
        )
