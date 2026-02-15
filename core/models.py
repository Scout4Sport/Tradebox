import secrets
from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone


class Currency(models.Model):
    """Global currency definitions."""
    code = models.CharField(max_length=3, unique=True, primary_key=True)  # e.g., EUR, USD, GBP
    name = models.CharField(max_length=50)  # e.g., Euro, US Dollar
    symbol = models.CharField(max_length=5, blank=True)  # e.g., €, $, £

    class Meta:
        verbose_name_plural = "Currencies"

    def __str__(self):
        return f"{self.code} - {self.name}"


class PaymentTerm(models.Model):
    """Payment term options for suppliers."""
    name = models.CharField(max_length=100)  # e.g., "Net 30", "COD", "Prepay"
    days = models.IntegerField(help_text="Number of days to pay (0 for immediate/COD)")

    class Meta:
        ordering = ["days", "name"]

    def __str__(self):
        return self.name


class CompanySettings(models.Model):
    """Company-level configuration for currencies, numbering, etc."""
    company = models.OneToOneField("Company", on_delete=models.CASCADE, related_name="settings")

    default_currency = models.ForeignKey(
        Currency,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="company_defaults",
    )

    # PO numbering
    po_number_prefix = models.CharField(max_length=10, default="PO", help_text="e.g., 'PO', 'PUR'")
    po_number_next = models.PositiveIntegerField(default=1, help_text="Next sequential number")
    quote_number_prefix = models.CharField(max_length=10, default="Q", help_text="e.g., 'Q', 'QT'")
    quote_number_next = models.PositiveIntegerField(default=1, help_text="Next quote sequence")
    invoice_number_prefix = models.CharField(max_length=10, default="I", help_text="e.g., 'I', 'INV'")
    invoice_number_next = models.PositiveIntegerField(default=1, help_text="Next invoice sequence")

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name_plural = "Company Settings"

    def __str__(self):
        return f"Settings for {self.company.name}"

    def _next_sequence(self, next_field):
        with transaction.atomic():
            locked = CompanySettings.objects.select_for_update().get(pk=self.pk)
            current = getattr(locked, next_field)
            setattr(locked, next_field, current + 1)
            locked.save(update_fields=[next_field])
            return current

    def generate_po_number(self):
        """Generate next PO number and increment counter."""
        current = self._next_sequence("po_number_next")
        return f"{self.po_number_prefix}-{self.company_id:04d}-{current:06d}"

    def generate_quote_number(self):
        """Generate next quote number and increment counter."""
        current = self._next_sequence("quote_number_next")
        return f"{self.quote_number_prefix}-{timezone.now().year}-{self.company_id:04d}-{current:06d}"

    def generate_invoice_number(self):
        """Generate next invoice number and increment counter."""
        current = self._next_sequence("invoice_number_next")
        return f"{self.invoice_number_prefix}-{timezone.now().year}-{self.company_id:04d}-{current:06d}"


class UnitOfMeasure(models.Model):
    """Units of measure for stock items with conversion relationships.
    
    Example:
    - EA (Eaches) - base unit, conversion_factor=1, base_unit=None
    - BOX (Boxes) - contains 6 each, conversion_factor=6, base_unit=EA
    - CARTON (Cartons) - contains 10 boxes, conversion_factor=10, base_unit=BOX
    - PALLET (Pallets) - contains 5 cartons, conversion_factor=5, base_unit=CARTON
    
    This allows buying in PALLET, stocking in BOX, and using in EA.
    """
    company = models.ForeignKey("Company", on_delete=models.CASCADE, related_name="units_of_measure")

    code = models.CharField(max_length=10)  # e.g., "EA", "BOX", "CARTON", "PALLET"
    name = models.CharField(max_length=50)  # e.g., "Eaches", "Box", "Carton", "Pallet"
    
    # Conversion relationship
    base_unit = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='derived_units',
        help_text="The smaller unit this converts to (e.g., BOX's base_unit is EA)"
    )
    conversion_factor = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('1'),
        help_text="How many base_units in one of this unit (e.g., 6 for BOX if base_unit=EA)"
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "code"]),
        ]
        unique_together = [("company", "code")]

    def __str__(self):
        if self.base_unit:
            return f"{self.code} ({self.conversion_factor} {self.base_unit.code})"
        return f"{self.code} - {self.name}"
    
    def get_conversion_to_base(self):
        """Get the total conversion factor all the way to the base unit."""
        factor = Decimal('1')
        current = self
        while current.base_unit:
            factor *= current.conversion_factor
            current = current.base_unit
        return factor, current  # Returns (total_factor, base_unit)


class Company(models.Model):
    name = models.CharField(max_length=200)
    country = models.CharField(max_length=100, blank=True)
    is_platform_owner = models.BooleanField(
        default=False,
        help_text="Internal TradeBox platform owner company used for subscription billing operations.",
    )

    subscription_status = models.CharField(
        max_length=20,
        default="active",
        choices=[
            ("active", "Active"),
            ("past_due", "Past Due"),
            ("locked", "Locked"),
            ("canceled", "Canceled"),
        ],
    )
    is_locked = models.BooleanField(default=False)
    locked_at = models.DateTimeField(null=True, blank=True)
    lock_reason = models.CharField(max_length=250, blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    def lock(self, reason=""):
        self.is_locked = True
        self.subscription_status = "locked"
        self.locked_at = timezone.now()
        self.lock_reason = reason
        self.save(update_fields=["is_locked", "subscription_status", "locked_at", "lock_reason"])

    def unlock(self):
        self.is_locked = False
        self.subscription_status = "active"
        self.locked_at = None
        self.lock_reason = ""
        self.save(update_fields=["is_locked", "subscription_status", "locked_at", "lock_reason"])

    def __str__(self):
        return self.name


class CompanyFeatureSettings(models.Model):
    """
    Feature toggles per company so the product can run in simple or advanced mode.
    """
    company = models.OneToOneField("Company", on_delete=models.CASCADE, related_name="feature_settings")

    # Core workflow
    enable_customer_requests = models.BooleanField(default=True)
    enable_quote_to_job_workflow = models.BooleanField(default=True)

    # Advanced modules
    enable_project_phases = models.BooleanField(default=False)
    enable_procurement = models.BooleanField(default=False)
    enable_stock = models.BooleanField(default=False)
    enable_supplier_management = models.BooleanField(default=False)
    enable_banking = models.BooleanField(default=False)

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Company Feature Settings"

    def __str__(self):
        return f"Features for {self.company.name}"


class Customer(models.Model):
    PAYMENT_TERM_CHOICES = [
        ("cod", "COD - Cash On Delivery"),
        ("3_days", "3 Days"),
        ("7_days", "7 Days"),
        ("14_days", "14 Days"),
        ("30_days", "30 Days"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="customers")

    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    address_line1 = models.CharField(max_length=200, blank=True)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, blank=True)

    # Payment terms (default is COD)
    payment_terms = models.CharField(
        max_length=20,
        choices=PAYMENT_TERM_CHOICES,
        default="cod",
        help_text="Default payment terms for invoices"
    )

    # Currency for this customer
    currency = models.ForeignKey(
        Currency,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Currency for quotes and invoices for this customer"
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "email"]),
            models.Index(fields=["company", "phone"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.company_id})"


class Job(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="jobs")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="jobs")

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        default="new",
        choices=[
            ("new", "New"),
            ("booked", "Booked"),
            ("in_progress", "In progress"),
            ("done", "Done"),
            ("invoiced", "Invoiced"),
            ("paid", "Paid"),
        ],
    )

    scheduled_start = models.DateTimeField(null=True, blank=True, help_text="When team will start work")
    scheduled_end = models.DateTimeField(null=True, blank=True, help_text="Expected delivery date")
    assigned_to = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_jobs",
    )

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_jobs",
    )

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "scheduled_start"]),
            models.Index(fields=["company", "customer"]),
        ]

    @property
    def accrued_cost(self):
        from django.db.models import Sum
        entry_total = self.cost_entries.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        # Include standalone supplier invoices not linked to GR/cost entries to avoid blind spots.
        supplier_invoice_total = self.supplier_invoices.filter(good_receiving__isnull=True).aggregate(
            total=Sum("total_amount")
        )["total"] or Decimal("0.00")
        return entry_total + supplier_invoice_total

    @property
    def invoiced_total(self):
        total = Decimal("0.00")
        for inv in self.invoices.exclude(status="void"):
            total += inv.total
        return total

    @property
    def gross_profit(self):
        return self.invoiced_total - self.accrued_cost

    @property
    def gross_margin_percent(self):
        if self.invoiced_total <= Decimal("0.00"):
            return Decimal("0.00")
        return (self.gross_profit / self.invoiced_total) * Decimal("100.00")

    def financial_summary(self):
        return {
            "accrued_cost": self.accrued_cost,
            "invoiced_total": self.invoiced_total,
            "gross_profit": self.gross_profit,
            "gross_margin_percent": self.gross_margin_percent,
            "phase_count": self.phases.count(),
            "invoice_count": self.invoices.count(),
            "supplier_invoice_count": self.supplier_invoices.count(),
        }

    def __str__(self):
        return f"{self.title} ({self.company_id})"

    @property
    def job_number(self):
        if not self.id:
            return ""
        return f"JOB-{self.company_id:04d}-{self.id:06d}"


