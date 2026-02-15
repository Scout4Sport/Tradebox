# TradeBox

TradeBox is a multi-tenant operations platform for trade businesses. It now includes:
- API + Django admin
- a full browser UI workflow (`/app/`)
- public customer request endpoints
- structured job card execution with service/material lines
- strict tenant isolation with per-user company memberships and active company switching
- communications delivery layer (email/WhatsApp templates, delivery logs, retry processing)
- mobile sync queue + job evidence attachment APIs
- SaaS controls (tenant audit log, API observability log, subscription write controls)

## 1. Quick Start

Run the full local cycle:

```powershell
.\scripts\test_reset_seed.ps1
```

This will:
- apply migrations
- refresh demo companies/users only
- preserve non-demo tenant data
- seed deterministic electrical + plumbing demo data
- run tests

Optional:

```powershell
# refresh demo scope + seed only
.\scripts\test_reset_seed.ps1 -SkipTests

# DANGEROUS: full database reset (local/dev only)
.\scripts\test_reset_seed.ps1 -FullReset

# direct command (safe demo refresh; keeps non-demo data)
.\.venv\Scripts\python.exe manage.py seed_test_data

# direct command (DANGEROUS full reset)
.\.venv\Scripts\python.exe manage.py seed_test_data --reset-all --confirm-reset-all
```

## 2. Access Points

- Web UI: `http://localhost:8000/app/`
- Web UI login page: `http://localhost:8000/app/login/`
- Web UI register user page: `http://localhost:8000/app/register-user/`
- Web UI register company page: `http://localhost:8000/app/register-company/`
- Web UI register reseller page: `http://localhost:8000/app/register-reseller/`
- Admin portal: `http://localhost:8000/admin/`
- API root domains:
  - Core app APIs: `http://localhost:8000/api/`
  - Public/customer APIs: `http://localhost:8000/api/public/...`
  - Ops query APIs: `http://localhost:8000/api/ops/...`

## 3. Demo Login

After seeding:
- `admin@tradebox.demo / Passw0rd!` (superuser, both companies)
- `owner.electrical@tradebox.demo / Passw0rd!` (Company A)
- `staff.electrical@tradebox.demo / Passw0rd!` (Company A)
- `owner.plumbing@tradebox.demo / Passw0rd!` (Company B)
- `staff.plumbing@tradebox.demo / Passw0rd!` (Company B)
- `ops@tradebox.demo / Passw0rd!` (linked to both Company A and Company B)
- `reseller.partner@tradebox.demo / Passw0rd!` (approved reseller, linked to Company A)
- `reseller.pending@tradebox.demo / Passw0rd!` (pending reseller registration)

Company seed names:
- Company A: `TradeBox Demo Electrical Install & Repair`
- Company B: `TradeBox Demo Plumbing Services`

## 3A. Tenant Isolation Test (Mandatory)

1. Login as `ops@tradebox.demo`.
2. Use the sidebar company selector (or `POST /api/company/switch/`) to switch between Company A and Company B.
3. Company context switches automatically on selection (no separate switch button).
4. Confirm lists (`customers`, `jobs`, `quotes`, `suppliers`, etc.) change by company and never mix records.
5. Validate context endpoint:
   - `GET /api/company/me/` returns `active_company_id`, available `companies`, and `memberships`.

## 3B. Registration + Approval Flow

Login/registration now uses separate screens:
- `Login`: `/app/login/`
- `Register User`: `/app/register-user/`
- `Register Company`: `/app/register-company/`
- `Register Reseller Partner`: `/app/register-reseller/`

Each register screen includes `Back to Login`.

### User registration (company access request)
1. Open `http://localhost:8000/app/register-user/`.
3. Choose one or more existing companies and set a default company.
4. Submit registration.
5. The user is created **inactive** with **pending** company memberships.
6. Company owner/admin approves via:
   - UI: `Configuration -> User Access Requests`, or
   - API: `POST /api/accounts/access-requests/{id}/approve/`.
7. On approval, user becomes active and default company context is assigned.

### Company registration
1. Open `http://localhost:8000/app/register-company/`.
2. Submit company + owner details.
3. Request is stored as pending onboarding.
4. Superuser approves via:
   - UI: `Platform Admin -> Pending Company Registrations`, or
   - API: `POST /api/accounts/company-onboarding/{id}/approve/`.
