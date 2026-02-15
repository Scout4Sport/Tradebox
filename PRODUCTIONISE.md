# TradeBox Productionise Guide

Last updated: 2026-02-15

## 1. Goal
This document defines what must be set up to move TradeBox from local/demo into a production-ready SaaS deployment, and how to test each platform layer (customer interaction, communications, mobile sync, SaaS controls).

## 2. Required Infrastructure
- Web/API runtime:
  - Python 3.13+
  - Gunicorn behind Nginx (or managed container service)
- Database:
  - Microsoft SQL Server / Azure SQL Database (project default backend is `mssql-django`)
- File storage:
  - S3-compatible storage for evidence attachments and generated documents
- Caching/queue:
  - Redis (recommended for async/background workloads)
- Background workers:
  - scheduler/worker process to run communication retries and periodic tasks
  - scheduler for subscription cycle processing (`process_subscription_billing`)
- Observability stack:
  - centralized logs
  - metrics dashboard
  - error tracking (Sentry or equivalent)

## 3. Core Application Configuration
Configure environment variables (example names; align with your deployment secrets policy):
- Django/core:
  - `DJANGO_SECRET_KEY`
  - `DJANGO_DEBUG=0`
  - `DJANGO_ALLOWED_HOSTS`
  - `CSRF_TRUSTED_ORIGINS`
- Database:
  - `DB_ENGINE=mssql`
  - `DB_NAME`
  - `DB_USER`
  - `DB_PASSWORD`
  - `DB_HOST`
  - `DB_PORT`
  - `DB_DRIVER` (`ODBC Driver 18 for SQL Server` for Azure SQL)
  - `DB_EXTRA_PARAMS` (`Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;` for Azure SQL)
- Static/media:
  - storage backend settings (S3 bucket, region, credentials)
- Email:
  - SMTP/API provider credentials
- WhatsApp delivery:
  - `WHATSAPP_WEBHOOK_URL` (or provider endpoint)
- Platform support routing:
  - `PLATFORM_SUPPORT_EMAIL`
  - `PLATFORM_ADMIN_COMPANY_NAME`
- Security:
  - secure session/cookie settings
  - TLS certificates

## 4. SaaS Tenant Controls to Enable
- Ensure `UserCompanyMembership` is mandatory for user-company access.
- Ensure company switching uses `/api/company/switch/` and is reflected in `/api/company/me/`.
- Ensure reseller users are only linked via active `ResellerCompanyLink` + active memberships.
- Use subscription status control for write-access policy.
- Enforce subscription suspension at tenant access layer:
  - suspended/past-due companies without grace are not accessible to normal users
- Monitor:
  - `TenantAuditEvent` stream
  - `ApiRequestLog` volume/latency/error rates

## 5. Deployment Sequence
1. Provision infrastructure (Azure resource group, VM or app host, Azure SQL server/database).
2. Install runtime dependencies (`python3-venv`, `nginx`, `msodbcsql18`, `unixodbc-dev`).
3. Deploy application code and Python dependencies:
   - `pip install -r requirements.txt`
4. Run migrations:
   - `python manage.py migrate`
5. Collect static assets:
   - `python manage.py collectstatic --noinput`
6. Seed demo tenants only (optional, safe for non-demo tenants):
   - `python manage.py seed_test_data`
7. Start web service (`gunicorn`) and reverse proxy (`nginx`).
8. Start worker/scheduler processes.
   - Run `process_subscription_billing` at least daily (plus explicit run on month-end close).
9. Run health checks against:
   - `/api/company/me/` (auth path)
   - read and write API endpoints
10. Validate logs, metrics, and audit records are ingesting.

## 6. Communications Layer Production Setup
- Configure real providers for email and WhatsApp.
- Pre-create default communication templates by channel.
- Run communication processor as recurring worker:
  - `python manage.py process_communications --limit 100`
- Monitoring:
  - failed deliveries
  - retry backlog age
  - per-channel success/failure ratio
  - subscription payment failure notification volume

## 7. Mobile Sync Production Setup
- Enable media storage for job evidence files.
- Validate max payload/file limits and upload timeouts.
- Define sync retry policy and idempotency handling for client operations.
- Monitor:
  - sync batch failure rate
  - operation-level failure types
  - queue latency to processed status

## 8. Security and Compliance Checklist
- Enforce HTTPS end-to-end.
- Enforce secure cookies and CSRF trusted origins.
- Rotate secrets via secret manager (not `.env` files in production images).
- Principle of least privilege for DB/storage credentials.
- Audit retention and access policy for tenant logs.
- Backup strategy:
  - database PITR backups
  - media/object store lifecycle and recovery plan

## 9. UAT / Production Readiness Test Plan

### 9.1 Tenant Isolation
- Login as multi-company user.
- Switch company using UI + `/api/company/switch/`.
- Verify list/entity data changes by company and does not leak.

### 9.2 Registration + Approval Lifecycle
- Register new user against selected company.
- Approve via owner/admin access-request queue.
- Verify user activation and company-limited data visibility.
- Register new company.
- Approve via superuser onboarding queue.
- Verify owner activation + new tenant creation.
- Register reseller partner.
- Approve reseller and link to a specific company.
- Verify reseller can only access linked company/company switch options.

### 9.3 Customer Interaction Flow
- Submit public work request (`POST /api/public/work-requests/`).
- Track status via public token endpoint.
- Convert request to quote/job and run full invoicing path.

### 9.4 Communications Flow
- Trigger quote send and invoice issue.
- Trigger support ticket create/reply flow and verify routed delivery address (reseller vs platform support).
- Verify `CommunicationDelivery` records and final status.
- Force retry path and confirm recovery.

### 9.5 Mobile Execution Flow
- Send job card, perform mobile check-in and job updates.
- Submit mobile sync batch with `job_entry`/`job_complete` operations.
- Upload evidence attachment and verify retrieval.

### 9.6 SaaS Control Flow
- Validate audit logs generated for write operations.
- Validate request telemetry logging.
- Validate subscription state endpoint and write gating behavior.

### 9.7 Subscription Monetization Flow
- Run month-end billing process (`process_subscription_billing`) in staging.
- Validate one monthly charge per tenant per month (`SubscriptionCharge` uniqueness).
- Validate platform owner invoice generation for active subscriptions.
- Validate tenant mirrored supplier invoice behavior when auto-invoicing enabled.
- Validate auto-payment gateway success/failure paths:
  - success -> invoice settlement + active access
  - failure -> notification + past-due lock behavior
- Validate superuser 7-day grace extension path and auto-expiry lock after grace period.

## 10. Recommended Operational Runbooks
- Incident response runbook (API down, DB unavailable, storage failure).
- Delivery failure runbook (email/WhatsApp provider outage).
- Sync backlog runbook (mobile queue delays/failures).
- Billing/subscription state exception runbook.
- Tenant access issue runbook (membership/approval/switching).

## 11. Non-Production Data Note
- `python manage.py seed_test_data` refreshes only the two demo tenants and preserves non-demo tenants.
- `python manage.py seed_test_data --reset-all --confirm-reset-all` deletes all tenant data and is for local/dev reset scenarios only.
- Never include full-reset seed commands in release or production runbooks.

## 12. Azure Cost-Control Baseline
- App VM: `Standard_B1ms` (upgrade only after sustained CPU/RAM pressure).
- Database: Azure SQL `Basic` tier for trial/demo stage.
- Monitor spend with Azure Cost Management budget alerts from day one.
- Keep a single environment until onboarding scale justifies dedicated staging/production environments.
