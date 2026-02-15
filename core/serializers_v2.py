from decimal import Decimal

from rest_framework import serializers
from .tenancy import get_active_company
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
    Job,
    JobCard,
    JobCardEntry,
    JobCardLineItem,
    JobLineItem,
    JobEvent,
    JobPhase,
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
    SupplierPaymentAllocation,
    TenantAuditEvent,
    UnitOfMeasure,
    MobileSyncBatch,
    MobileSyncOperation,
    JobEvidenceAttachment,
)


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = (
            "id",
            "name",
            "phone",
            "email",
            "address_line1",
            "address_line2",
            "city",
            "postal_code",
            "country",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "created_at")


class JobEventSerializer(serializers.ModelSerializer):
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)

    class Meta:
        model = JobEvent
        fields = (
            "id",
            "event_type",
            "message",
            "old_status",
            "new_status",
            "created_by_email",
            "created_at",
        )
        read_only_fields = ("id", "created_by_email", "created_at")


class JobSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    job_number = serializers.CharField(read_only=True)
    assigned_to_email = serializers.CharField(source="assigned_to.email", read_only=True)
    events = JobEventSerializer(many=True, read_only=True)
    phases = serializers.SerializerMethodField()
    accrued_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    invoiced_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    gross_profit = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    gross_margin_percent = serializers.DecimalField(max_digits=7, decimal_places=2, read_only=True)
    job_card_status = serializers.SerializerMethodField()
    job_card_assigned_to_email = serializers.SerializerMethodField()
    job_card_line_count = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = (
            "id",
            "job_number",
            "customer",
            "customer_name",
            "title",
            "description",
            "status",
            "scheduled_start",
            "scheduled_end",
            "assigned_to",
            "assigned_to_email",
            "created_at",
            "events",
            "phases",
            "accrued_cost",
            "invoiced_total",
            "gross_profit",
            "gross_margin_percent",
            "job_card_status",
            "job_card_assigned_to_email",
            "job_card_line_count",
        )
        read_only_fields = (
            "id",
            "job_number",
            "customer_name",
            "assigned_to_email",
            "created_at",
            "events",
            "phases",
            "accrued_cost",
            "invoiced_total",
            "gross_profit",
            "gross_margin_percent",
            "job_card_status",
            "job_card_assigned_to_email",
            "job_card_line_count",
        )

    def get_phases(self, obj):
        phases = obj.phases.order_by("created_at")
        return JobPhaseSerializer(phases, many=True).data

    def get_job_card_status(self, obj):
        card = getattr(obj, "job_card", None)
        return card.status if card else ""

    def get_job_card_assigned_to_email(self, obj):
        card = getattr(obj, "job_card", None)
        if not card or not card.assigned_to_id:
            return ""
        return card.assigned_to.email

    def get_job_card_line_count(self, obj):
        card = getattr(obj, "job_card", None)
        if not card:
            return 0
        return card.line_items.count()


class JobCreateSerializer(serializers.ModelSerializer):
    """
    A slimmer serializer for creation if you want to keep creation simple.
    """
    class Meta:
        model = Job
        fields = (
            "customer",
            "title",
            "description",
            "scheduled_start",
            "scheduled_end",
            "assigned_to",
        )


class JobPhaseSerializer(serializers.ModelSerializer):
    assigned_to_email = serializers.CharField(source="assigned_to.email", read_only=True)

    class Meta:
        model = JobPhase
        fields = (
            "id",
            "job",
            "name",
            "trade",
            "status",
            "assigned_to",
            "assigned_to_email",
            "scheduled_start",
            "scheduled_end",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "assigned_to_email", "created_at", "updated_at")


class JobCardEntrySerializer(serializers.ModelSerializer):
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)
    phase_name = serializers.CharField(source="phase.name", read_only=True)

    class Meta:
        model = JobCardEntry
        fields = (
            "id",
            "job",
            "phase",
            "phase_name",
            "entry_type",
            "message",
            "additional_description",
            "additional_amount",
            "invoiced_line_item",
            "created_by",
            "created_by_email",
            "created_at",
        )
        read_only_fields = (
            "id",
            "phase_name",
            "invoiced_line_item",
            "created_by",
            "created_by_email",
            "created_at",
        )