class JobPhase(models.Model):
    """
    Optional job breakdown for larger projects (e.g., plumbing/electrical/roofing).
    """
    TRADE_CHOICES = [
        ("general", "General"),
        ("plumbing", "Plumbing"),
        ("electrical", "Electrical"),
        ("roofing", "Roofing"),
        ("civil", "Civil"),
        ("other", "Other"),
    ]
    STATUS_CHOICES = [
        ("planned", "Planned"),
        ("in_progress", "In Progress"),
        ("blocked", "Blocked"),
        ("done", "Done"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_phases")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="phases")
    name = models.CharField(max_length=200)
    trade = models.CharField(max_length=20, choices=TRADE_CHOICES, default="general")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="planned")
    assigned_to = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_job_phases",
    )
    scheduled_start = models.DateTimeField(null=True, blank=True)
    scheduled_end = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "job", "status"]),
            models.Index(fields=["company", "trade"]),
        ]

    def clean(self):
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            raise ValidationError({"job": "Job company must match phase company."})

    def __str__(self):
        return f"{self.job_id} - {self.name}"


class JobCostEntry(models.Model):
    """
    Accrued job costs from purchasing/receiving and manual adjustments.
    """
    SOURCE_CHOICES = [
        ("receipt_stock", "Stock Receipt"),
        ("receipt_service", "Service Receipt"),
        ("supplier_invoice", "Supplier Invoice"),
        ("manual_adjustment", "Manual Adjustment"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_cost_entries")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="cost_entries")
    source_type = models.CharField(max_length=30, choices=SOURCE_CHOICES)
    source_ref = models.CharField(max_length=80, help_text="Stable source key e.g. grli:12")
    description = models.CharField(max_length=300, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "job", "source_type"]),
            models.Index(fields=["company", "source_ref"]),
        ]
        unique_together = [("company", "source_ref")]

    def clean(self):
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            raise ValidationError({"job": "Job company must match cost entry company."})
        if self.amount is not None and self.amount < Decimal("0.00"):
            raise ValidationError({"amount": "Amount cannot be negative."})

    def __str__(self):
        return f"{self.job_id} {self.source_type}: {self.amount}"


class JobEvent(models.Model):
    """
    A timeline entry for a job: note, status change, photo ref (later), etc.
    Keep it append-only to avoid sync/conflict pain later.
    """
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_events")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="events")

    event_type = models.CharField(
        max_length=30,
        default="note",
        choices=[
            ("note", "Note"),
            ("status", "Status Change"),
            ("system", "System"),
            ("photo", "Photo"),
            ("voice", "Voice"),
        ],
    )
    message = models.TextField(blank=True)

    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_events_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["company", "job", "created_at"]),
            models.Index(fields=["company", "event_type"]),
        ]

    def __str__(self):
        return f"{self.event_type} for job {self.job_id}"


class JobCardEntry(models.Model):
    """
    Mobile-friendly field updates for work completed on a job card.
    Additional charges captured here can be converted to invoice lines.
    """
    ENTRY_TYPES = [
        ("arrival", "Arrival / Check-in"),
        ("progress", "Progress Update"),
        ("issue", "Issue / Blocker"),
        ("material", "Material Used"),
        ("additional_charge", "Additional Charge"),
        ("completion", "Completion Note"),
        ("note", "General Note"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_card_entries")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="job_card_entries")
    phase = models.ForeignKey(
        JobPhase,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_entries",
    )
    entry_type = models.CharField(max_length=30, choices=ENTRY_TYPES, default="note")
    message = models.TextField(blank=True)

    additional_description = models.CharField(max_length=300, blank=True)
    additional_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    invoiced_line_item = models.ForeignKey(
        "InvoiceLineItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_entries",
    )

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_entries_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "job", "created_at"]),
            models.Index(fields=["company", "entry_type"]),
        ]

    def clean(self):
        errors = {}
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            errors["job"] = "Job company must match entry company."
        if self.phase_id and self.job_id and self.phase.job_id != self.job_id:
            errors["phase"] = "Phase must belong to selected job."
        if self.phase_id and self.company_id and self.phase.company_id != self.company_id:
            errors["phase"] = "Phase company must match entry company."
        if self.additional_amount < Decimal("0.00"):
            errors["additional_amount"] = "Additional amount cannot be negative."
        if self.additional_amount > Decimal("0.00") and self.entry_type != "additional_charge":
            errors["entry_type"] = "Non-zero additional amount requires 'additional_charge' entry type."
        if self.entry_type == "additional_charge" and self.additional_amount <= Decimal("0.00"):
            errors["additional_amount"] = "Additional charge must be greater than zero."
        if errors:
            raise ValidationError(errors)

    @property
    def is_billable(self):
        return self.entry_type == "additional_charge" and self.additional_amount > Decimal("0.00")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.job_id} - {self.entry_type}"


class JobCard(models.Model):
    """
    Structured job card assigned to a team for field execution.
    One active card per job keeps the workflow simple for trade users.
    """

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent to Team"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_cards")
    job = models.OneToOneField(Job, on_delete=models.CASCADE, related_name="job_card")
    assigned_to = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_cards_assigned",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    sent_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completion_notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_cards_created",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "assigned_to"]),
            models.Index(fields=["company", "job"]),
        ]

    def clean(self):
        errors = {}
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            errors["job"] = "Job company must match job card company."
        if self.assigned_to_id and self.company_id and not self.assigned_to.has_company_access(self.company_id):
            errors["assigned_to"] = "Assigned user must be linked to the job card company."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.job_id and not self.assigned_to_id and self.job.assigned_to_id:
            self.assigned_to_id = self.job.assigned_to_id
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"JobCard {self.job_id} ({self.status})"


