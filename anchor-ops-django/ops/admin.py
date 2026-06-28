from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from accounts.models import User
from . import models

admin.site.site_header = "Anchor Ops Admin"
admin.site.site_title = "Anchor Ops"

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "display_name", "email", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
    fieldsets = UserAdmin.fieldsets + (("Anchor", {"fields": ("role", "phone")}),)

for m in (models.Company, models.Supplier, models.Product, models.StockMovement,
          models.PurchaseOrder, models.PurchaseLine, models.Customer, models.Invoice,
          models.InvoiceLine, models.Payment, models.ExpenseCategory, models.Expense,
          models.Shipment):
    admin.site.register(m)