5. On approval, company is created and owner user is activated with owner membership.

### Reseller registration
1. Open `http://localhost:8000/app/register-reseller/`.
2. Submit reseller details and support email.
3. Superuser approves/rejects in `Platform Admin -> Reseller Partners`.
4. On approval, reseller can be linked to one or more companies.
5. Linked companies become the only companies the reseller can access/switch to.

## 3C. Superuser Platform Maintenance

Superuser users (for example `admin@tradebox.demo`) now have a `Platform Admin` screen with:
- Company maintenance list with dedicated `Company Record` maintenance panel
  - edit name/country/subscription status/lock controls
  - apply status actions (`Set Active`, `Set On Hold`, `Extend Grace 1 Week`)
- Pending company registrations with dedicated `Pending Company Registration Record` panel
  - edit registration details and subscription request values
  - approve/reject with decision notes from the same panel
- User maintenance list with dedicated `User Record` panel
  - edit user profile/role/staff-active state
  - maintain company access matrix per user (active companies + per-company role)
  - set exactly one default company from the same matrix
- Pending user access requests with dedicated `Pending Access Request Record` panel
  - edit requested role/default-company flag
  - approve/reject from the same panel
- Reseller partner maintenance with dedicated `Reseller Partner Record` panel
  - edit partner details and notes
  - approve/reject and maintain linked-company matrix from the same panel
  - set reseller user's default company context from linked companies

## 4. New UI Coverage

The web UI (`/app/`) includes screens for:
- Dashboard
- Configuration
- Customers
- Work Requests
- Quotes
- Jobs + Job Cards
- Invoices
- Suppliers
- Purchase Orders
- Goods Receiving
- Stock
- Finance
- Ops Query
- Platform Admin (superuser only)

The UI is responsive and supports desktop/mobile layouts.

A global `Help` button is available in the top bar on every page and opens contextual screen guidance with:
- purpose of the screen
- step-by-step usage guidance
- mandatory field guidance (when applicable)
- dependency notes between screens/workflows (when applicable)

All major list screens now include a context-relevant filter bar:
- Customers: `Customer`
- Work Requests: `Customer`, `Status`, `Job`
- Quotes: `Customer`, `Status`, `Job`
- Jobs: `Customer`, `Status`, `Job`
- Invoices: `Customer`, `Status`, `From`, `To`, `Job`
- Suppliers: `Supplier`, `Status`
- Purchase Orders: `Supplier`, `Status`, `From`, `To`, `Job`
- Goods Receiving: `Supplier`, `Status`, `From`, `To`, `Job`
- Stock: `SKU`, `Status`

Each list supports `Reset`.

## 5. Quote Lines: Stock vs Service

In **Quotes -> Add Quote Line**:
- Choose `Line Type`:
  - `Service`
  - `Stock Item`
- When `Stock Item` is selected:
  - stock selector is shown
  - description auto-fills from stock data
  - line is persisted as `stock`
- Service lines remain persisted as `service`

In **Quotes -> Quote Preview (Before Sending)**:
- Select a quote to view:
  - line-by-line detail (status, type, code, qty, rate, line total, accepted job)
  - cost total, markup, customer subtotal, discount, tax, and final quote total
- Apply quote-specific markup directly in preview:
  - markup by `%` or fixed value
  - totals update immediately and drive customer-facing quote value
- Use this preview to validate customer pricing before using `Send`.

In **Quotes -> Maintain Quote Lines (CRUD)**:
- Load a quote and maintain line items before acceptance:
  - edit qty, rate, description, type, and status
  - delete pending/cancelled lines
- Accepted lines are intentionally locked to preserve approved scope history.

In **Quotes -> Accept Pending Lines To Job**:
- Accept only pending lines and move them into job scope.
- You can:
  - create a new job from accepted lines, or
  - add accepted lines into an existing job for the same customer.
- After acceptance:
  - accepted quote lines are linked to job(s)
  - operational `Job Lines` are created and can be maintained on the job
  - quote remains editable for future pending additions (new revision cycle).

## 5A. Stock + UOM Setup

In **Stock -> Create / Maintain Stock Item**:
- `Item Description (Short)` is the core item description.
- `Additional Description` is for longer notes/details.
- UOM can be configured directly per stock code:
  - select an existing UOM, or
  - enable `Create new UOM for this stock item` and create it inline.