class JobCardLineItem(models.Model):
    """
    Structured task/material lines for execution and invoice automation.
    Material lines accrue costs on the linked job.
    """

    LINE_TYPE_CHOICES = [
        ("service", "Service Task"),
        ("material", "Material"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_card_line_items")
    job_card = models.ForeignKey(JobCard, on_delete=models.CASCADE, related_name="line_items")
    phase = models.ForeignKey(
        JobPhase,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_line_items",
    )
    stock_item = models.ForeignKey(
        "stock.StockItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_line_items",
    )
    line_type = models.CharField(max_length=20, choices=LINE_TYPE_CHOICES, default="service")
    description = models.CharField(max_length=300, blank=True, default="")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit = models.CharField(max_length=30, blank=True, default="EA")
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    markup_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    billable = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    invoiced_line_item = models.ForeignKey(
        "InvoiceLineItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_lines",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_card_lines_created",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["company", "job_card"]),
            models.Index(fields=["company", "line_type"]),
            models.Index(fields=["company", "invoiced_line_item"]),
        ]

    @property
    def total_cost(self):
        return (self.quantity or Decimal("0.00")) * (self.unit_cost or Decimal("0.00"))

    @property
    def billable_unit_price(self):
        return (self.unit_cost or Decimal("0.00")) * (
            Decimal("1.00") + ((self.markup_percent or Decimal("0.00")) / Decimal("100.00"))
        )

    @property
    def billable_total(self):
        return (self.quantity or Decimal("0.00")) * self.billable_unit_price

    def clean(self):
        errors = {}
        if self.job_card_id and self.company_id and self.job_card.company_id != self.company_id:
            errors["job_card"] = "Job card company must match line company."
        if self.phase_id:
            if self.company_id and self.phase.company_id != self.company_id:
                errors["phase"] = "Phase company must match line company."
            if self.job_card_id and self.phase.job_id != self.job_card.job_id:
                errors["phase"] = "Phase must belong to the same job as the job card."
        if self.stock_item_id:
            if self.company_id and self.stock_item.company_id != self.company_id:
                errors["stock_item"] = "Stock item company must match line company."
            self.line_type = "material"
        if self.quantity <= Decimal("0.00"):
            errors["quantity"] = "Quantity must be greater than zero."
        if self.unit_cost < Decimal("0.00"):
            errors["unit_cost"] = "Unit cost cannot be negative."
        if self.markup_percent < Decimal("0.00"):
            errors["markup_percent"] = "Markup cannot be negative."
        if errors:
            raise ValidationError(errors)

    def sync_job_cost_entry(self):
        source_ref = f"jcli:{self.pk}"
        if self.line_type != "material":
            JobCostEntry.objects.filter(company_id=self.company_id, source_ref=source_ref).delete()
            return

        JobCostEntry.objects.update_or_create(
            company_id=self.company_id,
            source_ref=source_ref,
            defaults={
                "job_id": self.job_card.job_id,
                "source_type": "manual_adjustment",
                "description": self.description or "Job card material",
                "quantity": self.quantity or Decimal("0.00"),
                "unit_cost": self.unit_cost or Decimal("0.00"),
                "amount": self.total_cost,
            },
        )

    def save(self, *args, **kwargs):
        if self.stock_item_id:
            if not self.description:
                self.description = self.stock_item.description or self.stock_item.name
            if self.unit_cost <= Decimal("0.00") and self.stock_item.cost_per_unit is not None:
                self.unit_cost = self.stock_item.cost_per_unit
            if self.stock_item.unit_of_measure_id and (not self.unit or self.unit == "EA"):
                self.unit = self.stock_item.unit_of_measure.code
        self.full_clean()
        super().save(*args, **kwargs)
        self.sync_job_cost_entry()

    def delete(self, *args, **kwargs):
        JobCostEntry.objects.filter(company_id=self.company_id, source_ref=f"jcli:{self.pk}").delete()
        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.job_card_id} - {self.line_type}: {self.description}"


class JobLineItem(models.Model):
    """
    Operational job lines copied from accepted quote lines, then maintained on-site.
    """

    LINE_TYPE_CHOICES = [
        ("service", "Service"),
        ("stock", "Stock Item"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_line_items")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="line_items")
    source_quote_line = models.ForeignKey(
        "QuoteLineItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_lines",
    )
    line_type = models.CharField(max_length=20, choices=LINE_TYPE_CHOICES, default="service")
    stock_item = models.ForeignKey(
        "stock.StockItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_lines",
    )
    description = models.CharField(max_length=300, blank=True, default="")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    unit = models.CharField(max_length=30, blank=True, default="EA")
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_lines_created",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["company", "job"]),
            models.Index(fields=["company", "line_type"]),
        ]

    def clean(self):
        errors = {}
        if self.company_id and self.job_id and self.job.company_id != self.company_id:
            errors["job"] = "Job company must match line company."
        if self.stock_item_id:
            if self.company_id and self.stock_item.company_id != self.company_id:
                errors["stock_item"] = "Stock item company must match line company."
            self.line_type = "stock"
        if self.source_quote_line_id:
            if self.company_id and self.source_quote_line.company_id != self.company_id:
                errors["source_quote_line"] = "Source quote line company must match line company."
            if self.job_id and self.source_quote_line.accepted_job_id and self.source_quote_line.accepted_job_id != self.job_id:
                errors["job"] = "Source quote line is linked to a different accepted job."
        if self.quantity <= Decimal("0.00"):
            errors["quantity"] = "Quantity must be greater than zero."
        if self.unit_price < Decimal("0.00"):
            errors["unit_price"] = "Unit price cannot be negative."
        if errors:
            raise ValidationError(errors)

    @property
    def total(self):
        return (self.quantity or Decimal("0.00")) * (self.unit_price or Decimal("0.00"))

    def save(self, *args, **kwargs):
        if self.stock_item_id and not self.description:
            self.description = self.stock_item.description or self.stock_item.name
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.job_id} - {self.description}"


class Quote(models.Model):
    MARKUP_TYPE_CHOICES = [
        ("none", "None"),
        ("percent", "Percent"),
        ("value", "Fixed Value"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="quotes")
    job = models.ForeignKey(Job, null=True, blank=True, on_delete=models.SET_NULL, related_name="quotes")
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="quotes")
    work_request = models.ForeignKey(
        "CustomerWorkRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quotes",
    )

    number = models.CharField(max_length=30)  # e.g. Q-2026-000001
    version = models.PositiveIntegerField(default=1)

    status = models.CharField(
        max_length=20,
        default="draft",
        choices=[
            ("draft", "Draft"),
            ("sent", "Sent"),
            ("accepted", "Accepted"),
            ("rejected", "Rejected"),
            ("expired", "Expired"),
        ],
    )

    currency = models.CharField(max_length=10, blank=True, default="EUR")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))  # percent, e.g. 19.00
    markup_type = models.CharField(max_length=20, choices=MARKUP_TYPE_CHOICES, default="none")
    markup_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)

    issued_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    
    # Validity period
    validity_period_days = models.PositiveIntegerField(default=14, help_text="Quote valid for N days from issue date")
    valid_until = models.DateTimeField(null=True, blank=True, help_text="Quote expires at this date/time")
    can_reactivate = models.BooleanField(default=True, help_text="Allow quote to be reactivated after expiry")

    public_token = models.CharField(max_length=64, unique=True, null=True, blank=True, default=None)
    public_enabled = models.BooleanField(default=False)
    public_enabled_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quotes_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "number"]),
            models.Index(fields=["company", "job"]),
            models.Index(fields=["company", "customer"]),
            models.Index(fields=["company", "work_request"]),
            models.Index(fields=["company", "status"]),
        ]
        unique_together = [("company", "number", "version")]

    def __str__(self):
        return f"{self.number} v{self.version}"

    def clean(self):
        errors = {}
        if not self.job_id and not self.customer_id:
            errors["customer"] = "Provide either a customer or a job for the quote."
        if self.job_id and self.customer_id and self.job.customer_id != self.customer_id:
            errors["customer"] = "Selected customer does not match quote job customer."
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            errors["job"] = "Job company must match quote company."
        if self.customer_id and self.company_id and self.customer.company_id != self.company_id:
            errors["customer"] = "Customer company must match quote company."
        if self.work_request_id:
            if self.company_id and self.work_request.company_id != self.company_id:
                errors["work_request"] = "Work request company must match quote company."
            if self.customer_id and self.work_request.customer_id != self.customer_id:
                errors["work_request"] = "Work request customer must match quote customer."
        if self.markup_value < Decimal("0.00"):
            errors["markup_value"] = "Markup value cannot be negative."
        if self.markup_type == "none":
            self.markup_value = Decimal("0.00")
        if errors:
            raise ValidationError(errors)
    
    def save(self, *args, **kwargs):
        if self.job_id and not self.customer_id:
            self.customer = self.job.customer
        if not self.public_token:
            self.public_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        total = Decimal("0.00")
        for li in self.line_items.all():
            total += li.total
        return total

    @property
    def total_cost(self):
        """
        Internal base cost before quote-level markup.
        """
        return self.subtotal

    @property
    def markup_amount(self):
        if self.markup_type == "percent":
            return self.subtotal * ((self.markup_value or Decimal("0.00")) / Decimal("100.00"))
        if self.markup_type == "value":
            return self.markup_value or Decimal("0.00")
        return Decimal("0.00")

    @property
    def customer_subtotal(self):
        return self.subtotal + self.markup_amount

    @property
    def tax_amount(self):
        return (self.customer_subtotal - self.discount_amount) * (self.tax_rate / Decimal("100.00"))

    @property
    def total(self):
        """
        Final customer-facing quote total.
        """
        return (self.customer_subtotal - self.discount_amount) + self.tax_amount


class BankAccount(models.Model):
    """Simple bank account model for cash management."""
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="bank_accounts")
    name = models.CharField(max_length=200, help_text="Display name for the bank account")
    bank_name = models.CharField(max_length=200, blank=True)
    account_number = models.CharField(max_length=100, blank=True)
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["company", "name"])]

    def __str__(self):
        return f"{self.name} ({self.bank_name})"


class SupplierInvoice(models.Model):
    """Supplier invoices which can be linked to a Good Receiving or a Job.

    Can be marked paid/unpaid and be associated with payments.
    """
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("unpaid", "Unpaid"),
        ("paid", "Paid"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="supplier_invoices")
    supplier = models.ForeignKey('Supplier', on_delete=models.CASCADE, related_name="invoices")
    good_receiving = models.ForeignKey('GoodReceiving', null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_invoices")
    good_receivings = models.ManyToManyField(
        "GoodReceiving",
        blank=True,
        related_name="supplier_invoices_multi",
        help_text="Optional list of goods receipts covered by this supplier invoice.",
    )
    job = models.ForeignKey('Job', null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_invoices")
    invoice_number = models.CharField(max_length=100, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["company", "supplier", "status"])]

    def __str__(self):
        return f"Inv {self.invoice_number} - {self.supplier.name} ({self.total_amount})"


class SupplierPayment(models.Model):
    """Back-office payments that impact bank balances once verified."""
    PAYMENT_TYPE = [
        ("supplier", "Supplier Payment"),
        ("customer", "Customer Receipt"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="supplier_payments")
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="customer_payments")
    bank_account = models.ForeignKey(BankAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_payments")
    supplier_invoice = models.ForeignKey(SupplierInvoice, null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_payments")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_reference = models.CharField(max_length=100, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_payments_created")
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="supplier_payments_verified")
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["company", "payment_type"])]
        verbose_name = "Payment"
        verbose_name_plural = "Payments"

    def __str__(self):
        return f"{self.payment_type} - {self.amount}"

    def clean(self):
        errors = {}
        if self.amount is None or self.amount <= Decimal("0.00"):
            errors["amount"] = "Payment amount must be greater than zero."

        if self.company_id:
            if self.customer_id and self.customer.company_id != self.company_id:
                errors["customer"] = "Customer company mismatch."
            if self.bank_account_id and self.bank_account.company_id != self.company_id:
                errors["bank_account"] = "Bank account company mismatch."
            if self.supplier_invoice_id and self.supplier_invoice.company_id != self.company_id:
                errors["supplier_invoice"] = "Supplier invoice company mismatch."

        if self.payment_type == "customer":
            if not self.customer_id:
                errors["customer"] = "Customer is required for customer receipts."
            if self.supplier_invoice_id:
                errors["supplier_invoice"] = "Customer receipts cannot directly target supplier invoices."
        elif self.payment_type == "supplier":
            if self.customer_id:
                errors["customer"] = "Supplier payments cannot be linked to a customer."
        else:
            errors["payment_type"] = "Unsupported payment type."

        if errors:
            raise ValidationError(errors)

    def verify(self, user=None):
        """Mark payment as verified and apply resulting bank balance changes."""
        if self.verified:
            return

        with transaction.atomic():
            locked = SupplierPayment.objects.select_for_update().get(pk=self.pk)
            locked.full_clean()

            allocations = locked.allocations.select_related(
                "supplier_invoice",
                "customer_invoice",
                "customer_invoice__job__customer",
            )
            has_allocations = allocations.exists()

            # Backward-compatible single invoice mode.
            if locked.payment_type == "supplier" and locked.supplier_invoice_id and not has_allocations:
                SupplierPaymentAllocation.objects.create(
                    payment=locked,
                    supplier_invoice=locked.supplier_invoice,
                    amount=locked.amount,
                )
                allocations = locked.allocations.select_related("supplier_invoice", "customer_invoice")
                has_allocations = True

            if locked.payment_type == "customer" and not has_allocations:
                raise ValidationError("Customer receipts require at least one customer invoice allocation.")

            if has_allocations:
                alloc_total = allocations.aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
                if alloc_total != locked.amount:
                    raise ValidationError("Allocated total must equal payment amount before verification.")

                if locked.payment_type == "customer" and locked.customer_id:
                    wrong_customer = allocations.exclude(customer_invoice__isnull=True).exclude(
                        customer_invoice__job__customer_id=locked.customer_id
                    )
                    if wrong_customer.exists():
                        raise ValidationError("Customer payment allocations must belong to the selected customer.")

            locked.verified = True
            locked.verified_by = user
            locked.verified_at = timezone.now()
            if not locked.paid_at:
                locked.paid_at = timezone.now()
            locked.save(update_fields=["verified", "verified_by", "verified_at", "paid_at"])

            if has_allocations:
                for alloc in allocations:
                    alloc.apply_settlement()

            # Apply to bank account if present
            if locked.bank_account:
                bank_account = locked.bank_account.__class__.objects.select_for_update().get(pk=locked.bank_account_id)
                if locked.payment_type == "supplier":
                    bank_account.balance = (bank_account.balance or Decimal("0.00")) - locked.amount
                else:
                    bank_account.balance = (bank_account.balance or Decimal("0.00")) + locked.amount
                bank_account.save(update_fields=["balance"])

            self.verified = True
            self.verified_by = user
            self.verified_at = locked.verified_at
            self.paid_at = locked.paid_at

    @property
    def allocated_amount(self):
        return self.allocations.aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")

    @property
    def unallocated_amount(self):
        return (self.amount or Decimal("0.00")) - self.allocated_amount


