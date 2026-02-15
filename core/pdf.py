from decimal import Decimal
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from django.conf import settings
from django.utils import timezone


def _money(x) -> str:
    if x is None:
        return "0.00"
    if isinstance(x, Decimal):
        return f"{x:.2f}"
    return f"{Decimal(str(x)):.2f}"


def _safe_filename(s: str) -> str:
    return "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in s)


def generate_quote_pdf(quote, pending_only=False) -> tuple[str, str]:
    """
    Returns: (filename, absolute_path)
    """
    out_dir = Path(settings.MEDIA_ROOT)
    out_dir.mkdir(parents=True, exist_ok=True)

    filename = f"quote_{_safe_filename(quote.number)}_v{quote.version}.pdf"
    path = out_dir / filename

    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4

    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"QUOTE {quote.number} (v{quote.version})")

    y -= 30
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Date: {timezone.localtime(timezone.now()).strftime('%Y-%m-%d %H:%M')}")
    y -= 14
    c.drawString(50, y, f"Company: {quote.company.name}")
    y -= 14
    job_title = quote.job.title if getattr(quote, "job", None) else "-"
    customer_name = "-"
    customer_email = "-"
    if getattr(quote, "job", None) and getattr(quote.job, "customer", None):
        customer_name = quote.job.customer.name
        customer_email = quote.job.customer.email or "-"
    elif getattr(quote, "customer", None):
        customer_name = quote.customer.name
        customer_email = quote.customer.email or "-"

    c.drawString(50, y, f"Job: {job_title}")
    y -= 14
    c.drawString(50, y, f"Customer: {customer_name}")
    y -= 14
    c.drawString(50, y, f"Customer Email: {customer_email}")

    y -= 25
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Line Items")
    y -= 16

    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Description")
    c.drawString(330, y, "Qty")
    c.drawString(380, y, "Unit")
    c.drawString(430, y, "Unit Price")
    c.drawString(520, y, "Total")
    y -= 10
    c.line(50, y, 560, y)
    y -= 16

    lines = quote.line_items.filter(status="pending") if pending_only else quote.line_items.all()
    lines = list(lines.order_by("created_at", "id"))

    subtotal = Decimal("0.00")
    for li in lines:
        subtotal += li.total
        if y < 120:
            c.showPage()
            y = h - 60
        c.drawString(50, y, li.description[:45])
        c.drawRightString(365, y, _money(li.quantity))
        c.drawString(380, y, (li.unit or "")[:8])
        c.drawRightString(500, y, _money(li.unit_price))
        c.drawRightString(560, y, _money(li.total))
        y -= 14

    y -= 10
    c.line(350, y, 560, y)
    y -= 16

    c.drawRightString(500, y, "Cost Total:")
    c.drawRightString(560, y, _money(subtotal))
    y -= 14
    markup_amount = Decimal("0.00")
    if quote.markup_type == "percent":
        markup_amount = subtotal * ((quote.markup_value or Decimal("0.00")) / Decimal("100.00"))
    elif quote.markup_type == "value":
        markup_amount = quote.markup_value or Decimal("0.00")
    customer_subtotal = subtotal + markup_amount
    c.drawRightString(500, y, "Markup:")
    c.drawRightString(560, y, _money(markup_amount))
    y -= 14
    c.drawRightString(500, y, "Customer Subtotal:")
    c.drawRightString(560, y, _money(customer_subtotal))
    y -= 14
    c.drawRightString(500, y, "Discount:")
    c.drawRightString(560, y, _money(quote.discount_amount))
    y -= 14
    c.drawRightString(500, y, f"Tax ({_money(quote.tax_rate)}%):")
    tax_amount = (customer_subtotal - (quote.discount_amount or Decimal("0.00"))) * (
        (quote.tax_rate or Decimal("0.00")) / Decimal("100.00")
    )
    c.drawRightString(560, y, _money(tax_amount))
    y -= 14
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(500, y, "Quote Total:")
    final_total = (customer_subtotal - (quote.discount_amount or Decimal("0.00"))) + tax_amount
    c.drawRightString(560, y, _money(final_total))

    y -= 30
    c.setFont("Helvetica", 10)
    if quote.notes:
        c.drawString(50, y, "Notes:")
        y -= 14
        for line in quote.notes.splitlines()[:6]:
            c.drawString(60, y, line[:90])
            y -= 12

    c.showPage()
    c.save()

    return filename, str(path)