- Use `Edit` in the stock table to maintain existing stock codes and UOM assignments.

In **Configuration**:
- Maintain company numbering and default currency.
- Enable/disable modules via feature toggles.

## 5B. Data Visibility (Query Views)

In **Customers -> Query** (opens **Ops Query** with customer context):
- Select a customer and see:
  - work requests + statuses
  - jobs + statuses/financials
  - quotes + statuses/totals
  - invoices + statuses/totals
- Use quote preview actions directly from customer visibility.

In **Stock -> Query** (opens **Ops Query** with stock context):
- Select a stock item and see:
  - movement detail + movement totals by type
  - open purchase order lines and outstanding quantities
  - quote line usage
  - invoice references linked through quotes

In **Suppliers -> Query** (opens **Ops Query** with supplier context):
- Select a supplier and see:
  - purchase orders
  - goods receivings
  - supplier invoices
  - payments
- Use `Back` in Ops Query to return to the prior screen.

Ops Query now uses one uniform control:
- select `Entity`
- optionally select `Entity Record` (available for all entities)
- data auto-loads when `Entity` or `Entity Record` changes.

For `customers`, `suppliers`, and `stock-items`, the selected record opens full visibility detail.
For all other entities, `Entity Record` filters the loaded entity list.

Ops Query now applies active-company scoping to all entities, including `bank-accounts`, so cross-company rows cannot appear.

## 6. Logical Test Flow (Recommended)

Use this sequence in the UI so you can test all functionality without jumping around.

1. **Customers**
- Create one or more customers.

2. **Work Requests**
- Create a customer work request.
- Maintain existing requests with `Edit`.
- Use request actions:
  - `Acknowledge`
  - `Create Quote`
  - `Create Job`

3. **Quotes**
- Create quote manually or from work request.
- Add both stock and service quote lines.
- Use quote line CRUD to adjust lines before acceptance.
- Review full cost/value breakdown in preview (cost total, markup, subtotal, discount, tax, quote total).
- Run actions:
  - `Send`
  - `Accept` (accepts pending lines into existing/new job and sends a job card to the assigned team)
  - `To Invoice`

4. **Jobs + Job Cards**
- Load **Job Lines (Maintained Work Scope)** and adjust accepted scope lines as site reality changes.
- Select a job and add **job card lines**:
  - `Service Task` lines (work performed)
  - `Material` lines (cost accrual against the job)
- Use `Send Job Card` to dispatch the card to the assigned team.
- Add team updates (`progress`, `issue`, `additional_charge`) as work happens.
- Run `Mobile Check-in`.
- Run `Complete + Invoice` to test:
  - completion note capture
  - invoice generation from quote lines + billable job card lines
  - cost-plus pricing using line markup/default markup
  - invoice discount handling
  - additional charge pull-through
  - work request completion sync

5. **Invoices**
- Issue invoices (`Issue`).
- Mark payment status (`Mark Paid`) for lifecycle testing.

6. **Suppliers**
- Create supplier records with payment term and currency.

7. **Purchase Orders**
- Create PO.
- Add both stock and service PO lines.
- Use `Edit` from the PO list to maintain header + lines on one workflow.
- Use `Send` to generate supplier-facing PO PDF and mark as sent.
- Use `Print` to generate a print-ready PO PDF.

8. **Goods Receiving**
- Use `Create Good Receipt`.
- Select an open purchase order and receive:
  - all outstanding lines, or
  - selected lines with captured quantities.
- Optionally mark PO complete when no outstanding quantity remains.
- Validate stock/cost effects and PO receiving status updates.

9. **Stock**
- Create stock items and verify quantities/cost fields update through procurement/receiving workflows.

10. **Finance**
- Use section toggles to work in focused areas:
  - `Bank Management`
  - `Supplier Invoices`
  - `Customer Invoices`
  - `Operational Payments`
- Create bank account.
- Create supplier invoices (supports linking multiple GRNs on one invoice).
- Create ad-hoc customer invoices (with or without existing job link).
- Create operational payments:
  - supplier payments
  - customer receipts
- Verify payments to apply bank movement + settlement logic.

11. **Ops Query**
- Use entity-level query screen for consolidated visibility across:
  - customers, suppliers, stock, jobs, quotes, POs, receivings, invoices, payments, bank accounts.

