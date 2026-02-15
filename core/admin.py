from django.contrib import admin
from django.forms.models import BaseInlineFormSet
from .models import (
    ApiRequestLog,
    BankAccount,
    CommunicationDelivery,
    CommunicationTemplate,
    Company,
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
    JobCostEntry,
    JobEvidenceAttachment,
    JobEvent,
    JobPhase,
    MobileSyncBatch,
    MobileSyncOperation,
    PaymentTerm,
    PurchaseOrder,
    PurchaseOrderLineItem,
    Quote,
    QuoteComment,
    QuoteLineItem,
    QuotePaymentConfig,
    RoadmapItem,
    SupportTicket,
    SupportTicketMessage,
    SubscriptionCharge,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
    SupplierPaymentAllocation,
    TenantAuditEvent,
    UnitOfMeasure,
)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "is_platform_owner", "subscription_status", "is_locked", "created_at")
    search_fields = ("name",)
    list_filter = ("is_platform_owner", "subscription_status", "is_locked")


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "symbol")
    search_fields = ("code", "name")


@admin.register(PaymentTerm)
class PaymentTermAdmin(admin.ModelAdmin):
    list_display = ("name", "days")
    search_fields = ("name",)
    ordering = ("days", "name")


@admin.register(CompanySettings)
class CompanySettingsAdmin(admin.ModelAdmin):
    list_display = (
        "company",
        "default_currency",
        "po_number_prefix",
        "po_number_next",
        "quote_number_prefix",
        "quote_number_next",
        "invoice_number_prefix",
        "invoice_number_next",
    )
    search_fields = ("company__name",)
    fieldsets = (
        ("Company", {"fields": ("company",)}),
        ("Currency", {"fields": ("default_currency",)}),
        ("PO Numbering", {"fields": ("po_number_prefix", "po_number_next")}),
        ("Quote Numbering", {"fields": ("quote_number_prefix", "quote_number_next")}),
        ("Invoice Numbering", {"fields": ("invoice_number_prefix", "invoice_number_next")}),
    )


@admin.register(CompanyFeatureSettings)
class CompanyFeatureSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "company",
        "enable_customer_requests",
        "enable_quote_to_job_workflow",
        "enable_project_phases",
        "enable_procurement",
        "enable_stock",
        "enable_supplier_management",
        "enable_banking",
    )
    search_fields = ("company__name",)


@admin.register(UnitOfMeasure)
class UnitOfMeasureAdmin(admin.ModelAdmin):
    list_display = ("company", "code", "name", "base_unit", "conversion_factor", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("code", "name")
    ordering = ("company", "code")
    fieldsets = (
        ("Company", {"fields": ("company",)}),
        ("Unit Details", {"fields": ("code", "name")}),
        ("Conversion", {
            "fields": ("base_unit", "conversion_factor"),
            "description": "Leave base_unit empty for the smallest unit (e.g., EA). For larger units, select the smaller unit they convert to and specify how many."
        }),
        ("Status", {"fields": ("is_active",)}),
    )


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "email", "phone", "city", "payment_terms", "currency", "created_at")
    search_fields = ("name", "email", "phone")
    list_filter = ("company", "city", "payment_terms", "currency")
    fieldsets = (
        ("Basic Info", {"fields": ("company", "name", "email", "phone")}),
        ("Address", {"fields": ("address_line1", "address_line2", "city", "postal_code", "country")}),
        ("Payment Terms", {"fields": ("payment_terms",)}),
        ("Currency", {"fields": ("currency",)}),
        ("Notes", {"fields": ("notes",)}),
    )


class JobPhaseInline(admin.TabularInline):
    model = JobPhase
    extra = 0
    fields = ("name", "trade", "status", "assigned_to", "scheduled_start", "scheduled_end")


class JobCostEntryInline(admin.TabularInline):
    model = JobCostEntry
    extra = 0
    fields = ("source_type", "source_ref", "description", "quantity", "unit_cost", "amount", "created_at")
    readonly_fields = fields
    can_delete = False
    show_change_link = False


