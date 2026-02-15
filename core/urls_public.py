from django.urls import path
from .views_public import (
    PublicWorkRequestCreateView,
    PublicWorkRequestStatusView,
    PublicQuoteView,
    PublicInvoiceView,
    PublicQuoteDetailView,
    public_quote_pdf,
    PublicQuoteCommentsView,
    PublicPaymentCreateView,
    QuotePaymentConfigView,
)

urlpatterns = [
    # Legacy endpoints
    path("public/quote/<str:token>/", PublicQuoteView.as_view(), name="public-quote"),
    path("public/invoice/<str:token>/", PublicInvoiceView.as_view(), name="public-invoice"),
    
    # Enhanced public quote endpoints
    path("public/quotes/<str:token>/", PublicQuoteDetailView.as_view(), name="public-quote-detail"),
    path("public/quotes/<str:token>/pdf/", public_quote_pdf, name="public-quote-pdf"),
    path("public/quotes/<str:token>/comments/", PublicQuoteCommentsView.as_view(), name="public-quote-comments"),
    path("public/quotes/<str:token>/payments/", PublicPaymentCreateView.as_view(), name="public-quote-payment"),
    path("public/work-requests/", PublicWorkRequestCreateView.as_view(), name="public-work-request-create"),
    path("public/work-requests/<str:token>/status/", PublicWorkRequestStatusView.as_view(), name="public-work-request-status"),
    
    # Staff endpoints
    path("company/payment-config/", QuotePaymentConfigView.as_view(), name="payment-config"),
]

