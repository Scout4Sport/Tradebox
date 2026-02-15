from django.urls import path

from .views_ui import ui_app, ui_login, ui_register_company, ui_register_reseller, ui_register_user

urlpatterns = [
    path("login/", ui_login, name="tradebox-ui-login"),
    path("register-user/", ui_register_user, name="tradebox-ui-register-user"),
    path("register-company/", ui_register_company, name="tradebox-ui-register-company"),
    path("register-reseller/", ui_register_reseller, name="tradebox-ui-register-reseller"),
    path("", ui_app, name="tradebox-ui"),
]
