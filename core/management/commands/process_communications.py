from django.core.management.base import BaseCommand

from core.communications import process_pending_deliveries


class Command(BaseCommand):
    help = "Process queued/retrying communication deliveries (email/WhatsApp)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Maximum queued deliveries to process in this run.",
        )

    def handle(self, *args, **options):
        limit = max(1, int(options.get("limit") or 100))
        result = process_pending_deliveries(limit=limit)
        self.stdout.write(
            self.style.SUCCESS(
                "Processed={processed}, sent={sent}, failed={failed}".format(**result)
            )
        )
