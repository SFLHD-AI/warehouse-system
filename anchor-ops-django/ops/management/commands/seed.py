import datetime as dt
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from ops import models as m

U = get_user_model()


class Command(BaseCommand):
    help = "Seed Anchor Ops with realistic demo data (idempotent-ish)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Wipe ops data first")

    def handle(self, *args, **opts):
        if opts["reset"]:
            for Model in (m.Payment, m.InvoiceLine, m.Invoice, m.PurchaseLine, m.PurchaseOrder,
                          m.Shipment, m.Expense, m.StockMovement, m.Product, m.Customer,
                          m.Supplier, m.ExpenseCategory):
                Model.objects.all().delete()
            m.Company.objects.update(next_invoice_number=10427)

        co = m.Company.get()

        owner, created = U.objects.get_or_create(
            username="ray",
            defaults=dict(email="ray@anchorcardsupply.com", first_name="Ray",
                          last_name="Mercado", role="owner", is_staff=True, is_superuser=True),
        )
        if created:
            owner.set_password("anchor1234")
            owner.save()
            self.stdout.write(self.style.SUCCESS("Created owner login  ray / anchor1234"))

        # employee invite placeholder
        U.objects.get_or_create(username="warehouse",
            defaults=dict(email="warehouse@anchorcardsupply.com", role="warehouse", is_active=False))

        cats = {}
        for c in ["Shipping & Freight", "Marketplace Fees", "Rent / Storage", "Supplies",
                  "Software", "Marketing", "Utilities", "Other"]:
            cats[c], _ = m.ExpenseCategory.objects.get_or_create(name=c)

        sups = {}
        for s in ["Topps Direct Wholesale", "Panini Distribution", "Fanatics B2B",
                  "Leaf Trading Cards", "Pokémon Wholesale Intl.", "Ultra Pro Supply Co.",
                  "Upper Deck Authorized"]:
            sups[s], _ = m.Supplier.objects.get_or_create(name=s)

        if not m.Product.objects.exists():
            prods = [
                ("SEAL-TCB24-H","2024 Topps Chrome Baseball Hobby","box","A-12-03","71.40",18,8),
                ("CASE-BWC24","2024 Bowman Chrome Baseball Case","case","A-04-01","1640.00",3,2),
                ("SEAL-TS1-24-J","2024 Topps Series 1 Jumbo","box","A-12-08","142.00",26,10),
                ("SEAL-PRIZM-FB","2024 Panini Prizm Football Hobby","box","B-02-05","389.00",5,6),
                ("SEAL-POK-151","Pokémon SV 151 Booster Box","box","C-01-02","119.00",44,12),
                ("SEAL-POK-OBF","Pokémon Obsidian Flames Box","box","C-01-05","109.00",2,12),
                ("CASE-MOSAIC-BK","2023 Mosaic Basketball Case","case","B-05-01","2180.00",1,2),
                ("SUP-UP-TL35","Ultra Pro Toploaders 35pt (25ct)","supply","D-09-11","3.10",420,50),
                ("SUP-BCW-SLV","BCW Penny Sleeves (1000ct)","supply","D-09-02","9.50",180,40),
                ("SEAL-DONR-OPT","2024 Donruss Optic Football Hobby","box","B-02-09","256.00",9,6),
                ("SINGLE-LBJ-PSA10","LeBron James 2003 Topps PSA 10","single","VAULT","0.00",1,1),
                ("SEAL-TCB24-J","2024 Topps Chrome Baseball Jumbo","box","A-12-04","224.00",0,6),
            ]
            for sku,name,typ,loc,cost,qty,reorder in prods:
                m.Product.objects.create(sku=sku, name=name, type=typ, location=loc,
                                         avg_cost=Decimal(cost), qty=qty, reorder_level=reorder)

        prod = {p.sku: p for p in m.Product.objects.all()}

        if not m.PurchaseOrder.objects.exists():
            po = m.PurchaseOrder.objects.create(number="PO-2291", supplier=sups["Topps Direct Wholesale"],
                                                date=dt.date(2026,6,21), status="ordered")
            m.PurchaseLine.objects.create(order=po, product=prod["SEAL-TCB24-H"],
                description="2024 Topps Chrome Baseball Hobby", sku="SEAL-TCB24-H", qty=24, unit_cost=Decimal("71.40"))
            m.PurchaseLine.objects.create(order=po, product=prod["CASE-BWC24"],
                description="2024 Bowman Chrome Baseball Case", sku="CASE-BWC24", qty=6, unit_cost=Decimal("1640.00"))
            for n,sup,d,st in [("PO-2290","Panini Distribution",dt.date(2026,6,19),"partial"),
                               ("PO-2289","Fanatics B2B",dt.date(2026,6,16),"ordered"),
                               ("PO-2288","Leaf Trading Cards",dt.date(2026,6,11),"received"),
                               ("PO-2287","Pokémon Wholesale Intl.",dt.date(2026,6,6),"received")]:
                p2 = m.PurchaseOrder.objects.create(number=n, supplier=sups[sup], date=d, status=st)
                m.PurchaseLine.objects.create(order=p2, product=prod["SEAL-POK-151"],
                    description="Pokémon SV 151 Booster Box", sku="SEAL-POK-151", qty=20, unit_cost=Decimal("119.00"))

        custs = {}
        if not m.Customer.objects.exists():
            for name,terms,cert in [("Brickyard Breaks","Net 15","FL-RES-88421"),
                                    ("Capital City Cards","Net 30","FL-RES-77310"),
                                    ("Dugout Collectibles","Net 15",""),
                                    ("Grand Slam Hobby","Net 30","GA-RES-11902"),
                                    ("Northside Card Co.","Net 15",""),
                                    ("Coast2Coast Cards","Net 30","CA-RES-44money"),
                                    ("Whatnot Breakers LLC","Net 15","")]:
                custs[name] = m.Customer.objects.create(name=name, terms=terms, resale_cert=cert,
                    email=name.lower().replace(" ","").replace(".","")[:18]+"@example.com",
                    billing_address="Address on file")
        else:
            custs = {c.name: c for c in m.Customer.objects.all()}

        if not m.Invoice.objects.exists():
            # A finalized + partially paid invoice (deducts stock)
            inv = m.Invoice.objects.create(customer=custs["Brickyard Breaks"], terms="Net 15",
                issue_date=dt.date(2026,6,22), due_date=dt.date(2026,7,7))
            m.InvoiceLine.objects.create(invoice=inv, product=prod["SEAL-POK-151"],
                description="Pokémon SV 151 Booster Box", sku="SEAL-POK-151", qty=20, unit_price=Decimal("149.00"))
            m.InvoiceLine.objects.create(invoice=inv, product=prod["SEAL-TS1-24-J"],
                description="2024 Topps Series 1 Jumbo", sku="SEAL-TS1-24-J", qty=10, unit_price=Decimal("189.00"))
            inv.finalize()
            m.Payment.objects.create(invoice=inv, amount=Decimal("3380.00"), method="wire",
                reference="REF-8841902", date=dt.date(2026,6,23))

            # A draft invoice (no stock movement yet)
            d2 = m.Invoice.objects.create(customer=custs["Capital City Cards"], terms="Net 30",
                issue_date=dt.date(2026,6,25))
            m.InvoiceLine.objects.create(invoice=d2, product=prod["SEAL-TCB24-H"],
                description="2024 Topps Chrome Baseball Hobby", sku="SEAL-TCB24-H", qty=6, unit_price=Decimal("105.00"))

            # A finalized, fully paid invoice
            d3 = m.Invoice.objects.create(customer=custs["Grand Slam Hobby"], terms="Net 30",
                issue_date=dt.date(2026,6,9), due_date=dt.date(2026,7,9))
            m.InvoiceLine.objects.create(invoice=d3, product=prod["SUP-UP-TL35"],
                description="Ultra Pro Toploaders 35pt (25ct)", sku="SUP-UP-TL35", qty=100, unit_price=Decimal("5.20"))
            d3.finalize()
            m.Payment.objects.create(invoice=d3, amount=d3.total, method="ach",
                reference="REF-8842110", date=dt.date(2026,6,24))

        if not m.Expense.objects.exists():
            exps = [(dt.date(2026,6,24),"Marketplace Fees","eBay seller fees","eBay","Card · ****4471","1284.60"),
                    (dt.date(2026,6,22),"Shipping & Freight","FedEx freight — inbound case","FedEx","ACH","842.18"),
                    (dt.date(2026,6,20),"Rent / Storage","Warehouse rent — June","Stor-All Logistics","ACH","3200.00"),
                    (dt.date(2026,6,18),"Supplies","Bubble mailers & boxes (bulk)","Uline","Card · ****4471","496.30"),
                    (dt.date(2026,6,15),"Software","Inventory & accounting SaaS","Anchor Stack","Card · ****4471","189.00"),
                    (dt.date(2026,6,12),"Marketing","Sponsored breaker promo","Whatnot Ads","Card · ****4471","650.00")]
            for d,cat,desc,payee,meth,amt in exps:
                m.Expense.objects.create(date=d, category=cats[cat], description=desc,
                                         payee=payee, method=meth, amount=Decimal(amt))

        if not m.Shipment.objects.exists():
            ships = [("UPS","INV-10426","Brickyard Breaks","UPS Ground","transit","Jun 26 → Jun 30"),
                     ("USPS","INV-10421","Capital City Cards","Priority Mail","out","Jun 27"),
                     ("FedEx","INV-10410","Grand Slam Hobby","FedEx 2Day","delivered","Jun 24"),
                     ("UPS","","Dugout Collectibles","UPS Ground","label","—")]
            for carrier,inv,cust,meth,st,eta in ships:
                m.Shipment.objects.create(carrier=carrier, customer=cust, method=meth,
                                          status=st, eta=eta)

        self.stdout.write(self.style.SUCCESS("Seed complete."))
