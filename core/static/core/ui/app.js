
(function () {
  "use strict";

  const state = {
    company: null,
    companies: [],
    memberships: [],
    currentUser: null,
    isSuperuser: false,
    customers: [],
    workRequests: [],
    quotes: [],
    jobs: [],
    invoices: [],
    suppliers: [],
    purchaseOrders: [],
    goodReceivings: [],
    stockItems: [],
    bankAccounts: [],
    supplierInvoices: [],
    payments: [],
    roadmapItems: [],
    enhancementRequests: [],
    supportTickets: [],
    selectedSupportTicketId: "",
    supportTicketDetail: null,
    currencies: [],
    paymentTerms: [],
    units: [],
    activeJobCard: null,
    companySettings: null,
    featureSettings: null,
    selectedQuotePreviewId: "",
    customerVisibility: null,
    stockVisibility: null,
    supplierVisibility: null,
    selectedCustomerVisibilityId: "",
    selectedStockVisibilityId: "",
    selectedSupplierVisibilityId: "",
    selectedQuoteCrudId: "",
    quoteCrudLines: [],
    selectedJobLineJobId: "",
    jobLines: [],
    activeJobCardEntries: [],
    latestCompletionInvoice: null,
    selectedPoMaintainId: "",
    poMaintainLines: [],
    selectedGrPoId: "",
    grOutstandingPos: [],
    invoiceDetail: null,
    previousScreen: "dashboard",
    platformCompanies: [],
    platformCompanyRequests: [],
    platformUsers: [],
    platformResellers: [],
    accessRequests: [],
    canManageAccessRequests: false,
    platformCompanyDetail: null,
    platformOnboardingDetail: null,
    platformUserDetail: null,
    platformAccessDetail: null,
    platformResellerDetail: null,
  };

  const screenMeta = {
    dashboard: ["Dashboard", "Follow the guided flow to test end-to-end."],
    configuration: ["Configuration", "Company setup, numbering, and feature modules."],
    customers: ["Customers", "Set up customer master data for downstream flows."],
    "work-requests": ["Work Requests", "Capture requests and automate quote/job progression."],
    quotes: ["Quotes", "Build quotes and clearly label stock vs service lines."],
    jobs: ["Jobs + Job Cards", "Send job cards to teams, track line costs, and automate completion invoicing."],
    invoices: ["Invoices", "Issue invoices, mark paid, and track financial state."],
    suppliers: ["Suppliers", "Maintain supplier records and terms."],
    "purchase-orders": ["Purchase Orders", "Create orders and add stock/service lines."],
    receiving: ["Goods Receiving", "Receive ordered lines and trigger costing/stock updates."],
    stock: ["Stock", "Maintain items and availability."],
    finance: ["Finance", "Bank accounts, supplier invoices, and operational payments."],
    roadmap: ["Roadmap", "Upcoming features and enhancement requests."],
    support: ["Support", "Log support tickets and manage ticket correspondence."],
    ops: ["Ops Query", "Cross-entity operational visibility and summaries."],
    "platform-admin": ["Platform Admin", "Superuser company, user, and approval maintenance."],
  };

  const helpContent = {
    dashboard: {
      purpose: "Operational snapshot with guided flow to run the full TradeBox process.",
      steps: [
        "Review pipeline counters and financial snapshot cards first.",
        "Use guided buttons to jump straight into customer, request, and quote flow testing.",
      ],
      mandatory: [],
      dependencies: [
        "Counts and cashflow cards depend on transactional data being captured in other screens.",
      ],
    },
    configuration: {
      purpose: "Configure company-level controls that drive numbering and module behavior.",
      steps: [
        "Set default currency and document number prefixes/sequences.",
        "Enable only the feature modules required by your company workflow stage.",
        "Review pending access requests and approve/reject users.",
      ],
      mandatory: [
        "Default currency",
        "Document numbering prefixes and next numbers",
      ],
      dependencies: [
        "Company settings influence quote, PO, and invoice numbering.",
        "Feature toggles impact whether advanced workflows are available in UI/API.",
      ],
    },
    customers: {
      purpose: "Maintain customer master records used by work requests, jobs, quotes, and invoices.",
      steps: [
        "Create customer details from the customer editor panel.",
        "Use Query to open customer 360 detail in Ops Query for full history.",
      ],
      mandatory: ["Customer name"],
      dependencies: [
        "Customers must exist before work requests, quotes, and ad-hoc customer invoices can be created.",
      ],
    },
    "work-requests": {
      purpose: "Capture inbound customer work demand and progress each request to quote or job.",
      steps: [
        "Create request with location, preferred contact, and description.",
        "Acknowledge and convert to quote/job as workflow progresses.",
      ],
      mandatory: [
        "Customer",
        "Title",
        "Description",
        "Location",
      ],
      dependencies: [
        "Requires an existing customer record.",
        "Created requests feed quote/job workflows.",
      ],
    },
    quotes: {
      purpose: "Build customer-facing quotes with clear stock/service lines and controlled acceptance.",
      steps: [
        "Create or edit quote header details including tax, discount, and markup settings.",
        "Add stock/service lines, maintain line CRUD, and preview before sending.",
        "Accept pending lines into existing/new jobs when customer approves.",
      ],
      mandatory: [
        "Customer",
        "At least one quote line to price work",
      ],
      dependencies: [
        "Stock line selection depends on stock master records.",
        "Accepted lines can generate or update jobs.",
      ],
    },
    jobs: {
      purpose: "Execute operational work with job lines, mobile team updates, and completion-to-invoice.",
      steps: [
        "Maintain job details and status lifecycle from booked to done.",
        "Capture line-level costs on job/job-card lines and update team entries.",
        "Complete and invoice when the job is ready for billing.",
      ],
      mandatory: ["Job title", "Linked customer"],
      dependencies: [
        "Jobs can be created manually or from accepted quote lines.",
        "Job costs and entries impact invoice context and profitability visibility.",
      ],
    },
    invoices: {
      purpose: "Manage customer invoice lifecycle and payment state.",
      steps: [
        "Issue draft invoices when billing is approved.",
        "Review invoice detail panel for lines and totals.",
        "Mark invoices paid when settlement is confirmed.",
      ],
      mandatory: ["At least one invoice line"],
      dependencies: [
        "Invoices are created from quotes/jobs or via ad-hoc finance flow.",
      ],
    },
    suppliers: {
      purpose: "Maintain supplier master data and procurement counterparties.",
      steps: [
        "Capture supplier contact/terms.",
        "Use Query to inspect supplier procurement and payment history.",
      ],
      mandatory: ["Supplier name"],
      dependencies: [
        "Suppliers are required for purchase orders and supplier invoices.",
      ],
    },
    "purchase-orders": {
      purpose: "Manage PO header and line details for goods/services procurement.",
      steps: [
        "Create PO and maintain line items (stock/service).",
        "Send/print PO documents to supplier.",
        "Update PO lines as scope changes before completion.",
      ],
      mandatory: ["Supplier", "At least one PO line"],
      dependencies: [
        "Stock line population depends on stock master setup.",
        "Goods receiving references open PO lines.",
      ],
    },
    receiving: {
      purpose: "Capture goods receipts against open PO quantities.",
      steps: [
        "Select an open PO with outstanding quantities.",
        "Receive specific lines or all outstanding lines.",
        "Mark PO complete when outstanding balance is zero.",
      ],
      mandatory: ["Purchase order selection"],
      dependencies: [
        "Depends on existing PO lines with unreceived quantity.",
        "Receipts drive stock and supplier invoice traceability.",
      ],
    },
    stock: {
      purpose: "Maintain stock code, UOM, quantity, and costing master data.",
      steps: [
        "Create or edit stock items with description and additional detail.",
        "Maintain UOM context for stock records.",
      ],
      mandatory: ["SKU", "Item description"],
      dependencies: [
        "Stock codes are reused in quote lines, PO lines, and job/job-card material lines.",
      ],
    },
    finance: {
      purpose: "Run bank, supplier invoice, customer invoice, and operational payment functions.",
      steps: [
        "Use finance tabs to work one function at a time.",
        "Create/maintain bank accounts and transaction records.",
        "Capture supplier/customer invoices and verify payments.",
      ],
      mandatory: ["Payment type and amount for operational payments"],
      dependencies: [
        "Supplier invoice options depend on supplier and GRN context.",
        "Customer receipt allocations require selected customer invoices.",
      ],
    },
    roadmap: {
      purpose: "Share upcoming product direction and capture enhancement demand.",
      steps: [
        "Owners review roadmap visibility and timelines.",
        "Submit enhancement requests with business detail and impact.",
        "Superusers can accept/reject and promote requests to roadmap items.",
      ],
      mandatory: ["Enhancement title and details when submitting requests"],
      dependencies: [
        "Roadmap maintenance actions require superuser privileges.",
      ],
    },
    support: {
      purpose: "Capture and track support issues with ticket conversation history.",
      steps: [
        "Create ticket with subject, priority, and issue description.",
        "Open ticket detail and add threaded messages.",
        "Resolve/close tickets as actions are completed.",
      ],
      mandatory: ["Subject", "Description"],
      dependencies: [
        "Reseller-linked companies route support communication to reseller support email.",
      ],
    },
    ops: {
      purpose: "Read-only operational query and visibility layer across entities.",
      steps: [
        "Select entity and optional entity record filter.",
        "Review list + detail panels for customer/supplier/stock context.",
      ],
      mandatory: ["Entity selection"],
      dependencies: [
        "Ops query results are scoped to active company and available transactional data.",
      ],
    },
    "platform-admin": {
      purpose: "Superuser administration workspace for SaaS tenant and user governance.",
      steps: [
        "Use list sections to select the record type to maintain.",
        "Open the dedicated maintenance panel below each list and process edits/decisions there.",
        "In User Maintenance, manage company access matrix and set one default company per user.",
        "In Reseller Partners, maintain linked-company matrix and default company context for the reseller user.",
        "Run subscription billing and enforce hold/grace controls from company maintenance.",
      ],
      mandatory: [
        "Company name for company updates",
        "User role for user updates",
        "Decision action for pending onboarding/access/reseller requests",
      ],
      dependencies: [
        "Platform Admin screen requires superuser access.",
        "Onboarding approval creates company/subscription and activates owner membership.",
      ],
    },
  };

  const listFilterCapabilities = {
    customers: { customer: true, status: false, date: false, job: false, supplier: false, sku: false },
    "work-requests": { customer: true, status: true, date: false, job: true, supplier: false, sku: false },
    quotes: { customer: true, status: true, date: false, job: true, supplier: false, sku: false },
    jobs: { customer: true, status: true, date: false, job: true, supplier: false, sku: false },
    invoices: { customer: true, status: true, date: true, job: true, supplier: false, sku: false },
    suppliers: { customer: false, status: true, date: false, job: false, supplier: true, sku: false },
    "purchase-orders": { customer: false, status: true, date: true, job: true, supplier: true, sku: false },
    receiving: { customer: false, status: true, date: true, job: true, supplier: true, sku: false },
    stock: { customer: false, status: true, date: false, job: false, supplier: false, sku: true },
  };

  function qs(sel) {
    return document.querySelector(sel);
  }

  function qsa(sel) {
    return Array.from(document.querySelectorAll(sel));
  }

  function getCookie(name) {
    const cookies = document.cookie ? document.cookie.split(";") : [];
    for (const cookie of cookies) {
      const c = cookie.trim();
      if (c.startsWith(name + "=")) {
        return decodeURIComponent(c.substring(name.length + 1));
      }
    }
    return "";
  }

  async function api(url, options = {}) {
    const method = options.method || "GET";
    const headers = { Accept: "application/json" };
    const fetchOptions = {
      method,
      credentials: "same-origin",
      headers,
    };

    if (options.data !== undefined) {
      headers["Content-Type"] = "application/json";
      fetchOptions.body = JSON.stringify(options.data);
    }

    if (method !== "GET" && method !== "HEAD") {
      const csrf = getCookie("csrftoken");
      if (csrf) {
        headers["X-CSRFToken"] = csrf;
      }
    }

    if (!options.skipCompanyHeader && state.company && state.company.id) {
      headers["X-Company-Id"] = String(state.company.id);
    }

    const response = await fetch(url, fetchOptions);
    const contentType = response.headers.get("content-type") || "";
    const hasJson = contentType.includes("application/json");
    const payload = hasJson ? await response.json() : null;

    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      if (payload) {
        if (payload.detail) {
          detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail);
        } else {
          detail = JSON.stringify(payload);
        }
      }
      throw new Error(detail);
    }

    return payload;
  }

  async function listApi(url) {
    const data = await api(url);
    if (!data) {
      return [];
    }
    if (Array.isArray(data)) {
      return data;
    }
    if (Array.isArray(data.results)) {
      return data.results;
    }
    return [];
  }

  function asSinglePayload(data) {
    if (!data) {
      return null;
    }
    if (Array.isArray(data)) {
      return data[0] || null;
    }
    if (Array.isArray(data.results)) {
      return data.results[0] || null;
    }
    return data;
  }

  function showFlash(message, type = "info") {
    const box = qs("#tbFlash");
    if (!box) {
      return;
    }
    box.hidden = false;
    box.textContent = message;
    box.style.borderColor = type === "error" ? "#d88f80" : "#d5bd94";
    box.style.background = type === "error" ? "#ffe9e4" : "#fff4de";
    window.clearTimeout(showFlash._timer);
    showFlash._timer = window.setTimeout(() => {
      box.hidden = true;
    }, 4200);
  }

  function money(value) {
    if (value === null || value === undefined || value === "") {
      return "0.00";
    }
    const num = Number(value);
    if (Number.isNaN(num)) {
      return String(value);
    }
    return num.toFixed(2);
  }

  function esc(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function setOptions(selector, items, config = {}) {
    const el = typeof selector === "string" ? qs(selector) : selector;
    if (!el) {
      return;
    }
    const valueKey = config.valueKey || "id";
    const label = config.label || ((item) => item.name || item.title || item.number || item.id);
    const includeBlank = config.includeBlank !== false;
    const blankText = config.blankText || "--";

    const options = [];
    if (includeBlank) {
      options.push(`<option value="">${esc(blankText)}</option>`);
    }
    for (const item of items) {
      const val = item[valueKey];
      options.push(`<option value="${esc(val)}">${esc(label(item))}</option>`);
    }
    el.innerHTML = options.join("");
  }

  function toLabelCase(value) {
    return String(value || "")
      .replaceAll("_", " ")
      .replace(/\b\w/g, (m) => m.toUpperCase());
  }

  function getListFilterForm(listKey) {
    return qs(`[data-list-filter="${listKey}"]`);
  }

  function getListFilterField(listKey, field) {
    const form = getListFilterForm(listKey);
    if (!form) {
      return null;
    }
    return form.querySelector(`[data-filter-field="${field}"]`);
  }

  function setSelectOptionsPreserve(el, items, config = {}) {
    if (!el) {
      return;
    }
    const previous = el.value;
    setOptions(el, items, config);
    if (previous) {
      el.value = previous;
      if (el.value !== previous) {
        el.value = "";
      }
    }
  }

  function applyListFilterCapabilities() {
    qsa("[data-list-filter]").forEach((form) => {
      const listKey = form.dataset.listFilter || "";
      const caps = listFilterCapabilities[listKey] || {};
      const fieldMap = {
        customer: Boolean(caps.customer),
        status: Boolean(caps.status),
        date_from: Boolean(caps.date),
        date_to: Boolean(caps.date),
        job: Boolean(caps.job),
        supplier: Boolean(caps.supplier),
        sku: Boolean(caps.sku),
      };
      for (const field of Object.keys(fieldMap)) {
        const input = form.querySelector(`[data-filter-field="${field}"]`);
        if (!input) {
          continue;
        }
        const enabled = fieldMap[field];
        input.disabled = !enabled;
        if (!enabled) {
          input.value = "";
        }
      }
    });
  }

  function hydrateListFilterReferenceOptions() {
    qsa("[data-list-filter]").forEach((form) => {
      setSelectOptionsPreserve(form.querySelector('[data-filter-field="customer"]'), state.customers, {
        label: (x) => x.name,
      });
      setSelectOptionsPreserve(form.querySelector('[data-filter-field="job"]'), state.jobs, {
        label: (x) => `${x.job_number || ("#" + x.id)} - ${x.title}`,
      });
      setSelectOptionsPreserve(form.querySelector('[data-filter-field="supplier"]'), state.suppliers, {
        label: (x) => x.name,
      });
      setSelectOptionsPreserve(form.querySelector('[data-filter-field="sku"]'), state.stockItems, {
        valueKey: "sku",
        label: (x) => `${x.sku} - ${x.name}`,
      });
    });
  }

  function hydrateListStatusFilter(listKey, rows, statusResolver) {
    const statusEl = getListFilterField(listKey, "status");
    if (!statusEl || statusEl.disabled) {
      return;
    }
    const previous = statusEl.value;
    const statuses = Array.from(
      new Set(
        (rows || [])
          .map((row) => statusResolver(row))
          .filter((value) => value !== null && value !== undefined && String(value).trim() !== "")
          .map((value) => String(value))
      )
    );
    const options = statuses.map((value) => ({ value, label: toLabelCase(value) }));
    setOptions(statusEl, options, { valueKey: "value", label: (x) => x.label });
    if (previous) {
      statusEl.value = previous;
      if (statusEl.value !== previous) {
        statusEl.value = "";
      }
    }
  }

  function toDateOnly(value) {
    if (!value) {
      return "";
    }
    const text = String(value);
    if (/^\d{4}-\d{2}-\d{2}/.test(text)) {
      return text.slice(0, 10);
    }
    const parsed = new Date(text);
    if (Number.isNaN(parsed.getTime())) {
      return "";
    }
    const pad = (n) => String(n).padStart(2, "0");
    return `${parsed.getFullYear()}-${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())}`;
  }

  function displayDate(value) {
    return toDateOnly(value) || "-";
  }

  function resolveCustomerIdFromJob(jobId) {
    if (!jobId) {
      return "";
    }
    const job = state.jobs.find((x) => String(x.id) === String(jobId));
    return job && job.customer ? String(job.customer) : "";
  }

  function resolveListRowValues(listKey, row) {
    let customerId = row.customer || row.customer_id || "";
    let supplierId = row.supplier || row.supplier_id || "";
    let jobId = row.job || row.job_id || "";
    let statusValue = row.status || "";
    let skuValue = row.sku || "";
    let dateValue =
      row.created_at ||
      row.captured_at ||
      row.issued_at ||
      row.sent_at ||
      row.updated_at ||
      row.expected_delivery_date ||
      "";

    if (listKey === "customers") {
      customerId = row.id;
      if (typeof row.is_active === "boolean") {
        statusValue = row.is_active ? "active" : "inactive";
      }
    } else if (listKey === "suppliers") {
      supplierId = row.id;
      if (typeof row.is_active === "boolean") {
        statusValue = row.is_active ? "active" : "inactive";
      }
    } else if (listKey === "stock") {
      skuValue = row.sku || "";
      if (typeof row.is_active === "boolean") {
        statusValue = row.is_active ? "active" : "inactive";
      }
    } else if (listKey === "jobs") {
      jobId = row.id;
    } else if (listKey === "invoices") {
      dateValue = row.issued_at || row.created_at || "";
      if (!customerId && jobId) {
        customerId = resolveCustomerIdFromJob(jobId);
      }
    } else if (listKey === "quotes") {
      if (!customerId && jobId) {
        customerId = resolveCustomerIdFromJob(jobId);
      }
    } else if (listKey === "purchase-orders") {
      if (!customerId && jobId) {
        customerId = resolveCustomerIdFromJob(jobId);
      }
    } else if (listKey === "receiving") {
      dateValue = row.captured_at || row.created_at || "";
      if (!jobId && row.purchase_order) {
        const po = state.purchaseOrders.find((x) => String(x.id) === String(row.purchase_order));
        if (po) {
          jobId = po.job || "";
          if (!supplierId) {
            supplierId = po.supplier || "";
          }
        }
      }
      if (!customerId && jobId) {
        customerId = resolveCustomerIdFromJob(jobId);
      }
    } else if (listKey === "work-requests") {
      dateValue = row.created_at || row.acknowledged_at || "";
    }

    return {
      customerId: customerId ? String(customerId) : "",
      statusValue: statusValue ? String(statusValue) : "",
      dateValue: dateValue ? String(dateValue) : "",
      jobId: jobId ? String(jobId) : "",
      supplierId: supplierId ? String(supplierId) : "",
      skuValue: skuValue ? String(skuValue) : "",
    };
  }

  function getListFilterSelections(listKey) {
    const customer = (getListFilterField(listKey, "customer") || {}).value || "";
    const status = (getListFilterField(listKey, "status") || {}).value || "";
    const dateFrom = (getListFilterField(listKey, "date_from") || {}).value || "";
    const dateTo = (getListFilterField(listKey, "date_to") || {}).value || "";
    const job = (getListFilterField(listKey, "job") || {}).value || "";
    const supplier = (getListFilterField(listKey, "supplier") || {}).value || "";
    const sku = (getListFilterField(listKey, "sku") || {}).value || "";
    return { customer, status, dateFrom, dateTo, job, supplier, sku };
  }

  function rowMatchesListFilters(listKey, row) {
    const caps = listFilterCapabilities[listKey] || {};
    const selected = getListFilterSelections(listKey);
    const values = resolveListRowValues(listKey, row);

    if (caps.customer && selected.customer && values.customerId !== String(selected.customer)) {
      return false;
    }
    if (caps.status && selected.status && values.statusValue.toLowerCase() !== String(selected.status).toLowerCase()) {
      return false;
    }
    if (caps.job && selected.job && values.jobId !== String(selected.job)) {
      return false;
    }
    if (caps.supplier && selected.supplier && values.supplierId !== String(selected.supplier)) {
      return false;
    }
    if (caps.sku && selected.sku && values.skuValue.toLowerCase() !== String(selected.sku).toLowerCase()) {
      return false;
    }
    if (caps.date && (selected.dateFrom || selected.dateTo)) {
      const rowDate = toDateOnly(values.dateValue);
      if (selected.dateFrom && (!rowDate || rowDate < selected.dateFrom)) {
        return false;
      }
      if (selected.dateTo && (!rowDate || rowDate > selected.dateTo)) {
        return false;
      }
    }
    return true;
  }

  function getListFilteredRows(listKey, rows, statusResolver) {
    const safeRows = rows || [];
    hydrateListStatusFilter(listKey, safeRows, statusResolver || ((row) => row.status || ""));
    return safeRows.filter((row) => rowMatchesListFilters(listKey, row));
  }

  function renderTable(selector, columns, rows, actionsBuilder) {
    const table = qs(selector);
    if (!table) {
      return;
    }

    const header = `<thead><tr>${columns.map((c) => `<th>${esc(c.title)}</th>`).join("")}${actionsBuilder ? "<th>Actions</th>" : ""}</tr></thead>`;
    const bodyRows = rows.map((row) => {
      const tds = columns.map((c) => `<td>${esc(c.value(row))}</td>`).join("");
      const actions = actionsBuilder ? `<td>${actionsBuilder(row) || ""}</td>` : "";
      return `<tr>${tds}${actions}</tr>`;
    }).join("");

    table.innerHTML = `${header}<tbody>${bodyRows || "<tr><td colspan='99'>No records</td></tr>"}</tbody>`;
  }

  function bindNav() {
    qsa(".tb-nav").forEach((btn) => {
      btn.addEventListener("click", () => {
        activateScreen(btn.dataset.screen);
      });
    });

    qsa("[data-go]").forEach((btn) => {
      btn.addEventListener("click", () => activateScreen(btn.dataset.go));
    });
  }

  function activateScreen(screen) {
    const current = qsa(".tb-screen").find((sec) => !sec.hidden);
    if (current && current.dataset && current.dataset.screen && current.dataset.screen !== screen) {
      state.previousScreen = current.dataset.screen;
    }
    qsa(".tb-nav").forEach((b) => b.classList.toggle("is-active", b.dataset.screen === screen));
    qsa(".tb-screen").forEach((sec) => {
      sec.hidden = sec.dataset.screen !== screen;
    });
    const tuple = screenMeta[screen] || ["TradeBox", ""];
    const title = tuple[0];
    const subtitle = tuple[1];
    const titleEl = qs("#screenTitle");
    const subEl = qs("#screenSubtitle");
    if (titleEl) {
      titleEl.textContent = title;
    }
    if (subEl) {
      subEl.textContent = subtitle;
    }
  }

  function getActiveScreenName() {
    const active = qsa(".tb-screen").find((sec) => !sec.hidden);
    return active && active.dataset ? active.dataset.screen : "dashboard";
  }

  function closeHelpModal() {
    const modal = qs("#helpModal");
    if (modal) {
      modal.hidden = true;
    }
  }

  function buildHelpMarkup(entry) {
    if (!entry) {
      return "<p>No help content available for this screen yet.</p>";
    }
    if (typeof entry === "string") {
      return `<p>${esc(entry)}</p>`;
    }
    const sections = [];
    if (entry.purpose) {
      sections.push(`<p><strong>Purpose:</strong> ${esc(entry.purpose)}</p>`);
    }
    if (Array.isArray(entry.steps) && entry.steps.length) {
      sections.push(
        `<p><strong>How To Use:</strong></p><ul>${entry.steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
      );
    }
    if (Array.isArray(entry.mandatory) && entry.mandatory.length) {
      sections.push(
        `<p><strong>Mandatory Entries:</strong></p><ul>${entry.mandatory.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
      );
    }
    if (Array.isArray(entry.dependencies) && entry.dependencies.length) {
      sections.push(
        `<p><strong>Dependencies:</strong></p><ul>${entry.dependencies.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
      );
    }
    return sections.join("");
  }

  function openHelpModal() {
    const screen = getActiveScreenName();
    const meta = screenMeta[screen] || ["Help", ""];
    const title = qs("#helpModalTitle");
    const body = qs("#helpModalBody");
    const modal = qs("#helpModal");
    if (!title || !body || !modal) {
      return;
    }
    title.textContent = `${meta[0]} Help`;
    body.innerHTML = buildHelpMarkup(helpContent[screen]);
    modal.hidden = false;
  }

  function togglePanel(selector, visible) {
    const el = qs(selector);
    if (!el) {
      return;
    }
    el.hidden = !visible;
  }

  function clearCustomerEditMode() {
    const form = qs("#customerForm");
    if (form) {
      form.reset();
    }
    const editId = qs("#customerEditId");
    if (editId) {
      editId.value = "";
    }
    const title = qs("#customerEditorTitle");
    if (title) {
      title.textContent = "Add Customer";
    }
    const saveBtn = qs("#customerSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Save Customer";
    }
    togglePanel("#customerEditorPanel", false);
  }

  function setCustomerFormForEdit(item) {
    const form = qs("#customerForm");
    if (!form || !item) {
      return;
    }
    const editId = qs("#customerEditId");
    if (editId) {
      editId.value = item.id;
    }
    const title = qs("#customerEditorTitle");
    if (title) {
      title.textContent = `Edit Customer: ${item.name}`;
    }
    const saveBtn = qs("#customerSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Update Customer";
    }
    const fieldMap = {
      name: item.name || "",
      email: item.email || "",
      phone: item.phone || "",
      city: item.city || "",
      address_line1: item.address_line1 || "",
      country: item.country || "",
      notes: item.notes || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    toggleSection("#customerEditorPanel", true);
  }

  function clearSupplierEditMode() {
    const form = qs("#supplierForm");
    if (form) {
      form.reset();
    }
    const editId = qs("#supplierEditId");
    if (editId) {
      editId.value = "";
    }
    const title = qs("#supplierEditorTitle");
    if (title) {
      title.textContent = "Add Supplier";
    }
    const saveBtn = qs("#supplierSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Save Supplier";
    }
    togglePanel("#supplierEditorPanel", false);
  }

  function setSupplierFormForEdit(item) {
    const form = qs("#supplierForm");
    if (!form || !item) {
      return;
    }
    const editId = qs("#supplierEditId");
    if (editId) {
      editId.value = item.id;
    }
    const title = qs("#supplierEditorTitle");
    if (title) {
      title.textContent = `Edit Supplier: ${item.name}`;
    }
    const saveBtn = qs("#supplierSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Update Supplier";
    }
    const fieldMap = {
      name: item.name || "",
      contact_person: item.contact_person || "",
      email: item.email || "",
      phone: item.phone || "",
      payment_terms: item.payment_terms || "",
      currency: item.currency || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    toggleSection("#supplierEditorPanel", true);
  }

  function clearWorkRequestEditMode() {
    const form = qs("#workRequestForm");
    if (form) {
      form.reset();
    }
    const editId = qs("#workRequestEditId");
    if (editId) {
      editId.value = "";
    }
    const title = qs("#workRequestEditorTitle");
    if (title) {
      title.textContent = "Create Work Request";
    }
    const saveBtn = qs("#workRequestSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Create Request";
    }
    togglePanel("#workRequestEditorPanel", false);
  }

  function setWorkRequestFormForEdit(item) {
    const form = qs("#workRequestForm");
    if (!form || !item) {
      return;
    }
    const editId = qs("#workRequestEditId");
    if (editId) {
      editId.value = item.id;
    }
    const title = qs("#workRequestEditorTitle");
    if (title) {
      title.textContent = `Edit Work Request: ${item.title}`;
    }
    const saveBtn = qs("#workRequestSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Update Request";
    }
    const fieldMap = {
      customer: item.customer || "",
      title: item.title || "",
      description: item.description || "",
      location: item.location || "",
      preferred_contact: item.preferred_contact || "email",
      preferred_start_date: item.preferred_start_date || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    toggleSection("#workRequestEditorPanel", true);
  }

  function clearQuoteEditMode() {
    const form = qs("#quoteForm");
    if (form) {
      form.reset();
    }
    const editId = qs("#quoteEditId");
    if (editId) {
      editId.value = "";
    }
    const title = qs("#quoteCreateTitle");
    if (title) {
      title.textContent = "Create Quote";
    }
    const saveBtn = qs("#quoteSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Create Quote";
    }
    togglePanel("#quoteCreatePanel", false);
  }

  function setQuoteFormForEdit(item) {
    const form = qs("#quoteForm");
    if (!form || !item) {
      return;
    }
    const editId = qs("#quoteEditId");
    if (editId) {
      editId.value = item.id;
    }
    const title = qs("#quoteCreateTitle");
    if (title) {
      title.textContent = `Edit Quote ${item.number}`;
    }
    const saveBtn = qs("#quoteSaveBtn");
    if (saveBtn) {
      saveBtn.textContent = "Update Quote";
    }
    const fieldMap = {
      customer: item.customer || "",
      job: item.job || "",
      work_request: item.work_request || "",
      currency: item.currency || "",
      tax_rate: money(item.tax_rate || "0.00"),
      markup_type: item.markup_type || "none",
      markup_value: money(item.markup_value || "0.00"),
      discount_amount: money(item.discount_amount || "0.00"),
      notes: item.notes || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    toggleSection("#quoteCreatePanel", true);
  }

  function asDateTimeLocal(v) {
    if (!v) {
      return "";
    }
    try {
      const d = new Date(v);
      const p = (n) => String(n).padStart(2, "0");
      return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
    } catch (_err) {
      return "";
    }
  }

  function clearJobEditMode() {
    const form = qs("#jobForm");
    if (form) {
      form.reset();
    }
    const id = qs("#jobEditId");
    if (id) {
      id.value = "";
    }
    const title = qs("#jobEditorTitle");
    if (title) {
      title.textContent = "Edit Job";
    }
    togglePanel("#jobEditorPanel", false);
  }

  function setJobFormForEdit(item) {
    const form = qs("#jobForm");
    if (!form || !item) {
      return;
    }
    const id = qs("#jobEditId");
    if (id) {
      id.value = item.id;
    }
    const title = qs("#jobEditorTitle");
    if (title) {
      title.textContent = `Edit Job: ${item.job_number || ("#" + item.id)}`;
    }
    const fieldMap = {
      customer: item.customer || "",
      title: item.title || "",
      description: item.description || "",
      status: item.status || "new",
      scheduled_start: asDateTimeLocal(item.scheduled_start),
      scheduled_end: asDateTimeLocal(item.scheduled_end),
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    const jlJobSel = qs("#jlJobSelect");
    if (jlJobSel) {
      jlJobSel.value = item.id;
    }
    state.selectedJobLineJobId = String(item.id);
    const jcJob = qs("#jcJob");
    if (jcJob) {
      jcJob.value = item.id;
    }
    toggleSection("#jobEditorPanel", true);
    toggleSection("#jobLinesPanel", true);
    toggleSection("#jobTeamPanel", true);
  }

  function clearPoEditMode() {
    const form = qs("#poForm");
    if (form) {
      form.reset();
    }
    const id = qs("#poEditId");
    if (id) {
      id.value = "";
    }
    const title = qs("#poCreateTitle");
    if (title) {
      title.textContent = "Create Purchase Order";
    }
    const save = qs("#poSaveBtn");
    if (save) {
      save.textContent = "Create PO";
    }
    togglePanel("#poCreatePanel", false);
  }

  function setPoFormForEdit(item) {
    const form = qs("#poForm");
    if (!form || !item) {
      return;
    }
    const id = qs("#poEditId");
    if (id) {
      id.value = item.id;
    }
    const title = qs("#poCreateTitle");
    if (title) {
      title.textContent = `Edit Purchase Order: ${item.po_number || ("#" + item.id)}`;
    }
    const save = qs("#poSaveBtn");
    if (save) {
      save.textContent = "Update PO";
    }
    const fieldMap = {
      supplier: item.supplier || "",
      status: item.status || "draft",
      currency: item.currency || "",
      job: item.job || "",
      expected_delivery_date: item.expected_delivery_date || "",
      notes: item.notes || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    const polPo = qs("#polPo");
    if (polPo) {
      polPo.value = item.id;
    }
    state.selectedPoMaintainId = String(item.id);
    toggleSection("#poCreatePanel", true);
    toggleSection("#poLinePanel", true);
  }

  function toggleOpsDetailByEntity(entity) {
    togglePanel("#opsCustomerDetail", entity === "customers");
    togglePanel("#opsSupplierDetail", entity === "suppliers");
    togglePanel("#opsStockDetail", entity === "stock-items");
    togglePanel("#opsEntityListPanel", !["customers", "suppliers", "stock-items"].includes(entity));
  }

  function opsEntityUsesRecord(entity) {
    return [
      "customers",
      "suppliers",
      "stock-items",
      "jobs",
      "quotes",
      "purchase-orders",
      "good-receivings",
      "invoices",
      "payments",
      "bank-accounts",
    ].includes(entity);
  }

  function getOpsRecordOptions(entity) {
    if (entity === "customers") {
      return {
        rows: state.customers,
        label: (x) => x.name,
        selected: state.selectedCustomerVisibilityId || "",
      };
    }
    if (entity === "suppliers") {
      return {
        rows: state.suppliers,
        label: (x) => x.name,
        selected: state.selectedSupplierVisibilityId || "",
      };
    }
    if (entity === "stock-items") {
      return {
        rows: state.stockItems,
        label: (x) => `${x.sku} - ${x.name}`,
        selected: state.selectedStockVisibilityId || "",
      };
    }
    if (entity === "jobs") {
      return {
        rows: state.jobs,
        label: (x) => `${x.job_number || ("#" + x.id)} - ${x.title}`,
        selected: "",
      };
    }
    if (entity === "quotes") {
      return {
        rows: state.quotes,
        label: (x) => `${x.number} (${x.status || "draft"})`,
        selected: "",
      };
    }
    if (entity === "purchase-orders") {
      return {
        rows: state.purchaseOrders,
        label: (x) => `${x.po_number || ("#" + x.id)} (${x.status || "-"})`,
        selected: "",
      };
    }
    if (entity === "good-receivings") {
      return {
        rows: state.goodReceivings,
        label: (x) => `GR #${x.id} (${x.status || "-"})`,
        selected: "",
      };
    }
    if (entity === "invoices") {
      return {
        rows: state.invoices,
        label: (x) => `${x.number || ("#" + x.id)} (${x.status || "-"})`,
        selected: "",
      };
    }
    if (entity === "payments") {
      return {
        rows: state.payments,
        label: (x) => `Payment #${x.id} (${x.payment_type || "-"})`,
        selected: "",
      };
    }
    if (entity === "bank-accounts") {
      return {
        rows: state.bankAccounts,
        label: (x) => `${x.name} (${money(x.balance)})`,
        selected: "",
      };
    }
    return {
      rows: [],
      label: (x) => x.name || x.id,
      selected: "",
    };
  }

  function setOpsEntitySelection(entity, recordId = "") {
    const entitySel = qs("#opsEntity");
    if (entitySel) {
      entitySel.value = entity;
    }
    hydrateOpsEntityRecordOptions();
    const recordSel = qs("#opsEntityRecord");
    if (recordSel && recordId) {
      recordSel.value = String(recordId);
      if (recordSel.value !== String(recordId)) {
        recordSel.value = "";
      }
    }
    if (entity === "customers") {
      state.selectedCustomerVisibilityId = recordSel ? recordSel.value : String(recordId || "");
    } else if (entity === "suppliers") {
      state.selectedSupplierVisibilityId = recordSel ? recordSel.value : String(recordId || "");
    } else if (entity === "stock-items") {
      state.selectedStockVisibilityId = recordSel ? recordSel.value : String(recordId || "");
    }
    toggleOpsDetailByEntity(entity);
  }

  function filterOpsRowsByRecord(entity, rows, recordId) {
    if (!recordId) {
      return rows;
    }
    const target = String(recordId);
    return (rows || []).filter((row) => {
      if (row && row.id !== undefined && String(row.id) === target) {
        return true;
      }
      if (entity === "quotes" && row && row.quote_id !== undefined && String(row.quote_id) === target) {
        return true;
      }
      if (entity === "jobs" && row && row.job_id !== undefined && String(row.job_id) === target) {
        return true;
      }
      if (entity === "purchase-orders" && row && row.purchase_order_id !== undefined && String(row.purchase_order_id) === target) {
        return true;
      }
      if (entity === "good-receivings" && row && row.good_receiving_id !== undefined && String(row.good_receiving_id) === target) {
        return true;
      }
      if (entity === "invoices" && row && row.invoice_id !== undefined && String(row.invoice_id) === target) {
        return true;
      }
      if (entity === "payments" && row && row.payment_id !== undefined && String(row.payment_id) === target) {
        return true;
      }
      if (entity === "bank-accounts" && row && row.bank_account_id !== undefined && String(row.bank_account_id) === target) {
        return true;
      }
      return false;
    });
  }

  function restrictOpsRowsToVisibleEntityOptions(entity, rows) {
    const config = getOpsRecordOptions(entity);
    const allowedIds = new Set((config.rows || []).map((row) => String(row.id)));
    if (!allowedIds.size) {
      return rows || [];
    }
    return (rows || []).filter((row) => {
      if (row && row.id !== undefined) {
        return allowedIds.has(String(row.id));
      }
      if (entity === "quotes" && row && row.quote_id !== undefined) {
        return allowedIds.has(String(row.quote_id));
      }
      if (entity === "jobs" && row && row.job_id !== undefined) {
        return allowedIds.has(String(row.job_id));
      }
      if (entity === "purchase-orders" && row && row.purchase_order_id !== undefined) {
        return allowedIds.has(String(row.purchase_order_id));
      }
      if (entity === "good-receivings" && row && row.good_receiving_id !== undefined) {
        return allowedIds.has(String(row.good_receiving_id));
      }
      if (entity === "invoices" && row && row.invoice_id !== undefined) {
        return allowedIds.has(String(row.invoice_id));
      }
      if (entity === "payments" && row && row.payment_id !== undefined) {
        return allowedIds.has(String(row.payment_id));
      }
      if (entity === "bank-accounts" && row && row.bank_account_id !== undefined) {
        return allowedIds.has(String(row.bank_account_id));
      }
      return false;
    });
  }

  async function loadOpsEntityData() {
    const entity = (qs("#opsEntity") || {}).value || "customers";
    const recordSel = qs("#opsEntityRecord");
    const selectedRecordId = recordSel ? recordSel.value : "";
    toggleOpsDetailByEntity(entity);

    if (entity === "customers") {
      state.selectedCustomerVisibilityId = selectedRecordId;
      await refreshCustomerVisibility();
      return;
    }
    if (entity === "suppliers") {
      state.selectedSupplierVisibilityId = selectedRecordId;
      await refreshSupplierVisibility();
      return;
    }
    if (entity === "stock-items") {
      state.selectedStockVisibilityId = selectedRecordId;
      await refreshStockVisibility();
      return;
    }

    try {
      const rows = await listApi(`/api/ops/${entity}/`);
      const safeRows = restrictOpsRowsToVisibleEntityOptions(entity, rows);
      renderOpsTable(filterOpsRowsByRecord(entity, safeRows, selectedRecordId));
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  function hydrateOpsEntityRecordOptions() {
    const entitySel = qs("#opsEntity");
    const recordWrap = qs("#opsEntityRecordWrap");
    const recordSel = qs("#opsEntityRecord");
    if (!entitySel || !recordWrap || !recordSel) {
      return;
    }
    const entity = entitySel.value || "customers";
    const needsRecord = opsEntityUsesRecord(entity);
    recordWrap.hidden = !needsRecord;
    if (!needsRecord) {
      recordSel.innerHTML = "";
      return;
    }

    const config = getOpsRecordOptions(entity);
    setOptions(recordSel, config.rows, { label: config.label, blankText: "-- Select --" });
    if (config.selected) {
      recordSel.value = String(config.selected);
      if (recordSel.value !== String(config.selected)) {
        recordSel.value = "";
      }
    }
  }

  function toggleSection(panelSelector, show) {
    togglePanel(panelSelector, show);
    if (show) {
      const el = qs(panelSelector);
      if (el && typeof el.scrollIntoView === "function") {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }
  }

  const platformAdminEditorPanels = [
    "#platformCompanyEditorPanel",
    "#platformOnboardingEditorPanel",
    "#platformUserEditorPanel",
    "#platformAccessEditorPanel",
    "#platformResellerEditorPanel",
  ];

  function hidePlatformAdminEditors(exceptPanel) {
    platformAdminEditorPanels.forEach((panel) => {
      if (panel !== exceptPanel) {
        togglePanel(panel, false);
      }
    });
  }

  function openPlatformAdminEditor(panel) {
    hidePlatformAdminEditors(panel);
    toggleSection(panel, true);
  }

  function clearPlatformCompanyEditor() {
    state.platformCompanyDetail = null;
    const form = qs("#platformCompanyForm");
    if (form) {
      form.reset();
    }
    const idEl = qs("#platformCompanyEditId");
    if (idEl) {
      idEl.value = "";
    }
    const summary = qs("#platformCompanyEditorSummary");
    if (summary) {
      summary.textContent = "Select a company record to maintain.";
    }
    const title = qs("#platformCompanyEditorTitle");
    if (title) {
      title.textContent = "Company Record";
    }
    togglePanel("#platformCompanyEditorPanel", false);
  }

  function setPlatformCompanyEditor(company) {
    if (!company) {
      clearPlatformCompanyEditor();
      return;
    }
    state.platformCompanyDetail = company;
    const form = qs("#platformCompanyForm");
    if (!form) {
      return;
    }
    const idEl = qs("#platformCompanyEditId");
    if (idEl) {
      idEl.value = String(company.id || "");
    }
    const fieldMap = {
      name: company.name || "",
      country: company.country || "",
      subscription_status: company.subscription_status || "active",
      lock_reason: company.lock_reason || "",
    };
    Object.keys(fieldMap).forEach((key) => {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    });
    const locked = qs("#platformCompanyIsLocked");
    if (locked) {
      locked.checked = Boolean(company.is_locked);
    }
    const summary = qs("#platformCompanyEditorSummary");
    if (summary) {
      summary.textContent =
        `Company #${company.id} | Type: ${company.is_platform_owner ? "Platform Owner" : "Customer"} | ` +
        `Operational: ${company.operational_status || "-"} | Created: ${displayDate(company.created_at)}`;
    }
    const title = qs("#platformCompanyEditorTitle");
    if (title) {
      title.textContent = `Company Record: ${company.name || "#" + company.id}`;
    }
    const graceBtn = qs("#platformCompanyGraceBtn");
    if (graceBtn) {
      graceBtn.disabled = Boolean(company.is_platform_owner);
    }
    openPlatformAdminEditor("#platformCompanyEditorPanel");
  }

  function clearPlatformOnboardingEditor() {
    state.platformOnboardingDetail = null;
    const form = qs("#platformOnboardingForm");
    if (form) {
      form.reset();
    }
    const idEl = qs("#platformOnboardingEditId");
    if (idEl) {
      idEl.value = "";
    }
    const summary = qs("#platformOnboardingEditorSummary");
    if (summary) {
      summary.textContent = "Select a pending onboarding request to review and process.";
    }
    const title = qs("#platformOnboardingEditorTitle");
    if (title) {
      title.textContent = "Pending Company Registration Record";
    }
    togglePanel("#platformOnboardingEditorPanel", false);
  }

  function setPlatformOnboardingEditor(requestRow) {
    if (!requestRow) {
      clearPlatformOnboardingEditor();
      return;
    }
    state.platformOnboardingDetail = requestRow;
    const form = qs("#platformOnboardingForm");
    if (!form) {
      return;
    }
    const idEl = qs("#platformOnboardingEditId");
    if (idEl) {
      idEl.value = String(requestRow.id || "");
    }
    const subReq = requestRow.subscription_request || {};
    const fieldMap = {
      company_name: requestRow.company_name || "",
      country: requestRow.country || "",
      notes: requestRow.notes || "",
      plan_code: subReq.plan_code || "starter",
      monthly_fee: subReq.monthly_fee || "",
      billing_contact_email: subReq.billing_contact_email || "",
      payment_method_brand: subReq.payment_method_brand || "",
      payment_method_last4: subReq.payment_method_last4 || "",
      reseller_partner_id: subReq.reseller_partner_id || "",
      decision_notes: requestRow.decision_notes || "",
    };
    Object.keys(fieldMap).forEach((key) => {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    });
    const autoInvoicing = qs("#platformOnboardingAutoInvoicing");
    if (autoInvoicing) {
      autoInvoicing.checked = Boolean(subReq.auto_invoicing_enabled);
    }
    const autoPayment = qs("#platformOnboardingAutoPayment");
    if (autoPayment) {
      autoPayment.checked = Boolean(subReq.auto_payment_enabled);
    }
    const isPending = (requestRow.status || "") === "pending";
    const approveBtn = qs("#platformOnboardingApproveBtn");
    const rejectBtn = qs("#platformOnboardingRejectBtn");
    if (approveBtn) {
      approveBtn.disabled = !isPending;
    }
    if (rejectBtn) {
      rejectBtn.disabled = !isPending;
    }
    const summary = qs("#platformOnboardingEditorSummary");
    if (summary) {
      summary.textContent =
        `Request #${requestRow.id} | Requested By: ${requestRow.requested_by_email || "-"} | ` +
        `Status: ${requestRow.status || "pending"} | Created: ${displayDate(requestRow.created_at)}`;
    }
    const title = qs("#platformOnboardingEditorTitle");
    if (title) {
      title.textContent = `Pending Company Registration Record: ${requestRow.company_name || "#" + requestRow.id}`;
    }
    openPlatformAdminEditor("#platformOnboardingEditorPanel");
  }

  const membershipRoles = [
    { value: "owner", label: "Owner" },
    { value: "admin", label: "Admin" },
    { value: "staff", label: "Staff" },
    { value: "readonly", label: "Read-only" },
  ];

  function getSelectablePlatformCompanies() {
    return (state.platformCompanies || []).filter((row) => !row.is_platform_owner);
  }

  function buildMembershipRoleSelect(selectedRole, disabled) {
    return `<select data-user-membership-role ${disabled ? "disabled" : ""}>` +
      membershipRoles
        .map((role) => `<option value="${esc(role.value)}"${role.value === selectedRole ? " selected" : ""}>${esc(role.label)}</option>`)
        .join("") +
      `</select>`;
  }

  function renderPlatformUserCompanyAccessTable(user) {
    const table = qs("#platformUserCompanyAccessTable");
    if (!table) {
      return;
    }
    const companies = getSelectablePlatformCompanies();
    const membershipByCompany = {};
    (user && user.memberships ? user.memberships : []).forEach((membership) => {
      membershipByCompany[String(membership.company)] = membership;
    });
    const rows = companies.map((company) => {
      const membership = membershipByCompany[String(company.id)] || null;
      const isActive = Boolean(membership && membership.is_active);
      const isDefault = Boolean(membership && membership.is_active && membership.is_default);
      const roleValue = (membership && membership.role) || "staff";
      return (
        `<tr data-user-company-row data-company-id="${esc(company.id)}">` +
        `<td>${esc(company.name || "-")}</td>` +
        `<td>${esc(company.country || "-")}</td>` +
        `<td><input type="checkbox" data-user-membership-active ${isActive ? "checked" : ""}></td>` +
        `<td>${buildMembershipRoleSelect(roleValue, !isActive)}</td>` +
        `<td><input type="radio" name="platformUserDefaultCompanyRadio" data-user-membership-default ${isDefault ? "checked" : ""} ${isActive ? "" : "disabled"}></td>` +
        `</tr>`
      );
    });
    table.innerHTML =
      `<thead><tr><th>Company</th><th>Country</th><th>Has Access</th><th>Role</th><th>Default</th></tr></thead>` +
      `<tbody>${rows.join("") || "<tr><td colspan='5'>No companies available</td></tr>"}</tbody>`;

    const normalizeDefault = () => {
      const activeRows = qsa("#platformUserCompanyAccessTable [data-user-company-row]").filter((row) => {
        const activeInput = row.querySelector("[data-user-membership-active]");
        return Boolean(activeInput && activeInput.checked);
      });
      if (!activeRows.length) {
        return;
      }
      const selectedDefaults = activeRows.filter((row) => {
        const radio = row.querySelector("[data-user-membership-default]");
        return Boolean(radio && radio.checked);
      });
      if (!selectedDefaults.length) {
        const firstRadio = activeRows[0].querySelector("[data-user-membership-default]");
        if (firstRadio) {
          firstRadio.checked = true;
        }
      } else if (selectedDefaults.length > 1) {
        selectedDefaults.slice(1).forEach((row) => {
          const radio = row.querySelector("[data-user-membership-default]");
          if (radio) {
            radio.checked = false;
          }
        });
      }
    };

    qsa("#platformUserCompanyAccessTable [data-user-company-row]").forEach((row) => {
      const activeInput = row.querySelector("[data-user-membership-active]");
      const roleSelect = row.querySelector("[data-user-membership-role]");
      const radio = row.querySelector("[data-user-membership-default]");
      if (!activeInput || !roleSelect || !radio) {
        return;
      }
      activeInput.addEventListener("change", () => {
        const isActive = Boolean(activeInput.checked);
        roleSelect.disabled = !isActive;
        radio.disabled = !isActive;
        if (!isActive) {
          radio.checked = false;
        }
        normalizeDefault();
      });
      radio.addEventListener("change", () => {
        if (!radio.checked) {
          return;
        }
        qsa("#platformUserCompanyAccessTable [data-user-membership-default]").forEach((other) => {
          if (other !== radio) {
            other.checked = false;
          }
        });
      });
    });

    normalizeDefault();
  }

  function collectPlatformUserMembershipPayload() {
    const rows = qsa("#platformUserCompanyAccessTable [data-user-company-row]");
    const payload = rows.map((row) => {
      const companyId = Number(row.getAttribute("data-company-id"));
      const activeInput = row.querySelector("[data-user-membership-active]");
      const roleSelect = row.querySelector("[data-user-membership-role]");
      const radio = row.querySelector("[data-user-membership-default]");
      const isActive = Boolean(activeInput && activeInput.checked);
      const isDefault = Boolean(isActive && radio && radio.checked);
      return {
        company_id: companyId,
        role: ((roleSelect && roleSelect.value) || "staff").trim() || "staff",
        is_active: isActive,
        is_default: isDefault,
      };
    });
    const activeRows = payload.filter((row) => row.is_active);
    if (activeRows.length && !activeRows.some((row) => row.is_default)) {
      activeRows[0].is_default = true;
    }
    return payload;
  }

  function clearPlatformUserEditor() {
    state.platformUserDetail = null;
    const form = qs("#platformUserForm");
    if (form) {
      form.reset();
    }
    const idEl = qs("#platformUserEditId");
    if (idEl) {
      idEl.value = "";
    }
    renderTable("#platformUserCompanyAccessTable", [{ title: "Company Access", value: () => "No user selected" }], []);
    const summary = qs("#platformUserEditorSummary");
    if (summary) {
      summary.textContent = "Select a user record to maintain.";
    }
    const title = qs("#platformUserEditorTitle");
    if (title) {
      title.textContent = "User Record";
    }
    const toggleBtn = qs("#platformUserToggleActiveBtn");
    if (toggleBtn) {
      toggleBtn.textContent = "Activate / Deactivate";
      toggleBtn.dataset.active = "";
    }
    const saveAccessBtn = qs("#platformUserSaveAccessBtn");
    if (saveAccessBtn) {
      saveAccessBtn.disabled = true;
    }
    togglePanel("#platformUserEditorPanel", false);
  }

  function setPlatformUserEditor(user) {
    if (!user) {
      clearPlatformUserEditor();
      return;
    }
    state.platformUserDetail = user;
    const form = qs("#platformUserForm");
    if (!form) {
      return;
    }
    const idEl = qs("#platformUserEditId");
    if (idEl) {
      idEl.value = String(user.id || "");
    }
    const emailEl = qs("#platformUserEmail");
    if (emailEl) {
      emailEl.value = user.email || "";
    }
    const fullNameEl = form.querySelector('[name="full_name"]');
    if (fullNameEl) {
      fullNameEl.value = user.full_name || "";
    }
    const roleEl = form.querySelector('[name="role"]');
    if (roleEl) {
      roleEl.value = user.role || "staff";
    }
    const staffEl = qs("#platformUserIsStaff");
    if (staffEl) {
      staffEl.checked = Boolean(user.is_staff);
    }
    const activeEl = qs("#platformUserIsActive");
    if (activeEl) {
      activeEl.checked = Boolean(user.is_active);
    }
    renderPlatformUserCompanyAccessTable(user);
    const memberships = user.memberships || [];
    const activeMemberships = memberships.filter((membership) => membership.is_active);
    const summary = qs("#platformUserEditorSummary");
    if (summary) {
      summary.textContent =
        `User #${user.id} | Role: ${user.role || "-"} | Active: ${user.is_active ? "Yes" : "No"} | ` +
        `Company Access: ${activeMemberships.length} active / ${memberships.length} total`;
    }
    const title = qs("#platformUserEditorTitle");
    if (title) {
      title.textContent = `User Record: ${user.email || "#" + user.id}`;
    }
    const toggleBtn = qs("#platformUserToggleActiveBtn");
    if (toggleBtn) {
      toggleBtn.textContent = user.is_active ? "Deactivate User" : "Activate User";
      toggleBtn.dataset.active = user.is_active ? "1" : "0";
    }
    const saveAccessBtn = qs("#platformUserSaveAccessBtn");
    if (saveAccessBtn) {
      saveAccessBtn.disabled = false;
    }
    openPlatformAdminEditor("#platformUserEditorPanel");
  }

  function clearPlatformAccessEditor() {
    state.platformAccessDetail = null;
    const form = qs("#platformAccessRequestForm");
    if (form) {
      form.reset();
    }
    const idEl = qs("#platformAccessEditId");
    if (idEl) {
      idEl.value = "";
    }
    const summary = qs("#platformAccessEditorSummary");
    if (summary) {
      summary.textContent = "Select an access request to review and process.";
    }
    const title = qs("#platformAccessEditorTitle");
    if (title) {
      title.textContent = "Pending Access Request Record";
    }
    togglePanel("#platformAccessEditorPanel", false);
  }

  function setPlatformAccessEditor(requestRow) {
    if (!requestRow) {
      clearPlatformAccessEditor();
      return;
    }
    state.platformAccessDetail = requestRow;
    const form = qs("#platformAccessRequestForm");
    if (!form) {
      return;
    }
    const idEl = qs("#platformAccessEditId");
    if (idEl) {
      idEl.value = String(requestRow.id || "");
    }
    const userEl = qs("#platformAccessUser");
    if (userEl) {
      userEl.value = requestRow.user_email || requestRow.user || "";
    }
    const companyEl = qs("#platformAccessCompany");
    if (companyEl) {
      companyEl.value = requestRow.company_name || requestRow.company || "";
    }
    const createdEl = qs("#platformAccessCreatedAt");
    if (createdEl) {
      createdEl.value = displayDate(requestRow.created_at);
    }
    const roleEl = form.querySelector('[name="role"]');
    if (roleEl) {
      roleEl.value = requestRow.role || "";
    }
    const defaultEl = qs("#platformAccessIsDefault");
    if (defaultEl) {
      defaultEl.checked = Boolean(requestRow.is_default);
    }
    const isPending = !Boolean(requestRow.is_active);
    const approveBtn = qs("#platformAccessApproveBtn");
    const rejectBtn = qs("#platformAccessRejectBtn");
    if (approveBtn) {
      approveBtn.disabled = !isPending;
    }
    if (rejectBtn) {
      rejectBtn.disabled = !isPending;
    }
    const summary = qs("#platformAccessEditorSummary");
    if (summary) {
      summary.textContent =
        `Request #${requestRow.id} | Pending: ${isPending ? "Yes" : "No"} | ` +
        `Role: ${requestRow.role || "Use User Default"} | Created: ${displayDate(requestRow.created_at)}`;
    }
    const title = qs("#platformAccessEditorTitle");
    if (title) {
      title.textContent = `Pending Access Request Record: #${requestRow.id}`;
    }
    openPlatformAdminEditor("#platformAccessEditorPanel");
  }

  function renderPlatformResellerCompanyLinksTable(reseller) {
    const table = qs("#platformResellerCompanyLinksTable");
    if (!table) {
      return;
    }
    const links = Array.isArray(reseller.company_links) ? reseller.company_links : [];
    const linkByCompany = {};
    links.forEach((row) => {
      linkByCompany[String(row.company_id)] = row;
    });
    const companies = getSelectablePlatformCompanies();
    const rows = companies.map((company) => {
      const link = linkByCompany[String(company.id)] || {};
      const linked = Boolean(link.linked);
      const defaultSelected = Boolean(link.membership_default || (reseller.default_company_id && String(reseller.default_company_id) === String(company.id)));
      const disabled = reseller.status !== "approved";
      return (
        `<tr data-reseller-company-row data-company-id="${esc(company.id)}">` +
        `<td>${esc(company.name || "-")}</td>` +
        `<td>${esc(company.country || "-")}</td>` +
        `<td><input type="checkbox" data-reseller-linked ${linked ? "checked" : ""} ${disabled ? "disabled" : ""}></td>` +
        `<td><input type="radio" name="platformResellerDefaultCompanyRadio" data-reseller-default ${linked && defaultSelected ? "checked" : ""} ${linked && !disabled ? "" : "disabled"}></td>` +
        `<td>${esc(link.membership_active ? "Active" : "Inactive")}</td>` +
        `</tr>`
      );
    });
    table.innerHTML =
      `<thead><tr><th>Company</th><th>Country</th><th>Linked</th><th>Default</th><th>Reseller User Access</th></tr></thead>` +
      `<tbody>${rows.join("") || "<tr><td colspan='5'>No companies available</td></tr>"}</tbody>`;

    const normalizeDefault = () => {
      const linkedRows = qsa("#platformResellerCompanyLinksTable [data-reseller-company-row]").filter((row) => {
        const linkedInput = row.querySelector("[data-reseller-linked]");
        return Boolean(linkedInput && linkedInput.checked && !linkedInput.disabled);
      });
      if (!linkedRows.length) {
        return;
      }
      const selectedDefaults = linkedRows.filter((row) => {
        const radio = row.querySelector("[data-reseller-default]");
        return Boolean(radio && radio.checked);
      });
      if (!selectedDefaults.length) {
        const firstRadio = linkedRows[0].querySelector("[data-reseller-default]");
        if (firstRadio) {
          firstRadio.checked = true;
        }
      } else if (selectedDefaults.length > 1) {
        selectedDefaults.slice(1).forEach((row) => {
          const radio = row.querySelector("[data-reseller-default]");
          if (radio) {
            radio.checked = false;
          }
        });
      }
    };

    qsa("#platformResellerCompanyLinksTable [data-reseller-company-row]").forEach((row) => {
      const linkedInput = row.querySelector("[data-reseller-linked]");
      const radio = row.querySelector("[data-reseller-default]");
      if (!linkedInput || !radio) {
        return;
      }
      linkedInput.addEventListener("change", () => {
        const linked = Boolean(linkedInput.checked);
        radio.disabled = !linked || linkedInput.disabled;
        if (!linked) {
          radio.checked = false;
        }
        normalizeDefault();
      });
      radio.addEventListener("change", () => {
        if (!radio.checked) {
          return;
        }
        qsa("#platformResellerCompanyLinksTable [data-reseller-default]").forEach((other) => {
          if (other !== radio) {
            other.checked = false;
          }
        });
      });
    });
    normalizeDefault();
  }

  function collectPlatformResellerLinksPayload() {
    const rows = qsa("#platformResellerCompanyLinksTable [data-reseller-company-row]");
    const linkedIds = [];
    let defaultCompanyId = null;
    rows.forEach((row) => {
      const companyId = Number(row.getAttribute("data-company-id"));
      const linkedInput = row.querySelector("[data-reseller-linked]");
      const radio = row.querySelector("[data-reseller-default]");
      const linked = Boolean(linkedInput && linkedInput.checked && !linkedInput.disabled);
      if (!linked) {
        return;
      }
      linkedIds.push(companyId);
      if (radio && radio.checked) {
        defaultCompanyId = companyId;
      }
    });
    if (linkedIds.length && !defaultCompanyId) {
      defaultCompanyId = linkedIds[0];
    }
    return {
      company_ids: linkedIds,
      default_company_id: defaultCompanyId,
    };
  }

  function clearPlatformResellerEditor() {
    state.platformResellerDetail = null;
    const form = qs("#platformResellerForm");
    if (form) {
      form.reset();
    }
    const idEl = qs("#platformResellerEditId");
    if (idEl) {
      idEl.value = "";
    }
    const userEmail = qs("#platformResellerUserEmail");
    if (userEmail) {
      userEmail.value = "";
    }
    const statusEl = qs("#platformResellerStatus");
    if (statusEl) {
      statusEl.value = "";
    }
    renderTable("#platformResellerCompanyLinksTable", [{ title: "Company Links", value: () => "No reseller selected" }], []);
    const summary = qs("#platformResellerEditorSummary");
    if (summary) {
      summary.textContent = "Select a reseller partner record to maintain.";
    }
    const title = qs("#platformResellerEditorTitle");
    if (title) {
      title.textContent = "Reseller Partner Record";
    }
    const saveLinksBtn = qs("#platformResellerSaveLinksBtn");
    if (saveLinksBtn) {
      saveLinksBtn.disabled = true;
    }
    togglePanel("#platformResellerEditorPanel", false);
  }

  function setPlatformResellerEditor(reseller) {
    if (!reseller) {
      clearPlatformResellerEditor();
      return;
    }
    state.platformResellerDetail = reseller;
    const form = qs("#platformResellerForm");
    if (!form) {
      return;
    }
    const idEl = qs("#platformResellerEditId");
    if (idEl) {
      idEl.value = String(reseller.id || "");
    }
    const fieldMap = {
      partner_name: reseller.partner_name || "",
      support_email: reseller.support_email || "",
      notes: reseller.notes || "",
      decision_notes: "",
    };
    Object.keys(fieldMap).forEach((key) => {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    });
    const userEmail = qs("#platformResellerUserEmail");
    if (userEmail) {
      userEmail.value = reseller.user_email || "";
    }
    const statusEl = qs("#platformResellerStatus");
    if (statusEl) {
      statusEl.value = reseller.status || "";
    }
    renderPlatformResellerCompanyLinksTable(reseller);
    const isPending = (reseller.status || "") === "pending";
    const approveBtn = qs("#platformResellerApproveBtn");
    const rejectBtn = qs("#platformResellerRejectBtn");
    if (approveBtn) {
      approveBtn.disabled = !isPending;
    }
    if (rejectBtn) {
      rejectBtn.disabled = !isPending;
    }
    const saveLinksBtn = qs("#platformResellerSaveLinksBtn");
    if (saveLinksBtn) {
      saveLinksBtn.disabled = reseller.status !== "approved";
    }
    const summary = qs("#platformResellerEditorSummary");
    if (summary) {
      const linkedCount = (reseller.company_links || []).filter((row) => row.linked).length;
      summary.textContent =
        `Reseller #${reseller.id} | Status: ${reseller.status || "-"} | Linked Companies: ${linkedCount} | ` +
        `Approved At: ${displayDate(reseller.approved_at)} | Linked User: ${reseller.user_email || "-"}`;
    }
    const title = qs("#platformResellerEditorTitle");
    if (title) {
      title.textContent = `Reseller Partner Record: ${reseller.partner_name || "#" + reseller.id}`;
    }
    openPlatformAdminEditor("#platformResellerEditorPanel");
  }

  async function openPlatformCompanyEditorById(companyId) {
    const company = await api(`/api/accounts/admin-companies/${companyId}/`);
    setPlatformCompanyEditor(company);
    activateScreen("platform-admin");
  }

  async function openPlatformOnboardingEditorById(requestId) {
    const requestRow = await api(`/api/accounts/company-onboarding/${requestId}/`);
    setPlatformOnboardingEditor(requestRow);
    activateScreen("platform-admin");
  }

  async function openPlatformUserEditorById(userId) {
    const user = await api(`/api/accounts/admin-users/${userId}/`);
    setPlatformUserEditor(user);
    activateScreen("platform-admin");
  }

  async function openPlatformAccessEditorById(accessId) {
    const requestRow = await api(`/api/accounts/access-requests/${accessId}/`);
    setPlatformAccessEditor(requestRow);
    activateScreen("platform-admin");
  }

  async function openPlatformResellerEditorById(resellerId) {
    const [reseller, linkData] = await Promise.all([
      api(`/api/accounts/reseller-partners/${resellerId}/`),
      api(`/api/accounts/reseller-partners/${resellerId}/company-links/`),
    ]);
    reseller.company_links = (linkData && linkData.companies) || [];
    reseller.default_company_id = (linkData && linkData.default_company_id) || null;
    setPlatformResellerEditor(reseller);
    activateScreen("platform-admin");
  }

  function bindLogin() {
    const loginForm = qs("#loginForm");
    const registerUserForm = qs("#registerUserForm");
    const registerCompanyForm = qs("#registerCompanyForm");
    const registerResellerForm = qs("#registerResellerForm");
    if (!loginForm && !registerUserForm && !registerCompanyForm && !registerResellerForm) {
      return;
    }

    const registerCompanyIds = qs("#registerCompanyIds");
    const registerDefaultCompanyId = qs("#registerDefaultCompanyId");
    const errorEl = qs("#loginError");
    const showLoginError = (message) => {
      if (!errorEl) {
        return;
      }
      errorEl.hidden = false;
      errorEl.textContent = message;
    };
    const clearLoginError = () => {
      if (!errorEl) {
        return;
      }
      errorEl.hidden = true;
      errorEl.textContent = "";
    };

    const loadPublicCompanies = async () => {
      if (!registerCompanyIds || !registerDefaultCompanyId) {
        return;
      }
      try {
        const companies = await listApi("/api/accounts/public-companies/");
        registerCompanyIds.innerHTML = companies
          .map((company) => `<option value="${esc(company.id)}">${esc(company.name)} (#${esc(company.id)})</option>`)
          .join("");
        const syncDefaultOptions = () => {
          const selected = Array.from(registerCompanyIds.selectedOptions || []).map((opt) => opt.value);
          registerDefaultCompanyId.innerHTML = selected
            .map((id) => {
              const company = companies.find((item) => String(item.id) === String(id));
              const label = company ? `${company.name} (#${company.id})` : `Company ${id}`;
              return `<option value="${esc(id)}">${esc(label)}</option>`;
            })
            .join("");
          if (!registerDefaultCompanyId.value && selected.length) {
            registerDefaultCompanyId.value = selected[0];
          }
        };
        registerCompanyIds.addEventListener("change", syncDefaultOptions);
        syncDefaultOptions();
      } catch (_err) {
        showLoginError("Unable to load company list. Please try again.");
      }
    };

    clearLoginError();

    if (loginForm) {
      loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearLoginError();

        const email = qs("#email").value.trim();
        const password = qs("#password").value;
        try {
          await api("/api/accounts/login/", {
            method: "POST",
            data: { email, password },
          });
          window.location.href = "/app/";
        } catch (err) {
          showLoginError(err.message);
        }
      });
    }

    if (registerUserForm) {
      loadPublicCompanies();
      registerUserForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearLoginError();
        try {
          const selectedCompanyIds = Array.from(registerCompanyIds.selectedOptions || []).map((opt) => Number(opt.value));
          if (!selectedCompanyIds.length) {
            throw new Error("Select at least one company.");
          }
          const payload = {
            full_name: (registerUserForm.querySelector('[name="full_name"]') || {}).value || "",
            email: (registerUserForm.querySelector('[name="email"]') || {}).value || "",
            password: (registerUserForm.querySelector('[name="password"]') || {}).value || "",
            company_ids: selectedCompanyIds,
            default_company_id: Number((registerDefaultCompanyId || {}).value || selectedCompanyIds[0]),
          };
          await api("/api/accounts/register/", { method: "POST", data: payload });
          registerUserForm.reset();
          showLoginError("User registration submitted. Return to login and wait for owner/admin approval.");
        } catch (err) {
          showLoginError(err.message);
        }
      });
    }

    if (registerCompanyForm) {
      registerCompanyForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearLoginError();
        try {
          const monthlyFeeRaw = ((registerCompanyForm.querySelector('[name="monthly_fee"]') || {}).value || "").trim();
          const payload = {
            company_name: (registerCompanyForm.querySelector('[name="company_name"]') || {}).value || "",
            country: (registerCompanyForm.querySelector('[name="country"]') || {}).value || "",
            owner_full_name: (registerCompanyForm.querySelector('[name="owner_full_name"]') || {}).value || "",
            owner_email: (registerCompanyForm.querySelector('[name="owner_email"]') || {}).value || "",
            password: (registerCompanyForm.querySelector('[name="password"]') || {}).value || "",
            plan_code: (registerCompanyForm.querySelector('[name="plan_code"]') || {}).value || "starter",
            billing_contact_email: (registerCompanyForm.querySelector('[name="billing_contact_email"]') || {}).value || "",
            auto_invoicing_enabled: Boolean((registerCompanyForm.querySelector('[name="auto_invoicing_enabled"]') || {}).checked),
            auto_payment_enabled: Boolean((registerCompanyForm.querySelector('[name="auto_payment_enabled"]') || {}).checked),
            payment_method_token: (registerCompanyForm.querySelector('[name="payment_method_token"]') || {}).value || "",
            payment_method_brand: (registerCompanyForm.querySelector('[name="payment_method_brand"]') || {}).value || "",
            payment_method_last4: (registerCompanyForm.querySelector('[name="payment_method_last4"]') || {}).value || "",
            notes: (registerCompanyForm.querySelector('[name="notes"]') || {}).value || "",
          };
          const resellerIdRaw = ((registerCompanyForm.querySelector('[name="reseller_partner_id"]') || {}).value || "").trim();
          if (monthlyFeeRaw) {
            payload.monthly_fee = monthlyFeeRaw;
          }
          if (resellerIdRaw) {
            payload.reseller_partner_id = Number(resellerIdRaw);
          }
          await api("/api/accounts/register-company/", { method: "POST", data: payload });
          registerCompanyForm.reset();
          showLoginError("Company registration submitted. Return to login and wait for superuser approval.");
        } catch (err) {
          showLoginError(err.message);
        }
      });
    }

    if (registerResellerForm) {
      registerResellerForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        clearLoginError();
        try {
          const payload = {
            partner_name: (registerResellerForm.querySelector('[name="partner_name"]') || {}).value || "",
            support_email: (registerResellerForm.querySelector('[name="support_email"]') || {}).value || "",
            owner_full_name: (registerResellerForm.querySelector('[name="owner_full_name"]') || {}).value || "",
            owner_email: (registerResellerForm.querySelector('[name="owner_email"]') || {}).value || "",
            password: (registerResellerForm.querySelector('[name="password"]') || {}).value || "",
            notes: (registerResellerForm.querySelector('[name="notes"]') || {}).value || "",
          };
          await api("/api/accounts/register-reseller/", { method: "POST", data: payload });
          registerResellerForm.reset();
          showLoginError("Reseller registration submitted. Return to login and wait for superuser approval.");
        } catch (err) {
          showLoginError(err.message);
        }
      });
    }
  }

  async function loadCompany() {
    // Read active company from server session/context; avoid stale client header forcing old context.
    const response = await api("/api/company/me/", { skipCompanyHeader: true });
    if (!response || !response.company) {
      throw new Error("User is not linked to a company.");
    }
    state.company = response.company;
    state.companies = response.companies || [];
    state.memberships = response.memberships || [];
    state.currentUser = response.user || null;
    state.isSuperuser = Boolean(response.user && response.user.is_superuser);
    const badge = qs("#companyBadge");
    if (badge) {
      badge.textContent = `${state.company.name} (#${state.company.id})`;
    }
    const platformNav = qs("#platformAdminNav");
    if (platformNav) {
      platformNav.hidden = !state.isSuperuser;
    }
    if (!state.isSuperuser) {
      const platformScreen = qs('.tb-screen[data-screen="platform-admin"]');
      if (platformScreen) {
        platformScreen.hidden = true;
      }
      const platformNavActive = qs('.tb-nav[data-screen="platform-admin"]');
      if (platformNavActive && platformNavActive.classList.contains("is-active")) {
        activateScreen("dashboard");
      }
    }
    hydrateCompanySwitcher();
  }

  function hydrateCompanySwitcher() {
    const select = qs("#companySwitchSelect");
    if (!select) {
      return;
    }
    const items = (state.companies || []).map((company) => ({
      id: company.id,
      label: `${company.name} (#${company.id})`,
    }));
    setOptions(select, items, {
      valueKey: "id",
      label: (item) => item.label,
      includeBlank: false,
    });
    if (state.company && state.company.id) {
      select.value = String(state.company.id);
    }
  }

  async function refreshReferenceData() {
    const tuple = await Promise.all([
      listApi("/api/currencies/"),
      listApi("/api/payment-terms/"),
      listApi("/api/units/"),
      listApi("/api/customers/"),
      listApi("/api/jobs/"),
      listApi("/api/work-requests/"),
      listApi("/api/suppliers/"),
      listApi("/api/stock/items/"),
      listApi("/api/purchase-orders/"),
      listApi("/api/good-receivings/"),
      listApi("/api/bank-accounts/"),
      listApi("/api/invoices/"),
      listApi("/api/supplier-invoices/"),
      listApi("/api/quotes/"),
      listApi("/api/payments/"),
      listApi("/api/roadmap-items/"),
      listApi("/api/enhancement-requests/"),
      listApi("/api/support-tickets/"),
      api("/api/company-settings/").catch(() => null),
      api("/api/feature-settings/").catch(() => null),
    ]);

    state.currencies = tuple[0];
    state.paymentTerms = tuple[1];
    state.units = tuple[2];
    state.customers = tuple[3];
    state.jobs = tuple[4];
    state.workRequests = tuple[5];
    state.suppliers = tuple[6];
    state.stockItems = tuple[7];
    state.purchaseOrders = tuple[8];
    state.goodReceivings = tuple[9];
    state.bankAccounts = tuple[10];
    state.invoices = tuple[11];
    state.supplierInvoices = tuple[12];
    state.quotes = tuple[13];
    state.payments = tuple[14];
    state.roadmapItems = tuple[15];
    state.enhancementRequests = tuple[16];
    state.supportTickets = tuple[17];
    if (
      state.selectedSupportTicketId &&
      !(state.supportTickets || []).some((ticket) => String(ticket.id) === String(state.selectedSupportTicketId))
    ) {
      state.selectedSupportTicketId = "";
      state.supportTicketDetail = null;
    }
    state.companySettings = asSinglePayload(tuple[18]);
    state.featureSettings = asSinglePayload(tuple[19]);

    hydrateSelects();
  }

  function hydrateSelects() {
    hydrateCompanySwitcher();
    setOptions("#wrCustomer", state.customers);

    setOptions("#quoteCustomer", state.customers);
    setOptions("#quoteJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });
    setOptions("#quoteWorkRequest", state.workRequests, { label: (x) => `${x.title} (${x.status})` });
    setOptions("#quoteCurrency", state.currencies, { valueKey: "code", label: (x) => `${x.code} - ${x.name}` });

    setOptions("#qlQuote", state.quotes, { label: (x) => `${x.number} (${x.status})` });
    setOptions("#qlStock", state.stockItems, { label: (x) => `${x.sku} - ${x.name}` });
    setOptions("#qlIntendedJob", state.jobs, { label: (x) => `${x.job_number || ("#" + x.id)} - ${x.title}` });
    const qlCrudSel = qs("#qlCrudQuote");
    const prevQuoteCrud = qlCrudSel ? qlCrudSel.value : state.selectedQuoteCrudId;
    setOptions("#qlCrudQuote", state.quotes, { label: (x) => `${x.number} (${x.status})` });
    if (qlCrudSel) {
      qlCrudSel.value = prevQuoteCrud || qlCrudSel.value;
      state.selectedQuoteCrudId = qlCrudSel.value;
    }
    setOptions("#qlEditStock", state.stockItems, { label: (x) => `${x.sku} - ${x.name}` });
    setOptions(
      "#qlEditStatus",
      [
        { value: "pending", label: "Pending" },
        { value: "cancelled", label: "Cancelled" },
      ],
      { valueKey: "value", label: (x) => x.label }
    );

    const quotePreviewSel = qs("#quotePreviewSelect");
    const prevQuotePreview = quotePreviewSel ? quotePreviewSel.value : state.selectedQuotePreviewId;
    setOptions("#quotePreviewSelect", state.quotes, { label: (x) => `${x.number} (${x.status})` });
    if (quotePreviewSel) {
      quotePreviewSel.value = prevQuotePreview || quotePreviewSel.value;
      state.selectedQuotePreviewId = quotePreviewSel.value;
    }
    const quoteAcceptSel = qs("#quoteAcceptSelect");
    const prevQuoteAccept = quoteAcceptSel ? quoteAcceptSel.value : "";
    setOptions("#quoteAcceptSelect", state.quotes, { label: (x) => `${x.number} (${x.status})` });
    if (quoteAcceptSel) {
      quoteAcceptSel.value = prevQuoteAccept || quoteAcceptSel.value;
    }
    syncQuoteAcceptTargetJobs(quoteAcceptSel ? quoteAcceptSel.value : "");

    const jcJob = qs("#jcJob");
    const prevJob = jcJob ? jcJob.value : "";
    setOptions("#jcJob", state.jobs, { label: (x) => `${x.title} (${x.status})` });
    if (jcJob && prevJob) {
      jcJob.value = prevJob;
    }
    setOptions("#jclStock", state.stockItems, { label: (x) => `${x.sku} - ${x.name}` });
    setOptions("#jobCustomer", state.customers, { label: (x) => x.name });
    const jlJobSel = qs("#jlJobSelect");
    const prevJobLinesJob = jlJobSel ? jlJobSel.value : state.selectedJobLineJobId;
    setOptions("#jlJobSelect", state.jobs, { label: (x) => `${x.job_number || ("#" + x.id)} - ${x.title}` });
    if (jlJobSel) {
      jlJobSel.value = prevJobLinesJob || jlJobSel.value;
      state.selectedJobLineJobId = jlJobSel.value;
    }
    setOptions("#jlStock", state.stockItems, { label: (x) => `${x.sku} - ${x.name}` });

    setOptions("#supplierTerm", state.paymentTerms, { label: (x) => `${x.name} (${x.days}d)` });
    setOptions("#supplierCurrency", state.currencies, { valueKey: "code", label: (x) => `${x.code} - ${x.name}` });

    setOptions("#poSupplier", state.suppliers, { label: (x) => x.name });
    setOptions("#poCurrency", state.currencies, { valueKey: "code", label: (x) => `${x.code} - ${x.name}` });
    setOptions("#poJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });

    setOptions("#polPo", state.purchaseOrders, { label: (x) => `${x.po_number} (${x.status})` });
    setOptions("#polStock", state.stockItems, { label: (x) => `${x.sku} - ${x.name}` });
    setOptions("#polUnit", state.units, { label: (x) => `${x.code} - ${x.name}` });

    const grPoSel = qs("#grPo");
    if (grPoSel && state.selectedGrPoId) {
      grPoSel.value = state.selectedGrPoId;
    }

    setOptions("#stockUnit", state.units, { label: (x) => `${x.code} - ${x.name}` });
    setOptions("#stockInlineUomBase", state.units, { label: (x) => `${x.code} - ${x.name}` });
    setOptions("#cfgCurrency", state.currencies, { valueKey: "code", label: (x) => `${x.code} - ${x.name}` });

    setOptions("#siSupplier", state.suppliers, { label: (x) => x.name });
    setOptions("#siJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });
    setOptions("#siReceiving", state.goodReceivings, { label: (x) => `GR #${x.id} - ${x.supplier_name || x.supplier || "-"}` });
    setOptions("#ciCustomer", state.customers, { label: (x) => x.name });
    setOptions("#ciJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });
    setOptions("#ciCurrency", state.currencies, { valueKey: "code", label: (x) => `${x.code} - ${x.name}` });

    setOptions("#payCustomer", state.customers, { label: (x) => x.name });
    setOptions("#payBank", state.bankAccounts, { label: (x) => `${x.name} (${money(x.balance)})` });
    setOptions("#paySupplierInvoice", state.supplierInvoices, { label: (x) => `${x.invoice_number || "Supplier Invoice"} (${money(x.total_amount)})` });

    hydrateOpsEntityRecordOptions();
    hydrateListFilterReferenceOptions();
    applyListFilterCapabilities();
    hydrateConfigurationForms();
    refreshCustomerInvoiceOptions();
    refreshJobCardSnapshot();
    renderQuotePreview();
    refreshPoMaintainLines();
    refreshOutstandingPos();
    applySupplierInvoiceFilters();
    applyCustomerInvoiceJobFilter();
  }

  function syncQuoteAcceptTargetJobs(quoteId) {
    const targetSel = qs("#quoteAcceptTargetJob");
    if (!targetSel) {
      return;
    }
    let jobs = state.jobs;
    if (quoteId) {
      const quote = state.quotes.find((q) => String(q.id) === String(quoteId));
      if (quote && quote.customer) {
        jobs = state.jobs.filter((j) => String(j.customer) === String(quote.customer));
      }
    }
    const prev = targetSel.value;
    setOptions("#quoteAcceptTargetJob", jobs, { label: (x) => `${x.job_number || ("#" + x.id)} - ${x.title}` });
    targetSel.value = prev || targetSel.value;
  }

  function refreshCustomerInvoiceOptions() {
    const customerSel = qs("#payCustomer");
    const customerId = customerSel ? customerSel.value : "";
    const filtered = state.invoices.filter((inv) => {
      const job = state.jobs.find((j) => String(j.id) === String(inv.job));
      return customerId && job && String(job.customer) === String(customerId);
    });
    setOptions("#payCustomerInvoice", filtered, { label: (x) => `${x.number} (${x.status}) - ${money(x.total)}` });
  }

  function applySupplierInvoiceFilters() {
    const supplierSel = qs("#siSupplier");
    const supplierId = supplierSel ? supplierSel.value : "";
    if (!supplierId) {
      setOptions("#siJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });
      setOptions("#siReceiving", state.goodReceivings, { label: (x) => `GR #${x.id} - ${x.supplier_name || x.supplier || "-"}` });
      return;
    }
    const supplierReceipts = state.goodReceivings.filter((gr) => String(gr.supplier) === String(supplierId));
    const jobIds = new Set(supplierReceipts.filter((gr) => gr.job).map((gr) => String(gr.job)));
    const supplierPos = state.purchaseOrders.filter((po) => String(po.supplier) === String(supplierId));
    for (const po of supplierPos) {
      if (po.job) {
        jobIds.add(String(po.job));
      }
    }
    const supplierJobs = state.jobs.filter((job) => jobIds.has(String(job.id)));
    setOptions("#siJob", supplierJobs, { label: (x) => `${x.title} (#${x.id})` });
    setOptions("#siReceiving", supplierReceipts, { label: (x) => `GR #${x.id} (${x.status})` });
  }

  function applyCustomerInvoiceJobFilter() {
    const customerSel = qs("#ciCustomer");
    const customerId = customerSel ? customerSel.value : "";
    if (!customerId) {
      setOptions("#ciJob", state.jobs, { label: (x) => `${x.title} (#${x.id})` });
      return;
    }
    const jobs = state.jobs.filter((j) => String(j.customer) === String(customerId));
    setOptions("#ciJob", jobs, { label: (x) => `${x.title} (#${x.id})` });
  }

  async function refreshJobCardSnapshot() {
    const jobSel = qs("#jcJob");
    const tableSel = "#jobCardLinesTable";
    if (!jobSel || !qs(tableSel)) {
      return;
    }
    const jobId = jobSel.value;
    if (!jobId) {
      state.activeJobCard = null;
      renderTable(
        tableSel,
        [{ title: "Job Card", value: () => "Select a job to view job card lines." }],
        []
      );
      return;
    }

    try {
      const payload = await api(`/api/jobs/${jobId}/job-card/`);
      state.activeJobCard = payload;
      const lines = payload.lines || [];
      state.activeJobCardEntries = payload.entries || [];
      renderTable(
        tableSel,
        [
          { title: "Type", value: (r) => r.line_type },
          { title: "Description", value: (r) => r.description || "-" },
          { title: "Qty", value: (r) => money(r.quantity) },
          { title: "Unit Cost", value: (r) => money(r.unit_cost) },
          { title: "Markup %", value: (r) => money(r.markup_percent) },
          { title: "Billable", value: (r) => (r.billable ? "Yes" : "No") },
          { title: "Cost Total", value: (r) => money(r.total_cost) },
          { title: "Invoice Total", value: (r) => money(r.billable_total) },
          { title: "Invoiced", value: (r) => (r.invoiced_line_item ? "Yes" : "No") },
        ],
        lines
      );
      const summaryEl = qs("#jobTeamSummary");
      if (summaryEl) {
        const ls = payload.line_summary || {};
        const extra = payload.additional_charges || {};
        const job = payload.job || {};
        summaryEl.textContent =
          `Open Billable: ${money(ls.open_billable_total || "0.00")} (${ls.open_billable_count || 0} lines) | ` +
          `Material Cost: ${money(ls.material_cost_total || "0.00")} | ` +
          `Open Additional Charges: ${money(extra.open_total || "0.00")} (${extra.open_count || 0}) | ` +
          `Job Accrued: ${money(job.accrued_cost || "0.00")} | Invoiced: ${money(job.invoiced_total || "0.00")} | Profit: ${money(job.gross_profit || "0.00")}`;
      }
      renderTable(
        "#jobCardEntriesTable",
        [
          { title: "Date", value: (r) => r.created_at || "-" },
          { title: "Type", value: (r) => r.entry_type || "-" },
          { title: "Message", value: (r) => r.message || "-" },
          { title: "Add. Desc", value: (r) => r.additional_description || "-" },
          { title: "Add. Amount", value: (r) => money(r.additional_amount || "0.00") },
        ],
        state.activeJobCardEntries || [],
        (row) => (
          `<button class="tb-btn" data-action="job-entry-edit" data-id="${row.id}">Edit</button>` +
          `<button class="tb-btn" data-action="job-entry-delete" data-id="${row.id}">Delete</button>`
        )
      );
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  async function refreshCustomerVisibility() {
    const entitySel = qs("#opsEntity");
    const recordSel = qs("#opsEntityRecord");
    const customerId =
      entitySel && entitySel.value === "customers" && recordSel
        ? recordSel.value
        : state.selectedCustomerVisibilityId;
    state.selectedCustomerVisibilityId = customerId || "";
    if (!customerId) {
      state.customerVisibility = null;
      renderCustomerVisibility();
      return;
    }
    try {
      state.customerVisibility = await api(`/api/customers/${customerId}/visibility/`);
      renderCustomerVisibility();
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  async function refreshStockVisibility() {
    const entitySel = qs("#opsEntity");
    const recordSel = qs("#opsEntityRecord");
    const stockId =
      entitySel && entitySel.value === "stock-items" && recordSel
        ? recordSel.value
        : state.selectedStockVisibilityId;
    state.selectedStockVisibilityId = stockId || "";
    if (!stockId) {
      state.stockVisibility = null;
      renderStockVisibility();
      return;
    }
    try {
      state.stockVisibility = await api(`/api/stock/items/${stockId}/visibility/`);
      renderStockVisibility();
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  async function refreshSupplierVisibility() {
    const entitySel = qs("#opsEntity");
    const recordSel = qs("#opsEntityRecord");
    const supplierId =
      entitySel && entitySel.value === "suppliers" && recordSel
        ? recordSel.value
        : state.selectedSupplierVisibilityId;
    state.selectedSupplierVisibilityId = supplierId || "";
    if (!supplierId) {
      state.supplierVisibility = null;
      renderSupplierVisibility();
      return;
    }
    try {
      state.supplierVisibility = await api(`/api/suppliers/${supplierId}/visibility/`);
      renderSupplierVisibility();
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  function hydrateConfigurationForms() {
    const cfg = state.companySettings;
    if (cfg) {
      const form = qs("#companySettingsForm");
      if (form) {
        for (const key of Object.keys(cfg)) {
          const field = form.querySelector(`[name="${key}"]`);
          if (field) {
            field.value = cfg[key] ?? "";
          }
        }
      }
    }

    const feature = state.featureSettings;
    if (feature) {
      const form = qs("#featureSettingsForm");
      if (form) {
        const keys = [
          "enable_customer_requests",
          "enable_quote_to_job_workflow",
          "enable_project_phases",
          "enable_procurement",
          "enable_stock",
          "enable_supplier_management",
          "enable_banking",
        ];
        for (const key of keys) {
          const checkbox = form.querySelector(`[name="${key}"]`);
          if (checkbox) {
            checkbox.checked = Boolean(feature[key]);
          }
        }
      }
    }
  }

  function renderQuotePreview() {
    const sel = qs("#quotePreviewSelect");
    const selectedId = sel ? sel.value : state.selectedQuotePreviewId;
    state.selectedQuotePreviewId = selectedId || "";

    const summary = qs("#quotePreviewSummary");
    const markupTypeInput = qs("#quoteMarkupType");
    const markupValueInput = qs("#quoteMarkupValue");
    if (!selectedId) {
      if (summary) {
        summary.textContent = "Select a quote to view line details and totals.";
      }
      if (markupTypeInput) markupTypeInput.value = "none";
      if (markupValueInput) markupValueInput.value = "0.00";
      renderTable(
        "#quotePreviewLinesTable",
        [{ title: "Quote Lines", value: () => "No quote selected" }],
        []
      );
      return;
    }

    const quote = state.quotes.find((q) => String(q.id) === String(selectedId));
    if (!quote) {
      if (summary) {
        summary.textContent = "Quote not found in current list.";
      }
      if (markupTypeInput) markupTypeInput.value = "none";
      if (markupValueInput) markupValueInput.value = "0.00";
      renderTable(
        "#quotePreviewLinesTable",
        [{ title: "Quote Lines", value: () => "Quote not found" }],
        []
      );
      return;
    }

    if (summary) {
      summary.textContent =
        `Quote ${quote.number} v${quote.version} | Status: ${quote.status} | ` +
        `Cost Total: ${money(quote.total_cost || quote.subtotal)} | Markup: ${money(quote.markup_amount)} | ` +
        `Customer Subtotal: ${money(quote.customer_subtotal || quote.subtotal)} | Discount: ${money(quote.discount_amount)} | ` +
        `Tax: ${money(quote.tax_amount)} | Quote Total: ${money(quote.total)} | ` +
        `Lines (P/A): ${quote.pending_line_count || 0}/${quote.accepted_line_count || 0}`;
    }
    if (markupTypeInput) {
      markupTypeInput.value = quote.markup_type || "none";
    }
    if (markupValueInput) {
      markupValueInput.value = money(quote.markup_value || "0.00");
    }

    renderTable(
      "#quotePreviewLinesTable",
      [
        { title: "Status", value: (r) => r.status || "pending" },
        { title: "Type", value: (r) => r.line_type || "service" },
        { title: "Code", value: (r) => r.stock_item_sku || "-" },
        { title: "Description", value: (r) => r.description || "-" },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Unit", value: (r) => r.unit || "EA" },
        { title: "Unit Price", value: (r) => money(r.unit_price) },
        { title: "Line Total", value: (r) => money(r.total) },
        { title: "Accepted Job", value: (r) => r.accepted_job_number || "-" },
      ],
      quote.line_items || []
    );
  }

  async function refreshQuoteLineCrud() {
    const sel = qs("#qlCrudQuote");
    const quoteId = sel ? sel.value : state.selectedQuoteCrudId;
    state.selectedQuoteCrudId = quoteId || "";
    if (!quoteId) {
      state.quoteCrudLines = [];
      clearQuoteLineEdit();
      renderQuoteLineCrud();
      return;
    }
    try {
      const lines = await api(`/api/quotes/${quoteId}/lines/`);
      state.quoteCrudLines = Array.isArray(lines) ? lines : [];
      renderQuoteLineCrud();
    } catch (err) {
      state.quoteCrudLines = [];
      renderQuoteLineCrud();
      showFlash(err.message, "error");
    }
  }

  function renderQuoteLineCrud() {
    renderTable(
      "#quoteLineCrudTable",
      [
        { title: "ID", value: (r) => r.id },
        { title: "Status", value: (r) => r.status || "pending" },
        { title: "Type", value: (r) => r.line_type || "service" },
        { title: "Code", value: (r) => r.stock_item_sku || "-" },
        { title: "Description", value: (r) => r.description || "-" },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Unit Price", value: (r) => money(r.unit_price) },
        { title: "Line Total", value: (r) => money(r.total) },
        { title: "Intended Job", value: (r) => r.intended_job_number || "-" },
        { title: "Accepted Job", value: (r) => r.accepted_job_number || "-" },
      ],
      state.quoteCrudLines || [],
      (row) => {
        if (row.status === "accepted") {
          return "Locked";
        }
        return (
          `<button class="tb-btn" data-action="quote-line-edit" data-id="${row.id}">Edit</button>` +
          `<button class="tb-btn" data-action="quote-line-delete" data-id="${row.id}">Delete</button>`
        );
      }
    );
  }

  function setQuoteLineEditForm(line) {
    const form = qs("#quoteLineEditForm");
    if (!form || !line) {
      return;
    }
    const lineIdInput = qs("#qlEditLineId");
    if (lineIdInput) {
      lineIdInput.value = line.id;
    }
    const typeInput = qs("#qlEditType");
    const stockInput = qs("#qlEditStock");
    const stockWrap = qs("#qlEditStockWrap");
    const descInput = qs("#qlEditDescription");
    const statusInput = qs("#qlEditStatus");
    const qtyInput = form.querySelector('[name="quantity"]');
    const priceInput = form.querySelector('[name="unit_price"]');
    const unitInput = form.querySelector('[name="unit"]');
    if (typeInput) {
      typeInput.value = line.line_type || "service";
    }
    if (stockInput) {
      stockInput.value = line.stock_item || "";
    }
    if (stockWrap && typeInput) {
      stockWrap.hidden = typeInput.value !== "stock";
    }
    if (descInput) {
      descInput.value = line.description || "";
    }
    if (qtyInput) {
      qtyInput.value = money(line.quantity || "0.00");
    }
    if (priceInput) {
      priceInput.value = money(line.unit_price || "0.00");
    }
    if (unitInput) {
      unitInput.value = line.unit || "EA";
    }
    if (statusInput) {
      statusInput.value = line.status || "pending";
    }
  }

  function clearQuoteLineEdit() {
    const form = qs("#quoteLineEditForm");
    if (!form) {
      return;
    }
    const lineIdInput = qs("#qlEditLineId");
    if (lineIdInput) {
      lineIdInput.value = "";
    }
    form.reset();
    const typeInput = qs("#qlEditType");
    if (typeInput) {
      typeInput.value = "service";
    }
    const stockWrap = qs("#qlEditStockWrap");
    if (stockWrap) {
      stockWrap.hidden = true;
    }
    const statusInput = qs("#qlEditStatus");
    if (statusInput) {
      statusInput.value = "pending";
    }
  }

  async function refreshJobLines() {
    const sel = qs("#jlJobSelect");
    const jobId = sel ? sel.value : state.selectedJobLineJobId;
    state.selectedJobLineJobId = jobId || "";
    if (!jobId) {
      state.jobLines = [];
      clearJobLineEdit();
      renderJobLines();
      return;
    }
    try {
      const lines = await api(`/api/jobs/${jobId}/job-lines/`);
      state.jobLines = Array.isArray(lines) ? lines : [];
      renderJobLines();
    } catch (err) {
      state.jobLines = [];
      renderJobLines();
      showFlash(err.message, "error");
    }
  }

  function renderJobLines() {
    renderTable(
      "#jobLinesTable",
      [
        { title: "ID", value: (r) => r.id },
        { title: "Type", value: (r) => r.line_type || "service" },
        { title: "Code", value: (r) => r.stock_item_sku || "-" },
        { title: "Description", value: (r) => r.description || "-" },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Unit Price", value: (r) => money(r.unit_price) },
        { title: "Line Total", value: (r) => money(r.total) },
        { title: "Source Quote", value: (r) => r.source_quote_line || "-" },
      ],
      state.jobLines || [],
      (row) => (
        `<button class="tb-btn" data-action="job-line-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="job-line-delete" data-id="${row.id}">Delete</button>`
      )
    );
  }

  function setJobLineEditForm(line) {
    const form = qs("#jobLineForm");
    if (!form || !line) {
      return;
    }
    const lineIdInput = qs("#jlEditLineId");
    if (lineIdInput) {
      lineIdInput.value = line.id;
    }
    const typeInput = qs("#jlType");
    const stockWrap = qs("#jlStockWrap");
    const stockInput = qs("#jlStock");
    if (typeInput) {
      typeInput.value = line.line_type || "service";
    }
    if (stockInput) {
      stockInput.value = line.stock_item || "";
    }
    if (stockWrap && typeInput) {
      stockWrap.hidden = typeInput.value !== "stock";
    }
    const fieldMap = {
      description: line.description || "",
      quantity: money(line.quantity || "0.00"),
      unit_price: money(line.unit_price || "0.00"),
      unit: line.unit || "EA",
      notes: line.notes || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
  }

  function clearJobLineEdit() {
    const form = qs("#jobLineForm");
    if (!form) {
      return;
    }
    const lineIdInput = qs("#jlEditLineId");
    if (lineIdInput) {
      lineIdInput.value = "";
    }
    form.reset();
    const typeInput = qs("#jlType");
    if (typeInput) {
      typeInput.value = "service";
    }
    const stockWrap = qs("#jlStockWrap");
    if (stockWrap) {
      stockWrap.hidden = true;
    }
  }

  function clearJobEntryEdit() {
    const form = qs("#jobCardForm");
    if (!form) {
      return;
    }
    const editId = qs("#jobEntryEditId");
    if (editId) {
      editId.value = "";
    }
    form.reset();
    const btn = qs("#jobEntrySaveBtn");
    if (btn) {
      btn.textContent = "Add Team Update";
    }
  }

  function setJobEntryFormForEdit(entry) {
    const form = qs("#jobCardForm");
    if (!form || !entry) {
      return;
    }
    const editId = qs("#jobEntryEditId");
    if (editId) {
      editId.value = entry.id;
    }
    const fieldMap = {
      entry_type: entry.entry_type || "note",
      message: entry.message || "",
      additional_description: entry.additional_description || "",
      additional_amount: money(entry.additional_amount || "0.00"),
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    const btn = qs("#jobEntrySaveBtn");
    if (btn) {
      btn.textContent = "Update Team Entry";
    }
  }

  function renderCompletionInvoiceLines(invoice) {
    const table = qs("#jobCompletionInvoiceLinesTable");
    if (!table) {
      return;
    }
    if (!invoice) {
      renderTable("#jobCompletionInvoiceLinesTable", [{ title: "Invoice", value: () => "No completion invoice generated yet." }], []);
      return;
    }
    renderTable(
      "#jobCompletionInvoiceLinesTable",
      [
        { title: "Invoice", value: () => invoice.number || "-" },
        { title: "Status", value: () => invoice.status || "-" },
        { title: "Subtotal", value: () => money(invoice.subtotal || "0.00") },
        { title: "Tax", value: () => money(invoice.tax_amount || "0.00") },
        { title: "Total", value: () => money(invoice.total || "0.00") },
      ],
      [invoice]
    );
    const lines = invoice.line_items || [];
    if (lines.length) {
      const linesHtml = [
        "<thead><tr><th>Description</th><th>Qty</th><th>Unit</th><th>Unit Price</th><th>Total</th></tr></thead>",
        "<tbody>",
      ];
      for (const li of lines) {
        linesHtml.push(
          `<tr><td>${esc(li.description || "-")}</td><td>${esc(money(li.quantity))}</td><td>${esc(li.unit || "EA")}</td><td>${esc(money(li.unit_price))}</td><td>${esc(money(li.total))}</td></tr>`
        );
      }
      linesHtml.push("</tbody>");
      table.innerHTML = linesHtml.join("");
    }
  }

  function clearPoLineEdit() {
    const form = qs("#poLineForm");
    if (!form) {
      return;
    }
    const id = qs("#polEditLineId");
    if (id) {
      id.value = "";
    }
    form.reset();
    const btn = qs("#poLineSaveBtn");
    if (btn) {
      btn.textContent = "Add PO Line";
    }
  }

  function setPoLineFormForEdit(line) {
    const form = qs("#poLineForm");
    if (!form || !line) {
      return;
    }
    const id = qs("#polEditLineId");
    if (id) {
      id.value = line.id;
    }
    const fieldMap = {
      purchase_order: line.purchase_order,
      line_type: line.line_type || "stock",
      stock_item: line.stock_item || "",
      description: line.description || "",
      quantity: money(line.quantity || "0.00"),
      unit_price: money(line.unit_price || "0.00"),
      unit_of_measure: line.unit_of_measure || "",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    const polStockWrap = qs("#polStockWrap");
    if (polStockWrap) {
      polStockWrap.hidden = fieldMap.line_type !== "stock";
    }
    const btn = qs("#poLineSaveBtn");
    if (btn) {
      btn.textContent = "Update PO Line";
    }
  }

  async function refreshPoMaintainLines() {
    const poId = state.selectedPoMaintainId || ((qs("#polPo") || {}).value || "");
    if (!poId) {
      state.poMaintainLines = [];
      renderPoMaintainLines();
      return;
    }
    try {
      const po = await api(`/api/purchase-orders/${poId}/`);
      state.poMaintainLines = po.line_items || [];
      renderPoMaintainLines();
    } catch (err) {
      showFlash(err.message, "error");
    }
  }

  function renderPoMaintainLines() {
    renderTable(
      "#poLinesTable",
      [
        { title: "ID", value: (r) => r.id },
        { title: "Type", value: (r) => r.line_type || "-" },
        { title: "Code", value: (r) => r.stock_item_sku || "-" },
        { title: "Description", value: (r) => r.description || "-" },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Received", value: (r) => money(r.quantity_received || "0.00") },
        { title: "Outstanding", value: (r) => money(r.still_outstanding || "0.00") },
        { title: "Unit Price", value: (r) => money(r.unit_price) },
      ],
      state.poMaintainLines || [],
      (row) => (
        `<button class="tb-btn" data-action="po-line-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="po-line-delete" data-id="${row.id}">Delete</button>`
      )
    );
  }

  async function refreshOutstandingPos() {
    try {
      state.grOutstandingPos = await listApi("/api/good-receivings/outstanding-pos/");
    } catch (_err) {
      state.grOutstandingPos = [];
    }
    const poList = (state.grOutstandingPos || []).map((x) => ({
      id: x.id,
      po_number: x.po_number,
      status: x.status,
    }));
    setOptions("#grPo", poList, { label: (x) => `${x.po_number} (${x.status})` });
    const grPo = qs("#grPo");
    if (grPo && state.selectedGrPoId) {
      grPo.value = state.selectedGrPoId;
    }
    renderGrOutstandingLines();
  }

  function renderGrOutstandingLines() {
    const poId = (qs("#grPo") || {}).value || state.selectedGrPoId;
    state.selectedGrPoId = poId || "";
    const po = (state.grOutstandingPos || []).find((x) => String(x.id) === String(poId));
    if (!po) {
      renderTable("#grOutstandingLinesTable", [{ title: "Outstanding Lines", value: () => "Select a purchase order." }], []);
      return;
    }
    const rows = po.line_items || [];
    const table = qs("#grOutstandingLinesTable");
    if (!table) {
      return;
    }
    const html = [
      "<thead><tr><th>Receive</th><th>Description</th><th>Outstanding</th><th>Qty To Receive</th><th>Notes</th></tr></thead><tbody>",
    ];
    for (const r of rows) {
      html.push(
        `<tr>` +
        `<td><input type="checkbox" data-gr-line="${esc(r.id)}" checked></td>` +
        `<td>${esc((r.stock_item_sku ? r.stock_item_sku + " - " : "") + (r.description || ""))}</td>` +
        `<td>${esc(money(r.still_outstanding))}</td>` +
        `<td><input type="number" step="0.01" min="0" value="${esc(money(r.still_outstanding))}" data-gr-qty="${esc(r.id)}"></td>` +
        `<td><input type="text" data-gr-notes="${esc(r.id)}"></td>` +
        `</tr>`
      );
    }
    html.push("</tbody>");
    table.innerHTML = html.join("");
  }

  function renderInvoiceDetail(invoice) {
    const panel = qs("#invoiceDetailPanel");
    if (!panel) {
      return;
    }
    if (!invoice) {
      togglePanel("#invoiceDetailPanel", false);
      return;
    }
    toggleSection("#invoiceDetailPanel", true);
    const title = qs("#invoiceDetailTitle");
    if (title) {
      title.textContent = `Invoice Detail: ${invoice.number || "-"}`;
    }
    const summary = qs("#invoiceDetailSummary");
    if (summary) {
      summary.textContent =
        `Status: ${invoice.status || "-"} | Subtotal: ${money(invoice.subtotal || "0.00")} | ` +
        `Tax: ${money(invoice.tax_amount || "0.00")} | Total: ${money(invoice.total || "0.00")}`;
    }
    renderTable(
      "#invoiceDetailLinesTable",
      [
        { title: "Description", value: (r) => r.description || "-" },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Unit", value: (r) => r.unit || "EA" },
        { title: "Unit Price", value: (r) => money(r.unit_price) },
        { title: "Total", value: (r) => money(r.total) },
      ],
      invoice.line_items || []
    );
  }

  function setStockFormForEdit(item) {
    const form = qs("#stockForm");
    if (!form || !item) {
      return;
    }
    const stockEditId = qs("#stockEditId");
    if (stockEditId) {
      stockEditId.value = item.id;
    }
    const stockSaveBtn = qs("#stockSaveBtn");
    if (stockSaveBtn) {
      stockSaveBtn.textContent = "Update Stock Item";
    }
    const stockEditorTitle = qs("#stockEditorTitle");
    if (stockEditorTitle) {
      stockEditorTitle.textContent = `Edit Stock Item: ${item.sku}`;
    }
    const fieldMap = {
      sku: item.sku || "",
      name: item.name || "",
      description: item.description || "",
      unit_of_measure: item.unit_of_measure || "",
      quantity_on_hand: item.quantity_on_hand || "0.00",
      reorder_level: item.reorder_level || "0.00",
      cost_per_unit: item.cost_per_unit || "0.00",
    };
    for (const key of Object.keys(fieldMap)) {
      const field = form.querySelector(`[name="${key}"]`);
      if (field) {
        field.value = fieldMap[key];
      }
    }
    toggleSection("#stockEditorPanel", true);
  }

  function clearStockEditMode() {
    const stockEditId = qs("#stockEditId");
    if (stockEditId) {
      stockEditId.value = "";
    }
    const stockSaveBtn = qs("#stockSaveBtn");
    if (stockSaveBtn) {
      stockSaveBtn.textContent = "Save Stock Item";
    }
    const stockEditorTitle = qs("#stockEditorTitle");
    if (stockEditorTitle) {
      stockEditorTitle.textContent = "Create / Maintain Stock Item";
    }
    const form = qs("#stockForm");
    if (form) {
      form.reset();
    }
    const stockCreateUom = qs("#stockCreateUom");
    if (stockCreateUom) {
      stockCreateUom.checked = false;
    }
    toggleStockInlineUomFields();
    togglePanel("#stockEditorPanel", false);
  }

  function toggleStockInlineUomFields() {
    const enabled = Boolean((qs("#stockCreateUom") || {}).checked);
    const wraps = [
      "#stockInlineUomCodeWrap",
      "#stockInlineUomNameWrap",
      "#stockInlineUomBaseWrap",
      "#stockInlineUomFactorWrap",
    ];
    for (const selector of wraps) {
      const el = qs(selector);
      if (el) {
        el.hidden = !enabled;
      }
    }
  }

  async function loadDashboard() {
    const entities = [
      ["Customers", "customers", "/api/customers/"],
      ["Work Requests", "work-requests", "/api/work-requests/"],
      ["Quotes", "quotes", "/api/quotes/"],
      ["Jobs", "jobs", "/api/jobs/"],
      ["Invoices", "invoices", "/api/invoices/"],
      ["Suppliers", "suppliers", "/api/suppliers/"],
      ["POs", "purchase-orders", "/api/purchase-orders/"],
      ["Receivings", "good-receivings", "/api/good-receivings/"],
      ["Stock", "stock-items", "/api/ops/stock-items/"],
      ["Payments", "payments", "/api/ops/payments/"],
    ];

    const cards = [];
    for (const entry of entities) {
      const label = entry[0];
      const url = entry[2];
      try {
        const data = await api(url);
        const count = Array.isArray(data.results) ? data.count : (Array.isArray(data) ? data.length : "-");
        cards.push(`<div class="tb-card"><span>${esc(label)}</span><strong>${esc(count)}</strong></div>`);
      } catch (_err) {
        cards.push(`<div class="tb-card"><span>${esc(label)}</span><strong>!</strong></div>`);
      }
    }
    const wrap = qs("#dashboardCards");
    if (wrap) {
      wrap.innerHTML = cards.join("");
    }

    const asNumber = (value) => {
      const n = Number(value);
      return Number.isFinite(n) ? n : 0;
    };
    const bankBalanceTotal = (state.bankAccounts || []).reduce((sum, item) => sum + asNumber(item.balance), 0);
    const outstandingCustomerInvoices = (state.invoices || [])
      .filter((inv) => {
        const st = String(inv.status || "").toLowerCase();
        return st && st !== "paid" && st !== "cancelled";
      })
      .reduce((sum, inv) => sum + asNumber(inv.total), 0);
    const unpaidSupplierInvoices = (state.supplierInvoices || [])
      .filter((inv) => String(inv.status || "").toLowerCase() !== "paid")
      .reduce((sum, inv) => sum + asNumber(inv.total_amount), 0);

    const poLinePriceMap = new Map();
    for (const po of state.purchaseOrders || []) {
      for (const line of (po.line_items || [])) {
        poLinePriceMap.set(String(line.id), asNumber(line.unit_price));
      }
    }
    const invoicedGrIds = new Set();
    for (const inv of state.supplierInvoices || []) {
      if (inv.good_receiving) {
        invoicedGrIds.add(String(inv.good_receiving));
      }
      for (const grId of (inv.good_receiving_numbers || [])) {
        invoicedGrIds.add(String(grId));
      }
    }
    const pendingGrnExpenses = (state.goodReceivings || [])
      .filter((gr) => !invoicedGrIds.has(String(gr.id)))
      .reduce((sum, gr) => {
        const lineTotal = (gr.line_items || []).reduce((lineSum, line) => {
          const qty = asNumber(line.quantity_received);
          const price = poLinePriceMap.get(String(line.purchase_order_line)) || 0;
          return lineSum + (qty * price);
        }, 0);
        return sum + lineTotal;
      }, 0);

    const estimatedCashOut = unpaidSupplierInvoices + pendingGrnExpenses;
    const netCashflowPosition = bankBalanceTotal + outstandingCustomerInvoices - estimatedCashOut;

    const financeCards = [
      ["Current Bank Balances", money(bankBalanceTotal)],
      ["Outstanding Customer Invoices", money(outstandingCustomerInvoices)],
      ["Unpaid Supplier Invoices", money(unpaidSupplierInvoices)],
      ["Pending GRN Expenses (Est.)", money(pendingGrnExpenses)],
      ["Estimated Cash Out", money(estimatedCashOut)],
      ["Net Cashflow Position (Est.)", money(netCashflowPosition)],
    ];
    const financeWrap = qs("#dashboardFinanceCards");
    if (financeWrap) {
      financeWrap.innerHTML = financeCards
        .map((entry) => `<div class="tb-card"><span>${esc(entry[0])}</span><strong>${esc(entry[1])}</strong></div>`)
        .join("");
    }
  }

  function renderAllTables() {
    renderCustomers();
    renderWorkRequests();
    renderQuotes();
    renderQuoteLineCrud();
    renderJobs();
    renderJobLines();
    renderInvoices();
    renderSuppliers();
    renderPurchaseOrders();
    renderReceivings();
    renderStock();
    renderFinanceTables();
    renderRoadmap();
    renderSupportTickets();
    renderSupportTicketDetail();
    renderCustomerVisibility();
    renderStockVisibility();
    renderSupplierVisibility();
    renderConfigAccessRequests();
    renderPlatformAdminTables();
  }

  function renderCustomers() {
    const rows = getListFilteredRows(
      "customers",
      state.customers,
      (r) => (typeof r.is_active === "boolean" ? (r.is_active ? "active" : "inactive") : "")
    );
    renderTable(
      "#customersTable",
      [
        { title: "Name", value: (r) => r.name },
        { title: "Email", value: (r) => r.email || "-" },
        { title: "Phone", value: (r) => r.phone || "-" },
        { title: "City", value: (r) => r.city || "-" },
      ],
      rows,
      (row) =>
        `<button class="tb-btn" data-action="customer-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="customer-edit" data-id="${row.id}">Edit</button>`
    );
  }

  function renderWorkRequests() {
    const rows = getListFilteredRows("work-requests", state.workRequests, (r) => r.status || "");
    renderTable(
      "#workRequestsTable",
      [
        { title: "Date", value: (r) => displayDate(r.created_at) },
        { title: "Title", value: (r) => r.title },
        { title: "Customer", value: (r) => r.customer_name || r.customer },
        { title: "Status", value: (r) => r.status },
        { title: "Job", value: (r) => r.job_title || "-" },
      ],
      rows,
      (row) => (
        `<button class="tb-btn" data-action="wr-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="wr-ack" data-id="${row.id}">Acknowledge</button>` +
        `<button class="tb-btn" data-action="wr-quote" data-id="${row.id}">Create Quote</button>` +
        `<button class="tb-btn" data-action="wr-job" data-id="${row.id}">Create Job</button>`
      )
    );
  }

  function renderQuotes() {
    const rows = getListFilteredRows("quotes", state.quotes, (r) => r.status || "");
    renderTable(
      "#quotesTable",
      [
        { title: "Date", value: (r) => displayDate(r.created_at) },
        { title: "Number", value: (r) => `${r.number} v${r.version}` },
        { title: "Customer", value: (r) => r.customer_name || r.customer || "-" },
        { title: "Status", value: (r) => r.status },
        { title: "Jobs", value: (r) => {
          const accepted = (r.accepted_job_numbers || []).join(", ");
          if (r.job_number && accepted) return `${r.job_number}, ${accepted}`;
          return r.job_number || accepted || "-";
        } },
        { title: "Lines (P/A)", value: (r) => `${r.pending_line_count || 0}/${r.accepted_line_count || 0}` },
        { title: "Cost Total", value: (r) => money(r.total_cost || r.subtotal) },
        { title: "Markup", value: (r) => money(r.markup_amount || "0.00") },
        { title: "Customer Subtotal", value: (r) => money(r.customer_subtotal || r.subtotal) },
        { title: "Discount", value: (r) => money(r.discount_amount) },
        { title: "Tax", value: (r) => money(r.tax_amount) },
        { title: "Quote Total", value: (r) => money(r.total) },
      ],
      rows,
      (row) => (
        `<button class="tb-btn" data-action="q-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="q-preview" data-id="${row.id}">Preview</button>` +
        `<button class="tb-btn" data-action="q-send" data-id="${row.id}">Send</button>` +
        `<button class="tb-btn" data-action="q-accept" data-id="${row.id}">Accept</button>` +
        `<button class="tb-btn" data-action="q-invoice" data-id="${row.id}">To Invoice</button>`
      )
    );
  }

  function renderJobs() {
    const rows = getListFilteredRows("jobs", state.jobs, (r) => r.status || "");
    renderTable(
      "#jobsTable",
      [
        { title: "Date", value: (r) => displayDate(r.created_at) },
        { title: "Title", value: (r) => r.title },
        { title: "Status", value: (r) => r.status },
        { title: "Job Card", value: (r) => r.job_card_status || "-" },
        { title: "Card Lines", value: (r) => r.job_card_line_count || 0 },
        { title: "Customer", value: (r) => r.customer_name || r.customer },
        { title: "Accrued", value: (r) => money(r.accrued_cost) },
        { title: "Invoiced", value: (r) => money(r.invoiced_total) },
        { title: "Profit", value: (r) => money(r.gross_profit) },
      ],
      rows,
      (row) => `<button class="tb-btn" data-action="job-edit" data-id="${row.id}">Edit</button>`
    );
  }

  function renderInvoices() {
    const rows = getListFilteredRows("invoices", state.invoices, (r) => r.status || "");
    renderTable(
      "#invoicesTable",
      [
        { title: "Date", value: (r) => displayDate(r.issued_at || r.created_at) },
        { title: "Number", value: (r) => r.number },
        { title: "Job", value: (r) => r.job },
        { title: "Status", value: (r) => r.status },
        { title: "Total", value: (r) => money(r.total) },
      ],
      rows,
      (row) => (
        `<button class="tb-btn" data-action="inv-view" data-id="${row.id}">View</button>` +
        `<button class="tb-btn" data-action="inv-issue" data-id="${row.id}">Issue</button>` +
        `<button class="tb-btn" data-action="inv-paid" data-id="${row.id}">Mark Paid</button>`
      )
    );
  }

  function renderSuppliers() {
    const rows = getListFilteredRows(
      "suppliers",
      state.suppliers,
      (r) => (typeof r.is_active === "boolean" ? (r.is_active ? "active" : "inactive") : "")
    );
    renderTable(
      "#suppliersTable",
      [
        { title: "Name", value: (r) => r.name },
        { title: "Contact", value: (r) => r.contact_person || "-" },
        { title: "Email", value: (r) => r.email || "-" },
        { title: "Phone", value: (r) => r.phone || "-" },
      ],
      rows,
      (row) =>
        `<button class="tb-btn" data-action="supplier-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="supplier-edit" data-id="${row.id}">Edit</button>`
    );
  }

  function renderPurchaseOrders() {
    const rows = getListFilteredRows("purchase-orders", state.purchaseOrders, (r) => r.status || "");
    renderTable(
      "#poTable",
      [
        { title: "Date", value: (r) => displayDate(r.created_at) },
        { title: "PO", value: (r) => r.po_number || r.id },
        { title: "Supplier", value: (r) => r.supplier_name || r.supplier },
        { title: "Status", value: (r) => r.status },
        { title: "Total", value: (r) => money(r.total) },
      ],
      rows,
      (row) =>
        `<button class="tb-btn" data-action="po-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="po-send" data-id="${row.id}">Send</button>` +
        `<button class="tb-btn" data-action="po-print" data-id="${row.id}">Print</button>`
    );
  }

  function renderReceivings() {
    const rows = getListFilteredRows("receiving", state.goodReceivings, (r) => r.status || "");
    renderTable(
      "#grTable",
      [
        { title: "Date", value: (r) => displayDate(r.captured_at || r.created_at) },
        { title: "GR", value: (r) => r.id },
        { title: "Type", value: (r) => r.receipt_type },
        { title: "PO", value: (r) => r.purchase_order_number || r.purchase_order || "-" },
        { title: "Status", value: (r) => r.status },
      ],
      rows
    );
  }

  function renderStock() {
    const rows = getListFilteredRows(
      "stock",
      state.stockItems,
      (r) => (typeof r.is_active === "boolean" ? (r.is_active ? "active" : "inactive") : "")
    );
    renderTable(
      "#stockTable",
      [
        { title: "SKU", value: (r) => r.sku },
        { title: "Description", value: (r) => r.name },
        { title: "Additional", value: (r) => r.description || "-" },
        { title: "UOM", value: (r) => r.unit_of_measure_code || r.unit_of_measure || "-" },
        { title: "On Hand", value: (r) => money(r.quantity_on_hand) },
        { title: "Cost", value: (r) => money(r.cost_per_unit) },
      ],
      rows,
      (row) =>
        `<button class="tb-btn" data-action="stock-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="stock-edit" data-id="${row.id}">Edit</button>`
    );
  }

  function renderCustomerVisibility() {
    const summary = qs("#customerVisibilitySummary");
    const payload = state.customerVisibility;
    if (!payload || !payload.customer) {
      if (summary) {
        summary.textContent = "Select a customer to view jobs, requests, quotes, and invoices.";
      }
      renderTable("#customerWorkRequestsTable", [{ title: "Work Requests", value: () => "No customer selected" }], []);
      renderTable("#customerJobsTable", [{ title: "Jobs", value: () => "No customer selected" }], []);
      renderTable("#customerQuotesTable", [{ title: "Quotes", value: () => "No customer selected" }], []);
      renderTable("#customerInvoicesTable", [{ title: "Invoices", value: () => "No customer selected" }], []);
      return;
    }

    const customer = payload.customer;
    const workRequests = payload.work_requests || [];
    const jobs = payload.jobs || [];
    const quotes = payload.quotes || [];
    const invoices = payload.invoices || [];
    if (summary) {
      summary.textContent =
        `${customer.name} | Work Requests: ${workRequests.length} | Jobs: ${jobs.length} | ` +
        `Quotes: ${quotes.length} | Invoices: ${invoices.length}`;
    }

    renderTable(
      "#customerWorkRequestsTable",
      [
        { title: "Title", value: (r) => r.title },
        { title: "Status", value: (r) => r.status },
        { title: "Location", value: (r) => r.location || "-" },
      ],
      workRequests
    );

    renderTable(
      "#customerJobsTable",
      [
        { title: "Title", value: (r) => r.title },
        { title: "Status", value: (r) => r.status },
        { title: "Accrued", value: (r) => money(r.accrued_cost) },
        { title: "Invoiced", value: (r) => money(r.invoiced_total) },
      ],
      jobs
    );

    renderTable(
      "#customerQuotesTable",
      [
        { title: "Quote", value: (r) => `${r.number} v${r.version}` },
        { title: "Status", value: (r) => r.status },
        { title: "Total", value: (r) => money(r.total) },
      ],
      quotes,
      (row) => `<button class="tb-btn" data-action="q-preview" data-id="${row.id}">Preview</button>`
    );

    renderTable(
      "#customerInvoicesTable",
      [
        { title: "Invoice", value: (r) => r.number },
        { title: "Status", value: (r) => r.status },
        { title: "Total", value: (r) => money(r.total) },
      ],
      invoices
    );
  }

  function renderStockVisibility() {
    const summary = qs("#stockVisibilitySummary");
    const payload = state.stockVisibility;
    if (!payload || !payload.stock_item) {
      if (summary) {
        summary.textContent = "Select a stock item to view movements, open POs, quote usage, and invoice references.";
      }
      renderTable("#stockMovementsTable", [{ title: "Movements", value: () => "No stock item selected" }], []);
      renderTable("#stockMovementSummaryTable", [{ title: "Movement Totals", value: () => "No stock item selected" }], []);
      renderTable("#stockOpenPoLinesTable", [{ title: "Open POs", value: () => "No stock item selected" }], []);
      renderTable("#stockQuoteLinesTable", [{ title: "Quote Lines", value: () => "No stock item selected" }], []);
      renderTable("#stockInvoiceRefsTable", [{ title: "Invoice References", value: () => "No stock item selected" }], []);
      return;
    }

    const item = payload.stock_item;
    if (summary) {
      summary.textContent =
        `${item.sku} - ${item.name} | On Hand: ${money(item.quantity_on_hand)} | Reserved: ${money(item.quantity_reserved)} | ` +
        `Available: ${money(item.available_quantity)} | Reorder: ${item.needs_reorder ? "Yes" : "No"}`;
    }

    renderTable(
      "#stockMovementsTable",
      [
        { title: "Type", value: (r) => r.movement_type },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Job", value: (r) => r.job_title || "-" },
        { title: "Notes", value: (r) => r.notes || "-" },
      ],
      payload.movements || []
    );

    renderTable(
      "#stockMovementSummaryTable",
      [
        { title: "Type", value: (r) => r.movement_type },
        { title: "Total Qty", value: (r) => money(r.total_qty) },
        { title: "Count", value: (r) => r.movement_count },
      ],
      payload.movement_summary || []
    );

    renderTable(
      "#stockOpenPoLinesTable",
      [
        { title: "PO", value: (r) => r.po_number },
        { title: "Status", value: (r) => r.po_status },
        { title: "Supplier", value: (r) => r.supplier_name || "-" },
        { title: "Ordered", value: (r) => money(r.ordered_qty) },
        { title: "Outstanding", value: (r) => money(r.outstanding_qty) },
      ],
      payload.open_purchase_order_lines || []
    );

    renderTable(
      "#stockQuoteLinesTable",
      [
        { title: "Quote", value: (r) => r.quote_number },
        { title: "Status", value: (r) => r.quote_status },
        { title: "Qty", value: (r) => money(r.quantity) },
        { title: "Line Total", value: (r) => money(r.line_total) },
      ],
      payload.quote_lines || []
    );

    renderTable(
      "#stockInvoiceRefsTable",
      [
        { title: "Invoice", value: (r) => r.invoice_number },
        { title: "Status", value: (r) => r.status },
        { title: "Quote", value: (r) => r.quote_number || "-" },
        { title: "Total", value: (r) => money(r.total) },
      ],
      payload.invoice_refs || []
    );
  }

  function renderSupplierVisibility() {
    const summary = qs("#supplierVisibilitySummary");
    const payload = state.supplierVisibility;
    if (!payload || !payload.supplier) {
      if (summary) {
        summary.textContent = "Select a supplier to view purchase orders, receivings, invoices, and payments.";
      }
      renderTable("#supplierPurchaseOrdersTable", [{ title: "Purchase Orders", value: () => "No supplier selected" }], []);
      renderTable("#supplierReceivingsTable", [{ title: "Goods Receivings", value: () => "No supplier selected" }], []);
      renderTable("#supplierInvoicesDetailTable", [{ title: "Supplier Invoices", value: () => "No supplier selected" }], []);
      renderTable("#supplierPaymentsTable", [{ title: "Payments", value: () => "No supplier selected" }], []);
      return;
    }

    const supplier = payload.supplier;
    const purchaseOrders = payload.purchase_orders || [];
    const receivings = payload.receivings || [];
    const invoices = payload.invoices || [];
    const payments = payload.payments || [];
    if (summary) {
      summary.textContent =
        `${supplier.name} | POs: ${purchaseOrders.length} | Receivings: ${receivings.length} | ` +
        `Invoices: ${invoices.length} | Payments: ${payments.length}`;
    }

    renderTable(
      "#supplierPurchaseOrdersTable",
      [
        { title: "PO", value: (r) => r.po_number || `#${r.id}` },
        { title: "Status", value: (r) => r.status },
        { title: "Total", value: (r) => money(r.total) },
        { title: "Job", value: (r) => r.job || "-" },
      ],
      purchaseOrders
    );

    renderTable(
      "#supplierReceivingsTable",
      [
        { title: "GR", value: (r) => `#${r.id}` },
        { title: "Type", value: (r) => r.receipt_type || "-" },
        { title: "Status", value: (r) => r.status || "-" },
        { title: "PO", value: (r) => r.purchase_order_number || r.purchase_order || "-" },
      ],
      receivings
    );

    renderTable(
      "#supplierInvoicesDetailTable",
      [
        { title: "Invoice", value: (r) => r.invoice_number || `#${r.id}` },
        { title: "Status", value: (r) => r.status || "-" },
        { title: "Amount", value: (r) => money(r.total_amount) },
        { title: "Job", value: (r) => r.job || "-" },
      ],
      invoices
    );

    renderTable(
      "#supplierPaymentsTable",
      [
        { title: "Payment", value: (r) => `#${r.id}` },
        { title: "Type", value: (r) => r.payment_type || "-" },
        { title: "Amount", value: (r) => money(r.amount) },
        { title: "Verified", value: (r) => (r.verified ? "Yes" : "No") },
        { title: "Reference", value: (r) => r.payment_reference || "-" },
      ],
      payments
    );
  }

  function renderFinanceTables() {
    renderTable(
      "#bankTable",
      [
        { title: "Name", value: (r) => r.name },
        { title: "Bank", value: (r) => r.bank_name || "-" },
        { title: "Balance", value: (r) => money(r.balance) },
      ],
      state.bankAccounts
    );

    renderTable(
      "#supplierInvoiceTable",
      [
        { title: "Invoice", value: (r) => r.invoice_number || `#${r.id}` },
        { title: "Supplier", value: (r) => r.supplier_name || r.supplier },
        { title: "Status", value: (r) => r.status },
        { title: "Amount", value: (r) => money(r.total_amount) },
      ],
      state.supplierInvoices
    );

    renderTable(
      "#paymentsTable",
      [
        { title: "Type", value: (r) => r.payment_type },
        { title: "Amount", value: (r) => money(r.amount) },
        { title: "Allocated", value: (r) => money(r.allocated_amount) },
        { title: "Verified", value: (r) => (r.verified ? "Yes" : "No") },
      ],
      state.payments,
      (row) => row.verified ? "" : `<button class="tb-btn tb-btn-primary" data-action="pay-verify" data-id="${row.id}">Verify</button>`
    );
  }

  function renderRoadmap() {
    const roadmapRows = state.roadmapItems || [];
    renderTable(
      "#roadmapTable",
      [
        { title: "Title", value: (r) => r.title || "-" },
        { title: "Status", value: (r) => toLabelCase(r.status || "-") },
        { title: "Year", value: (r) => r.target_year || "TBD" },
        { title: "Quarter", value: (r) => r.target_quarter || "-" },
        { title: "Details", value: (r) => r.details || "-" },
      ],
      roadmapRows,
      (row) => (
        state.isSuperuser
          ? `<button class="tb-btn" data-action="roadmap-edit" data-id="${row.id}">Edit</button>`
          : ""
      )
    );

    const enhancementRows = state.enhancementRequests || [];
    renderTable(
      "#enhancementTable",
      [
        { title: "Submitted", value: (r) => displayDate(r.created_at) },
        { title: "Title", value: (r) => r.title || "-" },
        { title: "Status", value: (r) => toLabelCase(r.status || "-") },
        { title: "Roadmap", value: (r) => r.roadmap_title || "-" },
        { title: "Details", value: (r) => r.details || "-" },
        { title: "Review Notes", value: (r) => r.review_notes || "-" },
      ],
      enhancementRows,
      (row) => (
        state.isSuperuser
          ? `<button class="tb-btn tb-btn-primary" data-action="enhancement-accept" data-id="${row.id}">Accept</button>` +
            `<button class="tb-btn" data-action="enhancement-reject" data-id="${row.id}">Reject</button>`
          : ""
      )
    );

    const roadmapAdminPanel = qs("#roadmapAdminPanel");
    if (roadmapAdminPanel) {
      roadmapAdminPanel.hidden = !state.isSuperuser;
    }
  }

  function renderSupportTickets() {
    renderTable(
      "#supportTicketsTable",
      [
        { title: "Ticket", value: (r) => r.ticket_ref || `#${r.id}` },
        { title: "Subject", value: (r) => r.subject || "-" },
        { title: "Status", value: (r) => toLabelCase(r.status || "-") },
        { title: "Priority", value: (r) => toLabelCase(r.priority || "-") },
        { title: "Reseller", value: (r) => r.reseller_partner_name || "-" },
        { title: "Created", value: (r) => displayDate(r.created_at) },
      ],
      state.supportTickets || [],
      (row) => (
        `<button class="tb-btn" data-action="support-view" data-id="${row.id}">View</button>` +
        `<button class="tb-btn" data-action="support-resolve" data-id="${row.id}">Resolve</button>` +
        `<button class="tb-btn" data-action="support-close" data-id="${row.id}">Close</button>`
      )
    );
  }

  function renderSupportTicketDetail() {
    const panel = qs("#supportTicketDetailPanel");
    const summary = qs("#supportTicketSummary");
    const detail = state.supportTicketDetail;
    if (!panel || !summary) {
      return;
    }
    if (!detail || !detail.id) {
      panel.hidden = true;
      summary.textContent = "Select a ticket to view conversation.";
      renderTable("#supportTicketMessagesTable", [{ title: "Messages", value: () => "No ticket selected" }], []);
      return;
    }
    panel.hidden = false;
    summary.textContent =
      `${detail.ticket_ref || "#" + detail.id} | ${detail.subject || "-"} | ` +
      `Status: ${toLabelCase(detail.status || "-")} | Priority: ${toLabelCase(detail.priority || "-")} | ` +
      `Reseller: ${detail.reseller_partner_name || "Platform Support"}`;
    renderTable(
      "#supportTicketMessagesTable",
      [
        { title: "Date", value: (r) => displayDate(r.created_at) },
        { title: "Author", value: (r) => r.author_email || "-" },
        { title: "Internal", value: (r) => (r.is_internal ? "Yes" : "No") },
        { title: "Message", value: (r) => r.message || "-" },
      ],
      detail.messages || []
    );
  }

  async function loadSupportTicketDetail(ticketId) {
    if (!ticketId) {
      state.selectedSupportTicketId = "";
      state.supportTicketDetail = null;
      renderSupportTicketDetail();
      return;
    }
    const detail = await api(`/api/support-tickets/${ticketId}/`);
    state.selectedSupportTicketId = String(ticketId);
    state.supportTicketDetail = detail;
    const messageTicketId = qs("#supportMessageTicketId");
    if (messageTicketId) {
      messageTicketId.value = String(ticketId);
    }
    renderSupportTicketDetail();
  }

  function renderConfigAccessRequests() {
    const rows = state.accessRequests || [];
    const noPerm = !state.canManageAccessRequests;
    if (noPerm) {
      renderTable(
        "#configAccessRequestsTable",
        [{ title: "Access Requests", value: () => "Access request maintenance is available for owner/admin roles." }],
        []
      );
      return;
    }
    renderTable(
      "#configAccessRequestsTable",
      [
        { title: "Requested At", value: (r) => displayDate(r.created_at) },
        { title: "User", value: (r) => r.user_email || r.user || "-" },
        { title: "Company", value: (r) => r.company_name || r.company || "-" },
        { title: "Role", value: (r) => r.role || "-" },
      ],
      rows,
      (row) => (
        `<button class="tb-btn tb-btn-primary" data-action="access-approve" data-id="${row.id}">Approve</button>` +
        `<button class="tb-btn" data-action="access-reject" data-id="${row.id}">Reject</button>`
      )
    );
  }

  function renderPlatformAdminTables() {
    renderTable(
      "#platformCompaniesTable",
      [
        { title: "Name", value: (r) => r.name || "-" },
        { title: "Type", value: (r) => (r.is_platform_owner ? "Platform Owner" : "Customer") },
        { title: "Country", value: (r) => r.country || "-" },
        { title: "Status", value: (r) => r.operational_status || "-" },
        { title: "Subscription", value: (r) => r.subscription_status || "-" },
        { title: "Locked", value: (r) => (r.is_locked ? "Yes" : "No") },
        { title: "Created", value: (r) => displayDate(r.created_at) },
      ],
      state.platformCompanies || [],
      (row) => (
        `<button class="tb-btn" data-action="platform-company-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="platform-company-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn tb-btn-primary" data-action="platform-company-activate" data-id="${row.id}">Set Active</button>` +
        `<button class="tb-btn" data-action="platform-company-hold" data-id="${row.id}">Set On Hold</button>` +
        (row.is_platform_owner
          ? ""
          : `<button class="tb-btn" data-action="platform-company-grace-week" data-id="${row.id}">Extend Grace 1 Week</button>`)
      )
    );

    renderTable(
      "#platformCompanyRequestsTable",
      [
        { title: "Requested At", value: (r) => displayDate(r.created_at) },
        { title: "Company Name", value: (r) => r.company_name || r.name || "-" },
        { title: "Country", value: (r) => r.country || "-" },
        { title: "Requested By", value: (r) => r.requested_by_email || "-" },
        { title: "Status", value: (r) => r.status || r.operational_status || "pending" },
      ],
      state.platformCompanyRequests || [],
      (row) => {
        const requestId = row.request_id || row.id;
        return (
          `<button class="tb-btn" data-action="onboarding-query" data-id="${requestId}">Query</button>` +
          `<button class="tb-btn" data-action="onboarding-edit" data-id="${requestId}">Edit</button>` +
          `<button class="tb-btn tb-btn-primary" data-action="onboarding-approve" data-id="${requestId}">Approve</button>` +
          `<button class="tb-btn" data-action="onboarding-reject" data-id="${requestId}">Reject</button>`
        );
      }
    );

    renderTable(
      "#platformUsersTable",
      [
        { title: "Email", value: (r) => r.email || "-" },
        { title: "Name", value: (r) => r.full_name || "-" },
        { title: "Role", value: (r) => r.role || "-" },
        { title: "Default Company", value: (r) => {
          const defaultMembership = (r.memberships || []).find((m) => m.is_default) || (r.memberships || [])[0];
          return defaultMembership ? `${defaultMembership.company_name} (#${defaultMembership.company})` : (r.company || "-");
        } },
        { title: "Active", value: (r) => (r.is_active ? "Yes" : "No") },
        { title: "Staff", value: (r) => (r.is_staff ? "Yes" : "No") },
      ],
      state.platformUsers || [],
      (row) => (
        `<button class="tb-btn" data-action="platform-user-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="platform-user-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn" data-action="platform-user-toggle" data-id="${row.id}" data-active="${row.is_active ? "1" : "0"}">${row.is_active ? "Deactivate" : "Activate"}</button>`
      )
    );

    renderTable(
      "#platformAccessRequestsTable",
      [
        { title: "Requested At", value: (r) => displayDate(r.created_at) },
        { title: "User", value: (r) => r.user_email || r.user || "-" },
        { title: "Company", value: (r) => r.company_name || r.company || "-" },
        { title: "Role", value: (r) => r.role || "-" },
      ],
      state.accessRequests || [],
      (row) => (
        `<button class="tb-btn" data-action="platform-access-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="platform-access-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn tb-btn-primary" data-action="access-approve" data-id="${row.id}">Approve</button>` +
        `<button class="tb-btn" data-action="access-reject" data-id="${row.id}">Reject</button>`
      )
    );

    renderTable(
      "#platformResellersTable",
      [
        { title: "Partner", value: (r) => r.partner_name || "-" },
        { title: "Support Email", value: (r) => r.support_email || "-" },
        { title: "User", value: (r) => r.user_email || "-" },
        { title: "Status", value: (r) => r.status || "-" },
        { title: "Approved At", value: (r) => displayDate(r.approved_at) },
      ],
      state.platformResellers || [],
      (row) => (
        `<button class="tb-btn" data-action="platform-reseller-query" data-id="${row.id}">Query</button>` +
        `<button class="tb-btn" data-action="platform-reseller-edit" data-id="${row.id}">Edit</button>` +
        `<button class="tb-btn tb-btn-primary" data-action="platform-reseller-approve" data-id="${row.id}">Approve</button>` +
        `<button class="tb-btn" data-action="platform-reseller-reject" data-id="${row.id}">Reject</button>`
      )
    );
  }

  async function refreshPlatformAdminData() {
    state.platformCompanies = [];
    state.platformCompanyRequests = [];
    state.platformUsers = [];
    state.platformResellers = [];
    state.accessRequests = [];
    state.canManageAccessRequests = false;

    try {
      const accessRequests = await listApi("/api/accounts/access-requests/");
      state.accessRequests = accessRequests;
      state.canManageAccessRequests = true;
    } catch (_err) {
      state.accessRequests = [];
      state.canManageAccessRequests = false;
    }

    if (state.isSuperuser) {
      try {
        const [companiesCombined, onboardingRows, userRows, resellerRows] = await Promise.all([
          api("/api/accounts/admin-companies/combined/"),
          listApi("/api/accounts/company-onboarding/"),
          listApi("/api/accounts/admin-users/"),
          listApi("/api/accounts/reseller-partners/"),
        ]);
        state.platformCompanies = (companiesCombined && companiesCombined.companies) || [];
        const pendingOnboarding = (onboardingRows || []).filter((row) => row.status === "pending");
        state.platformCompanyRequests =
          pendingOnboarding.length
            ? pendingOnboarding
            : ((companiesCombined && companiesCombined.pending_requests) || []);
        state.platformUsers = userRows || [];
        state.platformResellers = resellerRows || [];
      } catch (err) {
        showFlash(err.message, "error");
      }
    }

    renderConfigAccessRequests();
    renderPlatformAdminTables();
  }

  async function switchActiveCompany(companyId, successMessage = "Active company switched.") {
    const targetId = Number(companyId || 0);
    if (!targetId) {
      return;
    }
    if (state.company && Number(state.company.id) === targetId) {
      return;
    }
    await api("/api/company/switch/", {
      method: "POST",
      data: { company_id: targetId },
      skipCompanyHeader: true,
    });
    await loadCompany();
    if (!state.company || Number(state.company.id) !== targetId) {
      throw new Error("Company switch did not apply. Please refresh and try again.");
    }
    await reloadAll();
    showFlash(successMessage);
  }

  function bindDynamicBehavior() {
    const helpBtn = qs("#helpBtn");
    if (helpBtn) {
      helpBtn.addEventListener("click", openHelpModal);
    }
    const helpModalCloseBtn = qs("#helpModalCloseBtn");
    if (helpModalCloseBtn) {
      helpModalCloseBtn.addEventListener("click", closeHelpModal);
    }
    const helpModal = qs("#helpModal");
    if (helpModal) {
      helpModal.addEventListener("click", (e) => {
        if (e.target === helpModal) {
          closeHelpModal();
        }
      });
    }

    const companySwitchSelect = qs("#companySwitchSelect");
    if (companySwitchSelect) {
      companySwitchSelect.addEventListener("change", async () => {
        const companyId = companySwitchSelect.value;
        if (!companyId) {
          return;
        }
        try {
          await switchActiveCompany(companyId);
        } catch (err) {
          companySwitchSelect.value = state.company ? String(state.company.id) : "";
          showFlash(err.message, "error");
        }
      });
    }
    const platformRefreshBtn = qs("#platformRefreshBtn");
    if (platformRefreshBtn) {
      platformRefreshBtn.addEventListener("click", async () => {
        await refreshPlatformAdminData();
        showFlash("Platform administration data refreshed.");
      });
    }
    const platformBillingRunBtn = qs("#platformBillingRunBtn");
    if (platformBillingRunBtn) {
      platformBillingRunBtn.addEventListener("click", async () => {
        try {
          await api("/api/accounts/admin-companies/process-subscription-billing/", {
            method: "POST",
            data: {},
          });
          await reloadAll();
          showFlash("Subscription billing cycle processed.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformCompanyEditorCloseBtn = qs("#platformCompanyEditorCloseBtn");
    if (platformCompanyEditorCloseBtn) {
      platformCompanyEditorCloseBtn.addEventListener("click", clearPlatformCompanyEditor);
    }
    const platformOnboardingEditorCloseBtn = qs("#platformOnboardingEditorCloseBtn");
    if (platformOnboardingEditorCloseBtn) {
      platformOnboardingEditorCloseBtn.addEventListener("click", clearPlatformOnboardingEditor);
    }
    const platformUserEditorCloseBtn = qs("#platformUserEditorCloseBtn");
    if (platformUserEditorCloseBtn) {
      platformUserEditorCloseBtn.addEventListener("click", clearPlatformUserEditor);
    }
    const platformAccessEditorCloseBtn = qs("#platformAccessEditorCloseBtn");
    if (platformAccessEditorCloseBtn) {
      platformAccessEditorCloseBtn.addEventListener("click", clearPlatformAccessEditor);
    }
    const platformResellerEditorCloseBtn = qs("#platformResellerEditorCloseBtn");
    if (platformResellerEditorCloseBtn) {
      platformResellerEditorCloseBtn.addEventListener("click", clearPlatformResellerEditor);
    }

    const platformCompanySetActiveBtn = qs("#platformCompanySetActiveBtn");
    if (platformCompanySetActiveBtn) {
      platformCompanySetActiveBtn.addEventListener("click", async () => {
        const companyId = (qs("#platformCompanyEditId") || {}).value || "";
        if (!companyId) {
          showFlash("Select a company record first.", "error");
          return;
        }
        try {
          await api(`/api/accounts/admin-companies/${companyId}/`, {
            method: "PATCH",
            data: { subscription_status: "active", is_locked: false, lock_reason: "" },
          });
          await reloadAll();
          await openPlatformCompanyEditorById(companyId);
          showFlash("Company set to active.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformCompanySetHoldBtn = qs("#platformCompanySetHoldBtn");
    if (platformCompanySetHoldBtn) {
      platformCompanySetHoldBtn.addEventListener("click", async () => {
        const companyId = (qs("#platformCompanyEditId") || {}).value || "";
        if (!companyId) {
          showFlash("Select a company record first.", "error");
          return;
        }
        try {
          await api(`/api/accounts/admin-companies/${companyId}/`, {
            method: "PATCH",
            data: {
              subscription_status: "past_due",
              is_locked: true,
              lock_reason: "On hold due to non payment",
            },
          });
          await reloadAll();
          await openPlatformCompanyEditorById(companyId);
          showFlash("Company set to on-hold.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformCompanyGraceBtn = qs("#platformCompanyGraceBtn");
    if (platformCompanyGraceBtn) {
      platformCompanyGraceBtn.addEventListener("click", async () => {
        const companyId = (qs("#platformCompanyEditId") || {}).value || "";
        if (!companyId) {
          showFlash("Select a company record first.", "error");
          return;
        }
        try {
          await api(`/api/accounts/admin-companies/${companyId}/extend-subscription-week/`, {
            method: "POST",
            data: {},
          });
          await reloadAll();
          await openPlatformCompanyEditorById(companyId);
          showFlash("Company grace period extended by 1 week.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const platformOnboardingApproveBtn = qs("#platformOnboardingApproveBtn");
    if (platformOnboardingApproveBtn) {
      platformOnboardingApproveBtn.addEventListener("click", async () => {
        const requestId = (qs("#platformOnboardingEditId") || {}).value || "";
        if (!requestId) {
          showFlash("Select an onboarding request first.", "error");
          return;
        }
        const notes = ((qs('#platformOnboardingForm [name="decision_notes"]') || {}).value || "").trim();
        try {
          await api(`/api/accounts/company-onboarding/${requestId}/approve/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          clearPlatformOnboardingEditor();
          await reloadAll();
          showFlash("Company onboarding approved.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformOnboardingRejectBtn = qs("#platformOnboardingRejectBtn");
    if (platformOnboardingRejectBtn) {
      platformOnboardingRejectBtn.addEventListener("click", async () => {
        const requestId = (qs("#platformOnboardingEditId") || {}).value || "";
        if (!requestId) {
          showFlash("Select an onboarding request first.", "error");
          return;
        }
        const notes = ((qs('#platformOnboardingForm [name="decision_notes"]') || {}).value || "").trim();
        try {
          await api(`/api/accounts/company-onboarding/${requestId}/reject/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          clearPlatformOnboardingEditor();
          await reloadAll();
          showFlash("Company onboarding rejected.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const platformUserSaveAccessBtn = qs("#platformUserSaveAccessBtn");
    if (platformUserSaveAccessBtn) {
      platformUserSaveAccessBtn.addEventListener("click", async () => {
        const userId = (qs("#platformUserEditId") || {}).value || "";
        if (!userId) {
          showFlash("Select a user record first.", "error");
          return;
        }
        try {
          const memberships = collectPlatformUserMembershipPayload();
          await api(`/api/accounts/admin-users/${userId}/sync-memberships/`, {
            method: "POST",
            data: { memberships },
          });
          await reloadAll();
          await openPlatformUserEditorById(userId);
          showFlash("User company access updated.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformUserToggleActiveBtn = qs("#platformUserToggleActiveBtn");
    if (platformUserToggleActiveBtn) {
      platformUserToggleActiveBtn.addEventListener("click", async () => {
        const userId = (qs("#platformUserEditId") || {}).value || "";
        if (!userId) {
          showFlash("Select a user record first.", "error");
          return;
        }
        const current = String(platformUserToggleActiveBtn.dataset.active || "") === "1";
        try {
          await api(`/api/accounts/admin-users/${userId}/`, {
            method: "PATCH",
            data: { is_active: !current },
          });
          await reloadAll();
          await openPlatformUserEditorById(userId);
          showFlash(!current ? "User activated." : "User deactivated.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const platformAccessApproveBtn = qs("#platformAccessApproveBtn");
    if (platformAccessApproveBtn) {
      platformAccessApproveBtn.addEventListener("click", async () => {
        const requestId = (qs("#platformAccessEditId") || {}).value || "";
        if (!requestId) {
          showFlash("Select an access request first.", "error");
          return;
        }
        try {
          await api(`/api/accounts/access-requests/${requestId}/approve/`, { method: "POST", data: {} });
          clearPlatformAccessEditor();
          await reloadAll();
          showFlash("Access request approved.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformAccessRejectBtn = qs("#platformAccessRejectBtn");
    if (platformAccessRejectBtn) {
      platformAccessRejectBtn.addEventListener("click", async () => {
        const requestId = (qs("#platformAccessEditId") || {}).value || "";
        if (!requestId) {
          showFlash("Select an access request first.", "error");
          return;
        }
        try {
          await api(`/api/accounts/access-requests/${requestId}/reject/`, { method: "POST", data: {} });
          clearPlatformAccessEditor();
          await reloadAll();
          showFlash("Access request rejected.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const platformResellerApproveBtn = qs("#platformResellerApproveBtn");
    if (platformResellerApproveBtn) {
      platformResellerApproveBtn.addEventListener("click", async () => {
        const resellerId = (qs("#platformResellerEditId") || {}).value || "";
        if (!resellerId) {
          showFlash("Select a reseller record first.", "error");
          return;
        }
        const notes = ((qs('#platformResellerForm [name="decision_notes"]') || {}).value || "").trim();
        try {
          await api(`/api/accounts/reseller-partners/${resellerId}/approve/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          await reloadAll();
          await openPlatformResellerEditorById(resellerId);
          showFlash("Reseller approved.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformResellerRejectBtn = qs("#platformResellerRejectBtn");
    if (platformResellerRejectBtn) {
      platformResellerRejectBtn.addEventListener("click", async () => {
        const resellerId = (qs("#platformResellerEditId") || {}).value || "";
        if (!resellerId) {
          showFlash("Select a reseller record first.", "error");
          return;
        }
        const notes = ((qs('#platformResellerForm [name="decision_notes"]') || {}).value || "").trim();
        try {
          await api(`/api/accounts/reseller-partners/${resellerId}/reject/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          await reloadAll();
          await openPlatformResellerEditorById(resellerId);
          showFlash("Reseller rejected.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }
    const platformResellerSaveLinksBtn = qs("#platformResellerSaveLinksBtn");
    if (platformResellerSaveLinksBtn) {
      platformResellerSaveLinksBtn.addEventListener("click", async () => {
        const resellerId = (qs("#platformResellerEditId") || {}).value || "";
        if (!resellerId) {
          showFlash("Select a reseller record first.", "error");
          return;
        }
        try {
          const payload = collectPlatformResellerLinksPayload();
          await api(`/api/accounts/reseller-partners/${resellerId}/sync-company-links/`, {
            method: "POST",
            data: payload,
          });
          await reloadAll();
          await openPlatformResellerEditorById(resellerId);
          showFlash("Reseller company links updated.");
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const configAccessRefreshBtn = qs("#configAccessRefreshBtn");
    if (configAccessRefreshBtn) {
      configAccessRefreshBtn.addEventListener("click", async () => {
        await refreshPlatformAdminData();
        showFlash("Access requests refreshed.");
      });
    }
    const roadmapRefreshBtn = qs("#roadmapRefreshBtn");
    if (roadmapRefreshBtn) {
      roadmapRefreshBtn.addEventListener("click", async () => {
        await reloadAll();
        showFlash("Roadmap refreshed.");
      });
    }

    const customerAddBtn = qs("#customerAddBtn");
    if (customerAddBtn) {
      customerAddBtn.addEventListener("click", () => {
        clearCustomerEditMode();
        togglePanel("#customerEditorPanel", true);
      });
    }
    const customerClearBtn = qs("#customerClearBtn");
    if (customerClearBtn) {
      customerClearBtn.addEventListener("click", clearCustomerEditMode);
    }
    const supplierAddBtn = qs("#supplierAddBtn");
    if (supplierAddBtn) {
      supplierAddBtn.addEventListener("click", () => {
        clearSupplierEditMode();
        togglePanel("#supplierEditorPanel", true);
      });
    }
    const supplierClearBtn = qs("#supplierClearBtn");
    if (supplierClearBtn) {
      supplierClearBtn.addEventListener("click", clearSupplierEditMode);
    }
    const stockAddBtn = qs("#stockAddBtn");
    if (stockAddBtn) {
      stockAddBtn.addEventListener("click", () => {
        clearStockEditMode();
        toggleSection("#stockEditorPanel", true);
      });
    }
    const workRequestAddBtn = qs("#workRequestAddBtn");
    if (workRequestAddBtn) {
      workRequestAddBtn.addEventListener("click", () => {
        clearWorkRequestEditMode();
        toggleSection("#workRequestEditorPanel", true);
      });
    }
    const workRequestClearBtn = qs("#workRequestClearBtn");
    if (workRequestClearBtn) {
      workRequestClearBtn.addEventListener("click", clearWorkRequestEditMode);
    }
    const quoteCreateToggleBtn = qs("#quoteCreateToggleBtn");
    if (quoteCreateToggleBtn) {
      quoteCreateToggleBtn.addEventListener("click", () => {
        clearQuoteEditMode();
        toggleSection("#quoteCreatePanel", true);
      });
    }
    const quoteAddLineToggleBtn = qs("#quoteAddLineToggleBtn");
    if (quoteAddLineToggleBtn) {
      quoteAddLineToggleBtn.addEventListener("click", () => toggleSection("#quoteAddLinePanel", true));
    }
    const quoteMaintainToggleBtn = qs("#quoteMaintainToggleBtn");
    if (quoteMaintainToggleBtn) {
      quoteMaintainToggleBtn.addEventListener("click", () => toggleSection("#quoteMaintainPanel", true));
    }
    const quotePreviewToggleBtn = qs("#quotePreviewToggleBtn");
    if (quotePreviewToggleBtn) {
      quotePreviewToggleBtn.addEventListener("click", () => toggleSection("#quotePreviewPanel", true));
    }
    const quoteAcceptToggleBtn = qs("#quoteAcceptToggleBtn");
    if (quoteAcceptToggleBtn) {
      quoteAcceptToggleBtn.addEventListener("click", () => toggleSection("#quoteAcceptPanel", true));
    }
    const quoteCreateCloseBtn = qs("#quoteCreateCloseBtn");
    if (quoteCreateCloseBtn) {
      quoteCreateCloseBtn.addEventListener("click", clearQuoteEditMode);
    }
    const quoteAddLineCloseBtn = qs("#quoteAddLineCloseBtn");
    if (quoteAddLineCloseBtn) {
      quoteAddLineCloseBtn.addEventListener("click", () => togglePanel("#quoteAddLinePanel", false));
    }
    const quoteMaintainCloseBtn = qs("#quoteMaintainCloseBtn");
    if (quoteMaintainCloseBtn) {
      quoteMaintainCloseBtn.addEventListener("click", () => togglePanel("#quoteMaintainPanel", false));
    }
    const quotePreviewCloseBtn = qs("#quotePreviewCloseBtn");
    if (quotePreviewCloseBtn) {
      quotePreviewCloseBtn.addEventListener("click", () => togglePanel("#quotePreviewPanel", false));
    }
    const quoteAcceptCloseBtn = qs("#quoteAcceptCloseBtn");
    if (quoteAcceptCloseBtn) {
      quoteAcceptCloseBtn.addEventListener("click", () => togglePanel("#quoteAcceptPanel", false));
    }
    const jobLinesToggleBtn = qs("#jobLinesToggleBtn");
    if (jobLinesToggleBtn) {
      jobLinesToggleBtn.addEventListener("click", () => toggleSection("#jobLinesPanel", true));
    }
    const jobCardToggleBtn = qs("#jobCardToggleBtn");
    if (jobCardToggleBtn) {
      jobCardToggleBtn.addEventListener("click", () => toggleSection("#jobCardPanel", true));
    }
    const jobTeamToggleBtn = qs("#jobTeamToggleBtn");
    if (jobTeamToggleBtn) {
      jobTeamToggleBtn.addEventListener("click", () => toggleSection("#jobTeamPanel", true));
    }
    const jobLinesCloseBtn = qs("#jobLinesCloseBtn");
    if (jobLinesCloseBtn) {
      jobLinesCloseBtn.addEventListener("click", () => togglePanel("#jobLinesPanel", false));
    }
    const jobCardCloseBtn = qs("#jobCardCloseBtn");
    if (jobCardCloseBtn) {
      jobCardCloseBtn.addEventListener("click", () => togglePanel("#jobCardPanel", false));
    }
    const jobTeamCloseBtn = qs("#jobTeamCloseBtn");
    if (jobTeamCloseBtn) {
      jobTeamCloseBtn.addEventListener("click", () => togglePanel("#jobTeamPanel", false));
    }
    const jobClearBtn = qs("#jobClearBtn");
    if (jobClearBtn) {
      jobClearBtn.addEventListener("click", clearJobEditMode);
    }
    const jobEntryClearBtn = qs("#jobEntryClearBtn");
    if (jobEntryClearBtn) {
      jobEntryClearBtn.addEventListener("click", clearJobEntryEdit);
    }
    const poCreateToggleBtn = qs("#poCreateToggleBtn");
    if (poCreateToggleBtn) {
      poCreateToggleBtn.addEventListener("click", () => {
        clearPoEditMode();
        toggleSection("#poCreatePanel", true);
      });
    }
    const poLineToggleBtn = qs("#poLineToggleBtn");
    if (poLineToggleBtn) {
      poLineToggleBtn.addEventListener("click", () => toggleSection("#poLinePanel", true));
    }
    const poCreateCloseBtn = qs("#poCreateCloseBtn");
    if (poCreateCloseBtn) {
      poCreateCloseBtn.addEventListener("click", clearPoEditMode);
    }
    const poLineCloseBtn = qs("#poLineCloseBtn");
    if (poLineCloseBtn) {
      poLineCloseBtn.addEventListener("click", () => togglePanel("#poLinePanel", false));
    }
    const poLineClearBtn = qs("#poLineClearBtn");
    if (poLineClearBtn) {
      poLineClearBtn.addEventListener("click", clearPoLineEdit);
    }
    const grCreateToggleBtn = qs("#grCreateToggleBtn");
    if (grCreateToggleBtn) {
      grCreateToggleBtn.addEventListener("click", () => toggleSection("#grCreatePanel", true));
    }
    const grCreateCloseBtn = qs("#grCreateCloseBtn");
    if (grCreateCloseBtn) {
      grCreateCloseBtn.addEventListener("click", () => togglePanel("#grCreatePanel", false));
    }

    const qlType = qs("#qlType");
    const qlStockWrap = qs("#qlStockWrap");
    const qlStock = qs("#qlStock");
    const qlDesc = qs("#qlDescription");
    if (qlType) {
      qlType.addEventListener("change", () => {
        const isStock = qlType.value === "stock";
        if (qlStockWrap) {
          qlStockWrap.hidden = !isStock;
        }
      });
    }
    if (qlStock) {
      qlStock.addEventListener("change", () => {
        const item = state.stockItems.find((x) => String(x.id) === String(qlStock.value));
        if (item && qlType.value === "stock") {
          qlDesc.value = item.description || item.name;
        }
      });
    }
    const qlCrudSel = qs("#qlCrudQuote");
    if (qlCrudSel) {
      qlCrudSel.addEventListener("change", async () => {
        state.selectedQuoteCrudId = qlCrudSel.value;
        await refreshQuoteLineCrud();
      });
    }
    const qlEditType = qs("#qlEditType");
    const qlEditStockWrap = qs("#qlEditStockWrap");
    const qlEditStock = qs("#qlEditStock");
    const qlEditDesc = qs("#qlEditDescription");
    if (qlEditType) {
      qlEditType.addEventListener("change", () => {
        const isStock = qlEditType.value === "stock";
        if (qlEditStockWrap) {
          qlEditStockWrap.hidden = !isStock;
        }
      });
    }
    if (qlEditStock) {
      qlEditStock.addEventListener("change", () => {
        const item = state.stockItems.find((x) => String(x.id) === String(qlEditStock.value));
        if (item && qlEditType && qlEditType.value === "stock" && qlEditDesc) {
          qlEditDesc.value = item.description || item.name;
        }
      });
    }
    const qlEditClearBtn = qs("#qlEditClearBtn");
    if (qlEditClearBtn) {
      qlEditClearBtn.addEventListener("click", () => {
        clearQuoteLineEdit();
      });
    }

    const quotePreviewSel = qs("#quotePreviewSelect");
    if (quotePreviewSel) {
      quotePreviewSel.addEventListener("change", () => {
        state.selectedQuotePreviewId = quotePreviewSel.value;
        renderQuotePreview();
      });
    }
    const quoteAcceptSel = qs("#quoteAcceptSelect");
    if (quoteAcceptSel) {
      quoteAcceptSel.addEventListener("change", () => {
        syncQuoteAcceptTargetJobs(quoteAcceptSel.value);
      });
    }
    const quoteAcceptUseExisting = qs("#quoteAcceptUseExisting");
    const quoteAcceptCreateNew = qs("#quoteAcceptCreateNew");
    if (quoteAcceptUseExisting) {
      quoteAcceptUseExisting.addEventListener("change", () => {
        if (quoteAcceptUseExisting.checked && quoteAcceptCreateNew) {
          quoteAcceptCreateNew.checked = false;
        }
      });
    }
    if (quoteAcceptCreateNew) {
      quoteAcceptCreateNew.addEventListener("change", () => {
        if (quoteAcceptCreateNew.checked && quoteAcceptUseExisting) {
          quoteAcceptUseExisting.checked = false;
        }
      });
    }

    const opsEntityRecord = qs("#opsEntityRecord");
    if (opsEntityRecord) {
      opsEntityRecord.addEventListener("change", async () => {
        await loadOpsEntityData();
      });
    }

    const jclType = qs("#jclType");
    const jclStockWrap = qs("#jclStockWrap");
    const jclStock = qs("#jclStock");
    const jclDesc = qs("#jclDescription");
    if (jclType) {
      jclType.addEventListener("change", () => {
        const isMaterial = jclType.value === "material";
        if (jclStockWrap) {
          jclStockWrap.hidden = !isMaterial;
        }
      });
    }
    if (jclStock) {
      jclStock.addEventListener("change", () => {
        const item = state.stockItems.find((x) => String(x.id) === String(jclStock.value));
        if (item && jclType && jclType.value === "material" && jclDesc) {
          jclDesc.value = item.description || item.name;
        }
      });
    }
    const jlType = qs("#jlType");
    const jlStockWrap = qs("#jlStockWrap");
    const jlStock = qs("#jlStock");
    const jlDesc = qs("#jobLineForm [name='description']");
    if (jlType) {
      jlType.addEventListener("change", () => {
        const isStock = jlType.value === "stock";
        if (jlStockWrap) {
          jlStockWrap.hidden = !isStock;
        }
      });
    }
    if (jlStock) {
      jlStock.addEventListener("change", () => {
        const item = state.stockItems.find((x) => String(x.id) === String(jlStock.value));
        if (item && jlType && jlType.value === "stock" && jlDesc) {
          jlDesc.value = item.description || item.name;
        }
      });
    }
    const jlJobSel = qs("#jlJobSelect");
    if (jlJobSel) {
      jlJobSel.addEventListener("change", async () => {
        state.selectedJobLineJobId = jlJobSel.value;
        await refreshJobLines();
      });
    }
    const jlClearBtn = qs("#jlClearBtn");
    if (jlClearBtn) {
      jlClearBtn.addEventListener("click", () => {
        clearJobLineEdit();
      });
    }

    const jcJob = qs("#jcJob");
    if (jcJob) {
      jcJob.addEventListener("change", refreshJobCardSnapshot);
    }

    const stockCreateUom = qs("#stockCreateUom");
    if (stockCreateUom) {
      stockCreateUom.addEventListener("change", toggleStockInlineUomFields);
    }
    const stockClearBtn = qs("#stockClearBtn");
    if (stockClearBtn) {
      stockClearBtn.addEventListener("click", () => {
        clearStockEditMode();
      });
    }
    toggleStockInlineUomFields();

    const polType = qs("#polType");
    const polStockWrap = qs("#polStockWrap");
    const polStock = qs("#polStock");
    const polDesc = qs("#polDescription");
    if (polType) {
      polType.addEventListener("change", () => {
        const isStock = polType.value === "stock";
        if (polStockWrap) {
          polStockWrap.hidden = !isStock;
        }
      });
    }
    if (polStock) {
      polStock.addEventListener("change", () => {
        const item = state.stockItems.find((x) => String(x.id) === String(polStock.value));
        if (item) {
          polDesc.value = item.description || item.name;
        }
      });
    }

    const payType = qs("#payType");
    const payCustomerWrap = qs("#payCustomerWrap");
    const paySupplierInvoiceWrap = qs("#paySupplierInvoiceWrap");
    const payCustomerInvoiceWrap = qs("#payCustomerInvoiceWrap");
    if (payType) {
      payType.addEventListener("change", () => {
        const isCustomer = payType.value === "customer";
        if (payCustomerWrap) payCustomerWrap.hidden = !isCustomer;
        if (payCustomerInvoiceWrap) payCustomerInvoiceWrap.hidden = !isCustomer;
        if (paySupplierInvoiceWrap) paySupplierInvoiceWrap.hidden = isCustomer;
      });
    }

    const payCustomer = qs("#payCustomer");
    if (payCustomer) {
      payCustomer.addEventListener("change", refreshCustomerInvoiceOptions);
    }

    const siSupplier = qs("#siSupplier");
    if (siSupplier) {
      siSupplier.addEventListener("change", applySupplierInvoiceFilters);
    }
    const ciCustomer = qs("#ciCustomer");
    if (ciCustomer) {
      ciCustomer.addEventListener("change", applyCustomerInvoiceJobFilter);
    }

    const grPo = qs("#grPo");
    if (grPo) {
      grPo.addEventListener("change", () => {
        state.selectedGrPoId = grPo.value;
        renderGrOutstandingLines();
      });
    }
    const grReceiveAll = qs("#grReceiveAll");
    if (grReceiveAll) {
      grReceiveAll.addEventListener("change", () => {
        const all = Boolean(grReceiveAll.checked);
        qsa("[data-gr-line]").forEach((el) => {
          el.checked = all;
        });
      });
    }

    const finToggles = [
      { btn: "#finBankToggleBtn", panel: "#finBankPanel" },
      { btn: "#finSuppInvToggleBtn", panel: "#finSuppInvPanel" },
      { btn: "#finCustInvToggleBtn", panel: "#finCustInvPanel" },
      { btn: "#finPayToggleBtn", panel: "#finPayPanel" },
    ];
    const activateFinancePanel = (activePanel, activeBtnSel) => {
      const panels = ["#finBankPanel", "#finSuppInvPanel", "#finCustInvPanel", "#finPayPanel"];
      for (const p of panels) {
        togglePanel(p, p === activePanel);
      }
      for (const item of finToggles) {
        const el = qs(item.btn);
        if (!el) {
          continue;
        }
        const isActive = item.btn === activeBtnSel;
        el.classList.toggle("is-active", isActive);
        el.classList.toggle("tb-btn-primary", isActive);
      }
    };
    for (const item of finToggles) {
      const btn = qs(item.btn);
      if (btn) {
        btn.addEventListener("click", () => activateFinancePanel(item.panel, item.btn));
      }
    }
    activateFinancePanel("#finBankPanel", "#finBankToggleBtn");

    const opsEntity = qs("#opsEntity");
    if (opsEntity) {
      opsEntity.addEventListener("change", async () => {
        hydrateOpsEntityRecordOptions();
        await loadOpsEntityData();
      });
      hydrateOpsEntityRecordOptions();
      loadOpsEntityData();
    }
    const opsBackBtn = qs("#opsBackBtn");
    if (opsBackBtn) {
      opsBackBtn.addEventListener("click", () => {
        activateScreen(state.previousScreen || "dashboard");
      });
    }

    qsa("[data-list-filter]").forEach((form) => {
      form.addEventListener("change", (e) => {
        const target = e.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        if (target.matches("[data-filter-field]")) {
          renderAllTables();
        }
      });
      const resetBtn = form.querySelector("[data-filter-reset]");
      if (resetBtn) {
        resetBtn.addEventListener("click", () => {
          Array.from(form.querySelectorAll("[data-filter-field]")).forEach((field) => {
            if (!field.disabled) {
              field.value = "";
            }
          });
          renderAllTables();
        });
      }
    });
    applyListFilterCapabilities();

    clearQuoteLineEdit();
    clearJobLineEdit();
    clearJobEntryEdit();
    clearPoLineEdit();
    clearCustomerEditMode();
    clearSupplierEditMode();
    clearWorkRequestEditMode();
    clearQuoteEditMode();
    clearJobEditMode();
    clearPoEditMode();
    clearPlatformCompanyEditor();
    clearPlatformOnboardingEditor();
    clearPlatformUserEditor();
    clearPlatformAccessEditor();
    clearPlatformResellerEditor();
  }

  function bindForm(selector, handler) {
    const form = qs(selector);
    if (!form) {
      return;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(form);
      const data = {};
      for (const pair of formData.entries()) {
        const key = pair[0];
        const value = pair[1];
        if (value === "") {
          continue;
        }
        if (Object.prototype.hasOwnProperty.call(data, key)) {
          if (!Array.isArray(data[key])) {
            data[key] = [data[key]];
          }
          data[key].push(value);
        } else {
          data[key] = value;
        }
      }
      try {
        await handler(data, form);
      } catch (err) {
        showFlash(err.message, "error");
      }
    });
  }

  function bindForms() {
    bindForm("#customerForm", async (data, form) => {
      const customerEditId = (qs("#customerEditId") || {}).value || "";
      if (customerEditId) {
        await api(`/api/customers/${customerEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/customers/", { method: "POST", data });
      }
      form.reset();
      clearCustomerEditMode();
      showFlash(customerEditId ? "Customer updated." : "Customer created.");
      await reloadAll();
    });

    bindForm("#workRequestForm", async (data, form) => {
      const wrEditId = (qs("#workRequestEditId") || {}).value || "";
      if (wrEditId) {
        await api(`/api/work-requests/${wrEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/work-requests/", { method: "POST", data });
      }
      form.reset();
      clearWorkRequestEditMode();
      showFlash(wrEditId ? "Work request updated." : "Work request created.");
      await reloadAll();
    });

    bindForm("#quoteForm", async (data, form) => {
      const quoteEditId = (qs("#quoteEditId") || {}).value || "";
      if (quoteEditId) {
        await api(`/api/quotes/${quoteEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/quotes/", { method: "POST", data });
      }
      form.reset();
      clearQuoteEditMode();
      togglePanel("#quoteCreatePanel", false);
      showFlash(quoteEditId ? "Quote updated." : "Quote created.");
      await reloadAll();
    });

    bindForm("#quoteLineForm", async (data, form) => {
      const quoteId = data.quote_id;
      delete data.quote_id;
      if (data.line_type !== "stock") {
        delete data.stock_item;
      }
      await api(`/api/quotes/${quoteId}/add_line/`, { method: "POST", data });
      state.selectedQuoteCrudId = String(quoteId);
      state.selectedQuotePreviewId = String(quoteId);
      form.reset();
      const qlQuote = qs("#qlQuote");
      if (qlQuote) {
        qlQuote.value = quoteId;
      }
      const qlType = qs("#qlType");
      const qlStockWrap = qs("#qlStockWrap");
      if (qlType) qlType.value = "service";
      if (qlStockWrap) qlStockWrap.hidden = true;
      toggleSection("#quoteMaintainPanel", true);
      showFlash("Quote line added.");
      await reloadAll();
    });

    bindForm("#quoteLineCrudSelectForm", async () => {
      const sel = qs("#qlCrudQuote");
      state.selectedQuoteCrudId = sel ? sel.value : "";
      await refreshQuoteLineCrud();
    });

    bindForm("#quoteLineEditForm", async (data) => {
      const quoteId = state.selectedQuoteCrudId || ((qs("#qlCrudQuote") || {}).value || "");
      const lineId = (qs("#qlEditLineId") || {}).value || "";
      if (!quoteId) {
        throw new Error("Select a quote before editing lines.");
      }
      if (!lineId) {
        throw new Error("Select a quote line to edit.");
      }
      if (data.line_type !== "stock") {
        delete data.stock_item;
      }
      await api(`/api/quotes/${quoteId}/line/${lineId}/`, { method: "PATCH", data });
      showFlash("Quote line updated.");
      await reloadAll();
    });

    bindForm("#quotePreviewForm", async () => {
      const quotePreviewSel = qs("#quotePreviewSelect");
      state.selectedQuotePreviewId = quotePreviewSel ? quotePreviewSel.value : "";
      renderQuotePreview();
    });

    bindForm("#quoteMarkupForm", async (data) => {
      const quoteId = state.selectedQuotePreviewId || ((qs("#quotePreviewSelect") || {}).value || "");
      if (!quoteId) {
        throw new Error("Select a quote before applying markup.");
      }
      if (!data.markup_type) {
        data.markup_type = "none";
      }
      if (!data.markup_value) {
        data.markup_value = "0.00";
      }
      await api(`/api/quotes/${quoteId}/`, { method: "PATCH", data });
      showFlash("Quote markup updated.");
      await reloadAll();
    });

    bindForm("#quoteAcceptForm", async () => {
      const quoteSel = qs("#quoteAcceptSelect");
      const quoteId = quoteSel ? quoteSel.value : "";
      if (!quoteId) {
        throw new Error("Select a quote to accept.");
      }
      const useExisting = Boolean((qs("#quoteAcceptUseExisting") || {}).checked);
      const createNew = Boolean((qs("#quoteAcceptCreateNew") || {}).checked);
      const targetJob = (qs("#quoteAcceptTargetJob") || {}).value || "";
      if (useExisting && !targetJob) {
        throw new Error("Select an existing job when Add to selected existing job is enabled.");
      }
      const payload = {
        add_to_existing_job: useExisting,
        create_new_job: createNew,
      };
      if (targetJob) {
        payload.target_job = targetJob;
      }
      await api(`/api/quotes/${quoteId}/accept/`, { method: "POST", data: payload });
      state.selectedQuoteCrudId = String(quoteId);
      state.selectedQuotePreviewId = String(quoteId);
      showFlash("Pending quote lines accepted and moved to job scope.");
      await reloadAll();
    });

    bindForm("#jobForm", async (data, form) => {
      const jobId = (qs("#jobEditId") || {}).value || "";
      if (!jobId) {
        throw new Error("Select a job to edit.");
      }
      await api(`/api/jobs/${jobId}/`, { method: "PATCH", data });
      form.reset();
      clearJobEditMode();
      showFlash("Job updated.");
      await reloadAll();
    });

    bindForm("#companySettingsForm", async (data) => {
      if (!state.companySettings || !state.companySettings.id) {
        throw new Error("Company settings record not loaded.");
      }
      await api(`/api/company-settings/${state.companySettings.id}/`, { method: "PATCH", data });
      showFlash("Company settings updated.");
      await reloadAll();
    });

    const featureSettingsForm = qs("#featureSettingsForm");
    if (featureSettingsForm) {
      featureSettingsForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        try {
          if (!state.featureSettings || !state.featureSettings.id) {
            throw new Error("Feature settings record not loaded.");
          }
          const payload = {
            enable_customer_requests: Boolean(featureSettingsForm.querySelector('[name="enable_customer_requests"]').checked),
            enable_quote_to_job_workflow: Boolean(featureSettingsForm.querySelector('[name="enable_quote_to_job_workflow"]').checked),
            enable_project_phases: Boolean(featureSettingsForm.querySelector('[name="enable_project_phases"]').checked),
            enable_procurement: Boolean(featureSettingsForm.querySelector('[name="enable_procurement"]').checked),
            enable_stock: Boolean(featureSettingsForm.querySelector('[name="enable_stock"]').checked),
            enable_supplier_management: Boolean(featureSettingsForm.querySelector('[name="enable_supplier_management"]').checked),
            enable_banking: Boolean(featureSettingsForm.querySelector('[name="enable_banking"]').checked),
          };
          await api(`/api/feature-settings/${state.featureSettings.id}/`, { method: "PATCH", data: payload });
          showFlash("Feature settings updated.");
          await reloadAll();
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    bindForm("#jobCardLineForm", async (data, form) => {
      const jobSel = qs("#jcJob");
      const jobId = jobSel ? jobSel.value : "";
      if (!jobId) {
        throw new Error("Select a job before adding job card lines.");
      }
      data.billable = String(data.billable).toLowerCase() === "true";
      if (data.line_type !== "material") {
        delete data.stock_item;
      }
      await api(`/api/jobs/${jobId}/job-card-line/`, { method: "POST", data });
      const selectedJob = jobSel ? jobSel.value : "";
      form.reset();
      if (jobSel) {
        jobSel.value = selectedJob;
      }
      const jclType = qs("#jclType");
      const jclStockWrap = qs("#jclStockWrap");
      if (jclType) jclType.value = "service";
      if (jclStockWrap) jclStockWrap.hidden = true;
      showFlash("Job card line added.");
      await reloadAll();
    });

    bindForm("#jobLineSelectForm", async () => {
      const sel = qs("#jlJobSelect");
      state.selectedJobLineJobId = sel ? sel.value : "";
      await refreshJobLines();
    });

    bindForm("#jobLineForm", async (data, form) => {
      const jobId = state.selectedJobLineJobId || ((qs("#jlJobSelect") || {}).value || "");
      if (!jobId) {
        throw new Error("Select a job before maintaining job lines.");
      }
      const editLineId = (qs("#jlEditLineId") || {}).value || "";
      if (data.line_type !== "stock") {
        delete data.stock_item;
      }
      if (editLineId) {
        await api(`/api/jobs/${jobId}/job-line/${editLineId}/`, { method: "PATCH", data });
      } else {
        await api(`/api/jobs/${jobId}/job-line/`, { method: "POST", data });
      }
      const sel = qs("#jlJobSelect");
      if (sel) {
        sel.value = jobId;
      }
      clearJobLineEdit();
      showFlash(editLineId ? "Job line updated." : "Job line created.");
      await reloadAll();
    });

    bindForm("#jobCardForm", async (data, form) => {
      const jobSel = qs("#jcJob");
      const jobId = jobSel ? jobSel.value : "";
      if (!jobId) {
        throw new Error("Select a job before adding updates.");
      }
      const entryEditId = (qs("#jobEntryEditId") || {}).value || "";
      if (entryEditId) {
        await api(`/api/jobs/${jobId}/job-card-entry/${entryEditId}/`, { method: "PATCH", data });
      } else {
        await api(`/api/jobs/${jobId}/job-card-entry/`, { method: "POST", data });
      }
      const selectedJob = jobSel ? jobSel.value : "";
      form.reset();
      if (jobSel) {
        jobSel.value = selectedJob;
      }
      clearJobEntryEdit();
      showFlash(entryEditId ? "Job team entry updated." : "Job card entry saved.");
      await reloadAll();
    });

    bindForm("#supplierForm", async (data, form) => {
      const supplierEditId = (qs("#supplierEditId") || {}).value || "";
      if (supplierEditId) {
        await api(`/api/suppliers/${supplierEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/suppliers/", { method: "POST", data });
      }
      form.reset();
      clearSupplierEditMode();
      showFlash(supplierEditId ? "Supplier updated." : "Supplier created.");
      await reloadAll();
    });

    bindForm("#poForm", async (data, form) => {
      const poEditId = (qs("#poEditId") || {}).value || "";
      if (poEditId) {
        await api(`/api/purchase-orders/${poEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/purchase-orders/", { method: "POST", data });
      }
      form.reset();
      clearPoEditMode();
      togglePanel("#poCreatePanel", false);
      showFlash(poEditId ? "Purchase order updated." : "Purchase order created.");
      await reloadAll();
    });

    bindForm("#poLineForm", async (data, form) => {
      const poId = data.purchase_order;
      const lineId = (qs("#polEditLineId") || {}).value || "";
      delete data.purchase_order;
      if (data.line_type !== "stock") {
        delete data.stock_item;
      }
      if (lineId) {
        await api(`/api/purchase-orders/${poId}/line/${lineId}/`, { method: "PATCH", data });
      } else {
        await api(`/api/purchase-orders/${poId}/add_line/`, { method: "POST", data });
      }
      form.reset();
      clearPoLineEdit();
      showFlash(lineId ? "PO line updated." : "PO line added.");
      await reloadAll();
    });

    bindForm("#grForm", async (data, form) => {
      const poId = data.purchase_order || ((qs("#grPo") || {}).value || "");
      if (!poId) {
        throw new Error("Select a purchase order.");
      }
      const receiveAll = Boolean((qs("#grReceiveAll") || {}).checked);
      const markComplete = Boolean((qs("#grMarkPoComplete") || {}).checked);
      const lines = [];
      qsa("[data-gr-line]").forEach((chk) => {
        if (!chk.checked && !receiveAll) {
          return;
        }
        const lineId = chk.getAttribute("data-gr-line");
        const qtyInput = qs(`[data-gr-qty="${lineId}"]`);
        const notesInput = qs(`[data-gr-notes="${lineId}"]`);
        const qty = qtyInput ? qtyInput.value : "";
        if (!qty || Number(qty) <= 0) {
          return;
        }
        lines.push({
          purchase_order_line: Number(lineId),
          quantity_received: qty,
          notes: notesInput ? notesInput.value : "",
        });
      });
      const payload = {
        purchase_order: poId,
        receive_all: receiveAll,
        lines,
        mark_po_complete: markComplete,
        notes: data.notes || "",
      };
      await api("/api/good-receivings/create-good-receipt/", { method: "POST", data: payload });
      form.reset();
      togglePanel("#grCreatePanel", false);
      showFlash("Good receipt created.");
      await reloadAll();
    });

    bindForm("#stockForm", async (data) => {
      const stockEditId = (qs("#stockEditId") || {}).value || "";
      const createInlineUom = Boolean((qs("#stockCreateUom") || {}).checked);
      if (createInlineUom) {
        const uomCode = ((qs("#stockInlineUomCode") || {}).value || "").trim().toUpperCase();
        const uomName = ((qs("#stockInlineUomName") || {}).value || "").trim();
        const uomBase = ((qs("#stockInlineUomBase") || {}).value || "").trim();
        const uomFactor = ((qs("#stockInlineUomFactor") || {}).value || "1.00").trim();
        if (!uomCode || !uomName) {
          throw new Error("New UOM code and name are required when inline UOM creation is enabled.");
        }
        const uomPayload = { code: uomCode, name: uomName, conversion_factor: uomFactor, is_active: true };
        if (uomBase) {
          uomPayload.base_unit = uomBase;
        }
        const newUom = await api("/api/units/", { method: "POST", data: uomPayload });
        data.unit_of_measure = newUom.id;
      }

      if (stockEditId) {
        await api(`/api/stock/items/${stockEditId}/`, { method: "PATCH", data });
      } else {
        await api("/api/stock/items/", { method: "POST", data });
      }
      clearStockEditMode();
      showFlash(stockEditId ? "Stock item updated." : "Stock item created.");
      await reloadAll();
    });

    bindForm("#bankForm", async (data, form) => {
      await api("/api/bank-accounts/", { method: "POST", data });
      form.reset();
      showFlash("Bank account created.");
      await reloadAll();
    });

    bindForm("#supplierInvoiceForm", async (data, form) => {
      if (data.good_receivings && !Array.isArray(data.good_receivings)) {
        data.good_receivings = [data.good_receivings];
      }
      if (Array.isArray(data.good_receivings) && data.good_receivings.length) {
        data.good_receiving = data.good_receivings[0];
      }
      await api("/api/supplier-invoices/", { method: "POST", data });
      form.reset();
      showFlash("Supplier invoice created.");
      await reloadAll();
    });

    bindForm("#customerInvoiceForm", async (data, form) => {
      await api("/api/invoices/create-ad-hoc/", { method: "POST", data });
      form.reset();
      showFlash("Customer invoice created.");
      await reloadAll();
    });

    bindForm("#paymentForm", async (data, form) => {
      const paymentType = data.payment_type;
      if (paymentType === "customer") {
        const customerInvoiceSel = qs("#payCustomerInvoice");
        const invoiceId = customerInvoiceSel ? customerInvoiceSel.value : "";
        if (!invoiceId) {
          throw new Error("Select a customer invoice for customer receipt allocation.");
        }
        data.allocations = [{ customer_invoice: Number(invoiceId), amount: data.amount }];
        delete data.supplier_invoice;
      } else {
        if (!data.supplier_invoice) {
          throw new Error("Select a supplier invoice for supplier payment.");
        }
        delete data.customer;
      }
      const created = await api("/api/payments/", { method: "POST", data });
      if (window.confirm("Payment created. Verify now?")) {
        await api(`/api/payments/${created.id}/verify/`, { method: "POST", data: {} });
      }
      form.reset();
      showFlash("Payment processed.");
      await reloadAll();
    });

    bindForm("#roadmapForm", async (data, form) => {
      const editId = form.dataset.editId || "";
      if (editId) {
        await api(`/api/roadmap-items/${editId}/`, { method: "PATCH", data });
      } else {
        await api("/api/roadmap-items/", { method: "POST", data });
      }
      form.reset();
      delete form.dataset.editId;
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.textContent = "Create Roadmap Item";
      }
      showFlash(editId ? "Roadmap item updated." : "Roadmap item created.");
      await reloadAll();
    });

    bindForm("#enhancementForm", async (data, form) => {
      await api("/api/enhancement-requests/", { method: "POST", data });
      form.reset();
      showFlash("Enhancement request submitted.");
      await reloadAll();
    });

    bindForm("#supportTicketForm", async (data, form) => {
      const ticket = await api("/api/support-tickets/", { method: "POST", data });
      form.reset();
      showFlash("Support ticket submitted.");
      await reloadAll();
      await loadSupportTicketDetail(ticket.id);
    });

    bindForm("#supportMessageForm", async (data, form) => {
      const ticketId = (qs("#supportMessageTicketId") || {}).value || state.selectedSupportTicketId || "";
      if (!ticketId) {
        throw new Error("Select a ticket first.");
      }
      await api(`/api/support-tickets/${ticketId}/messages/`, { method: "POST", data });
      form.reset();
      const ticketHidden = qs("#supportMessageTicketId");
      if (ticketHidden) {
        ticketHidden.value = String(ticketId);
      }
      showFlash("Ticket message added.");
      await reloadAll();
      await loadSupportTicketDetail(ticketId);
    });

    bindForm("#platformCompanyForm", async (_data) => {
      const companyId = (qs("#platformCompanyEditId") || {}).value || "";
      if (!companyId) {
        throw new Error("Select a company record first.");
      }
      const form = qs("#platformCompanyForm");
      if (!form) {
        throw new Error("Company maintenance form not available.");
      }
      const payload = {
        name: ((form.querySelector('[name="name"]') || {}).value || "").trim(),
        country: ((form.querySelector('[name="country"]') || {}).value || "").trim(),
        subscription_status: ((form.querySelector('[name="subscription_status"]') || {}).value || "active").trim(),
        is_locked: Boolean((qs("#platformCompanyIsLocked") || {}).checked),
        lock_reason: ((form.querySelector('[name="lock_reason"]') || {}).value || "").trim(),
      };
      if (!payload.name) {
        throw new Error("Company name is required.");
      }
      await api(`/api/accounts/admin-companies/${companyId}/`, {
        method: "PATCH",
        data: payload,
      });
      await reloadAll();
      await openPlatformCompanyEditorById(companyId);
      showFlash("Company record updated.");
    });

    bindForm("#platformOnboardingForm", async (_data) => {
      const requestId = (qs("#platformOnboardingEditId") || {}).value || "";
      if (!requestId) {
        throw new Error("Select an onboarding request first.");
      }
      const form = qs("#platformOnboardingForm");
      if (!form) {
        throw new Error("Onboarding maintenance form not available.");
      }
      const companyName = ((form.querySelector('[name="company_name"]') || {}).value || "").trim();
      if (!companyName) {
        throw new Error("Company name is required.");
      }
      const subscriptionRequest = {
        plan_code: ((form.querySelector('[name="plan_code"]') || {}).value || "starter").trim(),
        monthly_fee: ((form.querySelector('[name="monthly_fee"]') || {}).value || "").trim(),
        billing_contact_email: ((form.querySelector('[name="billing_contact_email"]') || {}).value || "").trim(),
        auto_invoicing_enabled: Boolean((qs("#platformOnboardingAutoInvoicing") || {}).checked),
        auto_payment_enabled: Boolean((qs("#platformOnboardingAutoPayment") || {}).checked),
        payment_method_brand: ((form.querySelector('[name="payment_method_brand"]') || {}).value || "").trim(),
        payment_method_last4: ((form.querySelector('[name="payment_method_last4"]') || {}).value || "").trim(),
        reseller_partner_id: ((form.querySelector('[name="reseller_partner_id"]') || {}).value || "").trim(),
      };
      const payload = {
        company_name: companyName,
        country: ((form.querySelector('[name="country"]') || {}).value || "").trim(),
        notes: ((form.querySelector('[name="notes"]') || {}).value || "").trim(),
        subscription_request: subscriptionRequest,
      };
      if (!payload.subscription_request.monthly_fee) {
        delete payload.subscription_request.monthly_fee;
      }
      if (!payload.subscription_request.billing_contact_email) {
        delete payload.subscription_request.billing_contact_email;
      }
      if (!payload.subscription_request.payment_method_brand) {
        delete payload.subscription_request.payment_method_brand;
      }
      if (!payload.subscription_request.payment_method_last4) {
        delete payload.subscription_request.payment_method_last4;
      }
      if (!payload.subscription_request.reseller_partner_id) {
        delete payload.subscription_request.reseller_partner_id;
      } else {
        payload.subscription_request.reseller_partner_id = Number(payload.subscription_request.reseller_partner_id);
      }
      await api(`/api/accounts/company-onboarding/${requestId}/update/`, {
        method: "POST",
        data: payload,
      });
      await reloadAll();
      await openPlatformOnboardingEditorById(requestId);
      showFlash("Onboarding request updated.");
    });

    bindForm("#platformUserForm", async (_data) => {
      const userId = (qs("#platformUserEditId") || {}).value || "";
      if (!userId) {
        throw new Error("Select a user record first.");
      }
      const form = qs("#platformUserForm");
      if (!form) {
        throw new Error("User maintenance form not available.");
      }
      const payload = {
        full_name: ((form.querySelector('[name="full_name"]') || {}).value || "").trim(),
        role: ((form.querySelector('[name="role"]') || {}).value || "staff").trim(),
        is_staff: Boolean((qs("#platformUserIsStaff") || {}).checked),
        is_active: Boolean((qs("#platformUserIsActive") || {}).checked),
      };
      await api(`/api/accounts/admin-users/${userId}/`, {
        method: "PATCH",
        data: payload,
      });
      await reloadAll();
      await openPlatformUserEditorById(userId);
      showFlash("User record updated.");
    });

    bindForm("#platformAccessRequestForm", async (_data) => {
      const requestId = (qs("#platformAccessEditId") || {}).value || "";
      if (!requestId) {
        throw new Error("Select an access request first.");
      }
      const form = qs("#platformAccessRequestForm");
      if (!form) {
        throw new Error("Access request form not available.");
      }
      const payload = {
        role: ((form.querySelector('[name="role"]') || {}).value || "").trim(),
        is_default: Boolean((qs("#platformAccessIsDefault") || {}).checked),
      };
      await api(`/api/accounts/access-requests/${requestId}/update/`, {
        method: "POST",
        data: payload,
      });
      await reloadAll();
      await openPlatformAccessEditorById(requestId);
      showFlash("Access request updated.");
    });

    bindForm("#platformResellerForm", async (_data) => {
      const resellerId = (qs("#platformResellerEditId") || {}).value || "";
      if (!resellerId) {
        throw new Error("Select a reseller record first.");
      }
      const form = qs("#platformResellerForm");
      if (!form) {
        throw new Error("Reseller maintenance form not available.");
      }
      const payload = {
        partner_name: ((form.querySelector('[name="partner_name"]') || {}).value || "").trim(),
        support_email: ((form.querySelector('[name="support_email"]') || {}).value || "").trim(),
        notes: ((form.querySelector('[name="notes"]') || {}).value || "").trim(),
      };
      if (!payload.partner_name) {
        throw new Error("Partner name is required.");
      }
      if (!payload.support_email) {
        throw new Error("Support email is required.");
      }
      await api(`/api/accounts/reseller-partners/${resellerId}/`, {
        method: "PATCH",
        data: payload,
      });
      await reloadAll();
      await openPlatformResellerEditorById(resellerId);
      showFlash("Reseller record updated.");
    });

    const jobCheckinBtn = qs("#jobCheckinBtn");
    if (jobCheckinBtn) {
      jobCheckinBtn.addEventListener("click", async () => {
        const jobSel = qs("#jcJob");
        const jobId = jobSel ? jobSel.value : "";
        if (!jobId) {
          showFlash("Select a job first.", "error");
          return;
        }
        try {
          await api(`/api/jobs/${jobId}/mobile-checkin/`, { method: "POST", data: { message: "Team checked in from UI." } });
          showFlash("Mobile check-in recorded.");
          await reloadAll();
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const jobSendCardBtn = qs("#jobSendCardBtn");
    if (jobSendCardBtn) {
      jobSendCardBtn.addEventListener("click", async () => {
        const jobSel = qs("#jcJob");
        const jobId = jobSel ? jobSel.value : "";
        if (!jobId) {
          showFlash("Select a job first.", "error");
          return;
        }
        try {
          await api(`/api/jobs/${jobId}/job-card-send/`, { method: "POST", data: {} });
          showFlash("Job card sent to team.");
          await reloadAll();
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const jobCompleteBtn = qs("#jobCompleteBtn");
    if (jobCompleteBtn) {
      jobCompleteBtn.addEventListener("click", async () => {
        const jobSel = qs("#jcJob");
        const jobId = jobSel ? jobSel.value : "";
        if (!jobId) {
          showFlash("Select a job first.", "error");
          return;
        }
        try {
          const completionNote = (qs("#jobCompletionNote") || {}).value || "Completed via TradeBox UI test flow.";
          const defaultMarkup = (qs("#jobDefaultMarkup") || {}).value || "25.00";
          const discountAmount = (qs("#jobInvoiceDiscount") || {}).value || "0.00";
          await api(`/api/jobs/${jobId}/mobile-complete/`, {
            method: "POST",
            data: {
              completion_note: completionNote,
              create_invoice: true,
              issue_invoice: true,
              include_quote_lines: true,
              include_job_card_lines: true,
              include_additional_charges: true,
              pricing_mode: "cost_plus",
              default_markup_percent: defaultMarkup,
              discount_amount: discountAmount,
              complete_work_requests: true,
            },
          });
          showFlash("Job completed and invoice processed from quote + job card lines.");
          await reloadAll();
        } catch (err) {
          showFlash(err.message, "error");
        }
      });
    }

    const opsForm = qs("#opsForm");
    if (opsForm) {
      opsForm.addEventListener("submit", (e) => e.preventDefault());
    }
  }

  function bindActionDelegates() {
    document.addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-action]");
      if (!btn) {
        return;
      }
      const id = btn.dataset.id;
      const action = btn.dataset.action;
      let requiresReload = true;

      try {
        if (action === "wr-ack") {
          await api(`/api/work-requests/${id}/acknowledge/`, { method: "POST", data: { notes: "Acknowledged from UI." } });
          showFlash("Work request acknowledged.");
        } else if (action === "wr-edit") {
          const item = state.workRequests.find((x) => String(x.id) === String(id));
          if (!item) {
            throw new Error("Work request not found.");
          }
          setWorkRequestFormForEdit(item);
          activateScreen("work-requests");
          showFlash(`Editing work request #${item.id}.`);
          requiresReload = false;
        } else if (action === "customer-view" || action === "customer-query") {
          setOpsEntitySelection("customers", String(id));
          activateScreen("ops");
          await refreshCustomerVisibility();
          showFlash("Customer query loaded.");
          requiresReload = false;
        } else if (action === "customer-edit") {
          const item = state.customers.find((x) => String(x.id) === String(id));
          if (!item) {
            throw new Error("Customer not found.");
          }
          setCustomerFormForEdit(item);
          activateScreen("customers");
          showFlash(`Editing customer ${item.name}.`);
          requiresReload = false;
        } else if (action === "wr-quote") {
          await api(`/api/work-requests/${id}/create_quote/`, { method: "POST", data: {} });
          showFlash("Quote created from work request.");
        } else if (action === "wr-job") {
          await api(`/api/work-requests/${id}/create_job/`, { method: "POST", data: {} });
          showFlash("Job created from work request.");
        } else if (action === "supplier-query") {
          setOpsEntitySelection("suppliers", String(id));
          activateScreen("ops");
          await refreshSupplierVisibility();
          showFlash("Supplier query loaded.");
          requiresReload = false;
        } else if (action === "supplier-edit") {
          const item = state.suppliers.find((x) => String(x.id) === String(id));
          if (!item) {
            throw new Error("Supplier not found.");
          }
          setSupplierFormForEdit(item);
          activateScreen("suppliers");
          showFlash(`Editing supplier ${item.name}.`);
          requiresReload = false;
        } else if (action === "q-send") {
          await api(`/api/quotes/${id}/send/`, { method: "POST", data: {} });
          showFlash("Quote sent.");
        } else if (action === "q-edit") {
          const quote = state.quotes.find((x) => String(x.id) === String(id));
          if (!quote) {
            throw new Error("Quote not found.");
          }
          setQuoteFormForEdit(quote);
          activateScreen("quotes");
          showFlash(`Editing quote ${quote.number}.`);
          requiresReload = false;
        } else if (action === "q-preview") {
          const quotePreviewSel = qs("#quotePreviewSelect");
          if (quotePreviewSel) {
            quotePreviewSel.value = id;
          }
          state.selectedQuotePreviewId = String(id);
          state.selectedQuoteCrudId = String(id);
          const qlCrudSel = qs("#qlCrudQuote");
          if (qlCrudSel) {
            qlCrudSel.value = id;
          }
          const quoteAcceptSel = qs("#quoteAcceptSelect");
          if (quoteAcceptSel) {
            quoteAcceptSel.value = id;
            syncQuoteAcceptTargetJobs(String(id));
          }
          activateScreen("quotes");
          toggleSection("#quotePreviewPanel", true);
          renderQuotePreview();
          await refreshQuoteLineCrud();
          showFlash("Quote preview loaded.");
          requiresReload = false;
        } else if (action === "q-accept") {
          const quoteAcceptSel = qs("#quoteAcceptSelect");
          if (quoteAcceptSel) {
            quoteAcceptSel.value = id;
            syncQuoteAcceptTargetJobs(String(id));
          }
          activateScreen("quotes");
          toggleSection("#quoteAcceptPanel", true);
          showFlash("Quote selected for acceptance. Use Accept Pending Lines To Job.");
          requiresReload = false;
        } else if (action === "q-invoice") {
          await api(`/api/quotes/${id}/to_invoice/`, { method: "POST", data: {} });
          showFlash("Invoice created from quote.");
        } else if (action === "quote-line-edit") {
          const line = (state.quoteCrudLines || []).find((x) => String(x.id) === String(id));
          if (!line) {
            throw new Error("Quote line not found.");
          }
          setQuoteLineEditForm(line);
          showFlash(`Editing quote line #${line.id}.`);
          requiresReload = false;
        } else if (action === "quote-line-delete") {
          const quoteId = state.selectedQuoteCrudId || ((qs("#qlCrudQuote") || {}).value || "");
          if (!quoteId) {
            throw new Error("Select a quote first.");
          }
          await api(`/api/quotes/${quoteId}/line/${id}/`, { method: "DELETE" });
          showFlash("Quote line deleted.");
        } else if (action === "job-line-edit") {
          const line = (state.jobLines || []).find((x) => String(x.id) === String(id));
          if (!line) {
            throw new Error("Job line not found.");
          }
          setJobLineEditForm(line);
          activateScreen("jobs");
          showFlash(`Editing job line #${line.id}.`);
          requiresReload = false;
        } else if (action === "job-line-delete") {
          const jobId = state.selectedJobLineJobId || ((qs("#jlJobSelect") || {}).value || "");
          if (!jobId) {
            throw new Error("Select a job first.");
          }
          await api(`/api/jobs/${jobId}/job-line/${id}/`, { method: "DELETE" });
          showFlash("Job line deleted.");
        } else if (action === "job-edit") {
          const job = state.jobs.find((x) => String(x.id) === String(id));
          if (!job) {
            throw new Error("Job not found.");
          }
          setJobFormForEdit(job);
          activateScreen("jobs");
          await refreshJobLines();
          await refreshJobCardSnapshot();
          showFlash(`Editing job ${job.job_number || ("#" + job.id)}.`);
          requiresReload = false;
        } else if (action === "job-entry-edit") {
          const entry = (state.activeJobCardEntries || []).find((x) => String(x.id) === String(id));
          if (!entry) {
            throw new Error("Job entry not found.");
          }
          setJobEntryFormForEdit(entry);
          showFlash(`Editing job entry #${entry.id}.`);
          requiresReload = false;
        } else if (action === "job-entry-delete") {
          const jobId = ((qs("#jcJob") || {}).value || "");
          if (!jobId) {
            throw new Error("Select a job first.");
          }
          await api(`/api/jobs/${jobId}/job-card-entry/${id}/`, { method: "DELETE" });
          clearJobEntryEdit();
          showFlash("Job entry deleted.");
        } else if (action === "stock-edit") {
          const item = state.stockItems.find((x) => String(x.id) === String(id));
          if (!item) {
            throw new Error("Stock item not found.");
          }
          setStockFormForEdit(item);
          activateScreen("stock");
          toggleSection("#stockEditorPanel", true);
          showFlash(`Editing stock item ${item.sku}.`);
          requiresReload = false;
        } else if (action === "stock-view" || action === "stock-query") {
          setOpsEntitySelection("stock-items", String(id));
          activateScreen("ops");
          await refreshStockVisibility();
          showFlash("Stock query loaded.");
          requiresReload = false;
        } else if (action === "inv-issue") {
          await api(`/api/invoices/${id}/issue/`, { method: "POST", data: {} });
          showFlash("Invoice issued.");
        } else if (action === "inv-view") {
          const inv = await api(`/api/invoices/${id}/`);
          state.invoiceDetail = inv;
          activateScreen("invoices");
          renderInvoiceDetail(inv);
          showFlash(`Invoice ${inv.number} loaded.`);
          requiresReload = false;
        } else if (action === "inv-paid") {
          await api(`/api/invoices/${id}/mark_paid/`, { method: "POST", data: {} });
          showFlash("Invoice marked paid.");
        } else if (action === "po-edit") {
          const po = state.purchaseOrders.find((x) => String(x.id) === String(id));
          if (!po) {
            throw new Error("Purchase order not found.");
          }
          setPoFormForEdit(po);
          activateScreen("purchase-orders");
          state.selectedPoMaintainId = String(po.id);
          await refreshPoMaintainLines();
          showFlash(`Editing ${po.po_number}.`);
          requiresReload = false;
        } else if (action === "po-send") {
          await api(`/api/purchase-orders/${id}/send/`, { method: "POST", data: {} });
          showFlash("Purchase order sent (PDF generated).");
        } else if (action === "po-print") {
          await api(`/api/purchase-orders/${id}/print/`, { method: "POST", data: {} });
          showFlash("Purchase order print PDF generated.");
        } else if (action === "po-line-edit") {
          const line = (state.poMaintainLines || []).find((x) => String(x.id) === String(id));
          if (!line) {
            throw new Error("PO line not found.");
          }
          setPoLineFormForEdit(line);
          showFlash(`Editing PO line #${line.id}.`);
          requiresReload = false;
        } else if (action === "po-line-delete") {
          const poId = state.selectedPoMaintainId || ((qs("#polPo") || {}).value || "");
          if (!poId) {
            throw new Error("Select a purchase order first.");
          }
          await api(`/api/purchase-orders/${poId}/line/${id}/`, { method: "DELETE" });
          clearPoLineEdit();
          showFlash("PO line deleted.");
        } else if (action === "pay-verify") {
          await api(`/api/payments/${id}/verify/`, { method: "POST", data: {} });
          showFlash("Payment verified.");
        } else if (action === "access-approve") {
          await api(`/api/accounts/access-requests/${id}/approve/`, { method: "POST", data: {} });
          if (state.platformAccessDetail && String(state.platformAccessDetail.id) === String(id)) {
            clearPlatformAccessEditor();
          }
          showFlash("Access request approved.");
        } else if (action === "access-reject") {
          await api(`/api/accounts/access-requests/${id}/reject/`, { method: "POST", data: {} });
          if (state.platformAccessDetail && String(state.platformAccessDetail.id) === String(id)) {
            clearPlatformAccessEditor();
          }
          showFlash("Access request rejected.");
        } else if (action === "platform-access-query" || action === "platform-access-edit") {
          await openPlatformAccessEditorById(id);
          showFlash("Access request loaded.");
          requiresReload = false;
        } else if (action === "platform-company-query") {
          await openPlatformCompanyEditorById(id);
          showFlash("Company record loaded.");
          requiresReload = false;
        } else if (action === "platform-company-edit") {
          await openPlatformCompanyEditorById(id);
          showFlash("Company record loaded for edit.");
          requiresReload = false;
        } else if (action === "onboarding-approve") {
          const notes =
            state.platformOnboardingDetail && String(state.platformOnboardingDetail.id) === String(id)
              ? (((qs('#platformOnboardingForm [name="decision_notes"]') || {}).value || "").trim())
              : "";
          await api(`/api/accounts/company-onboarding/${id}/approve/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          if (state.platformOnboardingDetail && String(state.platformOnboardingDetail.id) === String(id)) {
            clearPlatformOnboardingEditor();
          }
          showFlash("Company onboarding approved.");
        } else if (action === "onboarding-query") {
          await openPlatformOnboardingEditorById(id);
          showFlash("Onboarding request loaded.");
          requiresReload = false;
        } else if (action === "onboarding-edit") {
          await openPlatformOnboardingEditorById(id);
          showFlash("Onboarding request loaded for edit.");
          requiresReload = false;
        } else if (action === "onboarding-reject") {
          const notes =
            state.platformOnboardingDetail && String(state.platformOnboardingDetail.id) === String(id)
              ? (((qs('#platformOnboardingForm [name="decision_notes"]') || {}).value || "").trim())
              : "";
          await api(`/api/accounts/company-onboarding/${id}/reject/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          if (state.platformOnboardingDetail && String(state.platformOnboardingDetail.id) === String(id)) {
            clearPlatformOnboardingEditor();
          }
          showFlash("Company onboarding rejected.");
        } else if (action === "platform-company-activate") {
          await api(`/api/accounts/admin-companies/${id}/`, {
            method: "PATCH",
            data: {
              subscription_status: "active",
              is_locked: false,
              lock_reason: "",
            },
          });
          await reloadAll();
          await openPlatformCompanyEditorById(id);
          showFlash("Company set to active.");
          requiresReload = false;
        } else if (action === "platform-company-hold") {
          await api(`/api/accounts/admin-companies/${id}/`, {
            method: "PATCH",
            data: {
              subscription_status: "past_due",
              is_locked: true,
              lock_reason: "On hold due to non payment",
            },
          });
          await reloadAll();
          await openPlatformCompanyEditorById(id);
          showFlash("Company set to on-hold.");
          requiresReload = false;
        } else if (action === "platform-company-grace-week") {
          await api(`/api/accounts/admin-companies/${id}/extend-subscription-week/`, {
            method: "POST",
            data: {},
          });
          await reloadAll();
          await openPlatformCompanyEditorById(id);
          showFlash("Company grace period extended by 1 week.");
          requiresReload = false;
        } else if (action === "platform-user-query") {
          await openPlatformUserEditorById(id);
          showFlash("User record loaded.");
          requiresReload = false;
        } else if (action === "platform-user-edit") {
          await openPlatformUserEditorById(id);
          showFlash("User record loaded for edit.");
          requiresReload = false;
        } else if (action === "platform-user-toggle") {
          const currentlyActive = String(btn.dataset.active || "") === "1";
          await api(`/api/accounts/admin-users/${id}/`, {
            method: "PATCH",
            data: { is_active: !currentlyActive },
          });
          await reloadAll();
          await openPlatformUserEditorById(id);
          showFlash(!currentlyActive ? "User activated." : "User deactivated.");
          requiresReload = false;
        } else if (action === "roadmap-edit") {
          if (!state.isSuperuser) {
            throw new Error("Only superusers can edit roadmap items.");
          }
          const item = (state.roadmapItems || []).find((x) => String(x.id) === String(id));
          if (!item) {
            throw new Error("Roadmap item not found.");
          }
          const form = qs("#roadmapForm");
          if (!form) {
            throw new Error("Roadmap form not found.");
          }
          form.dataset.editId = String(item.id);
          const fieldMap = {
            title: item.title || "",
            status: item.status || "planned",
            target_year: item.target_year || "",
            target_quarter: item.target_quarter || "",
            details: item.details || "",
          };
          Object.keys(fieldMap).forEach((key) => {
            const field = form.querySelector(`[name="${key}"]`);
            if (field) {
              field.value = fieldMap[key];
            }
          });
          const submitBtn = form.querySelector('button[type="submit"]');
          if (submitBtn) {
            submitBtn.textContent = "Update Roadmap Item";
          }
          activateScreen("roadmap");
          showFlash("Roadmap item loaded for edit.");
          requiresReload = false;
        } else if (action === "enhancement-accept") {
          const reviewNotes = window.prompt("Review notes (optional):", "") || "";
          const createRoadmap = window.confirm("Create a roadmap item from this enhancement?");
          await api(`/api/enhancement-requests/${id}/accept/`, {
            method: "POST",
            data: {
              review_notes: reviewNotes,
              create_roadmap_item: createRoadmap,
            },
          });
          showFlash("Enhancement request accepted.");
        } else if (action === "enhancement-reject") {
          const reviewNotes = window.prompt("Reason for rejection:", "") || "";
          await api(`/api/enhancement-requests/${id}/reject/`, {
            method: "POST",
            data: { review_notes: reviewNotes },
          });
          showFlash("Enhancement request rejected.");
        } else if (action === "support-view") {
          await loadSupportTicketDetail(id);
          activateScreen("support");
          showFlash("Support ticket loaded.");
          requiresReload = false;
        } else if (action === "support-resolve") {
          await api(`/api/support-tickets/${id}/resolve/`, { method: "POST", data: {} });
          if (state.selectedSupportTicketId && String(state.selectedSupportTicketId) === String(id)) {
            await loadSupportTicketDetail(id);
          }
          showFlash("Support ticket resolved.");
        } else if (action === "support-close") {
          await api(`/api/support-tickets/${id}/close/`, { method: "POST", data: {} });
          if (state.selectedSupportTicketId && String(state.selectedSupportTicketId) === String(id)) {
            await loadSupportTicketDetail(id);
          }
          showFlash("Support ticket closed.");
        } else if (action === "platform-reseller-query") {
          await openPlatformResellerEditorById(id);
          showFlash("Reseller record loaded.");
          requiresReload = false;
        } else if (action === "platform-reseller-edit") {
          await openPlatformResellerEditorById(id);
          showFlash("Reseller record loaded for edit.");
          requiresReload = false;
        } else if (action === "platform-reseller-approve") {
          const notes =
            state.platformResellerDetail && String(state.platformResellerDetail.id) === String(id)
              ? (((qs('#platformResellerForm [name="decision_notes"]') || {}).value || "").trim())
              : "";
          await api(`/api/accounts/reseller-partners/${id}/approve/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          await reloadAll();
          await openPlatformResellerEditorById(id);
          showFlash("Reseller approved.");
          requiresReload = false;
        } else if (action === "platform-reseller-reject") {
          const notes =
            state.platformResellerDetail && String(state.platformResellerDetail.id) === String(id)
              ? (((qs('#platformResellerForm [name="decision_notes"]') || {}).value || "").trim())
              : "";
          await api(`/api/accounts/reseller-partners/${id}/reject/`, {
            method: "POST",
            data: { decision_notes: notes },
          });
          await reloadAll();
          await openPlatformResellerEditorById(id);
          showFlash("Reseller rejected.");
          requiresReload = false;
        }
        if (requiresReload) {
          await reloadAll();
        }
      } catch (err) {
        showFlash(err.message, "error");
      }
    });
  }

  function renderOpsTable(rows) {
    const table = qs("#opsTable");
    if (!table) {
      return;
    }

    if (!rows.length) {
      table.innerHTML = "<thead><tr><th>Result</th></tr></thead><tbody><tr><td>No records</td></tr></tbody>";
      return;
    }

    const keys = Object.keys(rows[0]).slice(0, 8);
    renderTable(
      "#opsTable",
      keys.map((k) => ({
        title: k,
        value: (r) => {
          const val = r[k];
          if (typeof val === "object" && val !== null) {
            return JSON.stringify(val);
          }
          return val;
        },
      })),
      rows
    );
  }

  async function reloadAll() {
    await refreshReferenceData();
    renderAllTables();
    await Promise.all([
      refreshCustomerVisibility(),
      refreshStockVisibility(),
      refreshSupplierVisibility(),
      refreshQuoteLineCrud(),
      refreshJobLines(),
      refreshPlatformAdminData(),
    ]);
    await loadDashboard();
  }

  async function initApp() {
    bindNav();
    bindDynamicBehavior();
    bindForms();
    bindActionDelegates();

    const logoutBtn = qs("#logoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        try {
          await api("/api/accounts/logout/", { method: "POST", data: {} });
        } catch (_err) {
          // ignore
        }
        window.location.href = "/app/login/";
      });
    }

    try {
      await loadCompany();
      await reloadAll();
      activateScreen("dashboard");
    } catch (err) {
      showFlash(err.message, "error");
      window.setTimeout(() => {
        window.location.href = "/app/login/";
      }, 900);
    }
  }

  function boot() {
    if (qs("#loginForm") || qs("#registerUserForm") || qs("#registerCompanyForm") || qs("#registerResellerForm")) {
      bindLogin();
      return;
    }
    if (qs(".tb-shell")) {
      initApp();
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
