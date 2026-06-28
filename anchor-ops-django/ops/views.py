import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, Q
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import models as M
from .models import gen_barcode

User = get_user_model()


# ----------------------------------------------------------------- helpers
def module_required(module):
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(request, *a, **kw):
            if not request.user.can_access(module):
                return render(request, "ops/forbidden.html", {"module": module}, status=403)
            return view(request, *a, **kw)
        return wrapped
    return deco


def _dec(val, default="0"):
    try:
        return Decimal(str(val).replace(",", "").replace("$", "").strip() or default)
    except (InvalidOperation, AttributeError):
        return Decimal(default)


def _int(val, default=0):
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default


# ----------------------------------------------------------------- dashboard
@module_required("dashboard")
def dashboard(request):
    invoices = M.Invoice.objects.exclude(status="void")
    paid_q = M.Payment.objects.filter(date__month=timezone.localdate().month)
    open_inv = invoices.exclude(status__in=["paid", "draft"])
    low = [p for p in M.Product.objects.all() if p.qty <= p.reorder_level]
    ctx = {
        "kpi_revenue": sum(i.total for i in invoices.exclude(status="draft")),
        "kpi_outstanding": sum(i.balance_due for i in open_inv),
        "kpi_inventory_value": sum(p.stock_value for p in M.Product.objects.all()),
        "kpi_low": len(low),
        "low_stock": low[:6],
        "recent_invoices": invoices.order_by("-created_at")[:6],
        "recent_expenses": M.Expense.objects.all()[:5],
        "recent_purchases": M.PurchaseOrder.objects.order_by("-date")[:5],
        "shipments": M.Shipment.objects.all()[:5],
        "open_count": open_inv.count(),
    }
    return render(request, "ops/dashboard.html", ctx)


# ----------------------------------------------------------------- inventory
@module_required("inventory")
def inventory(request):
    q = request.GET.get("q", "").strip()
    products = M.Product.objects.all()
    if q:
        products = products.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(barcode__icontains=q))
    ftype = request.GET.get("type", "")
    if ftype:
        products = products.filter(type=ftype)
    ctx = {"products": products.order_by("name"), "q": q, "ftype": ftype,
           "types": M.Product.Type.choices,
           "total_value": sum(p.stock_value for p in M.Product.objects.all()),
           "sku_count": M.Product.objects.count(),
           "low_count": len([p for p in M.Product.objects.all() if p.qty <= p.reorder_level])}
    return render(request, "ops/inventory.html", ctx)