class SupplierPaymentAllocation(models.Model):
    """
    One allocation from a payment to either a supplier invoice or a customer invoice.
    """
    payment = models.ForeignKey(SupplierPayment, on_delete=models.CASCADE, related_name="allocations")
    supplier_invoice = models.ForeignKey(
        SupplierInvoice,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="payment_allocations",
    )
    customer_invoice = models.ForeignKey(
        "Invoice",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="payment_allocations",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["payment"]),
            models.Index(fields=["supplier_invoice"]),
            models.Index(fields=["customer_invoice"]),
        ]

    def clean(self):
        errors = {}
        target_count = int(bool(self.supplier_invoice_id)) + int(bool(self.customer_invoice_id))
        if target_count != 1:
            errors["customer_invoice"] = "Allocation must target exactly one invoice."
        if self.amount <= Decimal("0.00"):
            errors["amount"] = "Allocation amount must be greater than zero."
        if self.payment_id:
            if self.supplier_invoice_id and self.payment.payment_type != "supplier":
                errors["supplier_invoice"] = "Supplier invoice allocations require supplier payment type."
            if self.customer_invoice_id and self.payment.payment_type != "customer":
                errors["customer_invoice"] = "Customer invoice allocations require customer payment type."
            if self.supplier_invoice_id and self.supplier_invoice.company_id != self.payment.company_id:
                errors["supplier_invoice"] = "Supplier invoice company mismatch."
            if self.customer_invoice_id and self.customer_invoice.company_id != self.payment.company_id:
                errors["customer_invoice"] = "Customer invoice company mismatch."
            if self.payment.customer_id and self.customer_invoice_id:
                if self.customer_invoice.job.customer_id != self.payment.customer_id:
                    errors["customer_invoice"] = "Invoice does not belong to selected customer."
            if self.payment.payment_type == "customer" and not self.payment.customer_id:
                errors["payment"] = "Customer receipts require a selected customer."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def apply_settlement(self):
        if self.supplier_invoice_id:
            total_paid = SupplierPaymentAllocation.objects.filter(
                supplier_invoice=self.supplier_invoice,
                payment__verified=True,
                payment__payment_type="supplier",
            ).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            next_status = "paid" if total_paid >= self.supplier_invoice.total_amount else "unpaid"
            if self.supplier_invoice.status != next_status:
                self.supplier_invoice.status = next_status
                self.supplier_invoice.save(update_fields=["status"])

        if self.customer_invoice_id:
            total_paid = SupplierPaymentAllocation.objects.filter(
                customer_invoice=self.customer_invoice,
                payment__verified=True,
                payment__payment_type="customer",
            ).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if total_paid >= self.customer_invoice.total and self.customer_invoice.status != "paid":
                self.customer_invoice.status = "paid"
                if not self.customer_invoice.paid_at:
                    self.customer_invoice.paid_at = timezone.now()
                self.customer_invoice.save(update_fields=["status", "paid_at"])


class QuoteLineItem(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("cancelled", "Cancelled"),
    ]

    LINE_TYPE_CHOICES = [
        ("service", "Service"),
        ("stock", "Stock Item"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="quote_line_items")
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="line_items")

    line_type = models.CharField(max_length=20, choices=LINE_TYPE_CHOICES, default="service")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    stock_item = models.ForeignKey(
        "stock.StockItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quote_lines",
    )
    intended_job = models.ForeignKey(
        Job,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="intended_quote_lines",
    )
    accepted_job = models.ForeignKey(
        Job,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="accepted_quote_lines",
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    description = models.CharField(max_length=300, blank=True, default="")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    unit = models.CharField(max_length=30, blank=True, default="")

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "quote"]),
            models.Index(fields=["company", "line_type"]),
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "accepted_job"]),
        ]

    def clean(self):
        errors = {}
        if self.quote_id and self.company_id and self.quote.company_id != self.company_id:
            errors["quote"] = "Quote company must match line company."
        if self.stock_item_id:
            if self.company_id and self.stock_item.company_id != self.company_id:
                errors["stock_item"] = "Stock item company must match line company."
            if self.line_type != "stock":
                self.line_type = "stock"
        if self.line_type == "stock" and not self.stock_item_id:
            errors["stock_item"] = "Stock item is required for stock lines."
        if self.intended_job_id:
            if self.company_id and self.intended_job.company_id != self.company_id:
                errors["intended_job"] = "Intended job company must match line company."
            quote_customer_id = self.quote.customer_id if self.quote_id else None
            if quote_customer_id and self.intended_job.customer_id != quote_customer_id:
                errors["intended_job"] = "Intended job customer must match quote customer."
        if self.accepted_job_id:
            if self.company_id and self.accepted_job.company_id != self.company_id:
                errors["accepted_job"] = "Accepted job company must match line company."
            quote_customer_id = self.quote.customer_id if self.quote_id else None
            if quote_customer_id and self.accepted_job.customer_id != quote_customer_id:
                errors["accepted_job"] = "Accepted job customer must match quote customer."
        if self.status == "accepted":
            if not self.accepted_job_id:
                errors["accepted_job"] = "Accepted lines must be linked to a job."
            if not self.accepted_at:
                self.accepted_at = timezone.now()
        elif self.status == "pending":
            self.accepted_job = None
            self.accepted_at = None
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.pk:
            prev = QuoteLineItem.objects.filter(pk=self.pk).first()
            if prev and prev.status == "accepted":
                locked_fields = ["line_type", "stock_item_id", "description", "quantity", "unit_price", "unit"]
                for field in locked_fields:
                    if getattr(prev, field) != getattr(self, field):
                        raise ValidationError(
                            {"detail": "Accepted quote lines are locked. Add a new pending line for revisions."}
                        )
        if self.stock_item_id and not self.description:
            self.description = self.stock_item.description or self.stock_item.name
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def total(self):
        return (self.quantity or Decimal("0.00")) * (self.unit_price or Decimal("0.00"))

    def __str__(self):
        return f"{self.description} ({self.total})"


class Invoice(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="invoices")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="invoices")
    quote = models.ForeignKey(Quote, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")

    number = models.CharField(max_length=30)  # e.g. I-2026-000001

    status = models.CharField(
        max_length=20,
        default="draft",
        choices=[
            ("draft", "Draft"),
            ("issued", "Issued"),
            ("paid", "Paid"),
            ("void", "Void"),
        ],
    )

    currency = models.CharField(max_length=10, blank=True, default="EUR")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    notes = models.TextField(blank=True)

    issued_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True, help_text="Invoice due date based on customer payment terms")
    paid_at = models.DateTimeField(null=True, blank=True)

    # Track if this is a partial invoice
    is_partial = models.BooleanField(default=False, help_text="Is this a partial invoice for the job?")
    partial_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="What percentage of job is invoiced?")

    public_token = models.CharField(max_length=64, unique=True, null=True, blank=True, default=None)
    public_enabled = models.BooleanField(default=False)
    public_enabled_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invoices_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "number"]),
            models.Index(fields=["company", "job"]),
            models.Index(fields=["company", "status"]),
        ]
        unique_together = [("company", "number")]

    def __str__(self):
        return self.number
    
    def save(self, *args, **kwargs):
        if not self.public_token:
            self.public_token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        total = Decimal("0.00")
        for li in self.line_items.all():
            total += li.total
        return total

    @property
    def tax_amount(self):
        return (self.subtotal - self.discount_amount) * (self.tax_rate / Decimal("100.00"))

    @property
    def total(self):
        return (self.subtotal - self.discount_amount) + self.tax_amount


