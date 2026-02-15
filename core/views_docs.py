from django.utils import timezone
from decimal import Decimal

from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError

from .pdf import generate_quote_pdf, generate_invoice_pdf
from django.contrib.auth import get_user_model
from .tenancy import get_active_company, user_has_company_access
from .communications import queue_delivery, deliver_communication

from .models import Quote, QuoteLineItem, Invoice, InvoiceLineItem, JobCard, JobEvent, Job, JobLineItem, CompanySettings, Customer
from .permissions import IsCompanyActiveOrReadOnly
from .serializers_docs import (
    QuoteSerializer,
    QuoteCreateSerializer,
    QuoteLineItemSerializer,
    InvoiceSerializer,
    InvoiceCreateSerializer,
    InvoiceLineItemSerializer,
)


class TenantScopedMixin:
    def get_company(self):
        company = get_active_company(self.request, required=True, allow_superuser=True)
        if not company:
            raise PermissionDenied("User is not linked to a company.")
        return company
class QuoteViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            Quote.objects.filter(company=company)
            .select_related("job", "job__customer", "customer", "work_request")
            .prefetch_related("line_items")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return QuoteCreateSerializer
        return QuoteSerializer

    def perform_create(self, serializer):
        company = self.get_company()
        job = serializer.validated_data.get("job")
        customer = serializer.validated_data.get("customer")
        work_request = serializer.validated_data.get("work_request")

        if job and job.company_id != company.id:
            raise PermissionDenied("Job does not belong to your company.")
        if customer and customer.company_id != company.id:
            raise PermissionDenied("Customer does not belong to your company.")
        if work_request and work_request.company_id != company.id:
            raise PermissionDenied("Work request does not belong to your company.")

        if work_request and not customer:
            customer = work_request.customer
        if work_request and not job and work_request.job_id:
            job = work_request.job

        if job and customer and job.customer_id != customer.id:
            raise ValidationError("Selected customer does not match the selected job.")
        if work_request and customer and work_request.customer_id != customer.id:
            raise ValidationError("Work request customer does not match selected customer.")
        if not job and not customer:
            raise ValidationError("Provide either a job or a customer to create a quote.")

        if job and not customer:
            customer = job.customer

        settings, _ = CompanySettings.objects.get_or_create(company=company)
        number = settings.generate_quote_number()
        quote = serializer.save(
            company=company,
            number=number,
            version=1,
            created_by=self.request.user,
            customer=customer,
            job=job,
            work_request=work_request,
        )

        if job:
            JobEvent.objects.create(
                company=company,
                job=job,
                event_type="system",
                message=f"Quote created: {quote.number} v{quote.version}",
                created_by=self.request.user,
            )
        if work_request:
            work_request.mark_status("quoted", user=self.request.user, notes=f"Quote {quote.number} created")

    def _as_bool(self, value, default=False):
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    def _resolve_assigned_user(self, quote, request):
        assigned_user = None
        assigned_to = request.data.get("assigned_to")
        if assigned_to:
            User = get_user_model()
            try:
                assigned_user = User.objects.get(id=assigned_to)
            except User.DoesNotExist:
                raise ValidationError("Assigned user not found in your company.")
            if not user_has_company_access(assigned_user, quote.company_id):
                raise ValidationError("Assigned user not found in your company.")
        elif quote.work_request_id and quote.work_request.assigned_to_id:
            assigned_user = quote.work_request.assigned_to
        return assigned_user

    def _resolve_target_job(self, quote, request, assigned_user, pending_lines):
        target_job = None
        target_job_id = request.data.get("target_job")
        add_to_existing_job = self._as_bool(request.data.get("add_to_existing_job"), False)
        create_new_job = self._as_bool(request.data.get("create_new_job"), False)

        if target_job_id:
            target_job = Job.objects.filter(company=quote.company, id=target_job_id).first()
            if not target_job:
                raise ValidationError("Selected target job was not found.")
            if quote.customer_id and target_job.customer_id != quote.customer_id:
                raise ValidationError("Selected target job must belong to the same customer.")
            return target_job, False

        intended_jobs = list(
            pending_lines.exclude(intended_job__isnull=True).values_list("intended_job_id", flat=True).distinct()
        )
        if len(intended_jobs) == 1 and (self._as_bool(request.data.get("use_intended_job"), True) or add_to_existing_job):
            target_job = Job.objects.filter(company=quote.company, id=intended_jobs[0]).first()
            if target_job:
                return target_job, False

        if add_to_existing_job and quote.job_id:
            return quote.job, False

        should_create = create_new_job or not quote.job_id or (quote.job_id and not add_to_existing_job)
        if should_create:
            if not quote.customer_id:
                raise ValidationError("Quote has no customer to create a job from.")
            new_job = Job.objects.create(
                company=quote.company,
                customer=quote.customer,
                title=request.data.get("job_title") or f"Job for {quote.number}",
                description=request.data.get("job_description") or quote.notes,
                status="booked",
                created_by=request.user,
                assigned_to=assigned_user or request.user,
                scheduled_start=timezone.now(),
            )
            return new_job, True

        return quote.job, False

    @action(detail=True, methods=["post"])
    def enable_share(self, request, pk=None):
        quote = self.get_object()
        if not quote.public_enabled:
            quote.public_enabled = True
            quote.public_enabled_at = timezone.now()
            quote.save(update_fields=["public_enabled", "public_enabled_at"])
        share_url = request.build_absolute_uri(f"/api/public/quote/{quote.public_token}/")

        if quote.job_id:
            JobEvent.objects.create(
                company=quote.company,
                job=quote.job,
                event_type="system",
                message=f"Public share link enabled for quote {quote.number}: {share_url}",
                created_by=request.user,
            )
        return Response({"share_url": share_url, "public_enabled": True})

    @action(detail=True, methods=["post"])
    def add_line(self, request, pk=None):
        company = self.get_company()
        quote = self.get_object()

        ser = QuoteLineItemSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        item = QuoteLineItem.objects.create(
            company=company,
            quote=quote,
            **ser.validated_data,
        )
        # New pending lines on an accepted quote represent a new revision cycle.
        if quote.status == "accepted":
            quote.status = "draft"
            quote.save(update_fields=["status"])
        return Response(QuoteLineItemSerializer(item).data, status=201)

    @action(detail=True, methods=["get"], url_path="lines")
    def list_lines(self, request, pk=None):
        quote = self.get_object()
        return Response(QuoteLineItemSerializer(quote.line_items.order_by("created_at", "id"), many=True).data)

    @action(detail=True, methods=["patch"], url_path=r"line/(?P<line_id>[^/.]+)")
    def update_line(self, request, pk=None, line_id=None):
        quote = self.get_object()
        line = quote.line_items.filter(id=line_id).first()
        if not line:
            return Response({"detail": "Quote line not found."}, status=404)
        serializer = QuoteLineItemSerializer(line, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(QuoteLineItemSerializer(updated).data)

    @action(detail=True, methods=["delete"], url_path=r"line/(?P<line_id>[^/.]+)")
    def delete_line(self, request, pk=None, line_id=None):
        quote = self.get_object()
        line = quote.line_items.filter(id=line_id).first()
        if not line:
            return Response({"detail": "Quote line not found."}, status=404)
        if line.status == "accepted":
            return Response({"detail": "Accepted quote lines cannot be deleted."}, status=400)
        line.delete()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        quote = self.get_object()
        if quote.status not in ["draft", "sent", "accepted"]:
            return Response({"detail": "Only draft/sent/accepted quotes can be sent."}, status=400)

        pending_lines = quote.line_items.filter(status="pending")
        if not pending_lines.exists():
            return Response({"detail": "No pending quote lines to send."}, status=400)

        quote.status = "sent"
        quote.issued_at = timezone.now()
        quote.save(update_fields=["status", "issued_at"])

        filename, abs_path = generate_quote_pdf(quote, pending_only=True)
        file_url = request.build_absolute_uri(f"/media/{filename}")
        delivery_payload = None
        if quote.customer and quote.customer.email:
            delivery = queue_delivery(
                company=quote.company,
                channel="email",
                to_address=quote.customer.email,
                to_name=quote.customer.name,
                template_key="quote_sent",
                subject=f"Quote {quote.number}",
                body=(
                    "Quote {quote_number} is ready.\n"
                    "View PDF: {pdf_url}\n"
                    "Quote total: {quote_total}"
                ),
                context={
                    "quote_number": quote.number,
                    "pdf_url": file_url,
                    "quote_total": str(quote.total),
                    "customer_name": quote.customer.name,
                },
                related_model="quote",
                related_id=str(quote.id),
                requested_by=request.user,
            )
            delivery = deliver_communication(delivery)
            delivery_payload = {
                "id": delivery.id,
                "status": delivery.status,
                "channel": delivery.channel,
                "attempts": delivery.attempts,
                "last_error": delivery.last_error,
            }

        if quote.job_id:
            JobEvent.objects.create(
                company=quote.company,
                job=quote.job,
                event_type="system",
                message=f"Quote sent (dev outbox): {quote.number} v{quote.version} -> {file_url}",
                created_by=request.user,
            )
        if quote.work_request_id and quote.work_request.status != "quoted":
            quote.work_request.mark_status("quoted", user=request.user, notes=f"Quote {quote.number} sent")

        return Response({
            "detail": "Quote marked as sent. PDF generated to dev outbox.",
            "quote": QuoteSerializer(quote).data,
            "pdf_filename": filename,
            "pdf_url": file_url,
            "pdf_path": abs_path,
            "delivered_to": (quote.customer.email if quote.customer else None),
            "delivery": delivery_payload,
        })

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        quote = self.get_object()
        if quote.status not in ["sent", "draft", "accepted"]:
            return Response({"detail": "Only sent/draft/accepted quotes can be accepted."}, status=400)

        feature_settings = getattr(quote.company, "feature_settings", None)
        if (
            feature_settings
            and not feature_settings.enable_quote_to_job_workflow
            and not quote.job_id
            and not request.data.get("target_job")
        ):
            return Response(
                {"detail": "Quote-to-job workflow is disabled for this company. Link an existing job first."},
                status=400,
            )

        assigned_user = self._resolve_assigned_user(quote, request)

        line_ids = request.data.get("line_ids") or []
        pending_lines_qs = quote.line_items.filter(status="pending")
        if line_ids:
            pending_lines_qs = pending_lines_qs.filter(id__in=line_ids)
        pending_lines = list(pending_lines_qs.order_by("created_at", "id"))
        if not pending_lines and quote.line_items.exists():
            return Response({"detail": "No pending quote lines available for acceptance."}, status=400)

        target_job, created_job = self._resolve_target_job(quote, request, assigned_user, pending_lines_qs)
        if assigned_user and target_job.assigned_to_id != assigned_user.id:
            target_job.assigned_to = assigned_user
            target_job.save(update_fields=["assigned_to"])

        created_job_lines = []
        for ql in pending_lines:
            jl = JobLineItem.objects.create(
                company=quote.company,
                job=target_job,
                source_quote_line=ql,
                line_type=ql.line_type,
                stock_item=ql.stock_item,
                description=ql.description,
                quantity=ql.quantity,
                unit_price=ql.unit_price,
                unit=ql.unit,
                created_by=request.user,
            )
            created_job_lines.append(jl.id)
            ql.status = "accepted"
            ql.accepted_job = target_job
            ql.accepted_at = timezone.now()
            ql.save(update_fields=["status", "accepted_job", "accepted_at"])

        if not quote.job_id:
            quote.job = target_job
            quote.save(update_fields=["job"])

        quote.accepted_at = timezone.now()
        has_pending = quote.line_items.filter(status="pending").exists()
        quote.status = "draft" if has_pending else "accepted"
        quote.save(update_fields=["status", "accepted_at"])

        card, _ = JobCard.objects.get_or_create(
            company=quote.company,
            job=target_job,
            defaults={
                "assigned_to": target_job.assigned_to,
                "created_by": request.user,
            },
        )
        card_updates = []
        if target_job.assigned_to_id and card.assigned_to_id != target_job.assigned_to_id:
            card.assigned_to = target_job.assigned_to
            card_updates.append("assigned_to")
        if card.status != "sent":
            card.status = "sent"
            card.sent_at = timezone.now()
            card_updates.extend(["status", "sent_at"])
        if card_updates:
            card.save(update_fields=card_updates + ["updated_at"])

        JobEvent.objects.create(
            company=quote.company,
            job=target_job,
            event_type="status",
            message=(
                f"Quote accepted and job created: {quote.number} v{quote.version}"
                if created_job else
                f"Quote accepted into existing job: {quote.number} v{quote.version}"
            ),
            created_by=request.user,
        )
        assignee = card.assigned_to.email if card.assigned_to_id else "unassigned"
        JobEvent.objects.create(
            company=quote.company,
            job=target_job,
            event_type="system",
            message=f"Job card sent to team: {assignee}",
            created_by=request.user,
        )
        if quote.work_request_id:
            wr = quote.work_request
            wr.job = target_job
            wr.team_notes = (
                f"{wr.team_notes}\nQuote accepted: {quote.number}".strip()
                if wr.team_notes else
                f"Quote accepted: {quote.number}"
            )
            wr.mark_status("job_created", user=request.user, notes=f"Linked Job {target_job.id}")
        payload = QuoteSerializer(quote).data
        payload.update(
            {
                "accepted_job_id": target_job.id,
                "accepted_job_number": target_job.job_number,
                "accepted_line_ids": [line.id for line in pending_lines],
                "created_job_line_ids": created_job_lines,
            }
        )
        return Response(payload)

    @action(detail=True, methods=["post"])
    def to_invoice(self, request, pk=None):
        company = self.get_company()
        quote = self.get_object()

        if quote.company_id != company.id:
            raise PermissionDenied("Quote does not belong to your company.")
        if quote.status not in ["accepted", "sent", "draft"]:
            return Response({"detail": "Quote not convertible in current status."}, status=400)
        if not quote.job_id:
            return Response({"detail": "Quote must be linked to a job before converting to invoice."}, status=400)

        settings, _ = CompanySettings.objects.get_or_create(company=company)
        inv_number = settings.generate_invoice_number()
        invoice = Invoice.objects.create(
            company=company,
            job=quote.job,
            quote=quote,
            number=inv_number,
            status="draft",
            currency=quote.currency,
            tax_rate=quote.tax_rate,
            discount_amount=quote.discount_amount,
            notes=quote.notes,
            created_by=request.user,
        )

        include_pending_only = self._as_bool(request.data.get("pending_only"), False)
        items = list(quote.line_items.filter(status="pending" if include_pending_only else "accepted"))
        if not items:
            items = list(quote.line_items.filter(status="pending"))
        if not items:
            items = list(quote.line_items.all())
        InvoiceLineItem.objects.bulk_create([
            InvoiceLineItem(
                company=company,
                invoice=invoice,
                description=i.description,
                quantity=i.quantity,
                unit_price=i.unit_price,
                unit=i.unit,
            )
            for i in items
        ])
        if quote.markup_amount > Decimal("0.00"):
            InvoiceLineItem.objects.create(
                company=company,
                invoice=invoice,
                description=(
                    f"Quote Markup ({quote.markup_value}%)"
                    if quote.markup_type == "percent"
                    else "Quote Markup (Fixed)"
                ),
                quantity=Decimal("1.00"),
                unit_price=quote.markup_amount,
                unit="EA",
            )

        JobEvent.objects.create(
            company=company,
            job=quote.job,
            event_type="system",
            message=f"Invoice created from quote {quote.number}: {invoice.number}",
            created_by=request.user,
        )

        return Response(InvoiceSerializer(invoice).data, status=201)


class InvoiceViewSet(TenantScopedMixin, viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsCompanyActiveOrReadOnly]

    def get_queryset(self):
        company = self.get_company()
        return (
            Invoice.objects.filter(company=company)
            .select_related("job", "job__customer", "quote")
            .prefetch_related("line_items")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return InvoiceCreateSerializer
        return InvoiceSerializer

    def perform_create(self, serializer):
        company = self.get_company()
        job = serializer.validated_data["job"]
        if job.company_id != company.id:
            raise PermissionDenied("Job does not belong to your company.")

        settings, _ = CompanySettings.objects.get_or_create(company=company)
        number = settings.generate_invoice_number()
        invoice = serializer.save(company=company, number=number, created_by=self.request.user)

        JobEvent.objects.create(
            company=company,
            job=job,
            event_type="system",
            message=f"Invoice created: {invoice.number}",
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def add_line(self, request, pk=None):
        company = self.get_company()
        invoice = self.get_object()

        ser = InvoiceLineItemSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        item = InvoiceLineItem.objects.create(
            company=company,
            invoice=invoice,
            **ser.validated_data,
        )
        return Response(InvoiceLineItemSerializer(item).data, status=201)

    @action(detail=False, methods=["post"], url_path="create-ad-hoc")
    def create_ad_hoc(self, request):
        company = self.get_company()
        customer_id = request.data.get("customer")
        if not customer_id:
            return Response({"detail": "customer is required."}, status=400)
        customer = Customer.objects.filter(company=company, id=customer_id).first()
        if not customer:
            return Response({"detail": "Customer not found."}, status=404)

        job = None
        job_id = request.data.get("job")
        if job_id:
            job = Job.objects.filter(company=company, customer=customer, id=job_id).first()
            if not job:
                return Response({"detail": "Selected job was not found for this customer."}, status=400)
        if not job:
            job = Job.objects.create(
                company=company,
                customer=customer,
                title=request.data.get("job_title") or f"Direct Invoice Job - {customer.name}",
                description=request.data.get("job_description") or "Auto-created for ad-hoc customer invoice.",
                status="in_progress",
                created_by=request.user,
            )

        settings, _ = CompanySettings.objects.get_or_create(company=company)
        invoice = Invoice.objects.create(
            company=company,
            job=job,
            number=settings.generate_invoice_number(),
            status="draft",
            currency=request.data.get("currency") or (customer.currency_id or "USD"),
            tax_rate=request.data.get("tax_rate") or Decimal("0.00"),
            discount_amount=request.data.get("discount_amount") or Decimal("0.00"),
            notes=request.data.get("notes") or "",
            created_by=request.user,
        )

        line_items = request.data.get("line_items") or []
        if not line_items:
            description = request.data.get("description")
            if not description:
                return Response({"detail": "Provide at least one invoice line."}, status=400)
            line_items = [
                {
                    "description": description,
                    "quantity": request.data.get("quantity") or "1.00",
                    "unit_price": request.data.get("unit_price") or "0.00",
                    "unit": request.data.get("unit") or "EA",
                }
            ]

        for li in line_items:
            ser = InvoiceLineItemSerializer(data=li)
            ser.is_valid(raise_exception=True)
            InvoiceLineItem.objects.create(
                company=company,
                invoice=invoice,
                **ser.validated_data,
            )

        JobEvent.objects.create(
            company=company,
            job=job,
            event_type="system",
            message=f"Ad-hoc customer invoice created: {invoice.number}",
            created_by=request.user,
        )

        return Response(InvoiceSerializer(invoice).data, status=201)

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status != "draft":
            return Response({"detail": "Only draft invoices can be issued."}, status=400)

        invoice.status = "issued"
        invoice.issued_at = timezone.now()
        invoice.save(update_fields=["status", "issued_at"])

        job = invoice.job
        old = job.status
        job.status = "invoiced"
        job.save(update_fields=["status"])

        filename, abs_path = generate_invoice_pdf(invoice)
        file_url = request.build_absolute_uri(f"/media/{filename}")
        delivery_payload = None
        customer = invoice.job.customer if invoice.job_id else None
        if customer and customer.email:
            delivery = queue_delivery(
                company=invoice.company,
                channel="email",
                to_address=customer.email,
                to_name=customer.name,
                template_key="invoice_issued",
                subject=f"Invoice {invoice.number}",
                body=(
                    "Invoice {invoice_number} has been issued.\n"
                    "View PDF: {pdf_url}\n"
                    "Invoice total: {invoice_total}"
                ),
                context={
                    "invoice_number": invoice.number,
                    "pdf_url": file_url,
                    "invoice_total": str(invoice.total),
                    "customer_name": customer.name,
                },
                related_model="invoice",
                related_id=str(invoice.id),
                requested_by=request.user,
            )
            delivery = deliver_communication(delivery)
            delivery_payload = {
                "id": delivery.id,
                "status": delivery.status,
                "channel": delivery.channel,
                "attempts": delivery.attempts,
                "last_error": delivery.last_error,
            }

        JobEvent.objects.create(
            company=invoice.company,
            job=job,
            event_type="status",
            message=f"Invoice issued (dev outbox): {invoice.number} -> {file_url}",
            old_status=old,
            new_status="invoiced",
            created_by=request.user,
        )

        return Response({
            "detail": "Invoice issued. PDF generated to dev outbox.",
            "invoice": InvoiceSerializer(invoice).data,
            "pdf_filename": filename,
            "pdf_url": file_url,
            "pdf_path": abs_path,
            "delivered_to": invoice.job.customer.email or None,
            "delivery": delivery_payload,
        })

    @action(detail=True, methods=["post"])
    def mark_paid(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status not in ["issued", "draft"]:
            return Response({"detail": "Only issued/draft invoices can be marked paid."}, status=400)

        invoice.status = "paid"
        invoice.paid_at = timezone.now()
        invoice.save(update_fields=["status", "paid_at"])

        job = invoice.job
        old = job.status
        job.status = "paid"
        job.save(update_fields=["status"])

        JobEvent.objects.create(
            company=invoice.company,
            job=job,
            event_type="status",
            message=f"Invoice paid: {invoice.number}",
            old_status=old,
            new_status="paid",
            created_by=request.user,
        )
        return Response(InvoiceSerializer(invoice).data)


    @action(detail=True, methods=["post"])
    def enable_share(self, request, pk=None):
        invoice = self.get_object()
        if not invoice.public_enabled:
            invoice.public_enabled = True
            invoice.public_enabled_at = timezone.now()
            invoice.save(update_fields=["public_enabled", "public_enabled_at"])
        share_url = request.build_absolute_uri(f"/api/public/invoice/{invoice.public_token}/")

        JobEvent.objects.create(
            company=invoice.company,
            job=invoice.job,
            event_type="system",
            message=f"Public share link enabled for invoice {invoice.number}: {share_url}",
            created_by=request.user,
        )
        return Response({"share_url": share_url, "public_enabled": True})

