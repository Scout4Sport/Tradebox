from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views_docs import QuoteViewSet, InvoiceViewSet

router = DefaultRouter()
router.register(r"quotes", QuoteViewSet, basename="quotes")
router.register(r"invoices", InvoiceViewSet, basename="invoices")

urlpatterns = [
    path("", include(router.urls)),
]