@module_required("inventory")
def product_detail(request, pk):
    p = get_object_or_404(M.Product, pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "adjust":
            delta = _int(request.POST.get("delta"))
            reason = request.POST.get("reason", "Manual adjustment")
            if delta:
                p.qty += delta
                p.save(update_fields=["qty"])
                M.StockMovement.objects.create(product=p, delta=delta, reason=reason, ref="ADJ")
                messages.success(request, f"Stock adjusted by {delta:+d}. New on-hand: {p.qty}.")
        elif action == "regen":
            p.barcode = gen_barcode(M.Company.get().barcode_prefix)
            p.save(update_fields=["barcode"])
            messages.success(request, "Barcode regenerated.")
        elif action == "save":
            p.name = request.POST.get("name", p.name)
            p.location = request.POST.get("location", p.location)
            p.avg_cost = _dec(request.POST.get("avg_cost"), str(p.avg_cost))
            p.reorder_level = _int(request.POST.get("reorder_level"), p.reorder_level)
            p.save()
            messages.success(request, "Product updated.")
        return redirect("product_detail", pk=p.pk)
    ctx = {"p": p, "movements": p.movements.all()[:20]}
    return render(request, "ops/product_detail.html", ctx)


# ----------------------------------------------------------------- shipments
@module_required("shipments")
def shipments(request):
    if request.method == "POST":
        s = M.Shipment.objects.create(
            carrier=request.POST.get("carrier", "UPS"),
            method=request.POST.get("method", ""),
            customer=request.POST.get("customer", ""),
            tracking=request.POST.get("tracking", ""),
            status=request.POST.get("status", "label"),
            eta=request.POST.get("eta", ""),
            notes=request.POST.get("notes", ""),
        )
        messages.success(request, f"Shipment created · {s.tracking}")
        return redirect("shipments")
    ctx = {"shipments": M.Shipment.objects.all(),
           "in_transit": M.Shipment.objects.filter(status="transit").count(),
           "delivered": M.Shipment.objects.filter(status="delivered").count(),
           "carriers": ["UPS", "USPS", "FedEx", "Freight / LTL"]}
    return render(request, "ops/shipments.html", ctx)


# ----------------------------------------------------------------- customers
@module_required("customers")
def customers(request):
    if request.method == "POST":
        c = M.Customer.objects.create(
            name=request.POST.get("name", "").strip() or "New customer",
            contact=request.POST.get("contact", ""),
            email=request.POST.get("email", ""),
            phone=request.POST.get("phone", ""),
            terms=request.POST.get("terms", "Net 15"),
            resale_cert=request.POST.get("resale_cert", ""),
            billing_address=request.POST.get("billing_address", ""),
        )
        messages.success(request, f"Customer “{c.name}” added.")
        return redirect("customer_detail", pk=c.pk)
    q = request.GET.get("q", "").strip()
    cs = M.Customer.objects.all()
    if q:
        cs = cs.filter(Q(name__icontains=q) | Q(email__icontains=q))
    return render(request, "ops/customers.html", {"customers": cs.order_by("name"), "q": q})


@module_required("customers")
def customer_detail(request, pk):
    c = get_object_or_404(M.Customer, pk=pk)
    if request.method == "POST":
        for f in ["name", "contact", "email", "phone", "terms", "resale_cert",
                  "billing_address", "shipping_address"]:
            if f in request.POST:
                setattr(c, f, request.POST.get(f))
        c.save()
        messages.success(request, "Customer updated.")
        return redirect("customer_detail", pk=c.pk)
    return render(request, "ops/customer_detail.html",
                  {"c": c, "invoices": c.invoices.all(),
                   "payments": M.Payment.objects.filter(invoice__customer=c)})


# ----------------------------------------------------------------- invoices
@module_required("invoices")
def invoices(request):
    status = request.GET.get("status", "")
    iv = M.Invoice.objects.select_related("customer")
    if status:
        iv = iv.filter(status=status)
    allinv = M.Invoice.objects.all()
    ctx = {
        "invoices": iv,
        "status": status,
        "kpi_total": sum(i.total for i in allinv.exclude(status="draft")),
        "kpi_outstanding": sum(i.balance_due for i in allinv),
        "kpi_draft": allinv.filter(status="draft").count(),
        "kpi_overdue": sum(i.balance_due for i in allinv.filter(status="overdue")),
        "kpi_paid": allinv.filter(status="paid").count(),
    }
    return render(request, "ops/invoices.html", ctx)


@module_required("invoices")
def invoice_new(request):
    cust = M.Customer.objects.first()
    if not cust:
        messages.error(request, "Add a customer first.")
        return redirect("customers")
    inv = M.Invoice.objects.create(customer=cust, terms=M.Company.get().default_terms,
                                   issue_date=timezone.localdate())
    messages.success(request, "Draft invoice created. Add line items, then finalize.")
    return redirect("invoice_detail", pk=inv.pk)


@module_required("invoices")
def invoice_detail(request, pk):
    inv = get_object_or_404(M.Invoice.objects.select_related("customer"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_line" and not inv.is_locked:
            prod = None
            pid = request.POST.get("product")
            if pid:
                prod = M.Product.objects.filter(pk=pid).first()
            M.InvoiceLine.objects.create(
                invoice=inv, product=prod,
                description=request.POST.get("description") or (prod.name if prod else "Item"),
                sku=(prod.sku if prod else request.POST.get("sku", "")),
                qty=_int(request.POST.get("qty"), 1),
                unit_price=_dec(request.POST.get("unit_price")))
            messages.success(request, "Line item added.")
        elif action == "del_line" and not inv.is_locked:
            M.InvoiceLine.objects.filter(pk=request.POST.get("line"), invoice=inv).delete()
            messages.success(request, "Line removed.")
        elif action == "set_customer" and not inv.is_locked:
            c = M.Customer.objects.filter(pk=request.POST.get("customer")).first()
            if c:
                inv.customer = c
                inv.terms = c.terms
                inv.save()
        elif action == "finalize":
            if not request.user.can_finalize:
                messages.error(request, "Your role can't finalize invoices.")
            else:
                try:
                    days = {"Net 15": 15, "Net 30": 30, "Net 7": 7}.get(inv.terms, 15)
                    if not inv.due_date:
                        inv.due_date = inv.issue_date + dt.timedelta(days=days)
                    inv.finalize()
                    messages.success(request, f"{inv.number} finalized. Inventory deducted for {inv.lines.count()} line(s).")
                except ValueError as e:
                    messages.error(request, str(e))
        elif action == "void":
            inv.status = "void"
            inv.save(update_fields=["status"])
            messages.success(request, "Invoice voided.")
        elif action == "pay":
            amt = _dec(request.POST.get("amount"))
            if amt > 0:
                M.Payment.objects.create(invoice=inv, amount=amt,
                    method=request.POST.get("method", "ach"),
                    reference=request.POST.get("reference", ""),
                    date=request.POST.get("date") or timezone.localdate())
                messages.success(request, f"Payment recorded · ${amt:,.2f}")
        return redirect("invoice_detail", pk=inv.pk)
    ctx = {"inv": inv, "products": M.Product.objects.order_by("name"),
           "customers": M.Customer.objects.order_by("name")}
    return render(request, "ops/invoice_detail.html", ctx)


# ----------------------------------------------------------------- payments
@module_required("payments")
def payments(request):
    open_inv = M.Invoice.objects.exclude(status__in=["paid", "draft", "void"]).select_related("customer")
    today = timezone.localdate()

    def bucket(inv):
        if not inv.due_date:
            return 0
        return (today - inv.due_date).days

    buckets = {"current": Decimal(0), "b30": Decimal(0), "b60": Decimal(0), "b90": Decimal(0)}
    for i in open_inv:
        d = bucket(i)
        if d <= 0:
            buckets["current"] += i.balance_due
        elif d <= 30:
            buckets["b30"] += i.balance_due
        elif d <= 60:
            buckets["b60"] += i.balance_due
        else:
            buckets["b90"] += i.balance_due
    total = sum(buckets.values()) or Decimal(1)
    ctx = {
        "open_invoices": open_inv,
        "history": M.Payment.objects.select_related("invoice", "invoice__customer")[:25],
        "outstanding": sum(buckets.values()),
        "overdue": sum(i.balance_due for i in open_inv if bucket(i) > 0),
        "collected_month": M.Payment.objects.filter(date__month=today.month).aggregate(s=Sum("amount"))["s"] or 0,
        "buckets": [
            ("Current", buckets["current"], int(buckets["current"] / total * 100), "var(--ok)"),
            ("1–30 days", buckets["b30"], int(buckets["b30"] / total * 100), "var(--accent)"),
            ("31–60 days", buckets["b60"], int(buckets["b60"] / total * 100), "var(--warn)"),
            ("60+ days", buckets["b90"], int(buckets["b90"] / total * 100), "var(--danger)"),
        ],
        "balances": [c for c in M.Customer.objects.all() if c.balance > 0][:4],
    }
    return render(request, "ops/payments.html", ctx)


# ----------------------------------------------------------------- purchases
@module_required("purchases")
def purchases(request):
    ctx = {"orders": M.PurchaseOrder.objects.select_related("supplier"),
           "spend_month": sum(o.total for o in M.PurchaseOrder.objects.filter(date__month=timezone.localdate().month)),
           "open_orders": M.PurchaseOrder.objects.exclude(status="received").count(),
           "suppliers": M.Supplier.objects.count()}
    return render(request, "ops/purchases.html", ctx)


@module_required("purchases")
def purchase_detail(request, pk):
    po = get_object_or_404(M.PurchaseOrder.objects.select_related("supplier"), pk=pk)
    if request.method == "POST" and request.POST.get("action") == "receive":
        po.receive()
        messages.success(request, f"{po.number} received · {po.unit_count} units added to stock.")
        return redirect("purchase_detail", pk=po.pk)
    return render(request, "ops/purchase_detail.html", {"po": po})


# ----------------------------------------------------------------- expenses
@module_required("expenses")
def expenses(request):
    if request.method == "POST":
        cat = M.ExpenseCategory.objects.filter(pk=request.POST.get("category")).first() \
            or M.ExpenseCategory.objects.first()
        M.Expense.objects.create(
            date=request.POST.get("date") or timezone.localdate(),
            category=cat, subcategory=request.POST.get("subcategory", ""),
            description=request.POST.get("description", "Expense"),
            payee=request.POST.get("payee", ""), method=request.POST.get("method", ""),
            amount=_dec(request.POST.get("amount")),
            receipt=request.FILES.get("receipt"))
        messages.success(request, "Expense saved.")
        return redirect("expenses")
    month = timezone.localdate().month
    ex = M.Expense.objects.select_related("category")
    cat = request.GET.get("category", "")
    if cat:
        ex = ex.filter(category__name=cat)
    ctx = {"expenses": ex, "categories": M.ExpenseCategory.objects.all(),
           "cat": cat,
           "spend_month": M.Expense.objects.filter(date__month=month).aggregate(s=Sum("amount"))["s"] or 0,
           "count_month": M.Expense.objects.filter(date__month=month).count()}
    return render(request, "ops/expenses.html", ctx)


# ----------------------------------------------------------------- reports + exports
@module_required("reports")
def reports(request):
    invoices = M.Invoice.objects.exclude(status="draft")
    revenue = sum(i.total for i in invoices)
    expenses_total = M.Expense.objects.aggregate(s=Sum("amount"))["s"] or 0
    cogs = sum((l.qty * (l.product.avg_cost if l.product else 0))
               for i in invoices for l in i.lines.all())
    ctx = {
        "revenue": revenue, "cogs": cogs, "opex": expenses_total,
        "net": revenue - cogs - expenses_total,
        "inv_value": sum(p.stock_value for p in M.Product.objects.all()),
        "outstanding": sum(i.balance_due for i in M.Invoice.objects.all()),
        "expense_breakdown": M.Expense.objects.values("category__name").annotate(s=Sum("amount")).order_by("-s"),
    }
    return render(request, "ops/reports.html", ctx)


@module_required("reports")
def export_profit_csv(request):
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="anchor-profit-{timezone.localdate()}.csv"'
    w = csv.writer(resp)
    invoices = M.Invoice.objects.exclude(status="draft")
    revenue = sum(i.total for i in invoices)
    cogs = sum((l.qty * (l.product.avg_cost if l.product else 0)) for i in invoices for l in i.lines.all())
    opex = M.Expense.objects.aggregate(s=Sum("amount"))["s"] or 0
    w.writerow(["Anchor Card Supply — Profit Report", str(timezone.localdate())])
    w.writerow([])
    w.writerow(["Metric", "Amount (USD)"])
    w.writerow(["Gross sales", f"{revenue:.2f}"])
    w.writerow(["Cost of goods sold", f"{cogs:.2f}"])
    w.writerow(["Operating expenses", f"{opex:.2f}"])
    w.writerow(["Net profit", f"{revenue - cogs - opex:.2f}"])
    w.writerow([])
    w.writerow(["Invoice", "Customer", "Status", "Total", "Paid", "Balance"])
    for i in invoices.select_related("customer"):
        w.writerow([i.number or "—", i.customer.name, i.status,
                    f"{i.total:.2f}", f"{i.amount_paid:.2f}", f"{i.balance_due:.2f}"])
    return resp


@module_required("reports")
def export_reconciliation_csv(request):
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = f'attachment; filename="anchor-inventory-recon-{timezone.localdate()}.csv"'
    w = csv.writer(resp)
    w.writerow(["Anchor Card Supply — Inventory Reconciliation", str(timezone.localdate())])
    w.writerow([])
    w.writerow(["SKU", "Product", "Location", "On hand", "Avg cost", "Stock value"])
    total = Decimal(0)
    for p in M.Product.objects.order_by("name"):
        total += p.stock_value
        w.writerow([p.sku, p.name, p.location, p.qty, f"{p.avg_cost:.2f}", f"{p.stock_value:.2f}"])
    w.writerow([])
    w.writerow(["", "", "", "", "Total valuation", f"{total:.2f}"])
    return resp


@module_required("reports")
def export_profit_pdf(request):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
    from io import BytesIO

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    W, H = letter
    co = M.Company.get()
    invoices = M.Invoice.objects.exclude(status="draft")
    revenue = sum(i.total for i in invoices)
    cogs = sum((l.qty * (l.product.avg_cost if l.product else 0)) for i in invoices for l in i.lines.all())
    opex = M.Expense.objects.aggregate(s=Sum("amount"))["s"] or 0
    net = revenue - cogs - opex

    c.setFillColorRGB(0.047, 0.055, 0.075)
    c.rect(0, H - 1.1 * inch, W, 1.1 * inch, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(0.8 * inch, H - 0.7 * inch, co.name)
    c.setFont("Helvetica", 11)
    c.drawString(0.8 * inch, H - 0.95 * inch, f"Monthly Profit Report — {timezone.localdate():%B %d, %Y}")

    y = H - 1.7 * inch
    c.setFillColorRGB(0.1, 0.1, 0.12)
    rows = [("Gross sales", revenue), ("Cost of goods sold", -cogs),
            ("Operating expenses", -opex), ("Net profit", net)]
    c.setFont("Helvetica", 12)
    for label, val in rows:
        if label == "Net profit":
            c.setFont("Helvetica-Bold", 13)
            c.line(0.8 * inch, y + 14, W - 0.8 * inch, y + 14)
        c.drawString(0.9 * inch, y, label)
        c.drawRightString(W - 0.9 * inch, y, f"${val:,.2f}")
        y -= 0.32 * inch
    c.setFont("Helvetica", 9)
    c.setFillColorRGB(0.5, 0.5, 0.5)
    c.drawString(0.8 * inch, 0.6 * inch, "Generated by Anchor Ops")
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="anchor-profit-{timezone.localdate()}.pdf"'
    return resp


# ----------------------------------------------------------------- settings
@module_required("settings")
def settings_view(request):
    co = M.Company.get()
    if request.method == "POST":
        for f in ["name", "email", "phone", "website", "invoice_address", "remit_address",
                  "invoice_prefix", "default_terms", "payment_instructions",
                  "barcode_prefix", "barcode_symbology", "accent"]:
            if f in request.POST:
                setattr(co, f, request.POST.get(f))
        co.next_invoice_number = _int(request.POST.get("next_invoice_number"), co.next_invoice_number)
        co.tax_rate = _dec(request.POST.get("tax_rate"), str(co.tax_rate))
        co.save()
        if request.POST.get("new_category"):
            M.ExpenseCategory.objects.get_or_create(name=request.POST["new_category"].strip())
        messages.success(request, "Settings saved.")
        return redirect("settings")
    return render(request, "ops/settings.html",
                  {"co": co, "categories": M.ExpenseCategory.objects.all(),
                   "sample_barcode": gen_barcode(co.barcode_prefix)})


# ----------------------------------------------------------------- users
@module_required("users")
def users(request):
    if request.method == "POST":
        uname = request.POST.get("email", "").split("@")[0] or "employee"
        base, i = uname, 1
        while User.objects.filter(username=uname).exists():
            uname = f"{base}{i}"; i += 1
        u = User.objects.create(username=uname, email=request.POST.get("email", ""),
                                first_name=request.POST.get("name", "").split(" ")[0],
                                role=request.POST.get("role", "warehouse"), is_active=False)
        messages.success(request, f"Invitation queued for {u.email or u.username}.")
        return redirect("users")
    roles = [
        ("Owner / Admin", "Full control including settings, branding and user management.", "b-violet"),
        ("Manager", "Everything except settings and user management. Can finalize invoices.", "b-info"),
        ("Sales", "Create and edit invoices, customers and payments. Cannot finalize.", "b-ok"),
        ("Warehouse", "Inventory, shipments and purchases. Read-only on sales.", "b-warn"),
    ]
    return render(request, "ops/users.html",
                  {"users": User.objects.all(), "roles": roles,
                   "role_choices": User.Role.choices})
