from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Single user model with a role. Owner/Admin starts with full access;
    additional roles are ready for future employees."""

    class Role(models.TextChoices):
        OWNER = "owner", "Owner / Admin"
        MANAGER = "manager", "Manager"
        SALES = "sales", "Sales"
        WAREHOUSE = "warehouse", "Warehouse"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OWNER)
    phone = models.CharField(max_length=40, blank=True)

    @property
    def initials(self):
        a = (self.first_name[:1] or self.username[:1]).upper()
        b = (self.last_name[:1] or (self.username[1:2])).upper()
        return (a + b) or "U"

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.username

    # --- permission helpers (role -> module access) ---
    MODULE_ACCESS = {
        "owner":     {"dashboard","inventory","shipments","invoices","customers","payments","purchases","expenses","reports","settings","users"},
        "manager":   {"dashboard","inventory","shipments","invoices","customers","payments","purchases","expenses","reports"},
        "sales":     {"dashboard","invoices","customers","payments"},
        "warehouse": {"dashboard","inventory","shipments","purchases"},
    }

    def can_access(self, module):
        return module in self.MODULE_ACCESS.get(self.role, set())

    @property
    def can_finalize(self):
        return self.role in ("owner", "manager")
