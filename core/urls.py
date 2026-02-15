from django.urls import path
from .views import (
    MyCompanyView,
    CreateCompanyView,
    CompanyMembershipsView,
    CompanySwitchView,
    ajax_get_po_lines,
    ajax_get_stock_item,
)

urlpatterns = [
    path("me/", MyCompanyView.as_view(), name="my-company"),
    path("memberships/", CompanyMembershipsView.as_view(), name="company-memberships"),
    path("switch/", CompanySwitchView.as_view(), name="company-switch"),
    path("create/", CreateCompanyView.as_view(), name="create-company"),
    path("ajax/po-lines/", ajax_get_po_lines, name="ajax-po-lines"),
    path("ajax/stock-item/", ajax_get_stock_item, name="ajax-stock-item"),
]