12. **Roadmap + Support**
- Open `Roadmap` to review upcoming features and submit enhancement requests.
- Superusers can accept/reject enhancement requests and edit roadmap items.
- Open `Support` to log tickets, manage conversation history, and close/resolve issues.
- If a company is linked to a reseller partner, support notifications route to reseller support email; otherwise to platform support email.

## 7. Customer-Facing/Public Flow

Public endpoints now support customer request interaction:
- `POST /api/public/work-requests/` to submit requests
- `GET /api/public/work-requests/{token}/status/` for status tracking

Quote/invoice public sharing remains available via token endpoints.

## 8. Key API Groups

- `/api/` includes:
  - `currencies`, `payment-terms`, `units`, `company-settings`
  - `customers`, `work-requests`, `jobs`, `job-phases`
  - `quotes`, `invoices`
  - `suppliers`, `purchase-orders`, `good-receivings`
  - `stock` (under `/api/stock/`)
  - `bank-accounts`, `supplier-invoices`, `payments`
- `feature-settings`
- `roadmap-items`, `enhancement-requests`, `support-tickets`
  - `communication-templates`, `communication-deliveries`
  - `mobile-sync`
  - `subscription`
  - `audit-events`, `request-logs`

Customer/stock visibility endpoints:
- `GET /api/customers/{id}/visibility/`
- `GET /api/stock/items/{id}/visibility/`

Job card execution endpoints under `jobs`:
- `POST /api/jobs/{id}/job-card-send/`
- `GET /api/jobs/{id}/job-card/`
- `POST /api/jobs/{id}/job-card-line/`
- `POST /api/jobs/{id}/job-card-entry/`
- `PATCH /api/jobs/{id}/job-card-entry/{entry_id}/`
- `DELETE /api/jobs/{id}/job-card-entry/{entry_id}/`
- `POST /api/jobs/{id}/mobile-checkin/`
- `POST /api/jobs/{id}/mobile-complete/`
- `GET /api/jobs/{id}/evidence/`
- `POST /api/jobs/{id}/evidence/`
- `DELETE /api/jobs/{id}/evidence/{evidence_id}/`

Quote/job line maintenance endpoints:
- `GET /api/quotes/{id}/lines/`
- `PATCH /api/quotes/{id}/line/{line_id}/`
- `DELETE /api/quotes/{id}/line/{line_id}/`
- `POST /api/quotes/{id}/accept/` (supports existing/new job routing for pending lines)
- `GET /api/jobs/{id}/job-lines/`
- `POST /api/jobs/{id}/job-line/`
- `PATCH /api/jobs/{id}/job-line/{line_id}/`
- `DELETE /api/jobs/{id}/job-line/{line_id}/`

Purchase + receiving maintenance endpoints:
- `PATCH /api/purchase-orders/{id}/line/{line_id}/`
- `DELETE /api/purchase-orders/{id}/line/{line_id}/`
- `POST /api/purchase-orders/{id}/send/`
- `POST /api/purchase-orders/{id}/print/`
- `GET /api/good-receivings/outstanding-pos/`
- `POST /api/good-receivings/create-good-receipt/`

Finance convenience endpoint:
- `POST /api/invoices/create-ad-hoc/`

- `/api/ops/` provides read-only query/summary endpoints.

Company tenancy endpoints:
- `GET /api/company/me/`
- `GET /api/company/memberships/`
- `POST /api/company/switch/`

Accounts + onboarding endpoints:
- `GET /api/accounts/public-companies/`
- `POST /api/accounts/register/`
- `POST /api/accounts/register-company/`
- `POST /api/accounts/register-reseller/`
- `GET /api/accounts/access-requests/`
- `POST /api/accounts/access-requests/{id}/approve/`
- `POST /api/accounts/access-requests/{id}/reject/`
- `POST /api/accounts/access-requests/{id}/update/`
- `GET /api/accounts/company-onboarding/` (superuser)
- `POST /api/accounts/company-onboarding/{id}/approve/` (superuser)
- `POST /api/accounts/company-onboarding/{id}/reject/` (superuser)
- `POST /api/accounts/company-onboarding/{id}/update/` (superuser)
- `GET /api/accounts/admin-companies/` (superuser)
- `GET /api/accounts/admin-users/` (superuser)
- `POST /api/accounts/admin-users/{id}/sync-memberships/` (superuser)
- `GET /api/accounts/reseller-partners/` (superuser)
- `POST /api/accounts/reseller-partners/{id}/approve/` (superuser)
- `POST /api/accounts/reseller-partners/{id}/reject/` (superuser)
- `POST /api/accounts/reseller-partners/{id}/link-company/` (superuser)
- `POST /api/accounts/reseller-partners/{id}/unlink-company/` (superuser)
- `GET /api/accounts/reseller-partners/{id}/company-links/` (superuser)
- `POST /api/accounts/reseller-partners/{id}/sync-company-links/` (superuser)
- `POST /api/accounts/admin-companies/{id}/extend-subscription-week/` (superuser)
- `POST /api/accounts/admin-companies/process-subscription-billing/` (superuser)

