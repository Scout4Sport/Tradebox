from django.contrib import admin
from django.urls import path, include
from core.views import home
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("", home, name="home"),
    path("app/", include("core.urls_ui")),
    path("admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/company/", include("core.urls")),
    path("api/stock/", include("stock.urls")),
    path("api/", include("core.urls_v2")),
    path("api/", include("core.urls_docs")),
    path("api/", include("core.urls_public")),
    path("api/ops/", include("core.urls_ops")),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