class InvoiceLineItem(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="invoice_line_items")
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="line_items")

    description = models.CharField(max_length=300)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    unit = models.CharField(max_length=30, blank=True, default="")

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "invoice"]),
        ]

    @property
    def total(self):
        return (self.quantity or Decimal("0.00")) * (self.unit_price or Decimal("0.00"))

    def __str__(self):
        return f"{self.description} ({self.total})"


class QuotePaymentConfig(models.Model):
    """Company-level configuration for quote payments and deposits."""
    company = models.OneToOneField(Company, on_delete=models.CASCADE, related_name="quote_payment_config")

    # Deposit settings
    requires_deposit = models.BooleanField(default=True)
    deposit_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("25.00")
    )  # e.g., 25.00 for 25%
    min_deposit_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )

    # Payment options
    allow_full_payment = models.BooleanField(default=True)
    allow_partial_payments = models.BooleanField(default=False)

    # Payment methods (comma-separated: bank_transfer, card, cash, etc.)
    payment_methods = models.CharField(max_length=200, default="bank_transfer,card")

    # Customer interaction settings
    allow_customer_comments = models.BooleanField(default=True)
    require_customer_acceptance = models.BooleanField(default=True)

    # Security
    require_email_verification = models.BooleanField(default=True)
    public_link_expiry_days = models.IntegerField(default=30)
    rate_limit_per_hour = models.IntegerField(default=100)  # requests per hour

    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Payment Config for {self.company.name}"


class Payment(models.Model):
    """Track all payments for quotes and invoices."""
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    PAYMENT_TYPE_CHOICES = [
        ("deposit", "Deposit"),
        ("partial", "Partial Payment"),
        ("full", "Full Payment"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="payments")
    quote = models.ForeignKey(Quote, null=True, blank=True, on_delete=models.CASCADE, related_name="payments")
    invoice = models.ForeignKey(Invoice, null=True, blank=True, on_delete=models.CASCADE, related_name="payments")

    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    payment_method = models.CharField(max_length=50, blank=True)  # e.g., bank_transfer, card, cash
    transaction_id = models.CharField(max_length=100, blank=True, unique=True)  # External transaction ID

    customer_email = models.EmailField(blank=True)
    customer_name = models.CharField(max_length=200, blank=True)

    notes = models.TextField(blank=True)

    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["quote", "status"]),
            models.Index(fields=["invoice", "status"]),
        ]

    def __str__(self):
        return f"{self.payment_type} - {self.amount} - {self.status}"


class QuoteComment(models.Model):
    """Customer comments and questions on quotes."""
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="quote_comments")
    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="comments")

    author_name = models.CharField(max_length=200)  # Customer name (public link access)
    author_email = models.EmailField()
    author_user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quote_comments_created",
    )  # For staff responses

    comment_type = models.CharField(
        max_length=20,
        default="question",
        choices=[
            ("question", "Question"),
            ("comment", "Comment"),
            ("concern", "Concern"),
            ("approval", "Approval"),
        ],
    )
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        default="new",
        choices=[
            ("new", "New"),
            ("acknowledged", "Acknowledged"),
            ("responded", "Responded"),
            ("resolved", "Resolved"),
        ],
    )

    response = models.TextField(blank=True)
    responded_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quote_responses_created",
    )
    responded_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["quote", "status"]),
            models.Index(fields=["company", "status"]),
        ]

    def __str__(self):
        return f"{self.comment_type} on {self.quote.number}"



class Supplier(models.Model):
    """Suppliers for purchasing stock items."""
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="suppliers")

    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)

    address_line1 = models.CharField(max_length=200, blank=True)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, blank=True)

    # Payment terms - dropdown selection
    payment_terms = models.ForeignKey(
        PaymentTerm,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Payment terms for this supplier"
    )

    # Currency - dropdown selection
    currency = models.ForeignKey(
        Currency,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Currency for orders from this supplier"
    )

    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "is_active"]),
        ]

    def __str__(self):
        return self.name


class PurchaseOrder(models.Model):
    """Purchase orders to suppliers for stock items."""
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent"),
        ("confirmed", "Confirmed"),
        ("partial", "Partially Received"),
        ("received", "Fully Received"),
        ("cancelled", "Cancelled"),
    ]

    DELIVERY_TYPE_CHOICES = [
        ("collection", "Collection"),
        ("delivery", "Delivery"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="purchase_orders")
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="purchase_orders")

    po_number = models.CharField(max_length=30, unique=True, editable=False)  # Auto-generated, e.g., PO-000001
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    currency = models.ForeignKey(
        Currency,
        to_field="code",
        db_column="currency",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Currency for this purchase order",
    )
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # Delivery
    delivery_type = models.CharField(max_length=20, choices=DELIVERY_TYPE_CHOICES, default="delivery")
    expected_delivery_date = models.DateField(null=True, blank=True)
    actual_delivery_date = models.DateField(null=True, blank=True)

    # References
    job = models.ForeignKey(Job, null=True, blank=True, on_delete=models.SET_NULL, related_name="purchase_orders", help_text="If PO created for a specific job")

    notes = models.TextField(blank=True)

    sent_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        editable=False,  # Auto-set to logged-in user, not editable
        on_delete=models.SET_NULL,
        null=True,
        related_name="purchase_orders_created",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["supplier", "status"]),
        ]

    def save(self, *args, **kwargs):
        if not self.po_number:
            # Auto-generate PO number from company settings
            try:
                settings = self.company.settings
                self.po_number = settings.generate_po_number()
            except CompanySettings.DoesNotExist:
                # Fallback if settings don't exist
                self.po_number = f"PO-{self.company.id:04d}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.po_number} - {self.supplier.name}"

    @property
    def subtotal(self):
        total = Decimal("0.00")
        for li in self.line_items.all():
            total += li.total
        return total

    @property
    def tax_amount(self):
        return (self.subtotal - self.discount_amount) * (self.tax_rate / Decimal("100.00"))

    @property
    def total(self):
        return (self.subtotal - self.discount_amount) + self.tax_amount

    def refresh_receiving_status(self):
        """
        Update PO status based on line receipt progress.
        Keeps terminal statuses unchanged.
        """
        if self.status in {"cancelled", "received"}:
            return

        lines = list(self.line_items.all())
        if not lines:
            return

        all_received = all((li.quantity_received or Decimal("0.00")) >= (li.quantity or Decimal("0.00")) for li in lines)
        any_received = any((li.quantity_received or Decimal("0.00")) > Decimal("0.00") for li in lines)

        update_fields = []
        if all_received and self.status != "received":
            self.status = "received"
            self.received_at = timezone.now()
            update_fields.extend(["status", "received_at"])
        elif any_received and self.status != "partial":
            self.status = "partial"
            update_fields.append("status")

        if update_fields:
            self.save(update_fields=update_fields)


class PurchaseOrderLineItem(models.Model):
    """Line items for purchase orders - can be stock items or services."""
    LINE_TYPE_CHOICES = [
        ("stock", "Stock Item"),
        ("service", "Service"),
    ]
    
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="po_line_items", editable=False)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="line_items")
    
    line_type = models.CharField(max_length=20, choices=LINE_TYPE_CHOICES, default="stock", help_text="Stock item or service")
    
    stock_item = models.ForeignKey(
        "stock.StockItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="purchase_orders",
        help_text="Link to stock item if applicable"
    )

    description = models.CharField(
        max_length=300,
        blank=True,
        default="",
        help_text="Auto-populated from stock item, can be overridden or enter service description"
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    
    unit_of_measure = models.ForeignKey(
        UnitOfMeasure,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Unit this item is ordered in (e.g., box, piece, liter)"
    )

    # Received tracking (updated via Good Receiving)
    quantity_received = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), editable=False)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "purchase_order"]),
        ]

    def save(self, *args, **kwargs):
        # Auto-assign company from purchase_order if not set
        if not self.company_id:
            self.company = self.purchase_order.company
        
        # Auto-populate description from stock_item if description is empty and stock_item is selected
        if not self.description and self.stock_item:
            self.description = self.stock_item.description or self.stock_item.name
            self.line_type = "stock"
        elif self.stock_item:
            self.line_type = "stock"
        else:
            self.line_type = "service"
        
        super().save(*args, **kwargs)

    @property
    def total(self):
        return (self.quantity or Decimal("0.00")) * (self.unit_price or Decimal("0.00"))

    @property
    def still_outstanding(self):
        return (self.quantity or Decimal("0.00")) - (self.quantity_received or Decimal("0.00"))

    def __str__(self):
        return f"{self.description} ({self.total})"