Communications processing command:
- `.\.venv\Scripts\python.exe manage.py process_communications --limit 100`

Subscription billing processing command:
- `.\.venv\Scripts\python.exe manage.py process_subscription_billing`
- Optional flags:
  - `--for-date YYYY-MM-DD`
  - `--force-generate`
  - `--skip-payments`
  - `--dry-run`

## 9. SaaS Readiness Controls

Implemented:
- Per-company feature toggles (`CompanyFeatureSettings`) for modular rollout.
- Per-company subscription model (`CompanySubscription`) with write gating via permissions.
- Tenant audit events (`TenantAuditEvent`) for API write tracking.
- API request observability logs (`ApiRequestLog`) with request ID + duration + status.
- Strict user-company membership model (`UserCompanyMembership`) with active context switching.

## 9A. Subscription Monetization Workflow

Implemented behavior:
- Every company has a `CompanySubscription` record with plan, monthly fee, billing contact, auto-invoicing flag, and auto-payment configuration.
- A dedicated platform owner company is auto-provisioned (`PLATFORM_ADMIN_COMPANY_NAME`) for subscription finance operations.
- Month-end billing runs generate one monthly subscription charge per company (`SubscriptionCharge`).
- On charge generation:
  - customer invoice is generated in the platform owner company finance books
  - if tenant `auto_invoicing_enabled=true`, a mirrored supplier invoice is generated in the tenant company
- Auto-payment:
  - if tenant `auto_payment_enabled=true` and payment token exists, payment attempt is run
  - successful payment marks platform invoice and tenant supplier invoice as paid
  - failed payment triggers notification and past-due handling
- Access enforcement:
  - unpaid subscriptions move to `past_due`
  - tenant is locked (not accessible) when payment is not made
  - superuser can grant a strict 7-day extension with `extend-subscription-week`
  - when grace expires and still unpaid, lock applies automatically

Registration capture:
- Company registration now captures:
  - `plan_code`
  - optional `monthly_fee` override
  - `billing_contact_email`
  - `auto_invoicing_enabled`
  - `auto_payment_enabled`
  - `payment_method_token` (+ optional card metadata)
  - optional approved `reseller_partner_id`

## 10. Level-Based Testing Guide

Use this sequence to validate each platform layer in isolation.

### Level 0: Access Lifecycle (Registration + Approval)
- Submit user registration from login page (`Register User`) and request access to Company A.
- Login as `owner.electrical@tradebox.demo` and approve in `Configuration -> User Access Requests`.
- Validate new user can login and sees only approved company data.
- Submit company registration from login page (`Register Company`).
- Login as `admin@tradebox.demo`, open `Platform Admin`, approve pending company request.
- Validate owner account activation and company creation.
- Submit reseller registration from login page (`Register Reseller Partner`).
- Approve reseller in `Platform Admin -> Reseller Partners`, link to Company A, and validate reseller can only access linked company data.

### Level 1: Tenant Isolation
- Login as `ops@tradebox.demo`.
- Switch company with UI selector or `POST /api/company/switch/`.
- Validate `GET /api/company/me/` active context changes.
- Confirm list data is tenant-specific after each switch.

### Level 2: Communications Layer
- Trigger quote send (`POST /api/quotes/{id}/send/`) or PO send (`POST /api/purchase-orders/{id}/send/`).
- Check `GET /api/communication-deliveries/` for status/attempts/errors.
- Force retry with `POST /api/communication-deliveries/{id}/retry/`.
- Run queue processor:
  - `.\.venv\Scripts\python.exe manage.py process_communications --limit 100`