class JobCardEntryInline(admin.TabularInline):
    model = JobCardEntry
    extra = 0
    fields = (
        "entry_type",
        "phase",
        "message",
        "additional_description",
        "additional_amount",
        "invoiced_line_item",
        "created_by",
        "created_at",
    )
    readonly_fields = ("invoiced_line_item", "created_by", "created_at")


class JobCardLineItemInline(admin.TabularInline):
    model = JobCardLineItem
    extra = 0
    fields = (
        "line_type",
        "phase",
        "stock_item",
        "description",
        "quantity",
        "unit",
        "unit_cost",
        "markup_percent",
        "billable",
        "invoiced_line_item",
    )
    readonly_fields = ("invoiced_line_item",)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "customer",
        "status",
        "accrued_cost_display",
        "invoiced_total_display",
        "gross_profit_display",
        "scheduled_start",
        "assigned_to",
        "created_at",
    )
    search_fields = ("title", "description", "customer__name")
    list_filter = ("company", "status")
    inlines = [JobPhaseInline, JobCostEntryInline, JobCardEntryInline]

    @admin.display(description="Accrued Cost")
    def accrued_cost_display(self, obj):
        return obj.accrued_cost

    @admin.display(description="Invoiced")
    def invoiced_total_display(self, obj):
        return obj.invoiced_total

    @admin.display(description="Gross Profit")
    def gross_profit_display(self, obj):
        return obj.gross_profit


@admin.register(JobPhase)
class JobPhaseAdmin(admin.ModelAdmin):
    list_display = ("job", "name", "trade", "status", "assigned_to", "scheduled_start", "scheduled_end", "created_at")
    list_filter = ("company", "trade", "status")
    search_fields = ("job__title", "name", "notes")


@admin.register(JobCostEntry)
class JobCostEntryAdmin(admin.ModelAdmin):
    list_display = ("job", "source_type", "source_ref", "amount", "created_at")
    list_filter = ("company", "source_type")
    search_fields = ("job__title", "source_ref", "description")


@admin.register(JobCardEntry)
class JobCardEntryAdmin(admin.ModelAdmin):
    list_display = (
        "job",
        "entry_type",
        "phase",
        "additional_amount",
        "invoiced_line_item",
        "created_by",
        "created_at",
    )
    list_filter = ("company", "entry_type")
    search_fields = ("job__title", "message", "additional_description")


@admin.register(JobCard)
class JobCardAdmin(admin.ModelAdmin):
    list_display = ("job", "company", "assigned_to", "status", "sent_at", "completed_at", "created_at")
    list_filter = ("company", "status")
    search_fields = ("job__title", "assigned_to__email", "completion_notes")
    inlines = [JobCardLineItemInline]


@admin.register(JobCardLineItem)
class JobCardLineItemAdmin(admin.ModelAdmin):
    list_display = (
        "job_card",
        "line_type",
        "description",
        "quantity",
        "unit_cost",
        "markup_percent",
        "billable",
        "invoiced_line_item",
    )
    list_filter = ("company", "line_type", "billable")
    search_fields = ("description", "job_card__job__title", "stock_item__sku", "stock_item__name")


@admin.register(JobEvent)
class JobEventAdmin(admin.ModelAdmin):
    list_display = ("event_type", "company", "job", "created_by", "created_at")
    search_fields = ("message", "job__title")
    list_filter = ("company", "event_type")


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("number", "version", "company", "customer", "work_request", "job", "status", "valid_until", "created_at")
    list_filter = ("company", "status")
    search_fields = ("number", "job__title", "customer__name", "work_request__title")
    readonly_fields = ("created_at", "issued_at", "accepted_at", "valid_until")
    fieldsets = (
        ("Document", {"fields": ("company", "customer", "work_request", "job", "number", "version", "status")}),
        ("Validity", {"fields": ("validity_period_days", "valid_until", "can_reactivate")}),
        ("Pricing", {"fields": ("currency", "tax_rate", "markup_type", "markup_value", "discount_amount")}),
        ("Timestamps", {"fields": ("created_at", "issued_at", "accepted_at")}),
        ("Public Access", {"fields": ("public_token", "public_enabled", "public_enabled_at")}),
        ("Notes", {"fields": ("notes",)}),
    )


