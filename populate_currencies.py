import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tradebox.settings")
django.setup()

from core.models import PurchaseOrder, Currency


def populate_currencies():
    # Get distinct currency values from PurchaseOrder
    currencies = PurchaseOrder.objects.values_list("currency", flat=True).distinct()

    for code in currencies:
        if code and not Currency.objects.filter(code=code).exists():
            Currency.objects.create(code=code, name=code, symbol=code)
            print(f"Added currency: {code}")


if __name__ == "__main__":
    populate_currencies()