### Level 3: Mobile Sync + Evidence
- Create sync batch:
  - `POST /api/mobile-sync/` with `operations[]` (`job_checkin`, `job_entry`, `job_card_line`, `job_complete`).
- Verify operation outcomes in response and `GET /api/mobile-sync/{id}/`.
- Upload evidence using multipart:
  - `POST /api/jobs/{job_id}/evidence/` with `file`, `evidence_type`, `caption`.
- Validate evidence list:
  - `GET /api/jobs/{job_id}/evidence/`.

### Level 4: SaaS Audit + Observability
- Perform API writes (create/update records).
- Review tenant audit stream:
  - `GET /api/audit-events/`
- Review request telemetry:
  - `GET /api/request-logs/`
- Check subscription state:
  - `GET /api/subscription/`

### Level 5: End-to-End Workflow by Company
- Repeat the full business flow in Company A and Company B independently:
  - work request -> quote -> accept -> job card -> invoice -> payment
  - supplier -> PO -> goods receipt -> supplier invoice -> supplier payment
- Validate no cross-tenant data leakage.

### Level 6: Roadmap + Support Flow
- Submit enhancement request in `Roadmap` as company owner/admin.
- Approve/reject request as superuser and optionally create roadmap item.
- Create support ticket as company user and add conversation messages.
- Resolve/close ticket and validate delivery logs in `CommunicationDelivery` for notifications.

### Level 7: Subscription Billing + Access Control
1. Register a new company using `/app/register-company/` and set subscription options.
2. Approve onboarding as superuser from `Platform Admin`.
3. Run billing cycle:
   - UI: `Platform Admin -> Run Subscription Billing`, or
   - CLI: `manage.py process_subscription_billing --for-date YYYY-MM-DD`
4. Validate generated docs:
   - Platform owner company has subscription customer invoice.
   - Tenant has mirrored supplier invoice only when auto-invoicing was enabled.
5. Validate payment outcomes:
   - token containing `fail` simulates payment failure (for testing).
   - success marks invoices paid and keeps company active.
6. Validate lock behavior:
   - unpaid company becomes inaccessible.
   - superuser can apply one-week grace using `Extend Grace 1 Week`.
   - when grace lapses without payment, company is locked again.

## 11. Validation Status

Automated coverage includes:
- tenant context switching and data isolation
- quote/job/work request workflows
- procurement + receiving + stock impacts
- payment allocations and verification
- communications delivery + retry behavior
- mobile sync processing
- audit and observability endpoint availability
- UI login/access behavior

Run tests:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

## 12. Bitbucket Version Control Workflow (Required)

Use this workflow so `main` always reflects a tested release.

Initial setup (run once in this folder):

```powershell
git init
git add .
git commit -m "Initial TradeBox baseline"
git branch -M main
git remote add origin https://bitbucket.org/<workspace>/<repo>.git
git push -u origin main
```

Change workflow (run for every requested change):

```powershell
git checkout main
git pull origin main
git checkout -b feature/<short-change-name>

# make code changes, then:
git add .
git commit -m "<clear summary>"
git push -u origin feature/<short-change-name>
```

After business testing is approved, release branch changes to `main`:

```powershell
git checkout main
git pull origin main
git merge --no-ff feature/<short-change-name> -m "Merge feature/<short-change-name>"
git push origin main
git tag -a vYYYY.MM.DD.N -m "TradeBox release"
git push origin vYYYY.MM.DD.N
```

Rollback of a bad release:

```powershell
git checkout main
git pull origin main
git revert <merge-commit-sha>
git push origin main
```

Data safety rules for releases:
- Never run `manage.py seed_test_data --reset-all --confirm-reset-all` outside local/dev reset scenarios.
- Standard seed command (`manage.py seed_test_data`) only refreshes demo tenant records and preserves non-demo tenants.
- Treat migrations as additive/backward-safe for live tenants; test migration + rollback in staging first.

## 13. Azure Deployment (Low-Cost, Exact Steps)

This runbook uses one small Linux VM for the app and Azure SQL for the database, which is typically the lowest practical managed setup cost for this stack.

### 13.1. Create Azure resources (PowerShell + Azure CLI)

