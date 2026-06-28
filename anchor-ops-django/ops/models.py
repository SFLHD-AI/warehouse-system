import random
from decimal import Decimal
from django.conf import settings as dj_settings
from django.db import models, transaction
from django.utils import timezone


def gen_barcode(prefix="ANC"):
    n = random.randint(0, 9_999_999_999)
    s = f"{n:010d}"
    check = sum(int(d) for d in s) % 10
    return f"{prefix} {s[:4]} {s[4:]} {check}"


# --------------------------------------------------------------- Company (singleton)
class Company(models.Model):
    name = models.CharField(max_length=160, default="Anchor Card Supply, LLC")
    email = models.EmailField(default="orders@anchorcardsupply.com")
    phone = models.CharField(max_length=40, default="(561) 555-0142")
    website = models.CharField(max_length=120, default="anchorcardsupply.com")
    invoice_address = models.TextField(default="1180 Distribution Pkwy, Bay 4\nBoca Raton, FL 33431")
    remit_address = models.TextField(blank=True)
    invoice_prefix = models.CharField(max_length=12, default="INV-")
    next_invoice_number = models.PositiveIntegerField(default=10427)
    default_terms = models.CharField(max_length=40, default="Net 15")
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    payment_instructions = models.TextField(
        default="ACH / Wire preferred. Make checks payable to Anchor Card Supply, LLC.")
    accent = models.CharField(max_length=9, default="#5b8def")
    barcode_prefix = models.CharField(max_length=8, default="ANC")
    barcode_symbology = models.CharField(max_length=20, default="Code 128")

    class Meta:
        verbose_name_plural = "Company"

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj

    @transaction.atomic
    def take_invoice_number(self):
        c = Company.objects.select_for_update().get(pk=self.pk)
        num = c.next_invoice_number
        c.next_invoice_number = num + 1
        c.save(update_fields=["next_invoice_number"])
        return f"{c.invoice_prefix}{num}"


# --------------------------------------------------------------- Suppliers / Products
class Supplier(models.Model):
    name = models.CharField(max_length=160)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    class Type(models.TextChoices):
        BOX = "box", "Sealed Box"
        CASE = "case", "Sealed Case"
        SINGLE = "single", "Single / Slab"
        SUPPLY = "supply", "Supply"
        MEMO = "memo", "Memorabilia"

    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=12, choices=Type.choices, default=Type.BOX)
    location = models.CharField(max_length=40, blank=True)
    avg_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    qty = models.IntegerField(default=0)
    reorder_level = models.IntegerField(default=6)
    barcode = models.CharField(max_length=40, blank=True)

    def save(self, *args, **kwargs):
        if not self.barcode:
            self.barcode = gen_barcode(Company.get().barcode_prefix)
        super().save(*args, **kwargs)

    @property
    def status(self):
        if self.qty <= 0:
            return ("Out of stock", "b-danger")
        if self.qty <= self.reorder_level:
            return ("Low stock", "b-warn")
        return ("In stock", "b-ok")

    @property
    def stock_value(self):
        return self.avg_cost * self.qty

    def __str__(self):
        return f"{self.sku} · {self.name}"


class StockMovement(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="movements")
    delta = models.IntegerField()  # +received, -shipped/adjusted
    reason = models.CharField(max_length=120)
    ref = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]


# --------------------------------------------------------------- Purchasing
class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ORDERED = "ordered", "Ordered"
        PARTIAL = "partial", "Partial"
        RECEIVED = "received", "Received"

    number = models.CharField(max_length=30, unique=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="orders")
    date = models.DateField(default=timezone.now)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    received_at = models.DateTimeField(null=True, blank=True)

    BADGE = {"draft": "b-neutral", "ordered": "b-info", "partial": "b-warn", "received": "b-ok"}

    @property
    def badge(self):
        return self.BADGE.get(self.status, "b-neutral")

    @property
    def total(self):
        return sum((l.line_total for l in self.lines.all()), Decimal("0"))

    @property
    def unit_count(self):
        return sum(l.qty for l in self.lines.all())

    @transaction.atomic
    def receive(self):
        if self.status == self.Status.RECEIVED:
            return
        for line in self.lines.select_related("product"):
            if line.product:
                p = Product.objects.select_for_update().get(pk=line.product_id)
                p.qty += line.qty
                p.save(update_fields=["qty"])
                StockMovement.objects.create(product=p, delta=line.qty,
                                             reason="Purchase received", ref=self.number)
        self.status = self.Status.RECEIVED
        self.received_at = timezone.now()
        self.save(update_fields=["status", "received_at"])

    def __str__(self):
        return self.number


