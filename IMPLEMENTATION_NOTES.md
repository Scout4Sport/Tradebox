# TradeBox Implementation Notes

Last updated: 2026-02-14

## 1. Implemented Functionality (Current State)

### 1.1 Mandatory Tenant Isolation
- `UserCompanyMembership` enforces explicit user-to-company links.
- `User.company` is retained as active-context pointer for compatibility.
- Tenant resolver (`core/tenancy.py`) resolves active company from:
  1. request header/query/body
  2. session
  3. user active company
- Membership-aware scoping was applied across core, stock, docs, and ops APIs.
- Active company switching is implemented in both API and UI:
  - `GET /api/company/me/`
  - `GET /api/company/memberships/`
  - `POST /api/company/switch/`
- Switch reliability fix implemented:
  - stale `X-Company-Id` headers no longer prevent switching.

### 1.2 Authentication, Registration, and Approval Workflows
- Access screens are now separated:
  - `/app/login/`
  - `/app/register-user/`
  - `/app/register-company/`
  - `/app/register-reseller/`
- Registration screens include explicit back navigation to login.
- User registration supports:
  - selecting one or more target companies
  - selecting a default company
  - creation of inactive user + inactive memberships pending approval
- Company owner/admin approval flow for user access requests:
  - `GET /api/accounts/access-requests/`
  - `POST /api/accounts/access-requests/{id}/approve/`
  - `POST /api/accounts/access-requests/{id}/reject/`
  - `POST /api/accounts/access-requests/{id}/update/`
- Company onboarding request flow (superuser approval):
  - `POST /api/accounts/register-company/`
  - `GET /api/accounts/company-onboarding/`
  - `POST /api/accounts/company-onboarding/{id}/approve/`
  - `POST /api/accounts/company-onboarding/{id}/reject/`
  - `POST /api/accounts/company-onboarding/{id}/update/`
- Approval behavior:
  - approved company onboarding creates company + defaults + owner membership
  - approved user access activates membership and user account
  - approved reseller registration activates reseller user and allows company linking from Platform Admin

### 1.2A Reseller Partner Controls
- Added reseller partner domain model and linking model:
  - `ResellerPartner`
  - `ResellerCompanyLink`
- Superuser APIs:
  - `GET /api/accounts/reseller-partners/`
  - `POST /api/accounts/reseller-partners/{id}/approve/`
  - `POST /api/accounts/reseller-partners/{id}/reject/`
  - `POST /api/accounts/reseller-partners/{id}/link-company/`
  - `POST /api/accounts/reseller-partners/{id}/unlink-company/`
  - `GET /api/accounts/reseller-partners/{id}/company-links/`
  - `POST /api/accounts/reseller-partners/{id}/sync-company-links/`
- Platform Admin now includes a reseller maintenance table with query/edit/approval/link actions.
- Support routing integration:
  - if company has active reseller link, support tickets route notifications to reseller support email
  - otherwise notifications route to platform support email (`PLATFORM_SUPPORT_EMAIL`)

### 1.3 Superuser Platform Administration
- Added dedicated `Platform Admin` UI screen (superuser only).
- Company maintenance list:
  - active/on-hold visibility
  - lock/subscription indicators
  - quick status actions (Set Active / Set On Hold)
- Pending company registration queue (approve/reject).
- User maintenance list (activate/deactivate).
- Pending user access request queue (approve/reject).
- Superuser APIs:
  - `/api/accounts/admin-companies/`
  - `/api/accounts/admin-companies/combined/`
  - `/api/accounts/admin-users/`
  - `POST /api/accounts/admin-users/{id}/sync-memberships/`

### 1.4 Communications Layer
- Added models:
  - `CommunicationTemplate`
  - `CommunicationDelivery`
- Added communications service and dispatch/retry lifecycle.
- Added queue processor command:
  - `manage.py process_communications --limit N`
- Workflow integrations:
  - quote send
  - invoice issue
  - purchase order send
  - job card send