```powershell
az login

$RG="tradebox-rg"
$LOC="eastus"
$VM="tradebox-vm"
$ADMINUSER="tradeboxadmin"
$SQLSERVER="<globally-unique-sql-server-name>"
$SQLDB="tradebox"
$SQLADMIN="tradeboxsqladmin"

az group create --name $RG --location $LOC
az vm create `
  --resource-group $RG `
  --name $VM `
  --image Ubuntu2204 `
  --size Standard_B1ms `
  --admin-username $ADMINUSER `
  --generate-ssh-keys
az vm open-port --resource-group $RG --name $VM --port 80
az vm open-port --resource-group $RG --name $VM --port 443

az sql server create `
  --resource-group $RG `
  --name $SQLSERVER `
  --location $LOC `
  --admin-user $SQLADMIN `
  --admin-password "<strong-password>"
az sql db create `
  --resource-group $RG `
  --server $SQLSERVER `
  --name $SQLDB `
  --service-objective Basic
az sql server firewall-rule create `
  --resource-group $RG `
  --server $SQLSERVER `
  --name AllowAzureServices `
  --start-ip-address 0.0.0.0 `
  --end-ip-address 0.0.0.0
```

### 13.2. Configure VM runtime

SSH into VM:

```powershell
az vm show -d -g $RG -n $VM --query publicIps -o tsv
ssh $ADMINUSER@<vm-public-ip>
```

Install system dependencies (Python, Nginx, ODBC 18):

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip git nginx curl gnupg unixodbc unixodbc-dev
curl https://packages.microsoft.com/keys/microsoft.asc | sudo gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/ubuntu/22.04/prod jammy main" | sudo tee /etc/apt/sources.list.d/microsoft-prod.list
sudo apt update
sudo ACCEPT_EULA=Y apt install -y msodbcsql18
```

### 13.3. Deploy TradeBox app on VM

```bash
cd /opt
sudo git clone https://bitbucket.org/<workspace>/<repo>.git tradebox
sudo chown -R $USER:$USER /opt/tradebox
cd /opt/tradebox
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.template .env
```

Edit `.env` with Azure SQL + host values:

```dotenv
DJANGO_SECRET_KEY=<strong-random-secret>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=<vm-public-ip>,<your-domain>
CORS_ALLOWED_ORIGINS=https://<your-domain>,http://<vm-public-ip>

DB_ENGINE=mssql
DB_NAME=tradebox
DB_USER=<sql-admin-user>@<globally-unique-sql-server-name>
DB_PASSWORD=<sql-admin-password>
DB_HOST=<globally-unique-sql-server-name>.database.windows.net
DB_PORT=1433
DB_DRIVER=ODBC Driver 18 for SQL Server
DB_EXTRA_PARAMS=Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;
```

Run app setup:

```bash
source /opt/tradebox/.venv/bin/activate
cd /opt/tradebox
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py seed_test_data
```

### 13.4. Run as system service (Gunicorn) + Nginx

Create `/etc/systemd/system/tradebox.service`:

```ini
[Unit]
Description=TradeBox Django Service
After=network.target

[Service]
User=tradeboxadmin
Group=www-data
WorkingDirectory=/opt/tradebox
Environment="PATH=/opt/tradebox/.venv/bin"
ExecStart=/opt/tradebox/.venv/bin/gunicorn tradebox.wsgi:application --bind 127.0.0.1:8000 --workers 2 --timeout 120
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable tradebox
sudo systemctl start tradebox
sudo systemctl status tradebox
```

Create `/etc/nginx/sites-available/tradebox`:

```nginx
server {
    listen 80;
    server_name <your-domain-or-vm-ip>;

    location /static/ {
        alias /opt/tradebox/staticfiles/;
    }

    location /media/ {
        alias /opt/tradebox/_outbox/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable site:

```bash
sudo ln -s /etc/nginx/sites-available/tradebox /etc/nginx/sites-enabled/tradebox
sudo nginx -t
sudo systemctl restart nginx
```

Optional TLS:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d <your-domain>
```

### 13.5. Keep costs low

- VM size: `Standard_B1ms` (upgrade only when needed).
- Database tier: Azure SQL `Basic` for trial/demo workloads.
- Use one environment only until customer onboarding volume requires staging/prod split.
- Do not provision Redis/worker nodes yet unless background volume requires it.
- Review cost in Azure Cost Management weekly and set a budget alert on day one.

## 14. Productionization Guide

A broader production-readiness checklist is available in:
- `PRODUCTIONISE.md`
