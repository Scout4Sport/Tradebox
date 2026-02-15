from django.utils import timezone


def _year():
    return timezone.now().year


def next_quote_number(company_id: int, seq: int) -> str:
    # seq should come from a company-scoped counter later; for MVP use timestamp-ish sequence externally.
    # We'll generate real sequential numbers in Step 5 using a CompanyCounter table.
    return f"Q-{_year()}-{company_id:04d}-{seq:06d}"


def next_invoice_number(company_id: int, seq: int) -> str:
    return f"I-{_year()}-{company_id:04d}-{seq:06d}"
