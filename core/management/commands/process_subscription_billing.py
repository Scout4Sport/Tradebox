from datetime import datetime

from django.core.management.base import BaseCommand, CommandError

from core.subscriptions import process_subscription_cycle


class Command(BaseCommand):
    help = "Process month-end subscription billing, auto-payment attempts, and access enforcement."

    def add_arguments(self, parser):
        parser.add_argument(
            "--for-date",
            type=str,
            default="",
            help="Billing run date in YYYY-MM-DD format (defaults to today).",
        )
        parser.add_argument(
            "--force-generate",
            action="store_true",
            help="Generate monthly charges even if the run date is not month-end.",
        )
        parser.add_argument(
            "--skip-payments",
            action="store_true",
            help="Skip payment attempt processing; only generate/enforce.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview cycle results without persisting updates.",
        )

    def handle(self, *args, **options):
        run_date = None
        raw_date = (options.get("for_date") or "").strip()
        if raw_date:
            try:
                run_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
            except ValueError as exc:
                raise CommandError("Invalid --for-date format. Use YYYY-MM-DD.") from exc

        result = process_subscription_cycle(
            run_date=run_date,
            force_generate=bool(options.get("force_generate")),
            process_payments=not bool(options.get("skip_payments")),
            dry_run=bool(options.get("dry_run")),
            requested_by=None,
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Billing={billing_day} scanned={subscriptions_scanned} created={charges_created} "
                "docs={documents_issued} pay_ok={payments_succeeded} pay_fail={payments_failed} "
                "active={active_companies} grace={grace_companies} locked={locked_companies}".format(**result)
            )
        )