class JobCardSerializer(serializers.ModelSerializer):
    assigned_to_email = serializers.CharField(source="assigned_to.email", read_only=True)
    line_count = serializers.SerializerMethodField()

    class Meta:
        model = JobCard
        fields = (
            "id",
            "job",
            "assigned_to",
            "assigned_to_email",
            "status",
            "sent_at",
            "completed_at",
            "completion_notes",
            "line_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "assigned_to_email",
            "sent_at",
            "completed_at",
            "line_count",
            "created_at",
            "updated_at",
        )

    def get_line_count(self, obj):
        return obj.line_items.count()


class JobCardLineItemSerializer(serializers.ModelSerializer):
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)
    phase_name = serializers.CharField(source="phase.name", read_only=True)
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    stock_item_sku = serializers.CharField(source="stock_item.sku", read_only=True)
    total_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    billable_unit_price = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    billable_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = JobCardLineItem
        fields = (
            "id",
            "job_card",
            "phase",
            "phase_name",
            "line_type",
            "stock_item",
            "stock_item_name",
            "stock_item_sku",
            "description",
            "quantity",
            "unit",
            "unit_cost",
            "markup_percent",
            "billable",
            "notes",
            "invoiced_line_item",
            "total_cost",
            "billable_unit_price",
            "billable_total",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "phase_name",
            "stock_item_name",
            "stock_item_sku",
            "invoiced_line_item",
            "total_cost",
            "billable_unit_price",
            "billable_total",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        )


class JobLineItemSerializer(serializers.ModelSerializer):
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    stock_item_sku = serializers.CharField(source="stock_item.sku", read_only=True)
    source_quote_line_description = serializers.CharField(source="source_quote_line.description", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)

    class Meta:
        model = JobLineItem
        fields = (
            "id",
            "job",
            "source_quote_line",
            "source_quote_line_description",
            "line_type",
            "stock_item",
            "stock_item_name",
            "stock_item_sku",
            "description",
            "quantity",
            "unit_price",
            "unit",
            "notes",
            "total",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "source_quote_line_description",
            "stock_item_name",
            "stock_item_sku",
            "total",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        )


class QuoteFromWorkRequestLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = QuoteLineItem
        fields = ("description", "quantity", "unit_price", "unit")


class QuoteFromWorkRequestSerializer(serializers.ModelSerializer):
    line_items = QuoteFromWorkRequestLineItemSerializer(many=True, required=False)

    class Meta:
        model = Quote
        fields = ("currency", "tax_rate", "markup_type", "markup_value", "discount_amount", "notes", "line_items")


class CustomerWorkRequestSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    assigned_to_email = serializers.CharField(source="assigned_to.email", read_only=True)
    job_number = serializers.CharField(source="job.job_number", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)
    quote_count = serializers.SerializerMethodField()

    class Meta:
        model = CustomerWorkRequest
        fields = (
            "id",
            "customer",
            "customer_name",
            "job_number",
            "title",
            "description",
            "location",
            "preferred_contact",
            "preferred_start_date",
            "preferred_end_date",
            "status",
            "team_notes",
            "assigned_to",
            "assigned_to_email",
            "job",
            "job_title",
            "quote_count",
            "public_token",
            "acknowledged_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "customer_name",
            "job_number",
            "assigned_to_email",
            "job_title",
            "quote_count",
            "public_token",
            "acknowledged_at",
            "completed_at",
            "created_at",
            "updated_at",
        )

    def get_quote_count(self, obj):
        return obj.quotes.count()


class CustomerWorkRequestCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerWorkRequest
        fields = (
            "customer",
            "title",
            "description",
            "location",
            "preferred_contact",
            "preferred_start_date",
            "preferred_end_date",
            "team_notes",
            "assigned_to",
        )


class PaymentTermSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTerm
        fields = ("id", "name", "days")


class CompanySettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanySettings
        fields = (
            "id",
            "default_currency",
            "po_number_prefix",
            "po_number_next",
            "quote_number_prefix",
            "quote_number_next",
            "invoice_number_prefix",
            "invoice_number_next",
        )
        read_only_fields = ("id",)


class CurrencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Currency
        fields = ("code", "name", "symbol")


class UnitOfMeasureSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitOfMeasure
        fields = ("id", "code", "name", "base_unit", "conversion_factor", "is_active")