- APIs exposed for template + delivery management and retries.

### 1.5 Mobile Execution and Sync Backend
- Job evidence attachments:
  - upload/list/delete endpoints by job
- Offline sync queue:
  - `MobileSyncBatch`
  - `MobileSyncOperation`
- Supported sync operation handlers:
  - `job_checkin`
  - `job_entry`
  - `job_card_line`
  - `job_complete`
  - `evidence_upload` (payload acknowledgement)

### 1.6 SaaS Readiness Controls
- `CompanySubscription` model and write-access gating.
- Tenant audit logging:
  - `TenantAuditEvent`
- API observability logging:
  - `ApiRequestLog`
- Middleware-enabled request context + audit + telemetry:
  - `TenantContextMiddleware`
  - `TenantAuditMiddleware`
  - `ApiRequestLogMiddleware`
- Read APIs:
  - `GET /api/subscription/`
  - `GET /api/audit-events/`
  - `GET /api/request-logs/`

### 1.6A Subscription Monetization Controls
- Extended `CompanySubscription` with monetization and enforcement attributes:
  - monthly fee/currency
  - billing contact
  - auto-invoicing and auto-payment toggles
  - payment method metadata/token storage
  - payment attempt/failure tracking
  - manual grace extension timestamp
- Added `SubscriptionCharge` model for idempotent month-level billing ledger:
  - one record per company per billing month
  - links to platform customer invoice and optional tenant supplier invoice
  - payment attempt state and failure details
- Added `Company.is_platform_owner` for the internal platform finance tenant.
- Added billing service module (`core/subscriptions.py`) implementing:
  - platform owner tenant auto-provisioning
  - month-end charge creation
  - platform invoice issuance
  - optional tenant mirrored supplier invoice
  - auto-payment attempt simulation + settlement
  - failure notifications
  - access locking/unlocking/grace enforcement
- Added management command:
  - `manage.py process_subscription_billing`
- Added superuser platform-admin APIs:
  - `POST /api/accounts/admin-companies/process-subscription-billing/`
  - `POST /api/accounts/admin-companies/{id}/extend-subscription-week/`
- Tenant accessibility enforcement:
  - locked/non-writable subscriptions are excluded from normal user active-company resolution
  - switch/login prevents access to suspended companies
- Company onboarding registration now captures subscription preferences:
  - plan, fee, billing contact, auto invoicing/payment flags, payment token details
  - optional approved reseller association at registration

### 1.7 UI Workflow Improvements Implemented
- Ops Query simplified to one action path:
  - entity selection
  - optional entity record selection
  - auto-load list/detail on entity or record change (no explicit load button)
- Removed redundant detail load buttons in Ops Query and consolidated behavior.
- Uniform button sizing standardized across list/forms/actions.
- Inline filter layout standardized to avoid overlap/clutter on list pages.
- Added owner/admin access-request panel under Configuration.
- Added superuser-only navigation gating for Platform Admin screen.
- Company switch now auto-applies on selector change (no extra switch button).
- Platform Admin lists now support additional query/edit actions for company/user maintenance.
- Finance section tabs now preserve active highlight correctly while switching between sub-panels.
- Added contextual help modal (`Help` topbar button) for every major page/screen.
- Expanded contextual help content per screen:
  - purpose
  - how-to-use steps
  - mandatory-entry guidance where relevant
  - cross-screen dependency notes where relevant
- Added Roadmap and Support screens to workflow UI:
  - roadmap item visibility and superuser maintenance
  - enhancement request submission/review
  - support ticket creation, threaded messaging, resolve/close actions
- Platform Admin now includes:
  - `Run Subscription Billing` action button
  - per-company `Extend Grace 1 Week` action for subscription arrears access override
- Platform Admin administration is now record-screen driven (no prompt/alert maintenance flow):
  - dedicated maintenance panels for company records, pending company registrations, users, pending user access requests, and reseller partners
  - edit + decision workflows are executed from those panels