@admin.register(QuoteLineItem)
class QuoteLineItemAdmin(admin.ModelAdmin):
    list_display = ("quote", "description", "quantity", "unit_price", "created_at")
    search_fields = ("description", "quote__number")


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "company", "job", "status", "issued_at", "due_date", "paid_at", "is_partial")
    list_filter = ("company", "status", "is_partial")
    search_fields = ("number", "job__title")
    readonly_fields = ("created_at", "issued_at", "paid_at")
    fieldsets = (
        ("Document", {"fields": ("company", "job", "quote", "number", "status")}),
        ("Partial Invoice", {"fields": ("is_partial", "partial_percentage")}),
        ("Pricing", {"fields": ("currency", "tax_rate", "discount_amount")}),
        ("Dates", {"fields": ("issued_at", "due_date", "paid_at", "created_at")}),
        ("Public Access", {"fields": ("public_token", "public_enabled", "public_enabled_at")}),
        ("Notes", {"fields": ("notes",)}),
    )


@admin.register(InvoiceLineItem)
class InvoiceLineItemAdmin(admin.ModelAdmin):
    list_display = ("invoice", "description", "quantity", "unit_price", "created_at")
    search_fields = ("description", "invoice__number")


@admin.register(QuotePaymentConfig)
class QuotePaymentConfigAdmin(admin.ModelAdmin):
    list_display = ("company", "requires_deposit", "deposit_percentage", "allow_full_payment")
    list_filter = ("requires_deposit", "allow_full_payment")
    fieldsets = (
        ("Company Settings", {"fields": ("company",)}),
        ("Deposit Options", {
            "fields": ("requires_deposit", "deposit_percentage", "min_deposit_amount")
        }),
        ("Payment Options", {
            "fields": ("allow_full_payment", "allow_partial_payments", "payment_methods")
        }),
        ("Customer Interaction", {
            "fields": ("allow_customer_comments", "require_customer_acceptance")
        }),
        ("Security", {
            "fields": ("require_email_verification", "public_link_expiry_days", "rate_limit_per_hour")
        }),
    )


@admin.register(QuoteComment)
class QuoteCommentAdmin(admin.ModelAdmin):
    list_display = ("id", "quote", "author_name", "comment_type", "status", "created_at")
    list_filter = ("company", "comment_type", "status", "created_at")
    search_fields = ("author_name", "author_email", "message")
    readonly_fields = ("created_at", "responded_at")
    fieldsets = (
        ("Quote & Author", {"fields": ("quote", "company", ("author_name", "author_email"), "author_user")}),
        ("Comment", {"fields": ("comment_type", "message", "status")}),
        ("Response", {"fields": ("response", ("responded_by", "responded_at"))}),
    )




