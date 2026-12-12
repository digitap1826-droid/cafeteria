# Indian Coffee House

A single-café ordering system. Start with the local setup, then read the launch checklist before serving customers. No tables, passwords, sales, or payment confirmations are preloaded.

## Local setup

Use Python 3.12 with pip. Extract the archive and open a terminal in the folder containing manage.py.

    python -m venv .venv

Activate the environment with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\Activate.ps1` in Windows PowerShell. Then run

    python -m pip install -r requirements.txt
    python start.py

If your system calls Python python3, use that command. On first launch use your email as BOTH the username and email. Set a unique long password. The launcher creates a development SQLite database and a local signing key, then starts a loopback server. Run python start.py again to restart. Never expose the local debug server to the internet.

1. Sign in at http://127.0.0.1:8000/admin/ with the email used as username.
2. In Table Management, add a table number and seating capacity. Use the Dashboard link at the top to return. The customer form stays disabled until a table exists.
3. In Settings, review the payee, GST, payment methods and contact details. Disable UPI until ownership of the receiving account is confirmed. Use cash for local tests. Opening hours are display text. Closed blocks new visits and orders. Paused blocks checkout.
4. Open http://127.0.0.1:8000/ in a separate private browser window. Use fictional details. Localhost QR links only work on the same device. Print new QR codes after deploying at the final HTTPS address.
5. Enable sound on each staff display. Keep the tab visible for three-second polling. Acknowledge and complete service requests. Check the Floor view to print combined bills and close tables after service and settlement. Close abandoned empty visits too.

## Operations

- Owner is a Django superuser. Staff Management → Add user, set username to email, then populate email, enable Active and Staff status and choose **one** group. Save. Manager handles service, reporting, refunds, stock, tables and menu. Cashier handles incoming orders, serving, payment confirmation and table settlement. Kitchen sees tickets and preparation actions only. Avoid direct user permissions. Superuser access overrides groups. Deactivate departing staff immediately.
- Reset by email from staff login after SMTP is configured. For local recovery export LOCAL=1 and run `python manage.py changepassword EMAIL`. Use the production environment instead on the host. Session cookies expire after six hours. Use dedicated staff devices.
- Menu and Stock Management share one editable inventory. Prices are whole rupees. Options are comma-separated choices with no surcharge. Use Enabled to archive items and tables. Available is a manual stock switch. Track enables quantity limits. Bulk actions can restock 10 each or change availability. Concurrent edits require a reload. Tracked stock is reserved when the order is placed. Rejection or cancellation before preparation restores it. Later waste requires manual adjustment. Review stock history and record counts regularly.
- Seed data comes from the 35 supplied lines in order, starting with Upma and ending with Curd. Item database IDs are internal. Photos are AI-generated category illustrations. Replace them in item forms, confirm vegetarian classifications and enter verified allergen data before launch. No recipes were assumed. The name filter uses basic format and word checks and cannot detect all abuse.
- Each device sees its own visit only. Staff can combine visits for the same table. Enable Require QR in Settings for dine-in deployment. A printed QR is a reusable bearer link and can be copied. Staff should confirm the table is occupied before accepting orders. Manual table entry is intended for supervised use. The active table is fixed on the server.
- Revenue uses payments received minus full refunds recorded in the selected India-time period. Average paid order uses gross receipts. Active counts and average rating are current/all-time. Category totals allocate net sales proportionally, rounded to paise. Day, week, month and year are calendar-to-date. Download CSV from Analytics. Receipts are plain text, not certified GST invoices. Confirm local invoicing requirements.

## Payments

The supplied UPI address is configured in Settings. Confirm it directly with the business before accepting any transfers. Payee, amounts, menu names and tax rates are snapshotted. Server totals apply the percentage discount before GST and round to paise.

**Manual mode is the default.** UPI QR and deep links contain the order reference and exact amount. Scanning, opening an app or submitting a reference never confirms a payment. Verify an actual settled credit, amount, payee and unique bank reference in the receiving account before choosing Verify UPI. Confirm cash only after collection. A failed payment can be reopened with Retry. Reconcile before retrying. The system prevents duplicate confirmations and reused verified references. It cannot stop someone sending money twice outside the site. Refund funds through the bank or till first, then record the full refund. Review late credits on cancelled orders manually.

Optional automatic confirmation requires a merchant account and a trusted server adapter for your gateway. No provider is connected. The adapter must verify the provider's native signature and settlement, validate the merchant, and map the UPI tr field (ICH followed by 32 UUID hex digits) to token without the ICH prefix. Only use providers that support this reconciliation. Set PAYMENT_WEBHOOK_SECRET to a separate high-entropy secret of at least 32 characters on both servers. Send POST /webhook/ over HTTPS with JSON fields

    {"event":"provider_event_id","token":"ORDER_UUID","status":"captured","paise":9240,"currency":"INR","payee":"SETTINGS_UPI_ID","reference":"UNIQUEBANKREF"}

Use X-Timestamp as Unix seconds and X-Signature as lowercase hex HMAC-SHA256 of the timestamp, a literal dot, and the exact raw body, keyed by that secret. Maximum clock skew is five minutes. Use a stable event ID and 8–35 uppercase alphanumeric reference. Reconcile failures and conflicting callbacks manually. Never put signing secrets in browser code.

## Deploy with Supabase PostgreSQL and Render

The stack uses Django 5.2, vanilla JavaScript, CSS, WhiteNoise and PostgreSQL. Django provides authentication, migrations and authorization. Browser clients never need database credentials. Images are converted to WebP and stored in the database. Foreground pages poll every three seconds. This implementation does not use Supabase Auth, Storage or Realtime.

1. Create a dedicated Supabase Postgres project. Use a private database login that owns only the coffee schema, with database CONNECT and permission to create that schema, or have a DBA create it with that login as owner. Do not grant superuser or BYPASSRLS. Execute database/bootstrap.sql as the schema owner. Keep coffee outside exposed API schemas. Never grant schema access to anon or authenticated. Use a direct TLS connection supporting startup options, with IPv6 connectivity or IPv4 support as needed. Avoid transaction poolers. A standard managed PostgreSQL database also works.
2. Push this folder to a private GitHub repository, including .github and excluding credentials. Create a Render Python web service from it. Use Python 3.12. Set LOCAL=0, HOSTS to your exact HTTPS hostname without scheme, DATABASE_URL to the percent-encoded PostgreSQL connection URI and SECRET_KEY to the output of `python -c "import secrets; print(secrets.token_urlsafe(64))"`. .env.example documents variables. The application reads process environment variables directly. Set SMTP_HOST, SMTP_USER and SMTP_PASSWORD for STARTTLS port 587. Verify the sender and host outbound mail permissions.
3. Build with `pip install -r requirements.txt && python manage.py collectstatic --noinput`. Before the first start and on updates run `python manage.py migrate` once as the schema owner via a pre-deploy command or a trusted shell using the same environment. Start with `gunicorn core.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 2`. Run `python manage.py createsuperuser` in a trusted shell. Use email as username. No public owner creation route exists.
4. The migration files in shop/migrations create tables, seed records and enable default-deny RLS for non-owners. The table owner is the trusted server and applies per-request permissions. database/schema.sql is a PostgreSQL reference dump only. Do not import it alongside migrations. Recheck RLS for new tables after schema changes.
5. Serve only behind an HTTPS proxy that overwrites X-Forwarded-Proto. Enforce upload limits, trusted client IP forwarding and distributed rate limits on login, password reset, QR and API endpoints. Local POST throttling is per process. Test shared café Wi-Fi limits. Enable backups and test restore. Run `python manage.py clearsessions` daily. Restrict admin access by network or an MFA-enabled access proxy. Review cookie, retention and privacy requirements, including mobile numbers and notes. Establish a deletion schedule. Run `python manage.py check --deploy`. HSTS subdomains and preload are intentionally off until every subdomain is HTTPS-ready.
6. Free tiers may sleep, pause, limit storage, block email or lack shell access. Always-on hosting, direct connectivity, backups, a domain, SMTP and gateway processing may cost money. Staff endpoints load order history for reporting. Benchmark with realistic history and add pagination or server aggregates before high-volume use. Writes serialize per café. This is a single-site build.

## Verification checklist

Run tests with DATABASE_URL unset and LOCAL=1 in the virtual environment. Set with `export LOCAL=1` or PowerShell `$env:LOCAL="1"`.

    python manage.py collectstatic --noinput
    python manage.py test
    python manage.py makemigrations --check --dry-run

Before live use verify on staging with separate customer, cashier, kitchen and owner browsers.

- Scan each printed code on a phone. Check closed hours messaging, invalid details, session isolation, cart reload, changed prices, disabled food, instructions and customizations.
- Race two checkouts for the last unit. Replay a submission. Check cancellation before and after cooking. Confirm earlier receipts retain their original prices.
- Test cash and UPI separately. Check real provider sandbox credits, duplicate callbacks, declined payments, refunds, CSV and settlement totals. No live transfers are needed for the included tests.
- Test all kitchen stages, service requests, notifications, mobile layout, receipt download, combined bill, table closure and feedback.
- Confirm access restrictions, password recovery, logout, upload validation, audit history, network recovery, printer output and backup restoration. Arrange an independent security review before public launch.

## Source map

- assets — customer and dashboard UI, styles, illustrations, Playfair Display and OFL license
- templates — app shell and management branding
- core — settings, routing, WSGI and ASGI
- shop — data models, API, role checks, admin forms, migrations and automated tests
- database — bootstrap and generated PostgreSQL schema
- .github/workflows — continuous integration
