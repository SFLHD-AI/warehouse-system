from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.shortcuts import render, redirect


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        user = authenticate(request,
                            username=request.POST.get("username", "").strip(),
                            password=request.POST.get("password", ""))
        if user is not None and user.is_active:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid credentials, or this account is not active.")
    return render(request, "accounts/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")