class GoodReceivingLineItem(models.Model):
    """Track which PO line items were received and in what quantity."""
    good_receiving = models.ForeignKey(
        "GoodReceiving",
        on_delete=models.CASCADE,
        related_name="line_items",
        help_text="Parent Good Receiving document"
    )
    purchase_order_line = models.ForeignKey(
        PurchaseOrderLineItem,
        on_delete=models.CASCADE,
        related_name="good_receiving_lines",
        help_text="Which PO line is being received"
    )
    
    # Quantity received for this line
    quantity_received = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Quantity received for this line"
    )
    
    notes = models.TextField(blank=True, help_text="Condition, damage, discrepancies, etc.")
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["good_receiving", "purchase_order_line"]),
        ]
    
    def __str__(self):
        return f"{self.purchase_order_line.description} - Qty: {self.quantity_received}"

    def clean(self):
        errors = {}
        if self.quantity_received is None or self.quantity_received <= Decimal("0.00"):
            errors["quantity_received"] = "Quantity received must be greater than zero."

        if self.good_receiving_id and self.purchase_order_line_id:
            gr = self.good_receiving
            pol = self.purchase_order_line

            if gr.receipt_type != "po":
                errors["good_receiving"] = "Line items are only valid for PO-based receipts."
            if not gr.purchase_order_id:
                errors["good_receiving"] = "Good Receiving must be linked to a Purchase Order."
            elif pol.purchase_order_id != gr.purchase_order_id:
                errors["purchase_order_line"] = "PO line must belong to the selected Purchase Order."

            if gr.company_id and pol.company_id != gr.company_id:
                errors["purchase_order_line"] = "PO line company does not match the receiving company."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """When saving a GR line item, update the related PO line's received qty
        and, for stocked items, update stock on hand and create a StockMovement.
        This handles creations and updates by applying the delta between the
        new and previous quantity_received.
        """
        self.full_clean()

        with transaction.atomic():
            previous_qty = Decimal("0.00")
            old_purchase_order_line_id = self.purchase_order_line_id
            if self.pk:
                prev = GoodReceivingLineItem.objects.select_for_update().get(pk=self.pk)
                previous_qty = prev.quantity_received or Decimal("0.00")
                old_purchase_order_line_id = prev.purchase_order_line_id

            if self.pk and old_purchase_order_line_id != self.purchase_order_line_id:
                raise ValidationError({"purchase_order_line": "Changing PO line on an existing receipt line is not supported."})

            super().save(*args, **kwargs)

            # Compute delta
            delta = (self.quantity_received or Decimal("0.00")) - previous_qty
            if delta == Decimal("0.00"):
                return

            # Update purchase order line with row lock
            pol = PurchaseOrderLineItem.objects.select_for_update().get(pk=self.purchase_order_line_id)
            outstanding_before = (pol.quantity or Decimal("0.00")) - (pol.quantity_received or Decimal("0.00"))
            if delta > outstanding_before:
                raise ValidationError({
                    "quantity_received": (
                        f"Cannot receive {delta}. Only {outstanding_before} is outstanding for this PO line."
                    )
                })

            next_received = (pol.quantity_received or Decimal("0.00")) + delta
            if next_received < Decimal("0.00"):
                raise ValidationError({"quantity_received": "Resulting received quantity cannot be negative."})
            pol.quantity_received = next_received
            pol.save(update_fields=["quantity_received"])

            # If this is a stocked line, update stock and create StockMovement
            try:
                from stock.models import StockItem, StockMovement
            except Exception:
                StockMovement = None

            stock_item = getattr(pol, "stock_item", None)
            if stock_item and pol.line_type == "stock":
                stock_item = stock_item.__class__.objects.select_for_update().get(pk=stock_item.pk)
                issue_to_job = bool(self.good_receiving.job_id and pol.purchase_order.job_id)
                net_stock_delta = Decimal("0.00") if issue_to_job else delta
                next_on_hand = (stock_item.quantity_on_hand or Decimal("0.00")) + net_stock_delta
                if next_on_hand < Decimal("0.00"):
                    raise ValidationError({"quantity_received": "Resulting stock quantity cannot be negative."})

                stock_item.quantity_on_hand = next_on_hand
                stock_item.last_received_date = timezone.now().date()
                stock_item.last_purchase_date = timezone.now().date()
                stock_item.last_purchase_price = pol.unit_price or stock_item.last_purchase_price
                stock_item.last_purchase_po_number = pol.purchase_order.po_number or stock_item.last_purchase_po_number
                stock_item.update_cost_from_last_purchase()
                stock_item.save(
                    update_fields=[
                        "quantity_on_hand",
                        "last_received_date",
                        "last_purchase_date",
                        "last_purchase_price",
                        "last_purchase_po_number",
                        "cost_per_unit",
                    ]
                )

                if StockMovement is not None:
                    StockMovement.objects.create(
                        company=stock_item.company,
                        stock_item=stock_item,
                        job=self.good_receiving.job,
                        movement_type="purchase",
                        quantity=delta,
                        notes=f"Received from PO {pol.purchase_order.po_number}",
                        created_by=self.good_receiving.captured_by,
                    )
                    if issue_to_job:
                        StockMovement.objects.create(
                            company=stock_item.company,
                            stock_item=stock_item,
                            job=self.good_receiving.job,
                            movement_type="usage" if delta > Decimal("0.00") else "return",
                            quantity=-delta,
                            notes=f"Issued to Job {self.good_receiving.job_id} from PO {pol.purchase_order.po_number}",
                            created_by=self.good_receiving.captured_by,
                        )

            if self.good_receiving.job_id:
                unit_cost = pol.unit_price or Decimal("0.00")
                source_type = "receipt_stock" if pol.line_type == "stock" else "receipt_service"
                JobCostEntry.objects.update_or_create(
                    company_id=self.good_receiving.company_id,
                    source_ref=f"grli:{self.pk}",
                    defaults={
                        "job_id": self.good_receiving.job_id,
                        "source_type": source_type,
                        "description": pol.description or "",
                        "quantity": self.quantity_received or Decimal("0.00"),
                        "unit_cost": unit_cost,
                        "amount": (self.quantity_received or Decimal("0.00")) * unit_cost,
                    },
                )
            else:
                JobCostEntry.objects.filter(
                    company_id=self.good_receiving.company_id,
                    source_ref=f"grli:{self.pk}",
                ).delete()

            pol.purchase_order.refresh_receiving_status()

    def delete(self, *args, **kwargs):
        """When deleting a GR line item, revert the previously applied quantities
        on the PO line and stock item, and record a reversal stock movement."""
        with transaction.atomic():
            qty = self.quantity_received or Decimal("0.00")
            pol = PurchaseOrderLineItem.objects.select_for_update().get(pk=self.purchase_order_line_id)

            next_received = (pol.quantity_received or Decimal("0.00")) - qty
            if next_received < Decimal("0.00"):
                raise ValidationError({"quantity_received": "Cannot delete receipt line; PO line would become negative."})
            pol.quantity_received = next_received
            pol.save(update_fields=["quantity_received"])

            try:
                from stock.models import StockMovement
            except Exception:
                StockMovement = None

            stock_item = getattr(pol, "stock_item", None)
            if stock_item and pol.line_type == "stock":
                issue_to_job = bool(self.good_receiving.job_id and pol.purchase_order.job_id)
                stock_item = stock_item.__class__.objects.select_for_update().get(pk=stock_item.pk)
                stock_reversal = Decimal("0.00") if issue_to_job else -qty
                next_on_hand = (stock_item.quantity_on_hand or Decimal("0.00")) + stock_reversal
                if next_on_hand < Decimal("0.00"):
                    raise ValidationError({"quantity_received": "Cannot delete receipt line; stock would become negative."})
                stock_item.quantity_on_hand = next_on_hand
                stock_item.save(update_fields=["quantity_on_hand"])
                if StockMovement is not None:
                    if issue_to_job:
                        StockMovement.objects.create(
                            company=stock_item.company,
                            stock_item=stock_item,
                            job=self.good_receiving.job,
                            movement_type="adjustment",
                            quantity=-qty,
                            notes=f"Reverted purchase receipt deletion for PO {pol.purchase_order.po_number}",
                            created_by=self.good_receiving.captured_by,
                        )
                        StockMovement.objects.create(
                            company=stock_item.company,
                            stock_item=stock_item,
                            job=self.good_receiving.job,
                            movement_type="adjustment",
                            quantity=qty,
                            notes=f"Reverted job issue for PO {pol.purchase_order.po_number}",
                            created_by=self.good_receiving.captured_by,
                        )
                    else:
                        StockMovement.objects.create(
                            company=stock_item.company,
                            stock_item=stock_item,
                            job=self.good_receiving.job,
                            movement_type="adjustment",
                            quantity=-qty,
                            notes=f"Reverted receipt deletion for PO {pol.purchase_order.po_number}",
                            created_by=self.good_receiving.captured_by,
                        )

            JobCostEntry.objects.filter(
                company_id=self.good_receiving.company_id,
                source_ref=f"grli:{self.pk}",
            ).delete()

            super().delete(*args, **kwargs)
            pol.purchase_order.refresh_receiving_status()

