import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory
from django.test import Client, TestCase
from accounts.models import UserCompanyMembership

from core.models import (
    BankAccount,
    Company,
    CompanyFeatureSettings,
    CompanySettings,
    Currency,
    Customer,
    CustomerWorkRequest,
    GoodReceiving,
    GoodReceivingLineItem,
    Invoice,
    InvoiceLineItem,
    Job,
    JobCard,
    JobCardEntry,
    JobCardLineItem,
    JobCostEntry,
    Payment,
    PurchaseOrder,
    PurchaseOrderLineItem,
    Quote,
    QuoteLineItem,
    QuotePaymentConfig,
    Supplier,
    SupplierInvoice,
    SupplierPayment,
    SupplierPaymentAllocation,
    CompanySubscription,
    SubscriptionCharge,
    UnitOfMeasure,
)
from core.admin import GoodReceivingLineItemFormSet
from core.serializers import CompanyCreateSerializer, CompanySerializer
from core.serializers_payments import ReceiptCaptureCreateSerializer, ReceiptCaptureSerializer
from core.subscriptions import extend_subscription_grace_week, process_subscription_cycle
from stock.models import StockItem
from stock.serializers import StockItemSerializer


User = get_user_model()


class CoreStabilityTests(TestCase):
    def setUp(self):
        self.client = Client()

        self.currency = Currency.objects.create(code="USD", name="US Dollar", symbol="$")

        self.company1 = Company.objects.create(name="ACME Trade", country="US")
        self.company2 = Company.objects.create(name="Other Trade", country="US")

        CompanySettings.objects.create(company=self.company1, default_currency=self.currency)
        CompanySettings.objects.create(company=self.company2, default_currency=self.currency)
        QuotePaymentConfig.objects.create(company=self.company1)
        CompanyFeatureSettings.objects.create(company=self.company1)
        CompanyFeatureSettings.objects.create(company=self.company2)

        self.user1 = User.objects.create_user(email="user1@example.com", password="Passw0rd!", company=self.company1, role="owner")
        self.user2 = User.objects.create_user(email="user2@example.com", password="Passw0rd!", company=self.company2, role="owner")
        self.superuser = User.objects.create_superuser(email="admin@example.com", password="Passw0rd!")

        self.customer1 = Customer.objects.create(company=self.company1, name="Customer One")
        self.customer2 = Customer.objects.create(company=self.company2, name="Customer Two")

        self.job1 = self.company1.jobs.create(customer=self.customer1, title="Job 1")
        self.job2 = self.company2.jobs.create(customer=self.customer2, title="Job 2")

        self.supplier1 = Supplier.objects.create(company=self.company1, name="Supplier A", currency=self.currency)
        self.supplier2 = Supplier.objects.create(company=self.company2, name="Supplier B", currency=self.currency)

        self.uom1 = UnitOfMeasure.objects.create(company=self.company1, code="EA", name="Each")
        self.uom2 = UnitOfMeasure.objects.create(company=self.company2, code="EA", name="Each")

        self.stock_item1 = StockItem.objects.create(
            company=self.company1,
            sku="SKU-1",
            name="Widget",
            unit_of_measure=self.uom1,
            quantity_on_hand=Decimal("10.00"),
        )
        self.stock_item2 = StockItem.objects.create(
            company=self.company2,
            sku="SKU-2",
            name="Other Widget",
            unit_of_measure=self.uom2,
            quantity_on_hand=Decimal("10.00"),
        )

        self.po1 = PurchaseOrder.objects.create(company=self.company1, supplier=self.supplier1, currency=self.currency, created_by=self.user1, job=self.job1)
        self.po2 = PurchaseOrder.objects.create(company=self.company2, supplier=self.supplier2, currency=self.currency, created_by=self.user2, job=self.job2)

        self.po_line1 = PurchaseOrderLineItem.objects.create(
            purchase_order=self.po1,
            stock_item=self.stock_item1,
            quantity=Decimal("5.00"),
            unit_price=Decimal("12.50"),
            unit_of_measure=self.uom1,
        )
        self.po_line2 = PurchaseOrderLineItem.objects.create(
            purchase_order=self.po2,
            stock_item=self.stock_item2,
            quantity=Decimal("5.00"),
            unit_price=Decimal("15.00"),
            unit_of_measure=self.uom2,
        )

    def test_serializers_bind_to_current_models(self):
        serializers = [
            CompanySerializer,
            CompanyCreateSerializer,
            StockItemSerializer,
            ReceiptCaptureSerializer,
            ReceiptCaptureCreateSerializer,
        ]
        for serializer_cls in serializers:
            serializer = serializer_cls()
            fields = serializer.get_fields()
            self.assertTrue(fields)

    def test_payment_models_are_distinct(self):
        self.assertNotEqual(Payment.__name__, SupplierPayment.__name__)
        self.assertNotEqual(Payment._meta.db_table, SupplierPayment._meta.db_table)

    def test_manual_receipt_uses_captured_user_company(self):
        receipt = GoodReceiving(receipt_type="manual", captured_by=self.user1, status="manual")
        receipt.save()
        self.assertEqual(receipt.company_id, self.company1.id)
        self.assertIsNone(receipt.purchase_order_id)

    def test_manual_receipt_without_company_context_is_rejected(self):
        receipt = GoodReceiving(receipt_type="manual", status="manual")
        with self.assertRaises(ValidationError):
            receipt.save()

    def test_receipt_line_rejects_po_mismatch(self):
        receipt = GoodReceiving.objects.create(
            receipt_type="po",
            purchase_order=self.po1,
            captured_by=self.user1,
        )
        line = GoodReceivingLineItem(
            good_receiving=receipt,
            purchase_order_line=self.po_line2,
            quantity_received=Decimal("1.00"),
        )
        with self.assertRaises(ValidationError):
            line.save()

    def test_receipt_line_updates_stock_and_po_status(self):
        receipt = GoodReceiving.objects.create(
            receipt_type="po",
            purchase_order=self.po1,
            captured_by=self.user1,
        )
        GoodReceivingLineItem.objects.create(
            good_receiving=receipt,
            purchase_order_line=self.po_line1,
            quantity_received=Decimal("5.00"),
        )

        self.po1.refresh_from_db()
        self.po_line1.refresh_from_db()
        self.stock_item1.refresh_from_db()

        self.assertEqual(self.po1.status, "received")
        self.assertEqual(self.po_line1.quantity_received, Decimal("5.00"))
        # PO is linked to a job, so stock is received and immediately issued to the job.
        self.assertEqual(self.stock_item1.quantity_on_hand, Decimal("10.00"))
        self.assertEqual(self.stock_item1.last_purchase_po_number, self.po1.po_number)

    def test_ajax_po_lines_requires_auth_and_company_scope(self):
        response = self.client.get(f"/api/company/ajax/po-lines/?po_id={self.po1.id}")
        self.assertIn(response.status_code, [302, 401, 403])

        self.client.force_login(self.user1)
        response = self.client.get(f"/api/company/ajax/po-lines/?po_id={self.po2.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["lines"], [])

        self.client.force_login(self.superuser)
        response = self.client.get(f"/api/company/ajax/po-lines/?po_id={self.po2.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["lines"]), 1)

    def test_ajax_stock_item_requires_auth_and_company_scope(self):
        response = self.client.get(f"/api/company/ajax/stock-item/?stock_item_id={self.stock_item1.id}")
        self.assertIn(response.status_code, [302, 401, 403])

        self.client.force_login(self.user1)
        response = self.client.get(f"/api/company/ajax/stock-item/?stock_item_id={self.stock_item2.id}")
        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.superuser)
        response = self.client.get(f"/api/company/ajax/stock-item/?stock_item_id={self.stock_item2.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["item"]["id"], self.stock_item2.id)

    def test_gr_inline_formset_uses_posted_purchase_order_for_choices(self):
        # Simulate add form POST where parent instance is unsaved but purchase_order is posted.
        data = {
            "purchase_order": str(self.po1.id),
            "receipt_type": "po",
            "line_items-TOTAL_FORMS": "1",
            "line_items-INITIAL_FORMS": "0",
            "line_items-MIN_NUM_FORMS": "0",
            "line_items-MAX_NUM_FORMS": "1000",
            "line_items-0-purchase_order_line": str(self.po_line1.id),
            "line_items-0-quantity_received": "1.00",
            "line_items-0-notes": "",
        }
        formset_cls = inlineformset_factory(
            GoodReceiving,
            GoodReceivingLineItem,
            formset=GoodReceivingLineItemFormSet,
            fields=("purchase_order_line", "quantity_received", "notes"),
            extra=0,
        )
        formset = formset_cls(data=data, instance=GoodReceiving())
        first_form = formset.forms[0]
        qs_ids = set(first_form.fields["purchase_order_line"].queryset.values_list("id", flat=True))
        self.assertIn(self.po_line1.id, qs_ids)

    def test_number_sequences_are_monotonic(self):
        settings = self.company1.settings
        q1 = settings.generate_quote_number()
        q2 = settings.generate_quote_number()
        i1 = settings.generate_invoice_number()
        i2 = settings.generate_invoice_number()

        self.assertTrue(q1.endswith("-000001"))
        self.assertTrue(q2.endswith("-000002"))
        self.assertTrue(i1.endswith("-000001"))
        self.assertTrue(i2.endswith("-000002"))

    def test_quote_accept_auto_creates_job_from_customer(self):
        self.client.force_login(self.user1)
        create_res = self.client.post(
            "/api/quotes/",
            {
                "customer": self.customer1.id,
                "currency": "USD",
                "tax_rate": "0.00",
                "discount_amount": "0.00",
                "notes": "Customer-only quote",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        quote_id = Quote.objects.filter(company=self.company1).latest("id").id

        accept_res = self.client.post(f"/api/quotes/{quote_id}/accept/")
        self.assertEqual(accept_res.status_code, 200)

        quote = Quote.objects.get(pk=quote_id)
        self.assertEqual(quote.status, "accepted")
        self.assertIsNotNone(quote.job_id)
        self.assertEqual(quote.job.customer_id, self.customer1.id)

    def test_quote_accept_blocked_when_quote_to_job_disabled(self):
        fs = self.company1.feature_settings
        fs.enable_quote_to_job_workflow = False
        fs.save(update_fields=["enable_quote_to_job_workflow"])

        self.client.force_login(self.user1)
        create_res = self.client.post(
            "/api/quotes/",
            {
                "customer": self.customer1.id,
                "currency": "USD",
                "tax_rate": "0.00",
                "discount_amount": "0.00",
                "notes": "Workflow disabled case",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        quote_id = Quote.objects.filter(company=self.company1).latest("id").id
        accept_res = self.client.post(f"/api/quotes/{quote_id}/accept/")
        self.assertEqual(accept_res.status_code, 400)
        self.assertIn("disabled", str(accept_res.json()["detail"]).lower())

    def test_company_settings_endpoint_get_and_patch(self):
        self.client.force_login(self.user1)
        get_res = self.client.get("/api/company-settings/")
        self.assertEqual(get_res.status_code, 200)
        payload = get_res.json()
        self.assertIn("id", payload)
        self.assertEqual(payload["quote_number_prefix"], "Q")

        patch_res = self.client.patch(
            f"/api/company-settings/{payload['id']}/",
            data=json.dumps({"quote_number_prefix": "QX"}),
            content_type="application/json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.company1.settings.refresh_from_db()
        self.assertEqual(self.company1.settings.quote_number_prefix, "QX")

    def test_quote_markup_changes_customer_total(self):
        self.client.force_login(self.user1)
        quote_res = self.client.post(
            "/api/quotes/",
            {
                "customer": self.customer1.id,
                "currency": "USD",
                "tax_rate": "10.00",
                "markup_type": "percent",
                "markup_value": "20.00",
                "discount_amount": "5.00",
                "notes": "Markup scenario",
            },
        )
        self.assertEqual(quote_res.status_code, 201)
        quote_id = Quote.objects.filter(company=self.company1).latest("id").id
        line_res = self.client.post(
            f"/api/quotes/{quote_id}/add_line/",
            {"description": "Base service", "quantity": "2.00", "unit_price": "50.00", "unit": "EA"},
        )
        self.assertEqual(line_res.status_code, 201)

        quote_detail = self.client.get(f"/api/quotes/{quote_id}/")
        self.assertEqual(quote_detail.status_code, 200)
        data = quote_detail.json()
        self.assertEqual(Decimal(data["total_cost"]), Decimal("100.00"))
        self.assertEqual(Decimal(data["markup_amount"]), Decimal("20.00"))
        self.assertEqual(Decimal(data["customer_subtotal"]), Decimal("120.00"))
        self.assertEqual(Decimal(data["total"]), Decimal("126.50"))

    def test_customer_visibility_endpoint_includes_workflow_docs(self):
        self.client.force_login(self.user1)
        quote = Quote.objects.create(
            company=self.company1,
            customer=self.customer1,
            job=self.job1,
            number=self.company1.settings.generate_quote_number(),
            status="draft",
            currency="USD",
            created_by=self.user1,
        )
        QuoteLineItem.objects.create(
            company=self.company1,
            quote=quote,
            description="Visibility line",
            quantity=Decimal("1.00"),
            unit_price=Decimal("10.00"),
            unit="EA",
        )
        inv = Invoice.objects.create(
            company=self.company1,
            job=self.job1,
            quote=quote,
            number=self.company1.settings.generate_invoice_number(),
            status="issued",
            currency="USD",
            created_by=self.user1,
        )
        InvoiceLineItem.objects.create(
            company=self.company1,
            invoice=inv,
            description="Visibility invoice line",
            quantity=Decimal("1.00"),
            unit_price=Decimal("10.00"),
            unit="EA",
        )

        res = self.client.get(f"/api/customers/{self.customer1.id}/visibility/")
        self.assertEqual(res.status_code, 200)
        payload = res.json()
        self.assertEqual(payload["customer"]["id"], self.customer1.id)
        self.assertGreaterEqual(len(payload["work_requests"]), 0)
        self.assertGreaterEqual(len(payload["quotes"]), 1)
        self.assertGreaterEqual(len(payload["invoices"]), 1)

    def test_stock_visibility_endpoint_includes_open_pos_and_movements(self):
        self.client.force_login(self.user1)

        # Create a quote line referencing stock for downstream visibility.
        quote = Quote.objects.create(
            company=self.company1,
            customer=self.customer1,
            job=self.job1,
            number=self.company1.settings.generate_quote_number(),
            status="draft",
            currency="USD",
            created_by=self.user1,
        )
        QuoteLineItem.objects.create(
            company=self.company1,
            quote=quote,
            line_type="stock",
            stock_item=self.stock_item1,
            description="Stock usage quote line",
            quantity=Decimal("1.00"),
            unit_price=Decimal("12.50"),
            unit="EA",
        )

        # Generate at least one movement.
        adjust_res = self.client.post(
            f"/api/stock/items/{self.stock_item1.id}/adjust_stock/",
            {"quantity": "1.00", "movement_type": "adjustment", "notes": "Visibility test"},
        )
        self.assertEqual(adjust_res.status_code, 200)

        res = self.client.get(f"/api/stock/items/{self.stock_item1.id}/visibility/")
        self.assertEqual(res.status_code, 200)
        payload = res.json()
        self.assertEqual(payload["stock_item"]["id"], self.stock_item1.id)
        self.assertGreaterEqual(len(payload["open_purchase_order_lines"]), 1)
        self.assertGreaterEqual(len(payload["movements"]), 1)
        self.assertGreaterEqual(len(payload["quote_lines"]), 1)

    def test_receipt_line_creates_and_reverses_job_cost_entry(self):
        receipt = GoodReceiving.objects.create(
            receipt_type="po",
            purchase_order=self.po1,
            captured_by=self.user1,
        )
        line = GoodReceivingLineItem.objects.create(
            good_receiving=receipt,
            purchase_order_line=self.po_line1,
            quantity_received=Decimal("2.00"),
        )

        self.stock_item1.refresh_from_db()
        self.po_line1.refresh_from_db()
        self.assertEqual(self.po_line1.quantity_received, Decimal("2.00"))
        # PO linked to job should issue stock immediately to job, net on-hand unchanged.
        self.assertEqual(self.stock_item1.quantity_on_hand, Decimal("10.00"))

        entry = JobCostEntry.objects.get(company=self.company1, source_ref=f"grli:{line.id}")
        self.assertEqual(entry.job_id, self.job1.id)
        self.assertEqual(entry.source_type, "receipt_stock")
        self.assertEqual(entry.amount, Decimal("25.00"))

        line.delete()
        self.po_line1.refresh_from_db()
        self.assertEqual(self.po_line1.quantity_received, Decimal("0.00"))
        self.assertFalse(JobCostEntry.objects.filter(company=self.company1, source_ref=f"grli:{line.id}").exists())

    def test_supplier_payment_multi_invoice_allocation_and_verify(self):
        bank = BankAccount.objects.create(
            company=self.company1,
            name="Operating",
            bank_name="Demo Bank",
            account_number="111",
            balance=Decimal("1000.00"),
        )
        inv1 = SupplierInvoice.objects.create(
            company=self.company1,
            supplier=self.supplier1,
            invoice_number="S-1",
            total_amount=Decimal("100.00"),
            status="unpaid",
        )
        inv2 = SupplierInvoice.objects.create(
            company=self.company1,
            supplier=self.supplier1,
            invoice_number="S-2",
            total_amount=Decimal("200.00"),
            status="unpaid",
        )
        payment = SupplierPayment.objects.create(
            company=self.company1,
            payment_type="supplier",
            bank_account=bank,
            amount=Decimal("300.00"),
            created_by=self.user1,
        )
        SupplierPaymentAllocation.objects.create(payment=payment, supplier_invoice=inv1, amount=Decimal("100.00"))
        SupplierPaymentAllocation.objects.create(payment=payment, supplier_invoice=inv2, amount=Decimal("200.00"))

        payment.verify(user=self.user1)

        bank.refresh_from_db()
        inv1.refresh_from_db()
        inv2.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(bank.balance, Decimal("700.00"))
        self.assertEqual(inv1.status, "paid")
        self.assertEqual(inv2.status, "paid")
        self.assertTrue(payment.verified)

    def test_customer_payment_allocates_multiple_invoices_for_single_customer(self):
        bank = BankAccount.objects.create(
            company=self.company1,
            name="Receipts",
            balance=Decimal("500.00"),
        )
        inv1 = Invoice.objects.create(
            company=self.company1,
            job=self.job1,
            number=self.company1.settings.generate_invoice_number(),
            status="issued",
            currency="USD",
            created_by=self.user1,
        )
        inv2 = Invoice.objects.create(
            company=self.company1,
            job=self.job1,
            number=self.company1.settings.generate_invoice_number(),
            status="issued",
            currency="USD",
            created_by=self.user1,
        )
        InvoiceLineItem.objects.create(company=self.company1, invoice=inv1, description="I1", quantity=1, unit_price=Decimal("120.00"))
        InvoiceLineItem.objects.create(company=self.company1, invoice=inv2, description="I2", quantity=1, unit_price=Decimal("80.00"))

        payment = SupplierPayment.objects.create(
            company=self.company1,
            payment_type="customer",
            customer=self.customer1,
            bank_account=bank,
            amount=Decimal("200.00"),
            created_by=self.user1,
        )
        SupplierPaymentAllocation.objects.create(payment=payment, customer_invoice=inv1, amount=Decimal("120.00"))
        SupplierPaymentAllocation.objects.create(payment=payment, customer_invoice=inv2, amount=Decimal("80.00"))

        payment.verify(user=self.user1)
        bank.refresh_from_db()
        inv1.refresh_from_db()
        inv2.refresh_from_db()

        self.assertEqual(bank.balance, Decimal("700.00"))
        self.assertEqual(inv1.status, "paid")
        self.assertEqual(inv2.status, "paid")

    def test_customer_payment_rejects_allocation_for_other_customer(self):
        other_customer = Customer.objects.create(company=self.company1, name="Other Customer")
        other_job = Job.objects.create(company=self.company1, customer=other_customer, title="Other Job")
        other_inv = Invoice.objects.create(
            company=self.company1,
            job=other_job,
            number=self.company1.settings.generate_invoice_number(),
            status="issued",
            currency="USD",
            created_by=self.user1,
        )
        InvoiceLineItem.objects.create(company=self.company1, invoice=other_inv, description="Other", quantity=1, unit_price=Decimal("50.00"))

        payment = SupplierPayment.objects.create(
            company=self.company1,
            payment_type="customer",
            customer=self.customer1,
            amount=Decimal("50.00"),
            created_by=self.user1,
        )

        with self.assertRaises(ValidationError):
            SupplierPaymentAllocation.objects.create(payment=payment, customer_invoice=other_inv, amount=Decimal("50.00"))

    def test_v2_payment_verify_endpoint(self):
        bank = BankAccount.objects.create(company=self.company1, name="Ops", balance=Decimal("1000.00"))
        inv = SupplierInvoice.objects.create(
            company=self.company1,
            supplier=self.supplier1,
            invoice_number="S-API",
            total_amount=Decimal("75.00"),
            status="unpaid",
        )

        self.client.force_login(self.user1)
        create_res = self.client.post(
            "/api/payments/",
            {
                "payment_type": "supplier",
                "bank_account": bank.id,
                "amount": "75.00",
                "allocations": [{"supplier_invoice": inv.id, "amount": "75.00"}],
            },
            content_type="application/json",
        )
        self.assertEqual(create_res.status_code, 201)
        payment_id = create_res.json()["id"]

        verify_res = self.client.post(f"/api/payments/{payment_id}/verify/")
        self.assertEqual(verify_res.status_code, 200)
        bank.refresh_from_db()
        self.assertEqual(bank.balance, Decimal("925.00"))

    def test_ops_payment_summary_endpoint(self):
        payment = SupplierPayment.objects.create(
            company=self.company1,
            payment_type="supplier",
            amount=Decimal("10.00"),
            created_by=self.user1,
        )
        self.client.force_login(self.user1)
        res = self.client.get(f"/api/ops/payments/{payment.id}/summary/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["payment_id"], payment.id)
        self.assertEqual(Decimal(data["unallocated_amount"]), Decimal("10.00"))

    def test_quote_line_stock_type_persists_and_description_autofills(self):
        self.client.force_login(self.user1)
        create_quote = self.client.post(
            "/api/quotes/",
            {
                "job": self.job1.id,
                "currency": "USD",
                "tax_rate": "0.00",
                "discount_amount": "0.00",
            },
        )
        self.assertEqual(create_quote.status_code, 201)
        quote_id = Quote.objects.filter(company=self.company1).latest("id").id

        add_line = self.client.post(
            f"/api/quotes/{quote_id}/add_line/",
            {
                "line_type": "stock",
                "stock_item": self.stock_item1.id,
                "quantity": "2.00",
                "unit_price": "12.00",
                "unit": "EA",
            },
        )
        self.assertEqual(add_line.status_code, 201)
        payload = add_line.json()
        self.assertEqual(payload["line_type"], "stock")
        self.assertEqual(payload["stock_item"], self.stock_item1.id)
        self.assertTrue(payload["description"])

    def test_v2_procurement_endpoints_create_po_and_receipt(self):
        self.client.force_login(self.user1)
        po_res = self.client.post(
            "/api/purchase-orders/",
            {
                "supplier": self.supplier1.id,
                "status": "draft",
                "currency": "USD",
                "tax_rate": "0.00",
                "discount_amount": "0.00",
            },
        )
        self.assertEqual(po_res.status_code, 201)
        po_id = po_res.json()["id"]

        line_res = self.client.post(
            f"/api/purchase-orders/{po_id}/add_line/",
            {
                "line_type": "stock",
                "stock_item": self.stock_item1.id,
                "quantity": "2.00",
                "unit_price": "5.00",
            },
        )
        self.assertEqual(line_res.status_code, 201)
        po_line_id = line_res.json()["id"]

        gr_res = self.client.post(
            "/api/good-receivings/",
            {
                "receipt_type": "po",
                "purchase_order": po_id,
                "status": "completed",
            },
        )
        self.assertEqual(gr_res.status_code, 201)
        gr_id = gr_res.json()["id"]

        self.stock_item1.refresh_from_db()
        before_qty = self.stock_item1.quantity_on_hand

        gr_line_res = self.client.post(
            f"/api/good-receivings/{gr_id}/add_line/",
            {
                "purchase_order_line": po_line_id,
                "quantity_received": "2.00",
                "notes": "Received in full",
            },
        )
        self.assertEqual(gr_line_res.status_code, 201)

        self.stock_item1.refresh_from_db()
        self.assertEqual(self.stock_item1.quantity_on_hand, before_qty + Decimal("2.00"))

    def test_ui_pages_access_and_login_redirect(self):
        login_page = self.client.get("/app/login/")
        self.assertEqual(login_page.status_code, 200)
        reg_user_page = self.client.get("/app/register-user/")
        self.assertEqual(reg_user_page.status_code, 200)
        reg_company_page = self.client.get("/app/register-company/")
        self.assertEqual(reg_company_page.status_code, 200)

        app_page_anon = self.client.get("/app/")
        self.assertIn(app_page_anon.status_code, [302, 301])

        self.client.force_login(self.user1)
        app_page_auth = self.client.get("/app/")
        self.assertEqual(app_page_auth.status_code, 200)
        self.assertContains(app_page_auth, "Workflow UI")
        reg_user_auth = self.client.get("/app/register-user/")
        self.assertIn(reg_user_auth.status_code, [302, 301])
        reg_company_auth = self.client.get("/app/register-company/")
        self.assertIn(reg_company_auth.status_code, [302, 301])

    def test_work_request_quote_acceptance_creates_job_and_links_request(self):
        self.client.force_login(self.user1)
        create_wr = self.client.post(
            "/api/work-requests/",
            {
                "customer": self.customer1.id,
                "title": "Kitchen faucet replacement",
                "description": "Leak under sink and tap replacement needed.",
                "location": "12 Test Street",
                "preferred_contact": "phone",
            },
        )
        self.assertEqual(create_wr.status_code, 201)
        wr_id = create_wr.json()["id"]

        quote_payload = {
            "currency": "USD",
            "tax_rate": "0.00",
            "discount_amount": "0.00",
            "line_items": [
                {"description": "Labor", "quantity": "2.00", "unit_price": "85.00", "unit": "HR"},
            ],
        }
        create_quote = self.client.post(
            f"/api/work-requests/{wr_id}/create_quote/",
            data=json.dumps(quote_payload),
            content_type="application/json",
        )
        self.assertEqual(create_quote.status_code, 201)
        quote_id = create_quote.json()["quote"]["id"]

        accept_quote = self.client.post(f"/api/quotes/{quote_id}/accept/")
        self.assertEqual(accept_quote.status_code, 200)

        wr = CustomerWorkRequest.objects.get(pk=wr_id)
        quote = Quote.objects.get(pk=quote_id)
        self.assertEqual(wr.status, "job_created")
        self.assertIsNotNone(wr.job_id)
        self.assertEqual(quote.work_request_id, wr.id)
        self.assertEqual(quote.job_id, wr.job_id)
        card = JobCard.objects.get(job_id=wr.job_id)
        self.assertEqual(card.status, "sent")

    def test_mobile_checkin_sets_job_in_progress(self):
        self.client.force_login(self.user1)
        res = self.client.post(
            f"/api/jobs/{self.job1.id}/mobile-checkin/",
            {"message": "Arrived on site"},
        )
        self.assertEqual(res.status_code, 200)
        self.job1.refresh_from_db()
        self.assertEqual(self.job1.status, "in_progress")
        entry = JobCardEntry.objects.filter(job=self.job1, entry_type="arrival").latest("id")
        self.assertIn("Arrived", entry.message)

    def test_mobile_complete_generates_invoice_from_quote_and_additional_charge(self):
        self.client.force_login(self.user1)

        create_quote = self.client.post(
            "/api/quotes/",
            {
                "job": self.job1.id,
                "currency": "USD",
                "tax_rate": "0.00",
                "discount_amount": "0.00",
                "notes": "Base quote",
            },
        )
        self.assertEqual(create_quote.status_code, 201)
        quote_id = Quote.objects.filter(company=self.company1, job=self.job1).latest("id").id
        add_line = self.client.post(
            f"/api/quotes/{quote_id}/add_line/",
            {"description": "Base labor", "quantity": "1.00", "unit_price": "100.00", "unit": "EA"},
        )
        self.assertEqual(add_line.status_code, 201)

        add_charge = self.client.post(
            f"/api/jobs/{self.job1.id}/job-card-entry/",
            {
                "entry_type": "additional_charge",
                "message": "Extra valve and fittings",
                "additional_description": "Extra valve and fittings",
                "additional_amount": "45.00",
            },
        )
        self.assertEqual(add_charge.status_code, 201)
        charge_entry_id = add_charge.json()["id"]

        complete_payload = {
            "completion_note": "Work completed and tested.",
            "create_invoice": True,
            "issue_invoice": True,
            "include_quote_lines": True,
            "include_additional_charges": True,
        }
        complete_res = self.client.post(
            f"/api/jobs/{self.job1.id}/mobile-complete/",
            data=json.dumps(complete_payload),
            content_type="application/json",
        )
        self.assertEqual(complete_res.status_code, 200)
        self.assertIsNotNone(complete_res.json()["invoice"])

        self.job1.refresh_from_db()
        self.assertEqual(self.job1.status, "invoiced")

        invoice_id = complete_res.json()["invoice"]["id"]
        invoice = Invoice.objects.get(pk=invoice_id)
        self.assertEqual(invoice.status, "issued")
        self.assertGreaterEqual(invoice.line_items.count(), 2)

        charge_entry = JobCardEntry.objects.get(pk=charge_entry_id)
        self.assertIsNotNone(charge_entry.invoiced_line_item_id)

    def test_job_card_material_line_accrues_cost_and_cost_plus_invoice(self):
        self.client.force_login(self.user1)

        line_res = self.client.post(
            f"/api/jobs/{self.job1.id}/job-card-line/",
            {
                "line_type": "material",
                "stock_item": self.stock_item1.id,
                "description": "Copper pipe and fittings",
                "quantity": "2.00",
                "unit": "EA",
                "unit_cost": "10.00",
                "markup_percent": "20.00",
                "billable": True,
            },
        )
        self.assertEqual(line_res.status_code, 201)
        line_id = line_res.json()["id"]

        line = JobCardLineItem.objects.get(pk=line_id)
        cost_entry = JobCostEntry.objects.get(source_ref=f"jcli:{line_id}", company=self.company1)
        self.assertEqual(cost_entry.amount, Decimal("20.00"))
        self.assertEqual(line.total_cost, Decimal("20.00"))

        complete_payload = {
            "completion_note": "Finished materials fit-off.",
            "create_invoice": True,
            "issue_invoice": False,
            "include_quote_lines": False,
            "include_job_card_lines": True,
            "include_additional_charges": False,
            "pricing_mode": "cost_plus",
            "discount_amount": "5.00",
            "tax_rate": "0.00",
        }
        complete_res = self.client.post(
            f"/api/jobs/{self.job1.id}/mobile-complete/",
            data=json.dumps(complete_payload),
            content_type="application/json",
        )
        self.assertEqual(complete_res.status_code, 200)

        invoice_id = complete_res.json()["invoice"]["id"]
        invoice = Invoice.objects.get(pk=invoice_id)
        self.assertEqual(invoice.status, "draft")
        self.assertEqual(invoice.discount_amount, Decimal("5.00"))
        self.assertEqual(invoice.line_items.count(), 1)

        inv_line = invoice.line_items.first()
        self.assertEqual(inv_line.quantity, Decimal("2.00"))
        self.assertEqual(inv_line.unit_price, Decimal("12.00"))
        self.assertEqual(invoice.subtotal, Decimal("24.00"))
        self.assertEqual(invoice.total, Decimal("19.00"))

        line.refresh_from_db()
        self.assertIsNotNone(line.invoiced_line_item_id)

    def test_public_work_request_create_and_status_tracking(self):
        payload = {
            "company_id": self.company1.id,
            "customer_name": "Portal Customer",
            "customer_email": "portal@example.com",
            "title": "Blocked drain",
            "description": "Drain is blocked and backing up.",
            "location": "99 Demo Lane",
            "preferred_contact": "email",
        }
        create_res = self.client.post(
            "/api/public/work-requests/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(create_res.status_code, 201)
        token = create_res.json()["public_token"]

        status_res = self.client.get(f"/api/public/work-requests/{token}/status/")
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.json()["status"], "new")
        self.assertEqual(status_res.json()["title"], "Blocked drain")

    def test_company_switch_enforces_membership_scope(self):
        UserCompanyMembership.objects.get_or_create(
            user=self.user1,
            company=self.company2,
            defaults={"role": "admin", "is_active": True, "is_default": False},
        )
        self.client.force_login(self.user1)

        switch_res = self.client.post(
            "/api/company/switch/",
            data=json.dumps({"company_id": self.company2.id}),
            content_type="application/json",
        )
        self.assertEqual(switch_res.status_code, 200)
        me_res = self.client.get("/api/company/me/")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["active_company_id"], self.company2.id)

        customers_res = self.client.get("/api/customers/")
        self.assertEqual(customers_res.status_code, 200)
        customer_ids = {row["id"] for row in customers_res.json().get("results", [])}
        self.assertIn(self.customer2.id, customer_ids)
        self.assertNotIn(self.customer1.id, customer_ids)

    def test_company_switch_ignores_stale_header_company(self):
        UserCompanyMembership.objects.get_or_create(
            user=self.user1,
            company=self.company2,
            defaults={"role": "admin", "is_active": True, "is_default": False},
        )
        self.client.force_login(self.user1)

        switch_res = self.client.post(
            "/api/company/switch/",
            data=json.dumps({"company_id": self.company2.id}),
            content_type="application/json",
            HTTP_X_COMPANY_ID=str(self.company1.id),
        )
        self.assertEqual(switch_res.status_code, 200)
        self.assertEqual(switch_res.json()["company"]["id"], self.company2.id)

        me_res = self.client.get("/api/company/me/")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["active_company_id"], self.company2.id)

    def test_owner_can_approve_pending_company_access_request(self):
        request_user = User.objects.create_user(
            email="pending-user@example.com",
            password="Passw0rd!",
            full_name="Pending User",
            role="staff",
            is_active=False,
        )
        membership = UserCompanyMembership.objects.create(
            user=request_user,
            company=self.company1,
            role="staff",
            is_active=False,
            is_default=True,
        )

        self.client.force_login(self.user1)
        approve_res = self.client.post(f"/api/accounts/access-requests/{membership.id}/approve/")
        self.assertEqual(approve_res.status_code, 200)

        membership.refresh_from_db()
        request_user.refresh_from_db()
        self.assertTrue(membership.is_active)
        self.assertTrue(request_user.is_active)
        self.assertEqual(request_user.company_id, self.company1.id)

    def test_communications_delivery_endpoint_and_retry(self):
        self.client.force_login(self.user1)
        create_res = self.client.post(
            "/api/communication-deliveries/",
            data=json.dumps(
                {
                    "channel": "whatsapp",
                    "to_address": "+15555550100",
                    "template_key": "job_card_sent",
                    "context": {"job_number": "JOB-TEST", "job_title": "Sync Job"},
                    "dispatch_now": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(create_res.status_code, 201)
        payload = create_res.json()
        self.assertEqual(payload["status"], "sent")

        retry_res = self.client.post(f"/api/communication-deliveries/{payload['id']}/retry/")
        self.assertEqual(retry_res.status_code, 400)

    def test_mobile_sync_batch_processes_job_entry_and_logs_audit(self):
        self.client.force_login(self.user1)
        batch_res = self.client.post(
            "/api/mobile-sync/",
            data=json.dumps(
                {
                    "device_id": "device-1",
                    "app_version": "1.0.0",
                    "process_now": True,
                    "operations": [
                        {
                            "client_operation_id": "op-1",
                            "operation_type": "job_entry",
                            "payload": {
                                "job_id": self.job1.id,
                                "entry_type": "progress",
                                "message": "Offline progress update",
                            },
                        }
                    ],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(batch_res.status_code, 201)
        self.assertEqual(batch_res.json()["status"], "processed")
        self.assertTrue(
            JobCardEntry.objects.filter(job=self.job1, message="Offline progress update").exists()
        )

        audit_res = self.client.get("/api/audit-events/")
        self.assertEqual(audit_res.status_code, 200)
        self.assertGreaterEqual(audit_res.json()["count"], 1)


class SubscriptionBillingTests(TestCase):
    def setUp(self):
        self.currency = Currency.objects.create(code="USD", name="US Dollar", symbol="$")
        self.company = Company.objects.create(name="Billing Test Co", country="US")
        CompanySettings.objects.create(company=self.company, default_currency=self.currency)
        QuotePaymentConfig.objects.create(company=self.company)
        CompanyFeatureSettings.objects.create(company=self.company)
        self.owner = User.objects.create_user(
            email="billing-owner@example.com",
            password="Passw0rd!",
            company=self.company,
            role="owner",
            is_active=True,
        )
        UserCompanyMembership.objects.create(
            user=self.owner,
            company=self.company,
            role="owner",
            is_active=True,
            is_default=True,
        )

    def test_month_end_cycle_creates_charge_and_locks_when_unpaid_manual(self):
        subscription = CompanySubscription.objects.create(
            company=self.company,
            plan_code="starter",
            status="active",
            monthly_fee=Decimal("49.00"),
            currency="USD",
            billing_contact_email=self.owner.email,
            auto_invoicing_enabled=False,
            auto_payment_enabled=False,
        )
        result = process_subscription_cycle(run_date=date(2026, 2, 28), requested_by=self.owner)
        self.assertGreaterEqual(result["charges_created"], 1)

        charge = SubscriptionCharge.objects.get(subscription=subscription, billing_period=date(2026, 2, 1))
        self.assertIsNotNone(charge.platform_invoice_id)
        subscription.refresh_from_db()
        self.company.refresh_from_db()
        self.assertEqual(subscription.status, "past_due")
        self.assertTrue(self.company.is_locked)

    def test_month_end_cycle_auto_payment_success_marks_paid(self):
        subscription = CompanySubscription.objects.create(
            company=self.company,
            plan_code="growth",
            status="active",
            monthly_fee=Decimal("99.00"),
            currency="USD",
            billing_contact_email=self.owner.email,
            auto_invoicing_enabled=True,
            auto_payment_enabled=True,
            payment_method_token="tok_success_billing_test",
            payment_method_brand="Visa",
            payment_method_last4="4242",
        )
        process_subscription_cycle(run_date=date(2026, 2, 28), requested_by=self.owner)

        charge = SubscriptionCharge.objects.get(subscription=subscription, billing_period=date(2026, 2, 1))
        self.assertEqual(charge.status, "paid")
        self.assertIsNotNone(charge.tenant_supplier_invoice_id)
        charge.tenant_supplier_invoice.refresh_from_db()
        self.assertEqual(charge.tenant_supplier_invoice.status, "paid")
        charge.platform_invoice.refresh_from_db()
        self.assertEqual(charge.platform_invoice.status, "paid")
        subscription.refresh_from_db()
        self.company.refresh_from_db()
        self.assertEqual(subscription.status, "active")
        self.assertFalse(self.company.is_locked)

    def test_extend_subscription_grace_week_unlocks_past_due_company(self):
        subscription = CompanySubscription.objects.create(
            company=self.company,
            plan_code="starter",
            status="past_due",
            monthly_fee=Decimal("49.00"),
            currency="USD",
            billing_contact_email=self.owner.email,
            auto_invoicing_enabled=False,
            auto_payment_enabled=False,
        )
        self.company.is_locked = True
        self.company.subscription_status = "past_due"
        self.company.lock_reason = "Subscription payment outstanding."
        self.company.save(update_fields=["is_locked", "subscription_status", "lock_reason"])

        extend_subscription_grace_week(subscription)
        subscription.refresh_from_db()
        self.company.refresh_from_db()
        self.assertIsNotNone(subscription.manual_grace_extended_until)
        self.assertTrue(subscription.can_write)
        self.assertFalse(self.company.is_locked)