- Platform Admin user maintenance enhanced:
  - company-access matrix per user
  - per-company role selection
  - explicit default-company selection within the same user maintenance record screen
- Platform Admin reseller maintenance enhanced:
  - linked-company matrix per reseller partner
  - default-company selection for reseller user context
  - company link synchronization in one save action
- Company registration screen now includes subscription setup fields.

### 1.8 Demo/Testing Data
- Seed data supports two distinct companies with isolated transactional datasets.
- Seeded users include:
  - company-specific users
  - multi-company operator
  - superuser
- seeded reseller users:
  - approved reseller linked to one company
  - pending reseller registration
- Seed includes communications templates and subscription records.
- Seed now includes roadmap items, enhancement requests, and support tickets/messages.
- Seed now includes:
  - platform owner company for subscription finance
  - subscription defaults per demo tenant (auto-pay enabled/disabled scenarios)
  - subscription communication templates (`subscription_invoice_issued`, `subscription_payment_failed`)

### 1.9 Ops Query Company Safety
- Added strict company scoping in ops read-only layer (`core/views_ops.py`).
- Added defensive UI-side entity option filtering before rendering ops list rows.
- This specifically prevents bank account or other entity rows from appearing outside active-company context.

## 2. Validation Completed
- `python manage.py check` passed.
- `python manage.py makemigrations` generated:
  - `accounts.0005_resellerpartner_resellercompanylink_and_more`
  - `accounts.0006_companyonboardingrequest_subscription_request`
  - `core.0023_roadmapitem_enhancementrequest_supportticket_and_more`
  - `core.0024_company_is_platform_owner_and_more`
- `python manage.py migrate` passed (applied accounts/core new migrations).
- `python manage.py test --keepdb` passed: 38 tests.
- `python manage.py seed_test_data --reset` passed with two-company + reseller + roadmap/support demo records.
- `python manage.py process_subscription_billing --for-date 2026-02-28 --force-generate` passed:
  - charges created per active tenant
  - auto-pay tenant settled and remained active
  - manual tenant moved to past-due and locked until grace/payment
- Added and passed focused subscription billing tests:
  - month-end charge generation + lock on unpaid
  - auto-payment success settlement path
  - one-week grace extension path

## 3. Remaining Gaps / Future Development

### 3.1 Communications Production Hardening
- Real provider adapters (SMTP production profile + WhatsApp provider integration).
- Delivery callback/webhook verification and dead-letter queue behavior.
- Notification preference management (per company/user/customer).

### 3.2 Mobile UX Completion
- Dedicated mobile-first screens (not only API support).
- Offline draft queue conflict resolution UX.
- Attachment chunking/resume for poor network conditions.

### 3.3 SaaS Commercialization
- Replace simulated gateway payment with real provider (Stripe/Adyen/etc) tokenization + webhook confirmation.
- Seat limits, feature entitlement matrix per subscription plan.
- Account suspension/reactivation automation on billing state.

### 3.4 Security / Operations
- SSO/MFA options.
- Secrets management and key rotation policy.
- Centralized logs/metrics/traces + alerting thresholds.
- Backup/restore drills and RPO/RTO validation.
- Role hardening for reseller support boundaries in back-office workflows (fine-grained capabilities by partner).

### 3.5 Product Gaps for Scale
- More advanced role/permission matrix (fine-grained module permissions).
- Bulk import/export pipelines.
- BI/reporting connectors and external analytics model.
- Full service-desk workflow state machine (SLA timers, assignment queues, escalation rules).
- Roadmap governance workflow (effort estimation, dependency tracking, release trains).

## 4. Suggested Next Build Order
1. Billing integration + plan/entitlement enforcement.
2. Mobile-first execution UX completion (offline queue UI + evidence UX).
3. Communications provider hardening + callback processing.
4. Security hardening (MFA/SSO/secrets/log pipeline).
5. Observability SLOs + operational runbooks.