class GoodReceiving(models.Model):
    """Good Receiving process - receive stock into inventory from POs or other sources."""
    RECEIPT_TYPE_CHOICES = [
        ("po", "From Purchase Order"),
        ("manual", "Manual Receipt (No PO)"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending Processing"),
        ("processing", "Being Analyzed"),
        ("completed", "Processed"),
        ("manual", "Manually Entered"),
        ("error", "Processing Error"),
    ]

    # Receipt type selector (determines what fields are visible/required)
    receipt_type = models.CharField(
        max_length=20,
        choices=RECEIPT_TYPE_CHOICES,
        default="po",
        help_text="PO-based receipt or manual stock entry?"
    )

    # PO Reference (required only if receipt_type="po")
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="good_receivings",
        help_text="Select the PO being received (required for PO-based receipts)"
    )
    
    # Auto-populated from PO (read-only)
    company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="good_receivings",
        editable=False,
        help_text="Auto-populated from PO"
    )
    job = models.ForeignKey(
        Job,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="good_receivings",
        editable=False,
        help_text="Auto-populated from PO if available"
    )
    supplier = models.ForeignKey(
        Supplier,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="good_receivings",
        editable=False,
        help_text="Auto-populated from PO"
    )
    
    # PO completion tracking
    po_complete = models.BooleanField(
        default=False,
        help_text="Mark when PO is complete/fully received"
    )
    
    # Receipt document/image
    receipt_image = models.ImageField(
        upload_to="good_receiving/%Y/%m/%d/",
        blank=True,
        help_text="Upload receipt/invoice image for OCR"
    )
    file_description = models.TextField(
        blank=True,
        help_text="Notes about the source document"
    )

    # OCR processing (future)
    ocr_raw_text = models.TextField(blank=True, help_text="Raw OCR output")
    items_extracted = models.JSONField(default=list, blank=True, help_text="[{item, qty, price}, ...]")
    
    # Status tracking
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        help_text="Processing status for OCR/document analysis"
    )

    # User who captured the document
    captured_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="good_receivings_created",
    )
    captured_at = models.DateTimeField(auto_now_add=True)

    # Verification
    verified_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="good_receivings_verified",
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True, help_text="General notes about this receipt")

    class Meta:
        ordering = ["-captured_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["purchase_order", "status"]),
        ]
        verbose_name_plural = "Good Receivings"

    def clean(self):
        errors = {}
        if self.receipt_type == "po":
            if not self.purchase_order:
                errors["purchase_order"] = "Purchase Order is required for PO-based receipts."
        elif self.receipt_type == "manual" and self.purchase_order_id:
            errors["purchase_order"] = "Manual receipts cannot be linked to a Purchase Order."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        # Auto-populate company, job, and supplier from purchase_order
        if self.purchase_order:
            self.company = self.purchase_order.company
            self.job = self.purchase_order.job
            self.supplier = self.purchase_order.supplier
        else:
            # Manual receipts still need a company for tenancy and indexing.
            if not self.company_id and self.captured_by:
                memberships = self.captured_by.memberships.filter(is_active=True).order_by("-is_default", "company__name")
                selected = (
                    memberships.filter(company_id=self.captured_by.company_id).first()
                    if self.captured_by.company_id
                    else memberships.first()
                )
                if selected:
                    self.company = selected.company
                elif self.captured_by.company_id:
                    self.company = self.captured_by.company
            self.job = None
            self.supplier = None

        self.full_clean()
        if not self.company_id:
            raise ValidationError({"company": "Company could not be determined for this receipt."})
        super().save(*args, **kwargs)

    def __str__(self):
        if self.purchase_order:
            return f"GR for {self.purchase_order.po_number} ({self.status})"
        return f"Good Receiving ({self.status})"


# Keep ReceiptCapture as alias for backward compatibility
ReceiptCapture = GoodReceiving


class CustomerWorkRequest(models.Model):
    """Customers can request new work through the portal."""
    STATUS_CHOICES = [
        ("new", "New Request"),
        ("acknowledged", "Acknowledged"),
        ("quoted", "Quote Sent"),
        ("accepted", "Accepted"),
        ("job_created", "Job Created"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="work_requests")
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="work_requests")

    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=200, help_text="Where the work is needed")

    # Customer contact preferences
    preferred_contact = models.CharField(
        max_length=20,
        choices=[
            ("email", "Email"),
            ("phone", "Phone"),
            ("sms", "SMS"),
        ],
        default="email"
    )

    # Requested dates
    preferred_start_date = models.DateField(null=True, blank=True)
    preferred_end_date = models.DateField(null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")

    # Staff response
    team_notes = models.TextField(blank=True, help_text="Internal notes for team")
    assigned_to = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="work_requests_assigned",
    )

    # Link to created job (if accepted)
    job = models.ForeignKey(Job, null=True, blank=True, on_delete=models.SET_NULL, related_name="work_requests")

    # Public token for customer to check status
    public_token = models.CharField(max_length=64, unique=True, null=True, blank=True, default=None)

    # Timestamps
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["company", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.public_token:
            self.public_token = secrets.token_urlsafe(32)
        self.full_clean()
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        if self.customer_id and self.company_id and self.customer.company_id != self.company_id:
            errors["customer"] = "Customer company must match request company."
        if self.assigned_to_id and self.company_id and not self.assigned_to.has_company_access(self.company_id):
            errors["assigned_to"] = "Assigned user must be linked to request company."
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            errors["job"] = "Linked job company must match request company."
        if self.job_id and self.customer_id and self.job.customer_id != self.customer_id:
            errors["job"] = "Linked job customer must match request customer."
        if errors:
            raise ValidationError(errors)

    def mark_status(self, status, user=None, notes=""):
        valid = {choice[0] for choice in self.STATUS_CHOICES}
        if status not in valid:
            raise ValidationError({"status": f"Invalid status: {status}"})

        old_status = self.status
        self.status = status
        if status == "acknowledged" and not self.acknowledged_at:
            self.acknowledged_at = timezone.now()
        if status == "completed":
            self.completed_at = timezone.now()
        self.save()

        if self.job_id:
            JobEvent.objects.create(
                company=self.company,
                job=self.job,
                event_type="system",
                message=(
                    f"Work request status changed: {old_status} -> {status}"
                    + (f" ({notes})" if notes else "")
                ),
                created_by=user,
            )

    def __str__(self):
        return f"{self.title} - {self.customer.name} ({self.status})"


class CommunicationTemplate(models.Model):
    CHANNEL_CHOICES = [
        ("email", "Email"),
        ("whatsapp", "WhatsApp"),
    ]

    company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="communication_templates",
        help_text="Optional tenant scope. Null = global fallback template.",
    )
    template_key = models.CharField(max_length=100, help_text="Stable key, e.g. quote_sent_v1")
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="email")
    locale = models.CharField(max_length=20, default="en")
    subject = models.CharField(max_length=200, blank=True)
    body_text = models.TextField(help_text="Use Python format placeholders, e.g. {quote_number}")
    body_html = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "template_key", "channel"]),
            models.Index(fields=["channel", "is_active"]),
        ]
        unique_together = [("company", "template_key", "channel", "locale")]

    def __str__(self):
        company = self.company.name if self.company_id else "GLOBAL"
        return f"{company}:{self.channel}:{self.template_key}:{self.locale}"


class CommunicationDelivery(models.Model):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("sent", "Sent"),
        ("failed", "Failed"),
        ("retrying", "Retrying"),
        ("cancelled", "Cancelled"),
    ]
    CHANNEL_CHOICES = CommunicationTemplate.CHANNEL_CHOICES

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="communication_deliveries")
    template = models.ForeignKey(
        CommunicationTemplate,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="deliveries",
    )
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default="email")
    to_address = models.CharField(max_length=250)
    to_name = models.CharField(max_length=200, blank=True)
    subject = models.CharField(max_length=250, blank=True)
    rendered_body = models.TextField(blank=True)
    context = models.JSONField(default=dict, blank=True)

    related_model = models.CharField(max_length=100, blank=True)
    related_id = models.CharField(max_length=50, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    provider_message_id = models.CharField(max_length=120, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=5)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    requested_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="communication_deliveries_requested",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status", "next_retry_at"]),
            models.Index(fields=["channel", "status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.channel}:{self.to_address} ({self.status})"

    @property
    def can_retry(self):
        return self.status in {"queued", "failed", "retrying"} and self.attempts < self.max_attempts

    def schedule_retry(self, base_minutes=5):
        next_attempt = timezone.now() + timedelta(minutes=max(base_minutes, 1) * max(self.attempts, 1))
        self.status = "retrying"
        self.next_retry_at = next_attempt
        self.save(update_fields=["status", "next_retry_at", "updated_at"])


class JobEvidenceAttachment(models.Model):
    EVIDENCE_TYPE_CHOICES = [
        ("photo", "Photo"),
        ("video", "Video"),
        ("audio", "Audio"),
        ("document", "Document"),
        ("signature", "Signature"),
        ("other", "Other"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="job_evidence")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="evidence")
    job_card_entry = models.ForeignKey(
        JobCardEntry,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="evidence",
    )
    evidence_type = models.CharField(max_length=20, choices=EVIDENCE_TYPE_CHOICES, default="photo")
    file = models.FileField(upload_to="job_evidence/%Y/%m/%d/")
    caption = models.CharField(max_length=300, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    captured_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="job_evidence_captured",
    )
    captured_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "job", "captured_at"]),
            models.Index(fields=["evidence_type", "captured_at"]),
        ]

    def clean(self):
        errors = {}
        if self.job_id and self.company_id and self.job.company_id != self.company_id:
            errors["job"] = "Job company must match evidence company."
        if self.job_card_entry_id:
            if self.company_id and self.job_card_entry.company_id != self.company_id:
                errors["job_card_entry"] = "Entry company must match evidence company."
            if self.job_id and self.job_card_entry.job_id != self.job_id:
                errors["job_card_entry"] = "Entry must belong to selected job."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Evidence {self.id} for Job {self.job_id}"


class MobileSyncBatch(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processed", "Processed"),
        ("partial", "Partially Processed"),
        ("failed", "Failed"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="mobile_sync_batches")
    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="mobile_sync_batches",
    )
    device_id = models.CharField(max_length=120, blank=True)
    app_version = models.CharField(max_length=50, blank=True)
    client_generated_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    summary = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status", "received_at"]),
            models.Index(fields=["device_id", "received_at"]),
        ]

    def __str__(self):
        return f"SyncBatch {self.id} ({self.status})"


