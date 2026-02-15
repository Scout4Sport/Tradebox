from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import RegisterView
from .views_auth import SessionLoginView, SessionLogoutView
from .views_admin import (
    AccessRequestViewSet,
    CompanyOnboardingRequestViewSet,
    PlatformCompanyViewSet,
    PlatformUserViewSet,
    PublicCompanyListView,
    RegisterCompanyView,
    RegisterResellerView,
    ResellerPartnerViewSet,
)

router = DefaultRouter()
router.register(r"access-requests", AccessRequestViewSet, basename="access-requests")
router.register(r"company-onboarding", CompanyOnboardingRequestViewSet, basename="company-onboarding")
router.register(r"admin-companies", PlatformCompanyViewSet, basename="admin-companies")
router.register(r"admin-users", PlatformUserViewSet, basename="admin-users")
router.register(r"reseller-partners", ResellerPartnerViewSet, basename="reseller-partners")

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("register-company/", RegisterCompanyView.as_view(), name="register-company"),
    path("register-reseller/", RegisterResellerView.as_view(), name="register-reseller"),
    path("public-companies/", PublicCompanyListView.as_view(), name="public-companies"),
    path("login/", SessionLoginView.as_view(), name="session-login"),
    path("logout/", SessionLogoutView.as_view(), name="session-logout"),
    path("", include(router.urls)),
]