# Custom formset for GoodReceivingLineItem - filters lines by selected PO
class GoodReceivingLineItemFormSet(BaseInlineFormSet):
    """
    Custom formset that filters purchase_order_line choices based on the parent 
    GoodReceiving's selected purchase_order and receipt_type.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        po_id = getattr(self.instance, "purchase_order_id", None)
        receipt_type = getattr(self.instance, "receipt_type", "po")

        # On add/edit submit, parent instance may still be unsaved.
        # Pull selected values from posted parent form data for correct inline validation.
        if self.is_bound:
            raw_po = self.data.get("purchase_order")
            raw_receipt_type = self.data.get("receipt_type")
            if raw_po:
                try:
                    po_id = int(raw_po)
                except (TypeError, ValueError):
                    po_id = None
            if raw_receipt_type in {"po", "manual"}:
                receipt_type = raw_receipt_type

        # Filter the purchase_order_line field for all forms
        for form in self.forms:
            if po_id and receipt_type == "po":
                # Only show line items from the selected PO
                form.fields['purchase_order_line'].queryset = PurchaseOrderLineItem.objects.filter(
                    purchase_order_id=po_id
                ).select_related('stock_item')
            else:
                # For manual receipts, no PO lines available
                form.fields['purchase_order_line'].queryset = PurchaseOrderLineItem.objects.none()


class GoodReceivingLineItemInline(admin.TabularInline):
    model = GoodReceivingLineItem
    formset = GoodReceivingLineItemFormSet
    extra = 0
    fields = ("purchase_order_line", "quantity_received", "notes")
    ordering = ("purchase_order_line",)


@admin.register(GoodReceiving)
class GoodReceivingAdmin(admin.ModelAdmin):
    list_display = ("id", "receipt_type", "purchase_order", "company", "supplier", "status", "captured_at")
    list_filter = ("company", "receipt_type", "status", "captured_at")
    search_fields = ("purchase_order__po_number",)
    readonly_fields = ("company", "job", "supplier", "captured_at", "verified_at")
    inlines = [GoodReceivingLineItemInline]
    
    fieldsets = (
        ("Receipt Type", {
            "fields": ("receipt_type",),
            "description": "Choose: PO-based receipt (tracked) or Manual receipt (OCR/manual entry)"
        }),
        ("Purchase Order Reference", {
            "fields": ("purchase_order",),
            "description": "Select the PO being received. Only show for 'From Purchase Order' type.",
            "classes": ("po-only",)
        }),
        ("Auto-populated from PO", {
            "fields": ("company", "job", "supplier"),
            "description": "These fields are automatically populated from the selected PO.",
            "classes": ("po-only",)
        }),
        ("Receiving Status", {
            "fields": ("status", "po_complete"),
            "description": "Check 'po_complete' when PO is completely received",
            "classes": ("po-only",)
        }),
        ("Receipt Document", {
            "fields": ("receipt_image", "file_description"),
            "description": "Upload receipt/invoice image for OCR processing (optional for both types)"
        }),
        ("OCR Processing", {
            "fields": ("ocr_raw_text", "items_extracted"),
            "description": "For manual/OCR-based receipts. Populated if OCR is run.",
            "classes": ("manual-only",)
        }),
        ("Verification", {
            "fields": ("verified_by", "verified_at")
        }),
        ("Tracking", {
            "fields": ("captured_by", "captured_at", "notes")
        }),
    )

    class Media:
        js = ('core/js/good_receiving_admin.js',)

    def save_model(self, request, obj, form, change):
        if not obj.captured_by_id:
            obj.captured_by = request.user
        super().save_model(request, obj, form, change)

    def get_fieldsets(self, request, obj=None):
        """Conditionally show/hide fieldsets based on receipt_type"""
        fieldsets = super().get_fieldsets(request, obj)
        
        if obj and obj.receipt_type == "po":
            # For PO-based receipts: show PO, auto-populated, and status sections; hide manual OCR
            return [fs for fs in fieldsets if "manual-only" not in fs[1].get("classes", [])]
        elif obj and obj.receipt_type == "manual":
            # For manual receipts: hide PO and auto-populated sections; show OCR
            return [fs for fs in fieldsets if "po-only" not in fs[1].get("classes", [])]
        
        return fieldsets

    def get_inline_instances(self, request, obj=None):
        """Hide GoodReceivingLineItemInline for manual receipts (no PO lines)"""
        inlines = super().get_inline_instances(request, obj)
        if obj and obj.receipt_type == "manual":
            # Filter out the line items inline for manual receipts
            return [inline for inline in inlines if not isinstance(inline, GoodReceivingLineItemInline)]
        return inlines


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "contact_person", "email", "phone", "payment_terms", "currency", "is_active")
    list_filter = ("company", "payment_terms", "currency", "is_active")
    search_fields = ("name", "contact_person", "email", "phone")
    fieldsets = (
        ("Basic Info", {"fields": ("company", "name", "contact_person", "email", "phone", "website")}),
        ("Address", {"fields": ("address_line1", "address_line2", "city", "postal_code", "country")}),
        ("Supplier Terms", {"fields": ("payment_terms", "currency")}),
        ("Status", {"fields": ("is_active",)}),
        ("Notes", {"fields": ("notes",)}),
    )


class PurchaseOrderLineItemInline(admin.TabularInline):
    model = PurchaseOrderLineItem
    extra = 1
    fields = ("line_type", "stock_item", "description", "quantity", "unit_of_measure", "unit_price")
    readonly_fields = ("quantity_received",)


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("po_number", "company", "supplier", "status", "currency", "expected_delivery_date", "created_by", "created_at")
    list_filter = ("company", "supplier", "status", "currency", "created_at")
    search_fields = ("po_number", "supplier__name")
    readonly_fields = ("po_number", "created_by", "created_at", "sent_at", "received_at")
    inlines = [PurchaseOrderLineItemInline]
    fieldsets = (
        ("Document", {"fields": ("po_number", "company", "supplier", "status")}),
        ("Delivery", {"fields": ("delivery_type", "expected_delivery_date", "actual_delivery_date")}),
        ("Job Reference", {"fields": ("job",)}),
        ("Pricing", {"fields": ("currency", "tax_rate", "discount_amount")}),
        ("Timestamps", {"fields": ("created_at", "sent_at", "received_at")}),
        ("Tracking", {"fields": ("created_by",)}),
        ("Notes", {"fields": ("notes",)}),
    )

    class Media:
        js = ("core/js/purchase_order_admin.js",)


@admin.register(CustomerWorkRequest)
class CustomerWorkRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "title", "location", "status", "preferred_start_date", "assigned_to", "created_at")
    list_filter = ("company", "status", "created_at", "preferred_contact")
    search_fields = ("title", "description", "location", "customer__name")
    readonly_fields = ("created_at", "updated_at", "acknowledged_at", "completed_at", "public_token")
    fieldsets = (
        ("Request", {"fields": ("company", "customer", "title", "description", "location")}),
        ("Dates", {"fields": ("preferred_start_date", "preferred_end_date", "acknowledged_at", "completed_at")}),
        ("Customer Contact", {"fields": ("preferred_contact",)}),
        ("Status & Assignment", {"fields": ("status", "assigned_to", "job")}),
        ("Staff Notes", {"fields": ("team_notes",)}),
        ("Tracking", {"fields": ("created_at", "updated_at", "public_token")}),
    )


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "bank_name", "company", "balance")
    list_filter = ("company",)
    search_fields = ("name", "bank_name")


@admin.register(SupplierInvoice)
class SupplierInvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "supplier", "company", "total_amount", "status", "created_at")
    list_filter = ("company", "status")
    search_fields = ("invoice_number", "supplier__name")


class SupplierPaymentAllocationInline(admin.TabularInline):
    model = SupplierPaymentAllocation
    extra = 0
    fields = ("supplier_invoice", "customer_invoice", "amount", "created_at")
    readonly_fields = ("created_at",)


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "payment_type",
        "company",
        "customer",
        "bank_account",
        "amount",
        "allocated_amount",
        "unallocated_amount",
        "verified",
        "paid_at",
    )
    list_filter = ("company", "payment_type", "verified")
    search_fields = ("bank_account__name", "supplier_invoice__invoice_number", "customer__name", "payment_reference")
    readonly_fields = ("allocated_amount", "unallocated_amount", "verified_at", "verified_by", "created_at")
    inlines = [SupplierPaymentAllocationInline]
    actions = ("verify_selected_payments",)

    fieldsets = (
        ("Payment", {"fields": ("company", "payment_type", "customer", "supplier_invoice", "bank_account", "amount", "payment_reference")}),
        ("Allocation", {"fields": ("allocated_amount", "unallocated_amount")}),
        ("Status", {"fields": ("verified", "paid_at", "verified_by", "verified_at")}),
        ("Audit", {"fields": ("created_by", "created_at", "notes")}),
    )

    @admin.action(description="Verify selected payments")
    def verify_selected_payments(self, request, queryset):
        updated = 0
        for payment in queryset:
            if payment.verified:
                continue
            payment.verify(user=request.user)
            updated += 1
        self.message_user(request, f"Verified {updated} payment(s).")


@admin.register(CommunicationTemplate)
class CommunicationTemplateAdmin(admin.ModelAdmin):
    list_display = ("template_key", "channel", "locale", "company", "is_active", "updated_at")
    list_filter = ("channel", "locale", "is_active", "company")
    search_fields = ("template_key", "subject", "body_text")


@admin.register(CommunicationDelivery)
class CommunicationDeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "company", "channel", "to_address", "status", "attempts", "created_at", "sent_at")
    list_filter = ("company", "channel", "status")
    search_fields = ("to_address", "subject", "related_model", "related_id")
    readonly_fields = ("attempts", "last_attempt_at", "last_error", "sent_at", "created_at", "updated_at")


@admin.register(JobEvidenceAttachment)
class JobEvidenceAttachmentAdmin(admin.ModelAdmin):
    list_display = ("id", "company", "job", "evidence_type", "captured_by", "captured_at")
    list_filter = ("company", "evidence_type")
    search_fields = ("job__title", "caption")


class MobileSyncOperationInline(admin.TabularInline):
    model = MobileSyncOperation
    extra = 0
    readonly_fields = ("client_operation_id", "operation_type", "status", "processed_at", "error_message", "result", "created_at")
    can_delete = False


@admin.register(MobileSyncBatch)
class MobileSyncBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "company", "user", "device_id", "status", "received_at")
    list_filter = ("company", "status")
    search_fields = ("device_id", "user__email")
    readonly_fields = ("received_at", "summary", "error_message")
    inlines = [MobileSyncOperationInline]


@admin.register(MobileSyncOperation)
class MobileSyncOperationAdmin(admin.ModelAdmin):
    list_display = ("id", "batch", "company", "operation_type", "status", "processed_at", "created_at")
    list_filter = ("company", "operation_type", "status")
    search_fields = ("client_operation_id", "error_message")
    readonly_fields = ("processed_at", "created_at", "result")


@admin.register(CompanySubscription)
class CompanySubscriptionAdmin(admin.ModelAdmin):
    list_display = (
        "company",
        "plan_code",
        "status",
        "monthly_fee",
        "currency",
        "auto_invoicing_enabled",
        "auto_payment_enabled",
        "seats",
        "current_period_end",
        "write_access_grace_until",
        "manual_grace_extended_until",
        "updated_at",
    )
    list_filter = ("status", "plan_code", "billing_provider")
    search_fields = ("company__name", "external_customer_id", "external_subscription_id")


@admin.register(SubscriptionCharge)
class SubscriptionChargeAdmin(admin.ModelAdmin):
    list_display = (
        "company",
        "billing_period",
        "due_date",
        "amount",
        "currency",
        "status",
        "payment_attempts",
        "updated_at",
    )
    list_filter = ("status", "currency", "billing_period")
    search_fields = ("company__name", "platform_invoice__number", "tenant_supplier_invoice__invoice_number")


@admin.register(TenantAuditEvent)
class TenantAuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "user", "action", "resource_type", "resource_id", "method", "path")
    list_filter = ("company", "action", "method")
    search_fields = ("request_id", "path", "resource_id", "user__email")
    readonly_fields = (
        "company",
        "user",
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


@admin.register(ApiRequestLog)
class ApiRequestLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "company", "user", "method", "path", "status_code", "duration_ms")
    list_filter = ("company", "method", "status_code")
    search_fields = ("request_id", "path", "user__email")
    readonly_fields = (
        "company",
        "user",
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


class SupportTicketMessageInline(admin.TabularInline):
    model = SupportTicketMessage
    extra = 0
    fields = ("author", "message", "is_internal", "created_at")
    readonly_fields = ("created_at",)


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("ticket_ref", "company", "subject", "priority", "status", "reseller_partner", "created_by", "created_at")
    list_filter = ("company", "status", "priority")
    search_fields = ("ticket_ref", "subject", "description", "created_by__email")
    readonly_fields = ("ticket_ref", "resolved_at", "created_at", "updated_at")
    inlines = [SupportTicketMessageInline]


@admin.register(SupportTicketMessage)
class SupportTicketMessageAdmin(admin.ModelAdmin):
    list_display = ("ticket", "company", "author", "is_internal", "created_at")
    list_filter = ("company", "is_internal")
    search_fields = ("ticket__ticket_ref", "author__email", "message")


@admin.register(RoadmapItem)
class RoadmapItemAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "target_year", "target_quarter", "is_visible_to_owners", "created_at")
    list_filter = ("status", "target_quarter", "is_visible_to_owners")
    search_fields = ("title", "details")


@admin.register(EnhancementRequest)
class EnhancementRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "status", "requested_by", "roadmap_item", "created_at")
    list_filter = ("company", "status")
    search_fields = ("title", "details", "requested_by__email")