class MobileSyncOperation(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processed", "Processed"),
        ("failed", "Failed"),
    ]
    TYPE_CHOICES = [
        ("job_checkin", "Job Check-in"),
        ("job_entry", "Job Entry"),
        ("job_card_line", "Job Card Line"),
        ("job_complete", "Job Complete"),
        ("evidence_upload", "Evidence Upload"),
        ("generic", "Generic"),
    ]

    batch = models.ForeignKey(MobileSyncBatch, on_delete=models.CASCADE, related_name="operations")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="mobile_sync_operations")
    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="mobile_sync_operations",
    )
    client_operation_id = models.CharField(max_length=120, blank=True)
    operation_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default="generic")
    target_job = models.ForeignKey(Job, null=True, blank=True, on_delete=models.SET_NULL, related_name="mobile_sync_operations")
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status", "created_at"]),
            models.Index(fields=["operation_type", "status"]),
            models.Index(fields=["client_operation_id"]),
        ]
        unique_together = [("company", "client_operation_id")]

    def __str__(self):
        return f"SyncOp {self.id}:{self.operation_type} ({self.status})"


class CompanySubscription(models.Model):
    STATUS_CHOICES = [
        ("trialing", "Trialing"),
        ("active", "Active"),
        ("past_due", "Past Due"),
        ("paused", "Paused"),
        ("canceled", "Canceled"),
    ]

    company = models.OneToOneField(Company, on_delete=models.CASCADE, related_name="subscription")
    plan_code = models.CharField(max_length=50, default="starter")
    billing_provider = models.CharField(max_length=50, default="manual", help_text="stripe, paddle, manual, ...")
    external_customer_id = models.CharField(max_length=120, blank=True)
    external_subscription_id = models.CharField(max_length=120, blank=True)
    monthly_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("49.00"))
    currency = models.CharField(max_length=10, default="USD")
    billing_contact_email = models.EmailField(blank=True)
    auto_invoicing_enabled = models.BooleanField(
        default=False,
        help_text="When enabled, subscription transactions are mirrored into tenant finance docs.",
    )
    auto_payment_enabled = models.BooleanField(
        default=False,
        help_text="When enabled, monthly charge attempts are run against saved payment method.",
    )
    payment_method_token = models.CharField(max_length=255, blank=True)
    payment_method_brand = models.CharField(max_length=40, blank=True)
    payment_method_last4 = models.CharField(max_length=4, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="trialing")
    seats = models.PositiveIntegerField(default=1)
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    write_access_grace_until = models.DateTimeField(null=True, blank=True)
    manual_grace_extended_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional superuser extension window. Typically set to 7 days.",
    )
    failed_payment_attempts = models.PositiveIntegerField(default=0)
    last_invoiced_period = models.DateField(null=True, blank=True)
    last_invoice_at = models.DateTimeField(null=True, blank=True)
    last_payment_at = models.DateTimeField(null=True, blank=True)
    last_payment_failure_at = models.DateTimeField(null=True, blank=True)
    last_payment_failure_reason = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "current_period_end"]),
            models.Index(fields=["billing_provider", "external_subscription_id"]),
        ]

    @property
    def can_write(self):
        if self.status in {"active", "trialing"}:
            return True
        if self.status == "past_due":
            grace_until = self.effective_grace_until
            if grace_until:
                return timezone.now() <= grace_until
        return False

    @property
    def effective_grace_until(self):
        grace_candidates = [self.write_access_grace_until, self.manual_grace_extended_until]
        grace_values = [value for value in grace_candidates if value]
        if not grace_values:
            return None
        return max(grace_values)

    def __str__(self):
        return f"{self.company.name} ({self.plan_code}/{self.status})"


class SubscriptionCharge(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("invoiced", "Invoiced"),
        ("payment_processing", "Payment Processing"),
        ("paid", "Paid"),
        ("past_due", "Past Due"),
        ("failed", "Failed"),
        ("canceled", "Canceled"),
    ]

    subscription = models.ForeignKey(
        CompanySubscription,
        on_delete=models.CASCADE,
        related_name="charges",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="subscription_charges",
    )
    platform_company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="platform_subscription_charges",
    )
    billing_period = models.DateField(help_text="Month anchor date (first day of billing month).")
    due_date = models.DateField()
    currency = models.CharField(max_length=10, default="USD")
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    platform_invoice = models.ForeignKey(
        "Invoice",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subscription_charges_platform",
    )
    tenant_supplier_invoice = models.ForeignKey(
        "SupplierInvoice",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="subscription_charges_tenant",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    auto_invoicing_enabled = models.BooleanField(default=False)
    auto_payment_enabled = models.BooleanField(default=False)
    payment_attempts = models.PositiveIntegerField(default=0)
    last_payment_attempt_at = models.DateTimeField(null=True, blank=True)
    last_payment_reference = models.CharField(max_length=120, blank=True)
    last_payment_error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "billing_period"]),
            models.Index(fields=["status", "due_date"]),
            models.Index(fields=["platform_company", "billing_period"]),
        ]
        unique_together = [("subscription", "billing_period")]

    def clean(self):
        errors = {}
        if self.subscription_id and self.company_id and self.subscription.company_id != self.company_id:
            errors["company"] = "Charge company must match subscription company."
        if self.platform_company_id and not self.platform_company.is_platform_owner:
            errors["platform_company"] = "Platform company must be marked as platform owner."
        if self.platform_invoice_id and self.platform_invoice.company_id != self.platform_company_id:
            errors["platform_invoice"] = "Platform invoice company mismatch."
        if self.tenant_supplier_invoice_id and self.tenant_supplier_invoice.company_id != self.company_id:
            errors["tenant_supplier_invoice"] = "Tenant supplier invoice company mismatch."
        if self.amount is None or self.amount < Decimal("0.00"):
            errors["amount"] = "Charge amount cannot be negative."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.subscription_id and not self.company_id:
            self.company_id = self.subscription.company_id
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.company.name} {self.billing_period} ({self.status})"


class TenantAuditEvent(models.Model):
    company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    action = models.CharField(max_length=120)
    resource_type = models.CharField(max_length=120, blank=True)
    resource_id = models.CharField(max_length=80, blank=True)
    method = models.CharField(max_length=10, blank=True)
    path = models.CharField(max_length=255, blank=True)
    ip_address = models.CharField(max_length=64, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    request_id = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["company", "created_at"]),
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["request_id"]),
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self):
        return f"{self.action} ({self.company_id})"


class ApiRequestLog(models.Model):
    company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="api_request_logs",
    )
    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="api_request_logs",
    )
    request_id = models.CharField(max_length=64, unique=True)
    method = models.CharField(max_length=10)
    path = models.CharField(max_length=255)
    query_string = models.CharField(max_length=255, blank=True)
    status_code = models.PositiveIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    response_size = models.PositiveIntegerField(default=0)
    ip_address = models.CharField(max_length=64, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["company", "created_at"]),
            models.Index(fields=["status_code", "created_at"]),
        ]

    def __str__(self):
        return f"{self.method} {self.path} [{self.status_code}]"


class RoadmapItem(models.Model):
    QUARTER_CHOICES = [
        ("", "Unscheduled"),
        ("Q1", "Q1"),
        ("Q2", "Q2"),
        ("Q3", "Q3"),
        ("Q4", "Q4"),
    ]
    STATUS_CHOICES = [
        ("proposed", "Proposed"),
        ("planned", "Planned"),
        ("in_progress", "In Progress"),
        ("released", "Released"),
        ("backlog", "Backlog"),
    ]

    title = models.CharField(max_length=250)
    details = models.TextField(blank=True)
    target_year = models.PositiveIntegerField(null=True, blank=True)
    target_quarter = models.CharField(max_length=2, choices=QUARTER_CHOICES, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="planned")
    is_visible_to_owners = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="roadmap_items_created",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "target_year", "target_quarter"]),
            models.Index(fields=["is_visible_to_owners", "status"]),
        ]

    def __str__(self):
        schedule = f"{self.target_year or 'TBD'} {self.target_quarter or ''}".strip()
        return f"{self.title} ({schedule})"


class EnhancementRequest(models.Model):
    STATUS_CHOICES = [
        ("submitted", "Submitted"),
        ("accepted", "Accepted"),
        ("planned", "Planned"),
        ("rejected", "Rejected"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="enhancement_requests")
    requested_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="enhancement_requests_created",
    )
    title = models.CharField(max_length=250)
    details = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="submitted")
    roadmap_item = models.ForeignKey(
        "RoadmapItem",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="enhancement_requests",
    )
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="enhancement_requests_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.company.name}: {self.title} ({self.status})"


class SupportTicket(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("waiting_support", "Waiting Support"),
        ("waiting_customer", "Waiting Customer"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]
    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="support_tickets")
    reseller_partner = models.ForeignKey(
        "accounts.ResellerPartner",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_tickets",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_tickets_created",
    )
    ticket_ref = models.CharField(max_length=40, unique=True, blank=True)
    subject = models.CharField(max_length=250)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="normal")
    assigned_to = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_tickets_assigned",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["company", "status", "priority", "created_at"]),
            models.Index(fields=["ticket_ref"]),
        ]

    def save(self, *args, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)
        if creating and not self.ticket_ref:
            self.ticket_ref = f"SUP-{self.company_id:04d}-{self.id:06d}"
            super().save(update_fields=["ticket_ref"])

    def __str__(self):
        return f"{self.ticket_ref or self.id} - {self.subject}"


class SupportTicketMessage(models.Model):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="support_ticket_messages")
    author = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_ticket_messages_created",
    )
    message = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["company", "ticket", "created_at"]),
        ]

    def clean(self):
        if self.ticket_id and self.company_id and self.ticket.company_id != self.company_id:
            raise ValidationError({"company": "Message company must match ticket company."})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket.ticket_ref} msg {self.id}"
