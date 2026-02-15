from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    StockCategoryViewSet,
    StockItemViewSet,
    StockMovementViewSet,
    QuoteLineItemStockViewSet,
)

router = DefaultRouter()
router.register(r"categories", StockCategoryViewSet, basename="stock-categories")
router.register(r"items", StockItemViewSet, basename="stock-items")
router.register(r"movements", StockMovementViewSet, basename="stock-movements")
router.register(r"quote-line-items", QuoteLineItemStockViewSet, basename="quote-line-items-stock")

urlpatterns = [
    path("", include(router.urls)),
]