class SupplierSerializer(serializers.ModelSerializer):
    payment_term_name = serializers.CharField(source="payment_terms.name", read_only=True)
    currency_code = serializers.CharField(source="currency.code", read_only=True)

    class Meta:
        model = Supplier
        fields = (
            "id",
            "name",
            "contact_person",
            "phone",
            "email",
            "website",
            "address_line1",
            "address_line2",
            "city",
            "postal_code",
            "country",
            "payment_terms",
            "payment_term_name",
            "currency",
            "currency_code",
            "notes",
            "is_active",
            "created_at",
        )
        read_only_fields = ("id", "payment_term_name", "currency_code", "created_at")


class PurchaseOrderLineItemSerializer(serializers.ModelSerializer):
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    stock_item_sku = serializers.CharField(source="stock_item.sku", read_only=True)
    unit_of_measure_code = serializers.CharField(source="unit_of_measure.code", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    still_outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = PurchaseOrderLineItem
        fields = (
            "id",
            "purchase_order",
            "line_type",
            "stock_item",
            "stock_item_name",
            "stock_item_sku",
            "description",
            "quantity",
            "unit_of_measure",
            "unit_of_measure_code",
            "unit_price",
            "quantity_received",
            "total",
            "still_outstanding",
            "created_at",
        )
        read_only_fields = (
            "id",
            "stock_item_name",
            "stock_item_sku",
            "unit_of_measure_code",
            "quantity_received",
            "total",
            "still_outstanding",
            "created_at",
        )


class PurchaseOrderSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    currency_code = serializers.CharField(source="currency.code", read_only=True)
    line_items = PurchaseOrderLineItemSerializer(many=True, read_only=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "supplier",
            "supplier_name",
            "po_number",
            "status",
            "currency",
            "currency_code",
            "tax_rate",
            "discount_amount",
            "delivery_type",
            "expected_delivery_date",
            "actual_delivery_date",
            "job",
            "notes",
            "sent_at",
            "received_at",
            "created_by",
            "created_at",
            "subtotal",
            "tax_amount",
            "total",
            "line_items",
        )
        read_only_fields = (
            "id",
            "po_number",
            "supplier_name",
            "currency_code",
            "sent_at",
            "received_at",
            "created_by",
            "created_at",
            "subtotal",
            "tax_amount",
            "total",
            "line_items",
        )


class PurchaseOrderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "po_number",
            "supplier",
            "status",
            "currency",
            "tax_rate",
            "discount_amount",
            "delivery_type",
            "expected_delivery_date",
            "actual_delivery_date",
            "job",
            "notes",
        )
        read_only_fields = ("id", "po_number")


class GoodReceivingLineItemSerializer(serializers.ModelSerializer):
    purchase_order_line_description = serializers.CharField(source="purchase_order_line.description", read_only=True)

    class Meta:
        model = GoodReceivingLineItem
        fields = (
            "id",
            "good_receiving",
            "purchase_order_line",
            "purchase_order_line_description",
            "quantity_received",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "purchase_order_line_description", "created_at")


class GoodReceivingSerializer(serializers.ModelSerializer):
    purchase_order_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    line_items = GoodReceivingLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = GoodReceiving
        fields = (
            "id",
            "receipt_type",
            "purchase_order",
            "purchase_order_number",
            "company",
            "job",
            "supplier",
            "supplier_name",
            "po_complete",
            "receipt_image",
            "file_description",
            "ocr_raw_text",
            "items_extracted",
            "status",
            "captured_by",
            "captured_at",
            "verified_by",
            "verified_at",
            "notes",
            "line_items",
        )
        read_only_fields = (
            "id",
            "purchase_order_number",
            "company",
            "job",
            "supplier",
            "supplier_name",
            "captured_at",
            "verified_at",
            "line_items",
        )


class GoodReceivingCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoodReceiving
        fields = (
            "id",
            "receipt_type",
            "purchase_order",
            "po_complete",
            "receipt_image",
            "file_description",
            "status",
            "notes",
        )
        read_only_fields = ("id",)


class BankAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankAccount
        fields = (
            "id",
            "name",
            "bank_name",
            "account_number",
            "balance",
            "created_at",
        )
        read_only_fields = ("id", "created_at")


class SupplierInvoiceSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    good_receiving_number = serializers.IntegerField(source="good_receiving.id", read_only=True)
    good_receivings = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=GoodReceiving.objects.all(),
        required=False,
    )
    good_receiving_numbers = serializers.SerializerMethodField()

    class Meta:
        model = SupplierInvoice
        fields = (
            "id",
            "supplier",
            "supplier_name",
            "good_receiving",
            "good_receiving_number",
            "good_receivings",
            "good_receiving_numbers",
            "job",
            "invoice_number",
            "total_amount",
            "status",
            "created_at",
        )
        read_only_fields = ("id", "supplier_name", "good_receiving_number", "good_receiving_numbers", "created_at")

    def get_good_receiving_numbers(self, obj):
        return list(obj.good_receivings.values_list("id", flat=True))

    def validate_good_receivings(self, receipts):
        request = self.context.get("request")
        company = getattr(request, "active_company", None) if request else None
        if not company and request and getattr(getattr(request, "user", None), "is_authenticated", False):
            try:
                company = get_active_company(request, required=False, allow_superuser=True)
            except Exception:
                company = None
        supplier = self.initial_data.get("supplier")
        supplier_id = None
        if supplier:
            try:
                supplier_id = int(supplier)
            except Exception:
                supplier_id = None
        for rec in receipts:
            if company and rec.company_id != company.id:
                raise serializers.ValidationError("Selected goods receipt does not belong to your company.")
            if supplier_id and rec.supplier_id != supplier_id:
                raise serializers.ValidationError("All selected goods receipts must belong to the selected supplier.")
        return receipts

    def create(self, validated_data):
        receipts = validated_data.pop("good_receivings", [])
        invoice = super().create(validated_data)
        if receipts:
            invoice.good_receivings.set(receipts)
            if not invoice.good_receiving_id:
                invoice.good_receiving = receipts[0]
                invoice.save(update_fields=["good_receiving"])
        return invoice

    def update(self, instance, validated_data):
        receipts = validated_data.pop("good_receivings", None)
        invoice = super().update(instance, validated_data)
        if receipts is not None:
            invoice.good_receivings.set(receipts)
            if receipts and not invoice.good_receiving_id:
                invoice.good_receiving = receipts[0]
                invoice.save(update_fields=["good_receiving"])
        return invoice


class CompanyFeatureSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyFeatureSettings
        fields = (
            "id",
            "enable_customer_requests",
            "enable_quote_to_job_workflow",
            "enable_project_phases",
            "enable_procurement",
            "enable_stock",
            "enable_supplier_management",
            "enable_banking",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class SupplierPaymentAllocationSerializer(serializers.ModelSerializer):
    supplier_invoice_number = serializers.CharField(source="supplier_invoice.invoice_number", read_only=True)
    customer_invoice_number = serializers.CharField(source="customer_invoice.number", read_only=True)

    class Meta:
        model = SupplierPaymentAllocation
        fields = (
            "id",
            "supplier_invoice",
            "supplier_invoice_number",
            "customer_invoice",
            "customer_invoice_number",
            "amount",
            "created_at",
        )
        read_only_fields = ("id", "supplier_invoice_number", "customer_invoice_number", "created_at")


class SupplierPaymentSerializer(serializers.ModelSerializer):
    allocations = SupplierPaymentAllocationSerializer(many=True, required=False)
    allocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    unallocated_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = SupplierPayment
        fields = (
            "id",
            "payment_type",
            "customer",
            "bank_account",
            "supplier_invoice",
            "amount",
            "allocated_amount",
            "unallocated_amount",
            "payment_reference",
            "paid_at",
            "verified",
            "verified_by",
            "verified_at",
            "notes",
            "created_at",
            "allocations",
        )
        read_only_fields = (
            "id",
            "allocated_amount",
            "unallocated_amount",
            "verified",
            "verified_by",
            "verified_at",
            "created_at",
        )

    def validate(self, attrs):
        payment_type = attrs.get("payment_type", getattr(self.instance, "payment_type", None))
        customer = attrs.get("customer", getattr(self.instance, "customer", None))
        supplier_invoice = attrs.get("supplier_invoice", getattr(self.instance, "supplier_invoice", None))
        amount = attrs.get("amount", getattr(self.instance, "amount", Decimal("0.00")))

        if amount <= Decimal("0.00"):
            raise serializers.ValidationError({"amount": "Payment amount must be greater than zero."})

        if payment_type == "customer":
            if not customer:
                raise serializers.ValidationError({"customer": "Customer is required for customer receipts."})
            if supplier_invoice:
                raise serializers.ValidationError({"supplier_invoice": "Customer receipts cannot target supplier invoices directly."})
        elif payment_type == "supplier":
            if customer:
                raise serializers.ValidationError({"customer": "Supplier payments cannot have a customer."})
        else:
            raise serializers.ValidationError({"payment_type": "Unsupported payment type."})

        return attrs

    def _replace_allocations(self, payment, allocations_data):
        payment.allocations.all().delete()
        for alloc in allocations_data:
            SupplierPaymentAllocation.objects.create(payment=payment, **alloc)

    def create(self, validated_data):
        allocations_data = validated_data.pop("allocations", [])
        payment = SupplierPayment.objects.create(**validated_data)
        if allocations_data:
            self._replace_allocations(payment, allocations_data)
        return payment

    def update(self, instance, validated_data):
        if instance.verified:
            raise serializers.ValidationError("Verified payments cannot be modified.")

        allocations_data = validated_data.pop("allocations", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.full_clean()
        instance.save()
        if allocations_data is not None:
            self._replace_allocations(instance, allocations_data)
        return instance


class CommunicationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunicationTemplate
        fields = (
            "id",
            "company",
            "template_key",
            "channel",
            "locale",
            "subject",
            "body_text",
            "body_html",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "company", "created_at", "updated_at")


class CommunicationDeliverySerializer(serializers.ModelSerializer):
    template_key = serializers.CharField(source="template.template_key", read_only=True)

    class Meta:
        model = CommunicationDelivery
        fields = (
            "id",
            "company",
            "template",
            "template_key",
            "channel",
            "to_address",
            "to_name",
            "subject",
            "rendered_body",
            "context",
            "related_model",
            "related_id",
            "status",
            "provider_message_id",
            "attempts",
            "max_attempts",
            "next_retry_at",
            "last_attempt_at",
            "last_error",
            "sent_at",
            "requested_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "company",
            "template_key",
            "provider_message_id",
            "attempts",
            "next_retry_at",
            "last_attempt_at",
            "last_error",
            "sent_at",
            "requested_by",
            "created_at",
            "updated_at",
        )


class JobEvidenceAttachmentSerializer(serializers.ModelSerializer):
    captured_by_email = serializers.CharField(source="captured_by.email", read_only=True)

    class Meta:
        model = JobEvidenceAttachment
        fields = (
            "id",
            "company",
            "job",
            "job_card_entry",
            "evidence_type",
            "file",
            "caption",
            "metadata",
            "captured_by",
            "captured_by_email",
            "captured_at",
        )
        read_only_fields = ("id", "company", "captured_by", "captured_by_email", "captured_at")


class MobileSyncOperationSerializer(serializers.ModelSerializer):
    class Meta:
        model = MobileSyncOperation
        fields = (
            "id",
            "batch",
            "company",
            "user",
            "client_operation_id",
            "operation_type",
            "target_job",
            "payload",
            "status",
            "result",
            "error_message",
            "processed_at",
            "created_at",
        )
        read_only_fields = (
            "id",
            "company",
            "user",
            "status",
            "result",
            "error_message",
            "processed_at",
            "created_at",
        )


class MobileSyncBatchSerializer(serializers.ModelSerializer):
    operations = MobileSyncOperationSerializer(many=True, read_only=True)

    class Meta:
        model = MobileSyncBatch
        fields = (
            "id",
            "company",
            "user",
            "device_id",
            "app_version",
            "client_generated_at",
            "received_at",
            "status",
            "summary",
            "error_message",
            "operations",
        )
        read_only_fields = ("id", "company", "user", "received_at", "status", "summary", "error_message", "operations")


class CompanySubscriptionSerializer(serializers.ModelSerializer):
    can_write = serializers.BooleanField(read_only=True)
    effective_grace_until = serializers.DateTimeField(read_only=True)
    payment_method_token = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = CompanySubscription
        fields = (
            "id",
            "company",
            "plan_code",
            "monthly_fee",
            "currency",
            "billing_contact_email",
            "auto_invoicing_enabled",
            "auto_payment_enabled",
            "payment_method_token",
            "payment_method_brand",
            "payment_method_last4",
            "billing_provider",
            "external_customer_id",
            "external_subscription_id",
            "status",
            "seats",
            "trial_ends_at",
            "current_period_end",
            "write_access_grace_until",
            "manual_grace_extended_until",
            "effective_grace_until",
            "failed_payment_attempts",
            "last_invoiced_period",
            "last_invoice_at",
            "last_payment_at",
            "last_payment_failure_at",
            "last_payment_failure_reason",
            "metadata",
            "can_write",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "company",
            "effective_grace_until",
            "failed_payment_attempts",
            "last_invoiced_period",
            "last_invoice_at",
            "last_payment_at",
            "last_payment_failure_at",
            "last_payment_failure_reason",
            "can_write",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        auto_pay = attrs.get(
            "auto_payment_enabled",
            getattr(self.instance, "auto_payment_enabled", False),
        )
        token = attrs.get("payment_method_token")
        existing_token = getattr(self.instance, "payment_method_token", "") if self.instance else ""
        if auto_pay and not (token or existing_token):
            raise serializers.ValidationError(
                {"payment_method_token": "A payment method token is required when auto payment is enabled."}
            )
        last4 = attrs.get("payment_method_last4", getattr(self.instance, "payment_method_last4", ""))
        if last4 and (len(str(last4)) != 4 or not str(last4).isdigit()):
            raise serializers.ValidationError({"payment_method_last4": "Last 4 must be exactly four digits."})
        return attrs


class TenantAuditEventSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = TenantAuditEvent
        fields = (
            "id",
            "company",
            "user",
            "user_email",
            "action",
            "resource_type",
            "resource_id",
            "method",
            "path",
            "ip_address",
            "user_agent",
            "request_id",
            "details",
            "created_at",
        )
        read_only_fields = fields


class ApiRequestLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)

    class Meta:
        model = ApiRequestLog
        fields = (
            "id",
            "company",
            "user",
            "user_email",
            "request_id",
            "method",
            "path",
            "query_string",
            "status_code",
            "duration_ms",
            "response_size",
            "ip_address",
            "user_agent",
            "created_at",
        )
        read_only_fields = fields


class RoadmapItemSerializer(serializers.ModelSerializer):
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)

    class Meta:
        model = RoadmapItem
        fields = (
            "id",
            "title",
            "details",
            "target_year",
            "target_quarter",
            "status",
            "is_visible_to_owners",
            "created_by",
            "created_by_email",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_by_email", "created_at", "updated_at")


class EnhancementRequestSerializer(serializers.ModelSerializer):
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True)
    roadmap_title = serializers.CharField(source="roadmap_item.title", read_only=True)

    class Meta:
        model = EnhancementRequest
        fields = (
            "id",
            "company",
            "requested_by",
            "requested_by_email",
            "title",
            "details",
            "status",
            "roadmap_item",
            "roadmap_title",
            "review_notes",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "company",
            "requested_by",
            "requested_by_email",
            "roadmap_title",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )


class SupportTicketMessageSerializer(serializers.ModelSerializer):
    author_email = serializers.CharField(source="author.email", read_only=True)

    class Meta:
        model = SupportTicketMessage
        fields = (
            "id",
            "ticket",
            "company",
            "author",
            "author_email",
            "message",
            "is_internal",
            "created_at",
        )
        read_only_fields = ("id", "ticket", "company", "author", "author_email", "created_at")


class SupportTicketSerializer(serializers.ModelSerializer):
    created_by_email = serializers.CharField(source="created_by.email", read_only=True)
    assigned_to_email = serializers.CharField(source="assigned_to.email", read_only=True)
    reseller_partner_name = serializers.CharField(source="reseller_partner.partner_name", read_only=True)
    messages = SupportTicketMessageSerializer(many=True, read_only=True)

    class Meta:
        model = SupportTicket
        fields = (
            "id",
            "ticket_ref",
            "company",
            "reseller_partner",
            "reseller_partner_name",
            "created_by",
            "created_by_email",
            "subject",
            "description",
            "status",
            "priority",
            "assigned_to",
            "assigned_to_email",
            "resolved_at",
            "created_at",
            "updated_at",
            "messages",
        )
        read_only_fields = (
            "id",
            "ticket_ref",
            "company",
            "reseller_partner",
            "reseller_partner_name",
            "created_by",
            "created_by_email",
            "assigned_to_email",
            "resolved_at",
            "created_at",
            "updated_at",
            "messages",
        )
