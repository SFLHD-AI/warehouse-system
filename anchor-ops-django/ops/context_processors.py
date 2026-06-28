from .models import Company


def company(request):
    nav = []
    if request.user.is_authenticated:
        nav = [m for m in (
            "dashboard", "inventory", "shipments", "invoices", "customers",
            "payments", "purchases", "expenses", "reports", "settings", "users",
        ) if request.user.can_access(m)]
    try:
        co = Company.get()
    except Exception:
        co = None
    return {"company": co, "allowed_nav": nav}
