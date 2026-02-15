from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render


def ui_login(request):
    if request.user.is_authenticated:
        return redirect("tradebox-ui")
    return render(request, "core/ui_login.html", {"login_mode": "login"})


def ui_register_user(request):
    if request.user.is_authenticated:
        return redirect("tradebox-ui")
    return render(request, "core/ui_login.html", {"login_mode": "register-user"})


def ui_register_company(request):
    if request.user.is_authenticated:
        return redirect("tradebox-ui")
    return render(request, "core/ui_login.html", {"login_mode": "register-company"})


def ui_register_reseller(request):
    if request.user.is_authenticated:
        return redirect("tradebox-ui")
    return render(request, "core/ui_login.html", {"login_mode": "register-reseller"})


@login_required
def ui_app(request):
    return render(request, "core/ui_app.html", {"user": request.user})
