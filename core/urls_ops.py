from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views_ops import (
    BankAccountOverviewViewSet,
    CustomerOverviewViewSet,
    GoodReceivingOverviewViewSet,
    InvoiceOverviewViewSet,
    JobOverviewViewSet,
    PurchaseOrderOverviewViewSet,
    QuoteOverviewViewSet,
    StockItemOverviewViewSet,
    SupplierOverviewViewSet,
    SupplierPaymentOverviewViewSet,
)

router = DefaultRouter()
router.register(r"suppliers", SupplierOverviewViewSet, basename="ops-suppliers")
router.register(r"customers", CustomerOverviewViewSet, basename="ops-customers")
router.register(r"stock-items", StockItemOverviewViewSet, basename="ops-stock-items")
router.register(r"bank-accounts", BankAccountOverviewViewSet, basename="ops-bank-accounts")
router.register(r"quotes", QuoteOverviewViewSet, basename="ops-quotes")
router.register(r"jobs", JobOverviewViewSet, basename="ops-jobs")
router.register(r"purchase-orders", PurchaseOrderOverviewViewSet, basename="ops-purchase-orders")
router.register(r"good-receivings", GoodReceivingOverviewViewSet, basename="ops-good-receivings")
router.register(r"invoices", InvoiceOverviewViewSet, basename="ops-invoices")
router.register(r"payments", SupplierPaymentOverviewViewSet, basename="ops-payments")

urlpatterns = [
    path("", include(router.urls)),
]
