from rest_framework import serializers

from .models import Invoice, InvoiceLineItem, Quote, QuoteLineItem


class QuoteLineItemSerializer(serializers.ModelSerializer):
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True)
    stock_item_sku = serializers.CharField(source="stock_item.sku", read_only=True)
    intended_job_number = serializers.CharField(source="intended_job.job_number", read_only=True)
    accepted_job_number = serializers.CharField(source="accepted_job.job_number", read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = QuoteLineItem
        fields = (
            "id",
            "line_type",
            "status",
            "stock_item",
            "stock_item_name",
            "stock_item_sku",
            "intended_job",
            "intended_job_number",
            "accepted_job",
            "accepted_job_number",
            "accepted_at",
            "description",
            "quantity",
            "unit_price",
            "unit",
            "total",
            "created_at",
        )
        read_only_fields = (
            "id",
            "accepted_job_number",
            "accepted_at",
            "total",
            "created_at",
        )


class QuoteSerializer(serializers.ModelSerializer):
    line_items = QuoteLineItemSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    job_number = serializers.CharField(source="job.job_number", read_only=True)
    accepted_job_numbers = serializers.SerializerMethodField()
    pending_line_count = serializers.SerializerMethodField()
    accepted_line_count = serializers.SerializerMethodField()
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total_cost = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    markup_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    customer_subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    discount_total = serializers.DecimalField(source="discount_amount", max_digits=14, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Quote
        fields = (
            "id",
            "job",
            "job_number",
            "customer",
            "customer_name",
            "work_request",
            "number",
            "version",
            "status",
            "currency",
            "tax_rate",
            "markup_type",
            "markup_value",
            "discount_amount",
            "notes",
            "issued_at",
            "accepted_at",
            "created_at",
            "accepted_job_numbers",
            "pending_line_count",
            "accepted_line_count",
            "subtotal",
            "total_cost",
            "markup_amount",
            "customer_subtotal",
            "discount_total",
            "tax_amount",
            "total",
            "line_items",
        )
        read_only_fields = (
            "id",
            "number",
            "version",
            "issued_at",
            "accepted_at",
            "created_at",
            "accepted_job_numbers",
            "pending_line_count",
            "accepted_line_count",
            "subtotal",
            "total_cost",
            "markup_amount",
            "customer_subtotal",
            "discount_total",
            "tax_amount",
            "total",
            "line_items",
        )

    def get_accepted_job_numbers(self, obj):
        job_ids = (
            obj.line_items.filter(status="accepted", accepted_job__isnull=False)
            .values_list("accepted_job_id", flat=True)
            .distinct()
        )
        jobs = obj.company.jobs.filter(id__in=list(job_ids))
        return [job.job_number for job in jobs]

    def get_pending_line_count(self, obj):
        return obj.line_items.filter(status="pending").count()

    def get_accepted_line_count(self, obj):
        return obj.line_items.filter(status="accepted").count()


class QuoteCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quote
        fields = (
            "job",
            "customer",
            "work_request",
            "currency",
            "tax_rate",
            "markup_type",
            "markup_value",
            "discount_amount",
            "notes",
        )


class InvoiceLineItemSerializer(serializers.ModelSerializer):
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceLineItem
        fields = ("id", "description", "quantity", "unit_price", "unit", "total", "created_at")
        read_only_fields = ("id", "total", "created_at")


class InvoiceSerializer(serializers.ModelSerializer):
    line_items = InvoiceLineItemSerializer(many=True, read_only=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    tax_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = (
            "id",
            "job",
            "quote",
            "number",
            "status",
            "currency",
            "tax_rate",
            "discount_amount",
            "notes",
            "issued_at",
            "paid_at",
            "created_at",
            "subtotal",
            "tax_amount",
            "total",
            "line_items",
        )
        read_only_fields = (
            "id",
            "number",
            "issued_at",
            "paid_at",
            "created_at",
            "subtotal",
            "tax_amount",
            "total",
            "line_items",
        )


class InvoiceCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ("job", "quote", "currency", "tax_rate", "discount_amount", "notes")