class PurchaseLine(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.CharField(max_length=200)
    sku = models.CharField(max_length=40, blank=True)
    qty = models.IntegerField(default=1)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def line_total(self):
        return self.qty * self.unit_cost


# --------------------------------------------------------------- Customers
class Customer(models.Model):
    name = models.CharField(max_length=160)
    contact = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    billing_address = models.TextField(blank=True)
    shipping_address = models.TextField(blank=True)
    resale_cert = models.CharField(max_length=60, blank=True)
    terms = models.CharField(max_length=40, default="Net 15")

    def __str__(self):
        return self.name

    @property
    def balance(self):
        return sum((i.balance_due for i in self.invoices.all()), Decimal("0"))

    @property
    def open_count(self):
        return self.invoices.exclude(status__in=["paid", "void", "draft"]).count()


# --------------------------------------------------------------- Sales / Invoices
class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        FINALIZED = "finalized", "Finalized"
        PARTIAL = "partial", "Partial"
        PAID = "paid", "Paid"
        OVERDUE = "overdue", "Overdue"
        VOID = "void", "Void"

    number = models.CharField(max_length=30, unique=True, null=True, blank=True, default=None)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="invoices")
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    terms = models.CharField(max_length=40, default="Net 15")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    BADGE = {"draft": "b-neutral", "finalized": "b-info", "partial": "b-warn",
             "paid": "b-ok", "overdue": "b-danger", "void": "b-neutral"}

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.number or f"Invoice #{self.pk}"

    @property
    def badge(self):
        return self.BADGE.get(self.status, "b-neutral")

    @property
    def subtotal(self):
        return sum((l.line_total for l in self.lines.all()), Decimal("0"))

    @property
    def total(self):
        return self.subtotal  # tax handled at company level; kept simple

    @property
    def amount_paid(self):
        return sum((p.amount for p in self.payments.all()), Decimal("0"))

    @property
    def balance_due(self):
        if self.status in ("draft", "void"):
            return Decimal("0")
        return self.total - self.amount_paid

    @property
    def is_locked(self):
        """Draft invoices are editable; finalized ones are locked."""
        return self.status != self.Status.DRAFT

    @transaction.atomic
    def finalize(self):
        """THE core rule: stock deducts only when an invoice is finalized."""
        if self.status != self.Status.DRAFT:
            raise ValueError("Only draft invoices can be finalized.")
        if not self.lines.exists():
            raise ValueError("Cannot finalize an invoice with no line items.")
        if not self.number:
            self.number = Company.get().take_invoice_number()
        for line in self.lines.select_related("product"):
            if line.product:
                p = Product.objects.select_for_update().get(pk=line.product_id)
                p.qty -= line.qty
                p.save(update_fields=["qty"])
                StockMovement.objects.create(product=p, delta=-line.qty,
                                             reason="Invoice finalized", ref=self.number)
        self.status = self.Status.FINALIZED
        self.finalized_at = timezone.now()
        self.save()
        self.recompute_status()

    def recompute_status(self):
        if self.status in ("draft", "void"):
            return
        paid = self.amount_paid
        if paid >= self.total and self.total > 0:
            self.status = self.Status.PAID
        elif paid > 0:
            self.status = self.Status.PARTIAL
        else:
            if self.due_date and self.due_date < timezone.localdate():
                self.status = self.Status.OVERDUE
            else:
                self.status = self.Status.FINALIZED
        self.save(update_fields=["status"])


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.CharField(max_length=200)
    sku = models.CharField(max_length=40, blank=True)
    qty = models.IntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def line_total(self):
        return self.qty * self.unit_price


class Payment(models.Model):
    class Method(models.TextChoices):
        ACH = "ach", "ACH Transfer"
        WIRE = "wire", "Wire"
        CHECK = "check", "Check"
        CARD = "card", "Card"
        CASH = "cash", "Cash"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.ACH)
    reference = models.CharField(max_length=60, blank=True)
    date = models.DateField(default=timezone.now)
    memo = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.invoice.recompute_status()


# --------------------------------------------------------------- Expenses
class ExpenseCategory(models.Model):
    name = models.CharField(max_length=80, unique=True)

    class Meta:
        verbose_name_plural = "Expense categories"

    def __str__(self):
        return self.name


class Expense(models.Model):
    date = models.DateField(default=timezone.now)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name="expenses")
    subcategory = models.CharField(max_length=120, blank=True)
    description = models.CharField(max_length=200)
    payee = models.CharField(max_length=160, blank=True)
    method = models.CharField(max_length=60, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    receipt = models.FileField(upload_to="receipts/", blank=True, null=True)

    class Meta:
        ordering = ["-date"]


# --------------------------------------------------------------- Shipments
class Shipment(models.Model):
    class Status(models.TextChoices):
        LABEL = "label", "Label created"
        TRANSIT = "transit", "In transit"
        OUT = "out", "Out for delivery"
        DELIVERED = "delivered", "Delivered"
        SCHEDULED = "scheduled", "Scheduled"

    tracking = models.CharField(max_length=60, blank=True)
    carrier = models.CharField(max_length=40, default="UPS")
    method = models.CharField(max_length=60, blank=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.SET_NULL, null=True, blank=True, related_name="shipments")
    customer = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.LABEL)
    ship_date = models.DateField(null=True, blank=True)
    eta = models.CharField(max_length=60, blank=True)
    notes = models.TextField(blank=True)

    BADGE = {"label": "b-warn", "transit": "b-info", "out": "b-violet",
             "delivered": "b-ok", "scheduled": "b-neutral"}

    @property
    def badge(self):
        return self.BADGE.get(self.status, "b-neutral")

    def save(self, *args, **kwargs):
        if not self.tracking:
            self.tracking = f"1Z{random.randint(1000000000, 9999999999)}"
        super().save(*args, **kwargs)
