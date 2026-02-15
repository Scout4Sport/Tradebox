from rest_framework import serializers
from .models import Payment, QuoteComment, ReceiptCapture, QuotePaymentConfig


class QuotePaymentConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuotePaymentConfig
        fields = [
            "id",
            "requires_deposit",
            "deposit_percentage",
            "min_deposit_amount",
            "allow_full_payment",
            "allow_partial_payments",
            "payment_methods",
            "allow_customer_comments",
            "require_customer_acceptance",
            "require_email_verification",
            "public_link_expiry_days",
            "rate_limit_per_hour",
            "created_at",
        ]
        read_only_fields = ["created_at"]


class PaymentSerializer(serializers.ModelSerializer):
    quote_number = serializers.CharField(source="quote.number", read_only=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "quote",
            "quote_number",
            "invoice",
            "invoice_number",
            "amount",
            "payment_type",
            "status",
            "payment_method",
            "transaction_id",
            "customer_email",
            "customer_name",
            "notes",
            "paid_at",
            "created_at",
        ]
        read_only_fields = ["created_at", "paid_at"]


class PaymentCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating payments from public links."""
    class Meta:
        model = Payment
        fields = [
            "quote",
            "invoice",
            "amount",
            "payment_type",
            "payment_method",
            "customer_email",
            "customer_name",
        ]


class QuoteCommentSerializer(serializers.ModelSerializer):
    author_user_email = serializers.CharField(source="author_user.email", read_only=True)
    responded_by_email = serializers.CharField(source="responded_by.email", read_only=True)

    class Meta:
        model = QuoteComment
        fields = [
            "id",
            "quote",
            "author_name",
            "author_email",
            "author_user",
            "author_user_email",
            "comment_type",
            "message",
            "status",
            "response",
            "responded_by",
            "responded_by_email",
            "responded_at",
            "created_at",
        ]
        read_only_fields = ["created_at", "responded_at", "author_user"]


class QuoteCommentCreateSerializer(serializers.ModelSerializer):
    """Simplified for public quote comment creation."""
    class Meta:
        model = QuoteComment
        fields = [
            "author_name",
            "author_email",
            "comment_type",
            "message",
        ]


class ReceiptCaptureSerializer(serializers.ModelSerializer):
    captured_by_email = serializers.CharField(source="captured_by.email", read_only=True)
    verified_by_email = serializers.CharField(source="verified_by.email", read_only=True)
    purchase_order_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = ReceiptCapture
        fields = [
            "id",
            "purchase_order",
            "purchase_order_number",
            "company",
            "job",
            "receipt_type",
            "status",
            "po_complete",
            "receipt_image",
            "file_description",
            "supplier_name",
            "ocr_raw_text",
            "items_extracted",
            "captured_by",
            "captured_by_email",
            "captured_at",
            "verified_by",
            "verified_by_email",
            "verified_at",
            "notes",
        ]
        read_only_fields = ["captured_at", "verified_at", "ocr_raw_text"]


class ReceiptCaptureCreateSerializer(serializers.ModelSerializer):
    """For creating receipt captures (mobile app uploads)."""
    class Meta:
        model = ReceiptCapture
        fields = [
            "receipt_type",
            "purchase_order",
            "receipt_image",
            "file_description",
            "status",
            "notes",
        ]
