from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views_v2 import (
    ApiRequestLogViewSet,
    BankAccountViewSet,
    CommunicationDeliveryViewSet,
    CommunicationTemplateViewSet,
    CompanyFeatureSettingsViewSet,
    CompanySettingsViewSet,
    CompanySubscriptionViewSet,
    CurrencyViewSet,
    CustomerViewSet,
    CustomerWorkRequestViewSet,
    GoodReceivingViewSet,
    MobileSyncBatchViewSet,
    RoadmapItemViewSet,
    EnhancementRequestViewSet,
    JobPhaseViewSet,
    JobViewSet,
    PaymentTermViewSet,
    PurchaseOrderViewSet,
    SupplierInvoiceViewSet,
    SupplierViewSet,
    SupplierPaymentViewSet,
    SupportTicketViewSet,
    TenantAuditEventViewSet,
    UnitOfMeasureViewSet,
)

router = DefaultRouter()
router.register(r"currencies", CurrencyViewSet, basename="currencies")
router.register(r"payment-terms", PaymentTermViewSet, basename="payment-terms")
router.register(r"company-settings", CompanySettingsViewSet, basename="company-settings")
router.register(r"units", UnitOfMeasureViewSet, basename="units")
router.register(r"customers", CustomerViewSet, basename="customers")
router.register(r"work-requests", CustomerWorkRequestViewSet, basename="work-requests")
router.register(r"jobs", JobViewSet, basename="jobs")
router.register(r"job-phases", JobPhaseViewSet, basename="job-phases")
router.register(r"feature-settings", CompanyFeatureSettingsViewSet, basename="feature-settings")
router.register(r"suppliers", SupplierViewSet, basename="suppliers")
router.register(r"purchase-orders", PurchaseOrderViewSet, basename="purchase-orders")
router.register(r"good-receivings", GoodReceivingViewSet, basename="good-receivings")
router.register(r"bank-accounts", BankAccountViewSet, basename="bank-accounts")
router.register(r"supplier-invoices", SupplierInvoiceViewSet, basename="supplier-invoices")
router.register(r"payments", SupplierPaymentViewSet, basename="payments")
router.register(r"communication-templates", CommunicationTemplateViewSet, basename="communication-templates")
router.register(r"communication-deliveries", CommunicationDeliveryViewSet, basename="communication-deliveries")
router.register(r"mobile-sync", MobileSyncBatchViewSet, basename="mobile-sync")
router.register(r"roadmap-items", RoadmapItemViewSet, basename="roadmap-items")
router.register(r"enhancement-requests", EnhancementRequestViewSet, basename="enhancement-requests")
router.register(r"support-tickets", SupportTicketViewSet, basename="support-tickets")
router.register(r"subscription", CompanySubscriptionViewSet, basename="subscription")
router.register(r"audit-events", TenantAuditEventViewSet, basename="audit-events")
router.register(r"request-logs", ApiRequestLogViewSet, basename="request-logs")

urlpatterns = [
    path("", include(router.urls)),
]