def generate_invoice_pdf(invoice) -> tuple[str, str]:
    out_dir = Path(settings.MEDIA_ROOT)
    out_dir.mkdir(parents=True, exist_ok=True)

    filename = f"invoice_{_safe_filename(invoice.number)}.pdf"
    path = out_dir / filename

    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4

    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"INVOICE {invoice.number}")

    y -= 30
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Date: {timezone.localtime(timezone.now()).strftime('%Y-%m-%d %H:%M')}")
    y -= 14
    c.drawString(50, y, f"Company: {invoice.company.name}")
    y -= 14
    c.drawString(50, y, f"Job: {invoice.job.title}")
    y -= 14
    c.drawString(50, y, f"Customer: {invoice.job.customer.name}")
    y -= 14
    c.drawString(50, y, f"Customer Email: {invoice.job.customer.email or '-'}")

    y -= 25
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Line Items")
    y -= 16

    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Description")
    c.drawString(330, y, "Qty")
    c.drawString(380, y, "Unit")
    c.drawString(430, y, "Unit Price")
    c.drawString(520, y, "Total")
    y -= 10
    c.line(50, y, 560, y)
    y -= 16

    for li in invoice.line_items.all():
        if y < 120:
            c.showPage()
            y = h - 60
        c.drawString(50, y, li.description[:45])
        c.drawRightString(365, y, _money(li.quantity))
        c.drawString(380, y, (li.unit or "")[:8])
        c.drawRightString(500, y, _money(li.unit_price))
        c.drawRightString(560, y, _money(li.total))
        y -= 14

    y -= 10
    c.line(350, y, 560, y)
    y -= 16

    c.drawRightString(500, y, "Subtotal:")
    c.drawRightString(560, y, _money(invoice.subtotal))
    y -= 14
    c.drawRightString(500, y, "Discount:")
    c.drawRightString(560, y, _money(invoice.discount_amount))
    y -= 14
    c.drawRightString(500, y, f"Tax ({_money(invoice.tax_rate)}%):")
    c.drawRightString(560, y, _money(invoice.tax_amount))
    y -= 14
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(500, y, "Total:")
    c.drawRightString(560, y, _money(invoice.total))

    y -= 30
    c.setFont("Helvetica", 10)
    if invoice.notes:
        c.drawString(50, y, "Notes:")
        y -= 14
        for line in invoice.notes.splitlines()[:6]:
            c.drawString(60, y, line[:90])
            y -= 12

    c.showPage()
    c.save()

    return filename, str(path)


def generate_purchase_order_pdf(po) -> tuple[str, str]:
    out_dir = Path(settings.MEDIA_ROOT)
    out_dir.mkdir(parents=True, exist_ok=True)

    filename = f"purchase_order_{_safe_filename(po.po_number)}.pdf"
    path = out_dir / filename

    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4

    y = h - 60
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, f"PURCHASE ORDER {po.po_number}")

    y -= 30
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Date: {timezone.localtime(timezone.now()).strftime('%Y-%m-%d %H:%M')}")
    y -= 14
    c.drawString(50, y, f"Company: {po.company.name}")
    y -= 14
    c.drawString(50, y, f"Supplier: {po.supplier.name}")
    y -= 14
    c.drawString(50, y, f"Supplier Email: {po.supplier.email or '-'}")
    y -= 14
    c.drawString(50, y, f"Status: {po.status}")

    y -= 25
    c.setFont("Helvetica-Bold", 11)
    c.drawString(50, y, "Line Items")
    y -= 16

    c.setFont("Helvetica", 10)
    c.drawString(50, y, "Description")
    c.drawString(320, y, "Qty")
    c.drawString(370, y, "Unit")
    c.drawString(420, y, "Unit Price")
    c.drawString(520, y, "Total")
    y -= 10
    c.line(50, y, 560, y)
    y -= 16

    for li in po.line_items.all().order_by("created_at", "id"):
        if y < 120:
            c.showPage()
            y = h - 60
        c.drawString(50, y, (li.description or "")[:45])
        c.drawRightString(355, y, _money(li.quantity))
        c.drawString(370, y, (getattr(li.unit_of_measure, "code", "") or "")[:8])
        c.drawRightString(500, y, _money(li.unit_price))
        c.drawRightString(560, y, _money(li.total))
        y -= 14

    y -= 10
    c.line(350, y, 560, y)
    y -= 16
    c.drawRightString(500, y, "Subtotal:")
    c.drawRightString(560, y, _money(po.subtotal))
    y -= 14
    c.drawRightString(500, y, "Discount:")
    c.drawRightString(560, y, _money(po.discount_amount))
    y -= 14
    c.drawRightString(500, y, f"Tax ({_money(po.tax_rate)}%):")
    c.drawRightString(560, y, _money(po.tax_amount))
    y -= 14
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(500, y, "Total:")
    c.drawRightString(560, y, _money(po.total))

    y -= 30
    c.setFont("Helvetica", 10)
    if po.notes:
        c.drawString(50, y, "Notes:")
        y -= 14
        for line in po.notes.splitlines()[:6]:
            c.drawString(60, y, line[:90])
            y -= 12

    c.showPage()
    c.save()

    return filename, str(path)
