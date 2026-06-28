from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from accounts import views as av
from ops import views as v

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", av.login_view, name="login"),
    path("logout/", av.logout_view, name="logout"),

    path("dashboard/", v.dashboard, name="dashboard"),

    path("inventory/", v.inventory, name="inventory"),
    path("inventory/<int:pk>/", v.product_detail, name="product_detail"),

    path("shipments/", v.shipments, name="shipments"),

    path("customers/", v.customers, name="customers"),
    path("customers/<int:pk>/", v.customer_detail, name="customer_detail"),

    path("invoices/", v.invoices, name="invoices"),
    path("invoices/new/", v.invoice_new, name="invoice_new"),
    path("invoices/<int:pk>/", v.invoice_detail, name="invoice_detail"),

    path("payments/", v.payments, name="payments"),

    path("purchases/", v.purchases, name="purchases"),
    path("purchases/<int:pk>/", v.purchase_detail, name="purchase_detail"),

    path("expenses/", v.expenses, name="expenses"),

    path("reports/", v.reports, name="reports"),
    path("reports/profit.csv", v.export_profit_csv, name="export_profit_csv"),
    path("reports/profit.pdf", v.export_profit_pdf, name="export_profit_pdf"),
    path("reports/reconciliation.csv", v.export_reconciliation_csv, name="export_reconciliation_csv"),

    path("settings/", v.settings_view, name="settings"),
    path("users/", v.users, name="users"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
