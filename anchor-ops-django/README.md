# Anchor Ops

The internal operating console for **Anchor Card Supply** — inventory, invoicing,
receivables, purchasing, expenses, shipments, reporting and team roles in one
dark, fast back-office app.

Built with Django + PostgreSQL. Runs locally on SQLite with zero setup.

**The core rule:** inventory is deducted **only when an invoice is finalized** —
never while it's a draft. Purchase orders add stock only when **received**.

---

## Demo login

```
username:  ray
password:  anchor1234
```

This owner account sees every module. The seed also creates sample products,
customers, invoices (one draft, one partially paid, one fully paid), purchase
orders, expenses and shipments so the app looks alive on first boot.

---

## Run it locally (5 minutes)

You need Python 3.12+.

```bash
# 1. create a virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. set up the database and load demo data
python manage.py migrate
python manage.py seed

# 4. run it
python manage.py runserver
```

Open **http://127.0.0.1:8000** and sign in with the demo login above.

Reset the demo data anytime with `python manage.py seed --reset`.

---

## Deploy to Render (your live domain)

Render gives you managed Postgres, automatic HTTPS, and a clean custom-domain
flow. There are two ways to deploy. The Blueprint is the easy one.

### A. One-click Blueprint (recommended)

1. **Put this project in a Git repo** (GitHub/GitLab/Bitbucket):
   ```bash
   git init && git add . && git commit -m "Anchor Ops"
   # create an empty repo on GitHub, then:
   git remote add origin https://github.com/<you>/anchor-ops.git
   git push -u origin main
   ```
2. In Render: **New + → Blueprint**, connect the repo. Render reads
   `render.yaml`, creates the web service **and** the Postgres database, and
   wires them together. `SECRET_KEY` is generated for you.
3. Wait for the first deploy to finish. Your app is live at
   `https://anchor-ops.onrender.com` (or whatever name you choose).

### B. Manual setup (if you prefer clicking)

1. Create a **PostgreSQL** instance on Render. Copy its *Internal Database URL*.
2. Create a **Web Service** from your repo with:
   - Build command: `./build.sh`
   - Start command: `gunicorn anchor.wsgi:application`
3. Add these **environment variables** on the web service:

   | Key | Value |
   |-----|-------|
   | `SECRET_KEY` | a long random string |
   | `DEBUG` | `False` |
   | `DATABASE_URL` | the Postgres URL from step 1 |
   | `ALLOWED_HOSTS` | `.onrender.com` |
   | `PYTHON_VERSION` | `3.12.6` |

   Generate a secret key with:
   ```bash
   python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
   ```

Every deploy runs `build.sh`, which installs deps, collects static files, runs
migrations, and seeds data (set `SEED_ON_DEPLOY=false` after the first deploy
if you don't want the seed to run again — it's idempotent either way).

---

## Point your own domain at it

1. In Render, open your web service → **Settings → Custom Domains → Add**.
   Enter e.g. `app.anchorcardsupply.com`.
2. Render shows you a DNS record to create. At your domain registrar
   (GoDaddy, Namecheap, Cloudflare, etc.) add it:
   - **Subdomain** (e.g. `app.`): a `CNAME` pointing to your
     `anchor-ops.onrender.com` host.
   - **Root/apex** (e.g. `anchorcardsupply.com`): an `ALIAS`/`ANAME` record, or
     the `A` record IPs Render provides.
3. Add the domain to `ALLOWED_HOSTS` (e.g. `ALLOWED_HOSTS=.onrender.com,app.anchorcardsupply.com`)
   and to `CSRF_TRUSTED_ORIGINS` (e.g. `https://app.anchorcardsupply.com`).
4. HTTPS is issued automatically once DNS propagates (usually minutes, up to a
   few hours).

---

## How it works

- **Roles & access** — Owner, Manager, Sales, Warehouse. The sidebar and every
  view are gated by role. Only Owner/Manager can finalize invoices. Manage the
  team on **Users & Roles**; set an invited employee's password from the Django
  admin at `/admin/`.
- **Inventory ↔ sales** — Finalizing an invoice deducts stock and writes a
  movement record per line, and assigns the next invoice number. Drafts touch
  nothing. Receiving a purchase order adds stock the same way.
- **Receivables** — Recording a payment automatically recomputes an invoice's
  status (finalized → partial → paid) and feeds the AR aging buckets on
  **Payments**.
- **Reports** — Real CSV and PDF exports (profit summary, inventory
  reconciliation).
- **Settings** — Company profile, invoice numbering, barcode format and expense
  categories, all saved to the database.

## Admin

Django's admin is at `/admin/` (the `ray` account is a superuser). Use it to set
passwords for invited employees or edit any record directly.

## Project layout

```
anchor/        project settings, urls, wsgi
accounts/      custom User model with roles + login views
ops/           all business models, views, exports, seed command, templates tags
templates/     base shell + per-module pages
static/assets/ theme + components CSS and the vanilla JS
build.sh       Render build steps
render.yaml    Render blueprint (web + postgres)
```
