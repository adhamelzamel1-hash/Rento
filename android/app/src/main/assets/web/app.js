/* Rento mobile app — vanilla JS, RTL-first. Talks to mobile/server.py. */
"use strict";

const $ = (s) => document.querySelector(s);

const S = {
  boot: null,
  user: null,
  page: "dashboard",
  cache: {},
  lang: "ar",
};

const T = {
  extra: {
    ar: {
      search: "بحث", exportPdf: "PDF", exportExcel: "Excel", add: "إضافة", save: "حفظ",
      cancel: "إلغاء", edit: "تعديل", delete: "حذف", close: "إغلاق", ok: "حسناً",
      need_property: "أضف عقاراً أولاً", need_unit: "أضف وحدة أولاً", need_contract: "أضف عقداً أولاً",
      voided_status: "ملغاة", active_status: "سارية", void: "إلغاء الدفعة",
      confirm: "تأكيد", syncNow: "مزامنة الآن", settings: "الإعدادات", logout: "خروج",
      appLanguage: "اللغة", theme: "المظهر", vat: "نسبة الضريبة", expiry: "نافذة العقود المنتهية (يوم)",
      activeYear: "السنة المالية النشطة", account: "الحساب", cloud: "المزامنة السحابية",
      cloudUrl: "رابط المشروع", cloudKey: "المفتاح العام", cloudEmail: "البريد", cloudPassword: "كلمة المرور",
      connect: "اتصال", lastSync: "آخر مزامنة", notConnected: "غير متصل", connected: "متصل",
      changePassword: "تغيير كلمة المرور", oldPassword: "كلمة المرور الحالية", newPassword: "كلمة المرور الجديدة",
      addPayment: "تسجيل دفعة", renew: "تجديد", statement: "كشف حساب", schedule: "الجدول",
      today: "اليوم", day: "يوم", days: "أيام", units: "وحدات", vacant: "شاغرة", rented: "مؤجرة",
      maintenance: "تحت الصيانة", reserved: "محجوزة", occupancy: "الإشغال", quick: "إجراءات سريعة",
      noResults: "لا توجد نتائج", total: "الإجمالي", netx: "الصافي", vatx: "المستحق الضريبي",
      expiringIn: "تنتهي خلال", none: "لا يوجد", pickTheme: "اختر مظهر التطبيق",
      years: "السنوات", deleteConfirm: "هل تريد الحذف؟", voidReason: "سبب الإلغاء",
      old: "قبل", neww: "بعد", opening: "رصيد افتتاحي", call: "اتصال", whatsapp: "واتساب",
      exported: "تم تجهيز الملف", filters: "تصفية", allTypes: "كل الأنواع", allStatuses: "كل الحالات",
      running: "جارٍ...", contractOf: "عقد", since: "من", until: "إلى",
      cloud_ok: "تمت المزامنة",
      bioUnlock: "فتح بالبصمة", bioTitle: "فتح بالبصمة",
      bioOffer: "تحب تفعّل فتح التطبيق بالبصمة بدل كتابة كلمة المرور كل مرة؟",
      bioEnabled: "تم تفعيل البصمة", bioDisabled: "تم إيقاف البصمة",
      bioUnavailable: "البصمة غير مسجلة على الجهاز — سجّلها من إعدادات الموبايل الأول",
      bioCancelled: "البصمة اتلغت — اكتب كلمة المرور",
      on: "مفعّل", off: "متوقف", enable: "تفعيل", disable: "إيقاف",
      updates: "تحديث التطبيق", upd_hint: "يتحقق من أحدث إصدار منشور على GitHub",
      upd_check: "التحقق من التحديث", upd_install: "تنزيل وتثبيت",
      upd_available: "يتوفر إصدار جديد", upd_current: "أنت على أحدث إصدار",
      upd_downloading: "جارٍ تنزيل التحديث…", upd_failed: "فشل تنزيل التحديث",
      upd_ready: "تم تنزيل التحديث — أكمل التثبيت",
      exitTitle: "الخروج من التطبيق", exitAsk: "هل تريد مزامنة بياناتك مع السحابة قبل الخروج؟",
      exitSync: "مزامنة وخروج", exitSkip: "خروج بدون مزامنة", exitStay: "البقاء",
      exitSyncing: "جارٍ المزامنة…",
      bulkRenew: "تجديد عدة عقود", selectAll: "تحديد الكل", selected: "المحدد",
      renewN: "تجديد المحدد", renewDone: "تم تجديد", renewFailed: "فشل تجديد", renewNone: "اختر عقدًا واحدًا على الأقل",
      owners: "الملاك", addOwner: "مالك جديد", commissionPct: "العمولة", propertiesN: "عقارات",
      pendingNet: "صرفيات قيد الصرف", statement: "كشف حساب", recordPayout: "تسجيل صرفية",
      period: "الفترة (شهر)", grossCollected: "إجمالي المحصل", commission: "العمولة",
      deductions: "الخصومات", deductionLabel: "بيان الخصم", netPayable: "الصافي المستحق",
      payoutMethod: "طريقة الصرف", reference: "المرجع", markPaid: "تأكيد الصرف",
      payoutHistory: "سجل الصرفيات", dupPayoutAsk: "توجد صرفية لنفس الفترة. تسجيل صرفية إضافية؟",
      cash: "نقدي", transfer: "تحويل بنكي", cheque: "شيك",
    },
    en: {
      search: "Search", exportPdf: "PDF", exportExcel: "Excel", add: "Add", save: "Save",
      cancel: "Cancel", edit: "Edit", delete: "Delete", close: "Close", ok: "OK",
      need_property: "Add a property first", need_unit: "Add a unit first", need_contract: "Add a contract first",
      voided_status: "Void", active_status: "Active", void: "Void payment",
      confirm: "Confirm", syncNow: "Sync now", settings: "Settings", logout: "Log out",
      appLanguage: "Language", theme: "Theme", vat: "VAT rate", expiry: "Expiring window (days)",
      activeYear: "Active fiscal year", account: "Account", cloud: "Cloud sync",
      cloudUrl: "Project URL", cloudKey: "Publishable key", cloudEmail: "Email", cloudPassword: "Password",
      connect: "Connect", lastSync: "Last sync", notConnected: "Not connected", connected: "Connected",
      changePassword: "Change password", oldPassword: "Current password", newPassword: "New password",
      addPayment: "Record payment", renew: "Renew", statement: "Statement", schedule: "Schedule",
      today: "Today", day: "day", days: "days", units: "units", vacant: "Vacant", rented: "Rented",
      maintenance: "Maintenance", reserved: "Reserved", occupancy: "Occupancy", quick: "Quick actions",
      noResults: "No results", total: "Total", netx: "Net", vatx: "VAT payable",
      expiringIn: "Expiring in", none: "None", pickTheme: "Choose app theme",
      years: "Years", deleteConfirm: "Delete this record?", voidReason: "Void reason",
      old: "before", neww: "after", opening: "Opening balance", call: "Call", whatsapp: "WhatsApp",
      exported: "File ready", filters: "Filters", allTypes: "All types", allStatuses: "All statuses",
      running: "Working...", contractOf: "Contract", since: "From", until: "To",
      cloud_ok: "Sync OK",
      bioUnlock: "Fingerprint unlock", bioTitle: "Fingerprint unlock",
      bioOffer: "Enable fingerprint unlock instead of typing the password every time?",
      bioEnabled: "Fingerprint unlock enabled", bioDisabled: "Fingerprint unlock disabled",
      bioUnavailable: "No fingerprint enrolled on this device — add one in phone settings first",
      bioCancelled: "Fingerprint cancelled — enter your password",
      on: "On", off: "Off", enable: "Enable", disable: "Disable",
      updates: "App update", upd_hint: "Checks the latest release published on GitHub",
      upd_check: "Check for updates", upd_install: "Download & install",
      upd_available: "New version available", upd_current: "You are up to date",
      upd_downloading: "Downloading update…", upd_failed: "Update download failed",
      upd_ready: "Update downloaded — finish installing",
      exitTitle: "Leave the app", exitAsk: "Do you want to sync your data to the cloud before leaving?",
      exitSync: "Sync & leave", exitSkip: "Leave without syncing", exitStay: "Stay",
      exitSyncing: "Syncing…",
      bulkRenew: "Renew multiple", selectAll: "Select all", selected: "Selected",
      renewN: "Renew selected", renewDone: "Renewed", renewFailed: "Failed", renewNone: "Pick at least one contract",
      owners: "Owners", addOwner: "New owner", commissionPct: "Commission", propertiesN: "properties",
      pendingNet: "Pending payouts", statement: "Statement", recordPayout: "Record payout",
      period: "Period (month)", grossCollected: "Gross collected", commission: "Commission",
      deductions: "Deductions", deductionLabel: "Deduction label", netPayable: "Net payable",
      payoutMethod: "Payout method", reference: "Reference", markPaid: "Mark paid",
      payoutHistory: "Payout history", dupPayoutAsk: "A payout exists for this period. Record an additional one?",
      cash: "Cash", transfer: "Bank transfer", cheque: "Cheque",
    },
  },
};

function L(key) {
  const lang = S.lang === "ar" ? "ar" : "en";
  const labels = (S.boot && S.boot.labels) || {};
  if (labels[key]) return labels[key];
  if (T.extra[lang][key]) return T.extra[lang][key];
  if (T.extra.en[key]) return T.extra.en[key];
  return key;
}

const ICONS = {
  dashboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/><path d="M9.5 21v-6h5v6"/></svg>',
  properties: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="3" width="10" height="18" rx="1.5"/><path d="M14 9h6v12h-6"/><path d="M7 7h1.5M10.5 7H12M7 10.5h1.5M10.5 10.5H12M7 14h1.5M10.5 14H12M17 12v.01M17 15v.01"/></svg>',
  tenants: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="9" cy="8" r="3.4"/><path d="M2.8 20c.6-3.4 3.1-5.4 6.2-5.4s5.6 2 6.2 5.4"/><circle cx="17.5" cy="9.5" r="2.6"/><path d="M15.9 14.4c2.7.3 4.7 2.1 5.3 5"/></svg>',
  contracts: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h6M9 15.5h6M9 8.5h2.5"/></svg>',
  payments: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="6" width="18" height="13" rx="2.5"/><path d="M3 10h18"/><circle cx="16.5" cy="14.8" r="1.2"/></svg>',
  owners: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c.8-3.6 3.9-5.5 7.5-5.5s6.7 1.9 7.5 5.5"/><path d="M18.5 3.5v4M16.5 5.5h4"/></svg>',
  reports: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20V4"/><path d="M4 20h16"/><rect x="7" y="12" width="3" height="5"/><rect x="12" y="8" width="3" height="9"/><rect x="17" y="5" width="3" height="12"/></svg>',
  settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14.2 3h-4.4l-.4 2.5a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2l.4 2.5h4.4l.4-2.5a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2Z"/></svg>',
  logout: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14 4h5v16h-5"/><path d="M3 12h11"/><path d="m10.5 8.5 3.5 3.5-3.5 3.5"/></svg>',
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 5v14M5 12h14"/></svg>',
};

const PAGES = [
  { id: "dashboard", icon: ICONS.dashboard },
  { id: "properties", icon: ICONS.properties },
  { id: "tenants", icon: ICONS.tenants },
  { id: "contracts", icon: ICONS.contracts },
  { id: "payments", icon: ICONS.payments },
  { id: "owners", icon: ICONS.owners },
  { id: "reports", icon: ICONS.reports },
];

/* ------------------------------------------------------------------ utils */

function money(n) {
  const v = Number(n || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${v} ${S.boot ? S.boot.currency : ""}`.trim();
}

function fmtDate(iso) { return iso ? String(iso).slice(0, 10) : "—"; }

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function toast(msg, isErr) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.toggle("err", !!isErr);
  el.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 3200);
}

function busy(on) { $("#loading").classList.toggle("hidden", !on); }

async function api(path, opts = {}) {
  const init = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, init);
  let data = {};
  try { data = await res.json(); } catch (e) { /* no body */ }
  if (res.status === 401) {
    showLogin();
    throw new Error(data.error || "Session expired");
  }
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function download(url) {
  const a = document.createElement("a");
  a.href = url;
  a.download = "";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function parseAmount(value) {
  const arabic = "٠١٢٣٤٥٦٧٨٩";
  const eastern = "۰۱۲۳۴۵۶۷۸۹";
  const s = String(value ?? "").replace(/[٠-٩۰-۹]/g, (d) => {
    const a = arabic.indexOf(d);
    return String(a >= 0 ? a : eastern.indexOf(d));
  }).replace(/[\s\u00a0]/g, "").replace(/٫/g, ".").replace(/[٬,]/g, "");
  if (!/^\d+(\.\d+)?$/.test(s)) return NaN;
  return Number(s);
}

function waLink(number, text) {
  return `https://wa.me/${encodeURIComponent(number)}?text=${encodeURIComponent(text || "")}`;
}

function waDisplay(number) {
  const n = String(number || "");
  return n.startsWith("966") ? "0" + n.slice(3) : n;
}

function openExternal(url) {
  const a = document.createElement("a");
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function openReminderSheet({ number, text, name }) {
  const el = sheet(`
    <h3>${esc(L("wa_reminder_title"))}</h3>
    ${name ? `<div class="sheet-sub">${esc(name)}</div>` : ""}
    <div class="recipient"><span class="muted">${esc(L("phone"))}</span><b>${esc(waDisplay(number))}</b></div>
    <label class="lbl" for="wa-text">${esc(L("wa_reminder_title"))}</label>
    <textarea id="wa-text" class="reminder-text" autocomplete="off">${esc(text)}</textarea>
    <div class="note">${esc(L("wa_reminder_hint"))}</div>
    <div class="form-actions">
      <button class="btn primary" id="wa-open">${esc(L("open_whatsapp"))}</button>
      <button class="btn ghost" data-close>${esc(L("cancel"))}</button>
    </div>`);
  el.querySelector("#wa-open").onclick = () => {
    const msg = el.querySelector("#wa-text").value.trim();
    if (!msg) { toast(L("wa_reminder_hint"), true); return; }
    openExternal(waLink(number, msg));
  };
}

function remindWhatsApp(row, name) {
  if (!row.wa) { toast(L("no_wa_number"), true); return; }
  const text = row.wa_text || "";
  openReminderSheet({ number: row.wa, text, name: name || row.party });
}

function openCollectedSheet(year) {
  return api(`/api/collection/payments${year ? `?year=${year}` : ""}`).then((d) => {
    const el = sheet(`
      <h3>${esc(L("rent_collected"))}</h3>
      <div class="sheet-sub">${esc(L("period"))}: ${esc(d.period || "")}</div>
      <div class="detail-grid">
        <div class="d"><div class="k">${esc(L("rent_collected"))}</div><div class="v" style="direction:ltr;color:var(--green)">${money(d.total)}</div></div>
        <div class="d"><div class="k">${esc(L("payments"))}</div><div class="v">${d.rows.length}</div></div>
      </div>
      <div class="list" style="max-height:48vh;overflow:auto">
        ${d.rows.map((p) => `
          <div class="pay-row" data-pay-contract="${p.contract_id || 0}" style="cursor:pointer">
            <div>
              <div style="font-weight:700">${esc(p.party)}</div>
              <div class="muted" style="font-size:12px">${esc(p.unit || "—")} · ${esc(p.contract_no || "")} · ${esc(fmtDate(p.pay_date))}</div>
              <div class="muted" style="font-size:12px">${esc(p.method_label || p.method || "")}${p.receipt_no ? " · " + esc(p.receipt_no) : ""}</div>
            </div>
            <div class="a" style="color:var(--green)">${money(p.amount)}</div>
          </div>`).join("") || `<div class="empty">${esc(L("no_payments_period"))}</div>`}
      </div>
      <div class="form-actions">
        <button class="btn ghost" id="col-pdf">${esc(L("export_payments"))}</button>
        <button class="btn ghost" data-close>${esc(L("close"))}</button>
      </div>`);
    el.querySelector("#col-pdf").onclick = () => {
      const q = new URLSearchParams({ kind: "payments" });
      if (year && year !== "all") q.set("year", year);
      download(`/api/export/pdf?${q}`);
      toast(L("exported"));
    };
    el.querySelectorAll("[data-pay-contract]").forEach((r) => {
      r.onclick = () => { const cid = Number(r.dataset.payContract); if (cid) { closeSheet(); contractDetail(cid); } };
    });
  }).catch((err) => toast(err.message, true));
}

function paymentForm(row, { onDone } = {}) {
  const isOpening = row.kind === "opening";
  const balance = Number(row.remaining || 0);
  formSheet({
    title: `${L("record_payment")} · ${row.contract_no}`,
    sub: [row.party, row.unit, row.kind === "opening" ? L("opening_balance_due") : fmtDate(row.due_date), money(row.remaining)].filter(Boolean).join(" · "),
    kind: "payment",
    locked: ["contract_id", "due_date"],
    initial: isOpening
      ? { contract_id: row.contract_id, amount: row.remaining }
      : { contract_id: row.contract_id, due_date: row.due_date, amount: row.remaining, installment_seq: row.seq, expected_remaining: row.remaining },
    preview: (value) => {
      const amount = parseAmount(value);
      if (!Number.isFinite(amount) || amount <= 0) return L("amount_positive");
      const cents = Math.round(amount * 100), total = Math.round(balance * 100);
      if (cents > total) return `${L("remaining_after")}: — (${money(balance)})`;
      return `${L("remaining_after")}: ${money((total - cents) / 100)}`;
    },
    onSave: async (data) => {
      await api("/api/payments", { method: "POST", body: data });
      toast(L("payment_saved"));
      if (onDone) await onDone();
    },
  });
}

function applyTheme() {
  const p = (S.boot && S.boot.theme_palette) || {};
  const root = document.documentElement.style;
  const map = {
    "--bg": "bg", "--panel": "panel", "--card": "card", "--card-border": "card_border",
    "--input": "input", "--input-border": "input_border", "--text": "text", "--text2": "text2",
    "--muted": "muted", "--accent": "accent", "--accent-soft": "accent_soft", "--cyan": "cyan",
    "--btn2": "btn2",
  };
  for (const [css, key] of Object.entries(map)) if (p[key]) root.setProperty(css, p[key]);
  try {
    root.setProperty("--navy", p.navy || "#0F1E3D");
    root.setProperty("--navy-soft", p.navy_soft || "#1B2F5B");
    root.setProperty("--gold", p.gold || "#C9A227");
    root.setProperty("--gold-soft", p.gold_soft || "#E6C766");
  } catch (e) { /* keep css defaults */ }
  document.documentElement.lang = S.lang;
  document.documentElement.dir = S.lang === "ar" ? "rtl" : "ltr";
  try {
    const bg = p.bg || getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
    if (bg && window.RentoApp && window.RentoApp.setBackground) window.RentoApp.setBackground(bg);
  } catch (e) { /* native bg is cosmetic */ }
}

/* ------------------------------------------------------------------ sheet */

function sheet(html, { onClose } = {}) {
  const back = $("#sheet-backdrop");
  const el = $("#sheet");
  el.innerHTML = `<div class="grab"></div>${html}`;
  back.classList.remove("hidden");
  back.onclick = (e) => {
    if (e.target === back) closeSheet();
  };
  const closeBtn = el.querySelector("[data-close]");
  if (closeBtn) closeBtn.onclick = closeSheet;
  sheet._onClose = onClose;
  return el;
}

function closeSheet() {
  $("#sheet-backdrop").classList.add("hidden");
  $("#sheet").innerHTML = "";
  const cb = sheet._onClose;
  sheet._onClose = null;
  if (cb) cb();
}

function confirmSheet(message, danger = true) {
  return new Promise((resolve) => {
    const el = sheet(`
      <h3>${esc(L("confirm"))}</h3>
      <p class="sheet-sub">${esc(message)}</p>
      <div class="form-actions">
        <button class="btn ${danger ? "red" : "primary"}" id="cf-ok">${esc(L("confirm"))}</button>
        <button class="btn ghost" data-close>${esc(L("cancel"))}</button>
      </div>`);
    el.querySelector("#cf-ok").onclick = () => { sheet._onClose = null; closeSheet(); resolve(true); };
    sheet._onClose = () => resolve(false);
  });
}

function promptSheet(title, label, value = "") {
  return new Promise((resolve) => {
    const el = sheet(`
      <h3>${esc(title)}</h3>
      <label class="lbl">${esc(label)}</label>
      <input id="pm-input" value="${esc(value)}">
      <div class="form-actions">
        <button class="btn primary" id="pm-ok">${esc(L("save"))}</button>
        <button class="btn ghost" data-close>${esc(L("cancel"))}</button>
      </div>`);
    const input = el.querySelector("#pm-input");
    setTimeout(() => input.focus(), 60);
    el.querySelector("#pm-ok").onclick = () => { const v = input.value.trim(); sheet._onClose = null; closeSheet(); resolve(v || null); };
    sheet._onClose = () => resolve(null);
  });
}

/* ------------------------------------------------------------------ forms */

function fieldControl(spec, value) {
  const id = `f-${spec.key}`;
  if (spec.type === "combo") {
    const opts = (spec.options || []).map((o) => {
      const v = JSON.stringify(o.value);
      const sel = value !== undefined && value !== null && JSON.stringify(value) === v ? " selected" : "";
      return `<option value='${esc(v)}'${sel}>${esc(o.label)}</option>`;
    });
    const noneSelected = value === undefined || value === null;
    return `<select id="${id}" data-key="${esc(spec.key)}" data-kind="json">
      ${noneSelected ? `<option value='${esc(JSON.stringify(null))}' selected>—</option>` : ""}${opts.join("")}
    </select>`;
  }
  if (spec.type === "date") {
    return `<input id="${id}" type="date" data-key="${esc(spec.key)}" value="${esc(fmtDate(value))}">`;
  }
  if (spec.type === "text") {
    return `<textarea id="${id}" data-key="${esc(spec.key)}">${esc(value ?? "")}</textarea>`;
  }
  const type = spec.type === "tel" ? "tel" : spec.type === "email" ? "email" : "text";
  const inputmode = ["entry", "tel"].includes(spec.type) ? "" : "";
  return `<input id="${id}" type="${type}" inputmode="${inputmode}" data-key="${esc(spec.key)}" value="${esc(value ?? "")}">`;
}

function formSheet({ title, sub, kind, initial = {}, locked = [], preview, onSave }) {
  const specs = ((S.boot.forms && S.boot.forms[kind]) || [])
    .filter((spec) => !locked.includes(spec.key));
  const values = { ...initial };
  const fields = specs.map((spec) => {
    let v = values[spec.key];
    if ((v === undefined || v === null || v === "") && spec.default !== undefined) v = spec.default;
    return `<label class="lbl">${esc(spec.label)}${spec.optional ? "" : " *"}</label>${fieldControl(spec, v)}`;
  }).join("");
  const el = sheet(`
    <h3>${esc(title)}</h3>
    ${sub ? `<div class="sheet-sub">${esc(sub)}</div>` : ""}
    <div class="form-grid">${fields}</div>
    ${preview ? '<div class="sheet-sub" data-preview aria-live="polite"></div>' : ""}
    <div class="form-actions">
      <button class="btn primary" id="form-save">${esc(L("save"))}</button>
      <button class="btn ghost" data-close>${esc(L("cancel"))}</button>
    </div>`);
  if (preview) {
    const amount = el.querySelector('[data-key="amount"]');
    const update = () => { el.querySelector("[data-preview]").textContent = preview(amount.value); };
    amount.inputMode = "decimal";
    amount.addEventListener("input", update);
    update();
  }
  el.querySelector("#form-save").onclick = async (e) => {
    const btn = e.currentTarget;
    const data = { ...initial };
    el.querySelectorAll("[data-key]").forEach((input) => {
      const key = input.dataset.key;
      if (input.dataset.kind === "json") {
        try { data[key] = JSON.parse(input.value); } catch (err) { data[key] = input.value; }
      } else {
        data[key] = input.value;
      }
    });
    btn.disabled = true;
    try {
      await onSave(data);
      closeSheet();
    } catch (err) {
      toast(err.message, true);
      btn.disabled = false;
    }
  };
}

/* ------------------------------------------------------------------ routing */

function nav() {
  const el = $("#bottomnav");
  el.innerHTML = PAGES.map((p) => `
    <button class="nav-item ${p.id === S.page ? "active" : ""}" data-page="${p.id}">
      ${p.icon}<span>${esc(L(p.id))}</span>
    </button>`).join("");
  el.querySelectorAll(".nav-item").forEach((b) => {
    b.onclick = () => { location.hash = `#/${b.dataset.page}`; };
  });
}

function setTitle(title) { $("#page-title").textContent = title; }

const RENDER = {
  dashboard: renderDashboard,
  properties: renderProperties,
  tenants: renderTenants,
  contracts: renderContracts,
  payments: renderPayments,
  owners: renderOwners,
  reports: renderReports,
  settings: renderSettings,
};

function currentRoute() {
  const raw = (location.hash || "#/dashboard").replace(/^#\/?/, "").split("?")[0];
  return raw || "dashboard";
}

async function go(page) {
  let route = page || "dashboard";
  if (/^tenant\/\d+$/.test(route)) {
    S.page = "tenants";
  } else if (!RENDER[route]) {
    route = "dashboard";
    S.page = "dashboard";
  } else {
    S.page = route;
  }
  nav();
  busy(true);
  try {
    if (route.startsWith("tenant/")) await renderTenantAccount(Number(route.split("/")[1]));
    else await RENDER[route]();
  } catch (err) {
    if (err.message !== "Session expired") toast(err.message, true);
  } finally {
    busy(false);
    window.scrollTo(0, 0);
  }
}

window.addEventListener("hashchange", () => {
  const page = currentRoute();
  if (S.user) go(page);
});

/* ------------------------------------------------------------------ pages */

async function renderDashboard() {
  const year = S.cache.dashYear || "";
  const d = await api(`/api/dashboard${year ? `?year=${year}` : ""}`);
  S.cache.dashYear = d.year || "all";
  setTitle(L("dashboard"));
  const ct = d.collection_totals || { overdue: d.metrics.overdue, upcoming: 0, overdue_count: 0, upcoming_count: 0, has_opening: false, opening_total: 0 };
  const rows = d.collection || [];
  const years = [`<button class="chip ${!d.year ? "active" : ""}" data-year="all">${esc(L("all_years"))}</button>`]
    .concat(d.years.map((y) => `<button class="chip ${y === d.year ? "active" : ""}" data-year="${y}">${y}</button>`));
  const occColors = { "مؤجرة": "var(--green)", "شاغرة": "var(--card-border)", "تحت الصيانة": "var(--amber)", "محجوزة": "var(--violet)" };
  const occ = d.occupancy.map((o) => `<span style="width:${(o.pct * 100).toFixed(1)}%;background:${occColors[o.status] || "var(--muted)"}"></span>`).join("");
  const occLegend = d.occupancy.map((o) => `<span class="badge ${o.status === "مؤجرة" ? "green" : o.status === "تحت الصيانة" ? "amber" : o.status === "محجوزة" ? "violet" : "gray"}">${esc(o.label)} ${o.count}</span>`).join(" ");
  const exp = d.expiring.map((c) => `
    <div class="card tap" data-contract="${c.id}" tabindex="0" role="button">
      <div class="rowline"><span class="t">${esc(c.contract_no)}</span>
        <span class="badge ${c.days_left <= 7 ? "red" : "amber"}">${c.days_left} ${esc(L("day"))}</span></div>
      <div class="rowline" style="margin-top:4px"><span class="s">${esc(c.party)} · ${esc(c.unit)}</span>
        <span class="s">${esc(fmtDate(c.end_date))}</span></div>
    </div>`).join("");
  const view = $("#view");
  view.innerHTML = `
    <div class="chips" style="margin:0 0 12px">${years.join("")}</div>
    <div class="kpis">
      <button type="button" class="kpi tap flag" data-drill="collected" aria-label="${esc(L("rent_collected"))}">
        <div class="k">${esc(L("rent_collected"))}</div><div class="v green">${money(d.metrics.cash_in)}</div>
        <div class="sub">${esc(d.year ? String(d.year) : L("all_years"))} · ${esc(L("view_all"))}</div>
      </button>
      <button type="button" class="kpi tap" data-drill="overdue" aria-label="${esc(L("overdue_installments"))}">
        <div class="k">${esc(L("overdue_installments"))}</div><div class="v red">${money(d.metrics.overdue)}</div>
        <div class="sub">${ct.overdue_count} ${esc(L("contracts"))}${ct.has_opening ? ` · ${esc(L("opening_balance_included"))}` : ""}</div>
      </button>
      <button type="button" class="kpi tap" data-drill="upcoming" aria-label="${esc(L("due_within_7"))}">
        <div class="k">${esc(L("due_within_7"))}</div><div class="v amber">${money(ct.upcoming)}</div>
        <div class="sub">${ct.upcoming_count} ${esc(L("contracts"))} · ${esc(L("upcoming_group"))}</div>
      </button>
      <div class="kpi"><div class="k">${esc(lblDash("cash_out"))}</div><div class="v blue">${money(d.metrics.cash_out)}</div></div>
    </div>
    <div class="kpis" style="grid-template-columns:1fr">
      <div class="kpi"><div class="k">${esc(L("net_collected"))}</div><div class="v">${money(d.metrics.net)}</div></div>
    </div>
    <section id="dash-collection"></section>
    <div class="card" style="margin-top:10px">
      <div class="rowline"><span class="t">${esc(lblDash("financial"))}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("revenue_exvat"))}</span><span class="v">${money(d.metrics.rev_net)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("expense_exvat"))}</span><span class="v">${money(d.metrics.exp_net)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("vat_payable"))}</span><span class="v">${money(d.metrics.vat_payable)}</span></div>
    </div>
    <div class="card">
      <div class="rowline"><span class="t">${esc(L("occupancy"))}</span><span class="s">${d.counts.units} ${esc(L("units"))}</span></div>
      <div class="occupancy">${occ}</div>
      <div class="chips">${occLegend}</div>
    </div>
    <div class="section-title"><h2>${esc(L("expiring_contracts"))}</h2>
      <span class="sub">${esc(L("expiringIn"))} ${d.expiry_days} ${esc(L("days"))}</span></div>
    ${exp || `<div class="empty">${esc(L("none"))}</div>`}
  `;
  const section = view.querySelector("#dash-collection");
  renderDashboardCollection(section, rows, d, ct);
  view.querySelectorAll("[data-year]").forEach((b) => {
    b.onclick = () => {
      S.cache.dashYear = b.dataset.year === "all" ? "all" : Number(b.dataset.year);
      go("dashboard");
    };
  });
  view.querySelectorAll("[data-drill]").forEach((b) => {
    b.onclick = () => {
      const kind = b.dataset.drill;
      if (kind === "collected") { openCollectedSheet(d.year || "all"); return; }
      S.cache.collectionFilter = kind;
      renderDashboardCollection(section, rows, d, ct);
      section.scrollIntoView({ behavior: "smooth", block: "start" });
    };
  });
  view.querySelectorAll("[data-contract]").forEach((c) => {
    c.onclick = () => contractDetail(Number(c.dataset.contract));
    c.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); contractDetail(Number(c.dataset.contract)); } };
  });
}

function renderDashboardCollection(section, rows, dash, ct) {
  const groups = { overdue: rows.filter((row) => row.overdue), upcoming: rows.filter((row) => !row.overdue) };
  if (!S.cache.collectionFilter || !groups[S.cache.collectionFilter]) {
    S.cache.collectionFilter = groups.overdue.length ? "overdue" : "upcoming";
  }
  const active = S.cache.collectionFilter;
  const labels = { overdue: L("needs_followup"), upcoming: L("due_within_7") };
  const list = groups[active];
  section.innerHTML = `
    <div class="section-title"><h2>${esc(L("needs_followup"))}</h2>
      <span class="sub">${esc(dash.year ? String(dash.year) : L("all_years"))} · ${esc(L("today"))}: ${esc(fmtDate(dash.today || S.boot.today))}</span></div>
    <div class="chips" role="tablist">
      ${Object.entries(groups).map(([key, items]) => `
        <button type="button" role="tab" class="chip ${key === active ? "active" : ""}" data-collection="${key}"
          aria-selected="${key === active}">${esc(labels[key])} · ${items.length} · ${money(items.reduce((sum, row) => sum + Number(row.remaining || 0), 0))}</button>
      `).join("")}
    </div>
    ${active === "overdue" && ct && ct.has_opening ? `<div class="note">${esc(L("opening_balance_included"))} · ${money(ct.opening_total)}</div>` : ""}
    <div id="followup-list">
      ${list.map((row, index) => `
        <div class="card followup ${row.overdue ? "" : "upcoming"}" data-row="${index}">
          <div class="rowline"><span class="t">${esc(row.party)}</span>
            <span class="badge ${row.overdue ? "red" : "gold"}">${money(row.remaining)}</span></div>
          <div class="meta">
            <span>${esc(L("property"))}/${esc(L("unit"))}: <b>${esc(row.unit || "—")}</b></span>
            <span>${esc(L("contract"))}: <b>${esc(row.contract_no || "—")}</b></span>
            <span>${esc(L("due_date"))}: <b>${esc(row.kind === "opening" ? "—" : fmtDate(row.due_date))}</b></span>
            <span>${row.kind === "opening" ? esc(L("opening_balance_due")) : (row.overdue && row.days_late > 0 ? `${row.days_late} ${esc(L("days"))}` : esc(L("due_today")))}</span>
          </div>
          ${row.overdue && row.overdue !== undefined && row.remaining !== row.amount ? `<div class="s" style="font-size:12px;color:var(--muted);margin-top:4px">${esc(L("paid"))}: ${money(row.paid)} / ${money(row.amount)}</div>` : ""}
          <div class="actions">
            <button type="button" class="btn small primary" data-act="pay" ${(!row.can_collect && row.kind !== "opening") ? "disabled" : ""}>${esc(L("record_payment"))}</button>
            <button type="button" class="btn small ghost" data-act="${row.wa ? "wa" : "wa-none"}">${esc(L("remind_whatsapp"))}</button>
            ${row.tenant_id ? `<button type="button" class="btn small ghost" data-act="account">${esc(L("tenant_account"))}</button>` : ""}
          </div>
          ${(!row.can_collect && row.kind !== "opening") ? `<div class="s" style="margin-top:6px;font-size:12px;color:var(--muted)">${esc(L("collect_oldest_first"))}</div>` : ""}
          ${row.kind === "opening" ? `<div class="s" style="margin-top:6px;font-size:12px;color:var(--muted)">${esc(L("opening_balance_included"))}</div>` : ""}
        </div>`).join("") || `<div class="empty">${esc(L("no_dues"))}</div>`}
    </div>`;
  section.querySelectorAll("[data-collection]").forEach((button) => {
    button.onclick = () => {
      S.cache.collectionFilter = button.dataset.collection;
      renderDashboardCollection(section, rows, dash, ct);
      const again = section.querySelector('[aria-selected="true"]');
      if (again) again.focus();
    };
  });
  section.querySelectorAll("[data-row]").forEach((cardEl) => {
    const row = list[Number(cardEl.dataset.row)];
    cardEl.querySelectorAll("[data-act]").forEach((button) => {
      button.onclick = () => {
        const act = button.dataset.act;
        if (act === "pay") {
          if (!row.can_collect && row.kind !== "opening") { toast(L("collect_oldest_first"), true); return; }
          paymentForm(row, { onDone: async () => { await go("dashboard"); } });
        } else if (act === "wa") {
          remindWhatsApp(row);
        } else if (act === "wa-none") {
          toast(L("no_wa_number"), true);
        } else if (act === "account" && row.tenant_id) {
          S.cache.acctYear = undefined;
          location.hash = `#/tenant/${row.tenant_id}`;
        }
      };
    });
  });
}

function lblDash(kind) {
  const lang = S.lang;
  if (kind === "cash_in") return lang === "ar" ? "الإيجارات المحصّلة" : "Rent collected";
  if (kind === "cash_out") return lang === "ar" ? "مدفوعات المصروفات" : "Expenses paid";
  return lang === "ar" ? "الملخص المالي" : "Financial summary";
}

async function renderTenantAccount(id) {
  setTitle(L("tenant_account"));
  const year = S.cache.acctYear || "";
  const a = await api(`/api/tenants/${id}${year ? `?year=${year}` : ""}`);
  const view = $("#view");
  const b = a.balance;
  const years = [`<button type="button" class="chip ${!a.year ? "active" : ""}" data-acct-year="all">${esc(L("all_years"))}</button>`]
    .concat((S.boot.years || []).map((y) => `<button type="button" class="chip ${y.year === a.year ? "active" : ""}" data-acct-year="${y.year}">${y.year}</button>`));
  const firstCollectable = a.installments.find((r) => r.can_collect && !r.expense && r.status !== "paid");
  const openingBal = a.year ? Number(b.carried || 0) : Number(a.opening_balance || 0);
  const events = [];
  if (Math.abs(openingBal) > 0.005) {
    events.push({ date: "", order: 0, type: "opening", html: `
      <li class="tl-item due">
        <div class="tl-ico">${esc(L("opening").slice(0, 1))}</div>
        <div class="tl-body">
          <div class="tl-top"><span class="tl-title">${esc(L("opening_balance_label"))}</span>
            <span class="tl-amt">${money(openingBal)}</span></div>
          <div class="tl-sub">${esc(a.year ? L("period") + ": " + a.period : L("opening_balance_label"))}</div>
          ${Number(a.opening_overdue) > 0.005 ? `<div class="tl-actions">
            <span class="badge red">${esc(L("opening_balance_due"))} · ${money(a.opening_overdue)}</span>
            ${a.carrier_contract_id && !a.year ? `<button type="button" class="btn small primary" data-open-pay>${esc(L("record_payment"))}</button>` : ""}
          </div>` : ""}
        </div>
      </li>` });
  }
  const hzDate = new Date(`${S.boot.today || new Date().toISOString().slice(0, 10)}T00:00:00`);
  hzDate.setDate(hzDate.getDate() + 7);
  const horizon = [hzDate.getFullYear(), String(hzDate.getMonth() + 1).padStart(2, "0"), String(hzDate.getDate()).padStart(2, "0")].join("-");
  a.installments.forEach((r) => {
    if (r.expense) return;
    const badge = r.status === "paid"
      ? `<span class="badge green">${esc(L("paid"))}</span>`
      : r.overdue ? `<span class="badge red">${esc(L("overdue"))}</span>`
      : r.paid > 0.005 ? `<span class="badge amber">${esc(L("inst_partial"))} · ${esc(L("paid"))} ${money(r.paid)}</span>`
      : (r.due_date || "") <= horizon ? `<span class="badge gold">${esc(L("due_within_7"))}</span>`
      : `<span class="badge gray">${esc(L("inst_upcoming"))}</span>`;
    let action = "";
    if (r.status !== "paid") {
      if (r.can_collect) action = `<button type="button" class="btn small primary" data-inst-pay="${r.contract_id}:${r.seq}">${esc(L("record_payment"))}</button>`;
      else action = `<span class="s" style="font-size:12px;color:var(--muted)">${esc(L("collect_oldest_first"))}</span>`;
    }
    events.push({ date: r.due_date || "", order: 1, type: r.overdue ? "overdue" : "due", html: `
      <li class="tl-item ${r.overdue ? "overdue" : "due"}">
        <div class="tl-ico">${esc(L("invoice_installment").slice(0, 1))}</div>
        <div class="tl-body">
          <div class="tl-top"><span class="tl-title">${esc(L("invoice_installment"))} ${r.seq} · ${esc(r.contract_no)}</span>
            <span class="tl-amt">${money(r.remaining > 0.005 ? r.remaining : r.amount)}</span></div>
          <div class="tl-sub">${esc(fmtDate(r.due_date))} · ${esc(r.unit || "—")} · ${esc(L("paid"))} ${money(r.paid)} / ${money(r.amount)} ${badge}</div>
          ${action ? `<div class="tl-actions">${action}</div>` : ""}
        </div>
      </li>` });
  });
  a.payments.forEach((p) => {
    events.push({ date: p.pay_date || "", order: 2 + (p.id || 0) / 1e9, type: "pay", html: `
      <li class="tl-item pay ${p.voided ? "voided" : ""}">
        <div class="tl-ico">${esc(L("payment_receipt").slice(0, 1))}</div>
        <div class="tl-body">
          <div class="tl-top"><span class="tl-title">${esc(L("payment_receipt"))}${p.receipt_no ? " · " + esc(p.receipt_no) : ""} · ${esc(p.contract_no)}</span>
            <span class="tl-amt" style="color:var(--green)">${money(p.amount)}</span></div>
          <div class="tl-sub">${esc(fmtDate(p.pay_date))} · ${esc(p.unit || "—")} · ${esc(p.method_label || p.method || "")}
            ${p.voided ? ` · <span class="badge red">${esc(L("voided_label"))}</span> ${esc(p.void_reason || "")}` : ""}</div>
          ${p.voided ? "" : `<div class="tl-actions"><button type="button" class="btn small ghost" data-void-pay="${p.id}">${esc(L("void"))}</button></div>`}
        </div>
      </li>` });
  });
  events.sort((x, y) => String(x.date || "").localeCompare(String(y.date || "")) || (x.order - y.order));
  const contractsHtml = a.contracts.map((c) => `
    <div class="card tap" data-contract="${c.id}" tabindex="0" role="button">
      <div class="rowline"><span class="t">${esc(c.contract_no)}
        <span class="badge ${c.expense ? "gray" : c.status === "نشط" || c.status === "مجدد" ? "green" : c.status === "منتهي" ? "gray" : "amber"}">${esc(c.type_label)}</span></span>
        <span class="badge ${c.overdue > 0.005 ? "red" : c.status === "نشط" || c.status === "مجدد" ? "green" : "gray"}">${esc(c.status_label)}</span></div>
      <div class="rowline" style="margin-top:3px"><span class="s">${esc(c.unit || "—")} · ${esc(fmtDate(c.start_date))} → ${esc(fmtDate(c.end_date))}</span></div>
      <div class="detail-grid" style="margin-bottom:0">
        <div class="d"><div class="k">${esc(L("total_after_vat"))}</div><div class="v" style="direction:ltr">${money(c.total)}</div></div>
        <div class="d"><div class="k">${esc(L("paid"))}</div><div class="v" style="direction:ltr;color:var(--green)">${money(c.paid)}</div></div>
        <div class="d"><div class="k">${esc(L("remaining"))}</div><div class="v" style="direction:ltr;color:var(--amber)">${money(c.remaining)}</div></div>
        <div class="d"><div class="k">${esc(L("overdue"))}</div><div class="v" style="direction:ltr;color:var(--red)">${money(c.overdue)}</div></div>
        ${Number(c.carried) > 0.005 ? `<div class="d"><div class="k">${esc(L("opening_balance_included"))}</div><div class="v" style="direction:ltr">${money(c.carried)}</div></div>` : ""}
        ${c.expense ? `<div class="d"><div class="k">${esc(L("type"))}</div><div class="v">${esc(L("expense_contract_label"))}</div></div>` : ""}
      </div>
    </div>`).join("");
  view.innerHTML = `
    <div class="back-row">
      <button type="button" class="btn small ghost" id="acct-back">‹ ${esc(L("back"))}</button>
      <span class="s muted" style="font-size:12.5px">${esc(L("period"))}: ${esc(a.period || L("all_years"))}</span>
    </div>
    <div class="account-head">
      <div class="name">${esc(a.name)}</div>
      <div class="sub">${esc([a.phone, L("tenant_account")].filter(Boolean).join(" · "))}</div>
      <div class="bal"><div class="k">${esc(L("account_current_balance"))}</div>
        <div class="v">${money(b.remaining)}</div></div>
      <div class="chips">${years.join("")}</div>
      <div class="detail-grid">
        <div class="d"><div class="k">${esc(L("total_after_vat"))}</div><div class="v" style="direction:ltr">${money(b.total)}</div></div>
        <div class="d"><div class="k">${esc(L("paid"))}</div><div class="v" style="direction:ltr">${money(b.paid)}</div></div>
        <div class="d"><div class="k">${esc(L("overdue"))}</div><div class="v" style="direction:ltr">${money(b.overdue)}</div></div>
        <div class="d"><div class="k">${esc(L("credit"))}</div><div class="v" style="direction:ltr">${money(b.credit)}</div></div>
        ${a.has_opening ? `<div class="d"><div class="k">${esc(L("opening_balance_label"))}</div><div class="v" style="direction:ltr">${money(a.opening_balance)}</div></div>` : ""}
        ${Number(b.carried) > 0.005 ? `<div class="d"><div class="k">${esc(L("carried_opening"))}</div><div class="v" style="direction:ltr">${money(b.carried)}</div></div>` : ""}
      </div>
    </div>
    <div class="card">
      <div class="actions" style="margin-top:0">
        <button type="button" class="btn primary" id="acct-pay" ${firstCollectable ? "" : "disabled"}>+ ${esc(L("record_payment"))}</button>
        <button type="button" class="btn ghost" id="acct-pdf">${esc(L("statement"))} PDF</button>
        <button type="button" class="btn ghost" id="acct-wa">${esc(L("remind_whatsapp"))}</button>
      </div>
      ${firstCollectable ? "" : `<div class="s" style="margin-top:6px;font-size:12px;color:var(--muted)">${esc(L("no_collectable"))}</div>`}
      ${a.wa_usable ? "" : `<div class="s" style="margin-top:6px;font-size:12px;color:var(--muted)">${esc(L("no_wa_number"))}</div>`}
    </div>
    <div class="section-title"><h2>${esc(L("contracts"))}</h2></div>
    ${contractsHtml || `<div class="empty">${esc(L("no_data"))}</div>`}
    <div class="section-title"><h2>${esc(L("timeline"))}</h2></div>
    <div class="card">
      <ul class="tl">${events.map((e) => e.html).join("")}</ul>
      ${events.length ? "" : `<div class="empty">${esc(L("no_data"))}</div>`}
    </div>`;
  view.querySelector("#acct-back").onclick = () => { location.hash = "#/tenants"; };
  view.querySelectorAll("[data-acct-year]").forEach((btn) => {
    btn.onclick = () => {
      S.cache.acctYear = btn.dataset.acctYear === "all" ? "" : Number(btn.dataset.acctYear);
      go(`tenant/${id}`);
    };
  });
  view.querySelectorAll("[data-contract]").forEach((c) => {
    c.onclick = () => contractDetail(Number(c.dataset.contract));
    c.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); contractDetail(Number(c.dataset.contract)); } };
  });
  const reload = async () => { await go(`tenant/${id}`); };
  const payBtn = view.querySelector("#acct-pay");
  if (firstCollectable) payBtn.onclick = () => paymentForm({ ...firstCollectable, party: a.name, kind: "installment" }, { onDone: reload });
  const openBtn = view.querySelector("[data-open-pay]");
  if (openBtn) {
    openBtn.onclick = () => {
      const c = a.contracts.find((x) => x.id === a.carrier_contract_id);
      paymentForm({ kind: "opening", contract_id: a.carrier_contract_id, contract_no: c ? c.contract_no : "",
        party: a.name, unit: c ? c.unit : "", remaining: a.opening_overdue }, { onDone: reload });
    };
  }
  view.querySelectorAll("[data-inst-pay]").forEach((btn) => {
    btn.onclick = () => {
      const [cid, seq] = btn.dataset.instPay.split(":").map(Number);
      const row = a.installments.find((r) => r.contract_id === cid && r.seq === seq);
      if (row) paymentForm({ ...row, party: a.name, kind: "installment" }, { onDone: reload });
    };
  });
  view.querySelectorAll("[data-void-pay]").forEach((btn) => {
    btn.onclick = async () => {
      const reason = await promptSheet(L("void"), L("voidReason"));
      if (!reason) return;
      try { await api(`/api/payments/${btn.dataset.voidPay}/void`, { method: "POST", body: { reason } }); toast(L("save")); await reload(); }
      catch (err) { toast(err.message, true); }
    };
  });
  view.querySelector("#acct-pdf").onclick = () => {
    const q = new URLSearchParams({ kind: "tenant-statement", id: String(id) });
    if (a.year) q.set("year", String(a.year));
    download(`/api/export/pdf?${q}`);
    toast(L("exported"));
  };
  view.querySelector("#acct-wa").onclick = () => {
    if (!a.wa_usable) { toast(L("no_wa_number"), true); return; }
    const openRow = a.installments.find((r) => r.status !== "paid" && !r.expense && r.wa_text);
    const text = a.opening_wa_text || (openRow && openRow.wa_text) || "";
    openReminderSheet({ number: a.wa, text, name: a.name });
  };
}

async function renderProperties() {
  setTitle(L("properties"));
  const props = await api("/api/properties");
  const view = $("#view");
  const cards = props.map((p) => {
    const st = p.stats;
    const segs = [
      ["var(--green)", st.rented], ["var(--card-border)", st.vacant],
      ["var(--amber)", st.maintenance], ["var(--violet)", st.reserved],
    ].filter(([, n]) => n > 0).map(([c, n]) => `<span style="width:${(n / Math.max(1, st.total) * 100).toFixed(1)}%;background:${c}"></span>`).join("");
    const tiles = p.units.map((u) => {
      const cls = u.contract_id ? (u.overdue > 0.005 ? "overdue" : "rented")
        : u.status === "تحت الصيانة" ? "maintenance" : u.status === "محجوزة" ? "reserved" : "vacant";
      const meta = u.contract_id ? (u.overdue > 0.005 ? money(u.overdue) : money(u.remaining)) : u.status_label;
      return `<div class="unit-tile ${cls}" data-unit='${esc(JSON.stringify(u))}' data-prop="${p.id}">
        <div class="u">${esc(L("units"))} ${esc(u.unit_no || "")}</div>
        <div class="p">${esc(u.contract_id ? u.party : "—")}</div>
        <div class="m">${esc(meta)}</div>
      </div>`;
    }).join("");
    return `<div class="card">
      <div class="rowline"><span class="t">${esc(p.name)}</span>
        <span class="badge blue">${p.units.length} ${esc(L("units"))}</span></div>
      <div class="rowline" style="margin-top:2px"><span class="s">${esc([p.type_label, p.city, p.address].filter(Boolean).join(" · "))}</span></div>
      ${p.owner ? `<div class="rowline" style="margin-top:2px"><span class="s">${esc(L("owner"))}: ${esc(p.owner)}</span></div>` : ""}
      <div class="rowline" style="margin-top:6px"><span class="s">${esc(L("rented"))} ${st.rented} · ${esc(L("vacant"))} ${st.vacant}${st.maintenance ? ` · ${esc(L("maintenance"))} ${st.maintenance}` : ""}</span></div>
      ${segs ? `<div class="occupancy">${segs}</div>` : ""}
      ${tiles ? `<div class="unit-grid">${tiles}</div>` : `<div class="empty">${esc(L("none"))}</div>`}
      <div class="actions">
        <button class="btn small primary" data-act="unit-add" data-prop="${p.id}">+ ${esc(L("add_unit"))}</button>
        <button class="btn small ghost" data-act="prop-edit" data-prop="${p.id}">${esc(L("edit"))}</button>
        <button class="btn small ghost" data-act="prop-del" data-prop="${p.id}">${esc(L("delete"))}</button>
      </div>
    </div>`;
  }).join("");
  view.innerHTML = `
    <div class="fab-row"><button class="btn primary" id="prop-add">+ ${esc(L("new_property"))}</button>
    <button class="btn ghost" id="units-all">${esc(L("units"))}</button></div>
    ${cards || `<div class="empty">${esc(L("no_data"))}</div>`}`;

  $("#prop-add").onclick = () => formSheet({
    title: L("new_property"), kind: "property",
    onSave: async (d) => { await api("/api/properties", { method: "POST", body: d }); toast(L("save")); go("properties"); },
  });
  $("#units-all").onclick = unitsSheet;
  view.querySelectorAll("[data-act]").forEach((btn) => {
    const pid = Number(btn.dataset.prop);
    const prop = props.find((x) => x.id === pid);
    if (btn.dataset.act === "unit-add") {
      btn.onclick = () => formSheet({
        title: L("add_unit") + " · " + prop.name, kind: "unit", initial: { property_id: pid, status: "شاغرة" },
        onSave: async (d) => { await api("/api/units", { method: "POST", body: d }); toast(L("save")); go("properties"); },
      });
    } else if (btn.dataset.act === "prop-edit") {
      btn.onclick = () => formSheet({
        title: L("edit") + " · " + prop.name, kind: "property", initial: prop,
        onSave: async (d) => { await api(`/api/properties/${pid}`, { method: "PUT", body: d }); toast(L("save")); go("properties"); },
      });
    } else {
      btn.onclick = async () => {
        if (!(await confirmSheet(L("deleteConfirm")))) return;
        try { await api(`/api/properties/${pid}`, { method: "DELETE" }); toast(L("delete")); go("properties"); }
        catch (err) { toast(err.message, true); }
      };
    }
  });
  view.querySelectorAll("[data-unit]").forEach((tile) => {
    tile.onclick = () => {
      const unit = JSON.parse(tile.dataset.unit);
      formSheet({
        title: `${L("units")} ${unit.unit_no || ""}`, kind: "unit",
        initial: { ...unit, property_id: Number(tile.dataset.prop) },
        onSave: async (d) => { await api(`/api/units/${unit.id}`, { method: "PUT", body: d }); toast(L("save")); go("properties"); },
      });
    };
  });
}

async function unitsSheet() {
  const units = await api("/api/units");
  const el = sheet(`
    <h3>${esc(L("units"))}</h3>
    <div class="list" style="margin-top:8px">
      ${units.map((u) => `<div class="card" style="margin:0">
        <div class="rowline"><span class="t">${esc(u.property || "")} · ${esc(u.unit_no || "")}</span>
          <span class="badge ${u.status === "مؤجرة" ? "green" : u.status === "شاغرة" ? "blue" : u.status === "تحت الصيانة" ? "amber" : "violet"}">${esc(u.status_label)}</span></div>
        <div class="rowline" style="margin-top:4px"><span class="s">${esc(L("amount"))}: ${money(u.rent)}</span>
          <button class="btn small ghost" data-edit="${u.id}">${esc(L("edit"))}</button></div>
      </div>`).join("") || `<div class="empty">${esc(L("no_data"))}</div>`}
    </div>
    <div class="form-actions">
      <button class="btn primary" id="unit-new">+ ${esc(L("add"))}</button>
      <button class="btn ghost" data-close>${esc(L("close"))}</button>
    </div>`);
  el.querySelectorAll("[data-edit]").forEach((b) => {
    b.onclick = () => {
      const u = units.find((x) => x.id === Number(b.dataset.edit));
      closeSheet();
      setTimeout(() => formSheet({
        title: `${L("units")} ${u.unit_no || ""}`, kind: "unit", initial: u,
        onSave: async (d) => { await api(`/api/units/${u.id}`, { method: "PUT", body: d }); toast(L("save")); go("properties"); },
      }), 40);
    };
  });
  el.querySelector("#unit-new").onclick = () => {
    closeSheet();
    const firstProp = (S.boot.forms.unit.find((f) => f.key === "property_id") || {}).options;
    if (!firstProp || !firstProp.length) return toast(L("need_property"), true);
    setTimeout(() => formSheet({
      title: L("add_unit"), kind: "unit", initial: { status: "شاغرة" },
      onSave: async (d) => { await api("/api/units", { method: "POST", body: d }); toast(L("save")); go("properties"); },
    }), 40);
  };
}

async function renderTenants() {
  setTitle(L("tenants"));
  const tenants = await api("/api/tenants");
  const view = $("#view");
  view.innerHTML = `
    <div class="toolbar"><input id="tenant-search" placeholder="${esc(L("search"))}">
      <button class="btn primary" id="tenant-add">+</button></div>
    <div id="tenant-list"></div>`;
  const draw = (filter = "") => {
    const f = filter.trim().toLowerCase();
    const list = tenants.filter((t) => !f || [t.name, t.phone, t.id_no].some((v) => (v || "").toLowerCase().includes(f)));
    $("#tenant-list").innerHTML = list.map((t) => `
      <div class="card">
        <div class="rowline"><span class="t">${esc(t.name)}</span>
          <span class="badge ${t.type === "شركة" ? "violet" : "blue"}">${esc(t.type)}</span></div>
        <div class="rowline" style="margin-top:3px"><span class="s">${esc([t.phone, t.id_no].filter(Boolean).join(" · "))}</span>
          <span class="s">${t.contracts} ${esc(L("contracts"))}</span></div>
        ${Number(t.opening_balance) ? `<div class="rowline" style="margin-top:3px"><span class="s">${esc(L("opening"))}</span><span class="s">${money(t.opening_balance)}</span></div>` : ""}
        <div class="actions">
          <button type="button" class="btn small primary" data-act="account" data-id="${t.id}">${esc(L("tenant_account"))}</button>
          ${t.phone ? `<a class="btn small ghost" href="tel:${esc(t.phone)}">${esc(L("call"))}</a>
          <a class="btn small ghost" href="https://wa.me/${esc(String(t.phone).replace(/[^0-9]/g, ""))}">${esc(L("whatsapp"))}</a>` : ""}
          <button class="btn small ghost" data-act="edit" data-id="${t.id}">${esc(L("edit"))}</button>
          <button class="btn small ghost" data-act="statement" data-id="${t.id}">${esc(L("statement"))} PDF</button>
          <button class="btn small ghost" data-act="opening" data-id="${t.id}">${esc(L("opening"))}</button>
          <button class="btn small ghost" data-act="del" data-id="${t.id}">${esc(L("delete"))}</button>
        </div>
      </div>`).join("") || `<div class="empty">${esc(L("noResults"))}</div>`;
    $("#tenant-list").querySelectorAll("[data-act]").forEach((b) => {
      const t = tenants.find((x) => x.id === Number(b.dataset.id));
      b.onclick = async () => {
        if (b.dataset.act === "account") {
          S.cache.acctYear = "";
          location.hash = `#/tenant/${t.id}`;
        } else if (b.dataset.act === "edit") {
          formSheet({
            title: L("edit") + " · " + t.name, kind: "tenant", initial: t,
            onSave: async (d) => { await api(`/api/tenants/${t.id}`, { method: "PUT", body: d }); toast(L("save")); go("tenants"); },
          });
        } else if (b.dataset.act === "del") {
          if (!(await confirmSheet(L("deleteConfirm")))) return;
          try { await api(`/api/tenants/${t.id}`, { method: "DELETE" }); toast(L("delete")); go("tenants"); }
          catch (err) { toast(err.message, true); }
        } else if (b.dataset.act === "statement") {
          download(`/api/export/pdf?kind=tenant-statement&id=${t.id}`);
          toast(L("exported"));
        } else if (b.dataset.act === "opening") {
          const v = await promptSheet(L("opening") + " · " + t.name, L("opening"), String(t.opening_balance || 0));
          if (v === null) return;
          try { await api(`/api/tenants/${t.id}/opening`, { method: "POST", body: { amount: v } }); toast(L("save")); go("tenants"); }
          catch (err) { toast(err.message, true); }
        }
      };
    });
  };
  draw();
  $("#tenant-search").oninput = (e) => draw(e.target.value);
  $("#tenant-add").onclick = () => formSheet({
    title: L("add"), kind: "tenant", initial: { tenant_type: "فرد" },
    onSave: async (d) => { await api("/api/tenants", { method: "POST", body: d }); toast(L("save")); go("tenants"); },
  });
}

function renderContracts() {
  setTitle(L("contracts"));
  return api("/api/contracts").then((contracts) => {
    const view = $("#view");
    let selMode = false;
    let sel = new Set();
    let visible = contracts;
    view.innerHTML = `
      <div class="toolbar"><input id="contract-search" placeholder="${esc(L("search"))}">
        <button class="btn primary" id="contract-add">+</button></div>
      <div class="fab-row" id="contract-bulk-row"><button class="btn ghost" id="contract-bulk">⇄ ${esc(L("bulkRenew"))}</button></div>
      <div id="bulk-bar"></div>
      <div id="contract-list"></div>`;
    const drawBar = () => {
      const bar = $("#bulk-bar");
      if (!selMode) { bar.innerHTML = ""; return; }
      bar.innerHTML = `
        <div class="bulkbar">
          <span class="count">${esc(L("selected"))}: <b>${sel.size}</b></span>
          <button class="btn small ghost" id="sel-all">${esc(L("selectAll"))}</button>
          <button class="btn small primary" id="sel-go">${esc(L("renewN"))}</button>
          <button class="btn small ghost" id="sel-cancel">${esc(L("cancel"))}</button>
        </div>`;
      $("#sel-all").onclick = () => {
        if (sel.size === visible.length) sel.clear();
        else visible.forEach((c) => sel.add(c.id));
        draw();
      };
      $("#sel-cancel").onclick = () => { selMode = false; sel.clear(); draw(); };
      $("#sel-go").onclick = async () => {
        if (!sel.size) return toast(L("renewNone"), true);
        if (!(await confirmSheet(`${L("renewN")} (${sel.size})؟`, false))) return;
        busy(true);
        let ok = 0;
        const fails = [];
        for (const id of sel) {
          const c = contracts.find((x) => x.id === id);
          try { await api(`/api/contracts/${id}/renew`, { method: "POST", body: {} }); ok++; }
          catch (err) { fails.push(`${c ? c.contract_no : id}: ${err.message}`); }
        }
        busy(false);
        if (fails.length) toast(`${L("renewDone")} ${ok} · ${L("renewFailed")} ${fails.length} — ${fails[0]}`, true);
        else toast(`${L("renewDone")} ${ok}`);
        go("contracts");
      };
    };
    const draw = (filter = "") => {
      const f = filter.trim().toLowerCase();
      const list = contracts.filter((c) => !f || [c.contract_no, c.party, c.unit, c.property].some((v) => String(v || "").toLowerCase().includes(f)));
      visible = list;
      $("#contract-bulk-row").style.display = selMode ? "none" : "";
      $("#contract-list").innerHTML = list.map((c) => `
        <div class="card tap ${selMode && sel.has(c.id) ? "picked" : ""}" data-id="${c.id}">
          <div class="rowline"><span class="t">${selMode ? `<span class="pick ${sel.has(c.id) ? "on" : ""}"></span>` : ""}${esc(c.contract_no)}</span>
            <span class="badge ${c.status === "نشط" || c.status === "مجدد" ? "green" : c.status === "منتهي" ? "gray" : c.status === "ملغي" ? "red" : "amber"}">${esc(c.status_label)}</span></div>
          <div class="rowline" style="margin-top:3px"><span class="s">${esc(c.party)} · ${esc([c.property, c.unit].filter(Boolean).join(" - "))}</span>
            <span class="s">${esc(c.type_label)}</span></div>
          <div class="rowline" style="margin-top:5px"><span class="s">${esc(fmtDate(c.start_date))} → ${esc(fmtDate(c.end_date))}</span>
            <span class="t" style="direction:ltr">${money(c.total)}</span></div>
        </div>`).join("") || `<div class="empty">${esc(L("noResults"))}</div>`;
      $("#contract-list").querySelectorAll("[data-id]").forEach((cardEl) => {
        cardEl.onclick = () => {
          const cid = Number(cardEl.dataset.id);
          if (!selMode) return contractDetail(cid);
          if (sel.has(cid)) sel.delete(cid); else sel.add(cid);
          draw($("#contract-search").value);
        };
      });
      drawBar();
    };
    draw();
    $("#contract-search").oninput = (e) => draw(e.target.value);
    $("#contract-bulk").onclick = () => { selMode = true; sel.clear(); draw($("#contract-search").value); };
    $("#contract-add").onclick = () => {
      const units = (S.boot.forms.contract.find((x) => x.key === "unit_id") || {}).options || [];
      if (!units.length) return toast(L("need_unit"), true);
      formSheet({
        title: L("add") + " · " + L("contractOf"), kind: "contract",
        initial: { status: "نشط", cycle: "سنوي", contract_type: "إيراد", apply_vat: "لا", vat_inclusive: "غير شامل" },
        onSave: async (d) => { await api("/api/contracts", { method: "POST", body: d }); toast(L("save")); go("contracts"); },
      });
    };
  });
}

async function contractDetail(id) {
  busy(true);
  try {
    const d = await api(`/api/contracts/${id}`);
    const c = d.contract, a = d.amounts;
    const pays = d.payments.map((p) => `
      <div class="pay-row ${p.voided ? "voided" : ""}">
        <div><div style="font-weight:700">${esc(fmtDate(p.pay_date))}</div>
          <div class="muted" style="font-size:12px">${esc(p.method || "")} ${p.receipt_no ? "· " + esc(p.receipt_no) : ""}${p.voided ? " · " + esc(p.void_reason || "") : ""}</div></div>
        <div class="a">${money(p.amount)}</div>
        ${p.voided ? "" : `<button class="btn small ghost" data-void="${p.id}">✕</button>`}
      </div>`).join("");
    const el = sheet(`
      <h3>${esc(c.contract_no)} <span class="badge ${c.status === "نشط" || c.status === "مجدد" ? "green" : "gray"}">${esc(c.status_label)}</span></h3>
      <div class="sheet-sub">${esc(c.party)} · ${esc([c.prop, c.unit_no].filter(Boolean).join(" - "))}</div>
      <div class="detail-grid">
        <div class="d"><div class="k">${esc(L("total_after_vat"))}</div><div class="v" style="direction:ltr">${money(a.total)}</div></div>
        <div class="d"><div class="k">${esc(L("paid"))}</div><div class="v" style="direction:ltr;color:var(--green)">${money(a.paid)}</div></div>
        <div class="d"><div class="k">${esc(L("remaining"))}</div><div class="v" style="direction:ltr;color:var(--amber)">${money(a.remaining)}</div></div>
        <div class="d"><div class="k">${esc(L("vat"))}</div><div class="v" style="direction:ltr">${money(a.vat)}</div></div>
        <div class="d"><div class="k">${esc(L("start_date"))}</div><div class="v">${esc(fmtDate(c.start_date))}</div></div>
        <div class="d"><div class="k">${esc(L("end_date"))}</div><div class="v">${esc(fmtDate(c.end_date))}</div></div>
      </div>
      <div class="section-title"><h2>${esc(L("payments"))}</h2></div>
      ${pays || `<div class="empty">${esc(L("none"))}</div>`}
      <div class="section-title"><h2>${esc(L("schedule"))}</h2></div>
      <div class="list">${d.schedule.map((s) => `<div class="pay-row"><span>${esc(fmtDate(s.due_date))}</span><span class="a">${money(s.amount)}</span></div>`).join("") || `<div class="empty">${esc(L("none"))}</div>`}</div>
      <div class="actions">
        <button class="btn small primary" id="cd-pay">+ ${esc(L("addPayment"))}</button>
        <button class="btn small ghost" id="cd-renew">${esc(L("renew"))}</button>
        <button class="btn small ghost" id="cd-pdf">${esc(L("statement"))} PDF</button>
        <button class="btn small ghost" id="cd-edit">${esc(L("edit"))}</button>
        <button class="btn small ghost" id="cd-del">${esc(L("delete"))}</button>
      </div>
      <div class="form-actions"><button class="btn ghost" data-close>${esc(L("close"))}</button></div>
    `);
    el.querySelector("#cd-pay").onclick = () => {
      closeSheet();
      setTimeout(() => formSheet({
        title: L("addPayment") + " · " + c.contract_no, kind: "payment", initial: { contract_id: c.id },
        onSave: async (dd) => { await api("/api/payments", { method: "POST", body: dd }); toast(L("save")); contractDetail(id); },
      }), 40);
    };
    el.querySelector("#cd-renew").onclick = async () => {
      if (!(await confirmSheet(L("renew") + "؟", false))) return;
      try { await api(`/api/contracts/${id}/renew`, { method: "POST", body: {} }); toast(L("save")); closeSheet(); go("contracts"); }
      catch (err) { toast(err.message, true); }
    };
    el.querySelector("#cd-pdf").onclick = () => { download(`/api/export/pdf?kind=contract-statement&id=${id}`); toast(L("exported")); };
    el.querySelector("#cd-edit").onclick = () => {
      closeSheet();
      setTimeout(() => formSheet({
        title: L("edit") + " · " + c.contract_no, kind: "contract", initial: c,
        onSave: async (dd) => { await api(`/api/contracts/${id}`, { method: "PUT", body: dd }); toast(L("save")); closeSheet(); go("contracts"); },
      }), 40);
    };
    el.querySelector("#cd-del").onclick = async () => {
      if (!(await confirmSheet(L("deleteConfirm")))) return;
      try { await api(`/api/contracts/${id}`, { method: "DELETE" }); toast(L("delete")); closeSheet(); go("contracts"); }
      catch (err) { toast(err.message, true); }
    };
    el.querySelectorAll("[data-void]").forEach((b) => {
      b.onclick = async () => {
        const reason = await promptSheet(L("void"), L("voidReason"));
        if (!reason) return;
        try { await api(`/api/payments/${b.dataset.void}/void`, { method: "POST", body: { reason } }); toast(L("save")); contractDetail(id); }
        catch (err) { toast(err.message, true); }
      };
    });
  } finally {
    busy(false);
  }
}

async function renderPayments() {
  setTitle(L("payments"));
  const pays = await api("/api/payments");
  const view = $("#view");
  const total = pays.filter((p) => !p.voided).reduce((s, p) => s + Number(p.amount || 0), 0);
  view.innerHTML = `
    <div class="kpis"><div class="kpi"><div class="k">${esc(L("net_collected"))}</div>
      <div class="v green">${money(total)}</div></div>
      <div class="kpi"><div class="k">${esc(L("payments"))}</div><div class="v">${pays.length}</div></div></div>
    <div class="fab-row"><button class="btn primary" id="pay-add">+ ${esc(L("addPayment"))}</button></div>
    <div class="list">${pays.map((p) => `
      <div class="card ${p.voided ? "" : "tap"}" data-id="${p.contract_id || 0}" style="${p.voided ? "opacity:.55" : ""}">
        <div class="rowline"><span class="t" style="direction:ltr">${money(p.amount)}</span>
          <span class="badge ${p.voided ? "red" : "green"}">${esc(p.voided ? L("voided_status") : L("active_status"))}</span></div>
        <div class="rowline" style="margin-top:3px"><span class="s">${esc(p.contract_no || "")} · ${esc(p.party || "")}</span>
          <span class="s">${esc(fmtDate(p.pay_date))}</span></div>
        <div class="rowline" style="margin-top:2px"><span class="s">${esc(p.method || "")} ${p.receipt_no ? "· " + esc(p.receipt_no) : ""}</span>
          ${p.voided ? `<span class="s">${esc(p.void_reason || "")}</span>` : `<button class="btn small ghost" data-void="${p.id}">${esc(L("void"))}</button>`}</div>
      </div>`).join("") || `<div class="empty">${esc(L("no_data"))}</div>`}</div>`;
  $("#pay-add").onclick = () => {
    const contracts = (S.boot.forms.payment.find((x) => x.key === "contract_id") || {}).options || [];
    if (!contracts.length) return toast(L("need_contract"), true);
    formSheet({
      title: L("addPayment"), kind: "payment",
      onSave: async (d) => { await api("/api/payments", { method: "POST", body: d }); toast(L("save")); go("payments"); },
    });
  };
  view.querySelectorAll("[data-void]").forEach((b) => {
    b.onclick = async (e) => {
      e.stopPropagation();
      const reason = await promptSheet(L("void"), L("voidReason"));
      if (!reason) return;
      try { await api(`/api/payments/${b.dataset.void}/void`, { method: "POST", body: { reason } }); toast(L("save")); go("payments"); }
      catch (err) { toast(err.message, true); }
    };
  });
  view.querySelectorAll("[data-id]").forEach((cardEl) => {
    const cid = Number(cardEl.dataset.id);
    if (cid) cardEl.onclick = () => contractDetail(cid);
  });
}


async function renderOwners() {
  setTitle(L("owners"));
  const owners = await api("/api/owners");
  const view = $("#view");
  view.innerHTML = `
    <div class="toolbar"><input id="owner-search" placeholder="${esc(L("search"))}">
      <button class="btn primary" id="owner-add">+</button></div>
    <div id="owner-list"></div>`;
  const draw = (filter = "") => {
    const f = filter.trim().toLowerCase();
    const list = owners.filter((o) => !f || [o.name, o.phone, o.email].some((v) => (v || "").toLowerCase().includes(f)));
    $("#owner-list").innerHTML = list.map((o) => `
      <div class="card">
        <div class="rowline"><span class="t">${esc(o.name)}</span>
          <span class="badge blue">${esc(L("commissionPct"))} ${o.commission_pct}%</span></div>
        <div class="rowline" style="margin-top:3px"><span class="s">${esc([o.phone, o.email].filter(Boolean).join(" · "))}</span>
          <span class="s">${o.properties} ${esc(L("propertiesN"))}</span></div>
        ${Number(o.pending_net) ? `<div class="rowline" style="margin-top:3px"><span class="s">${esc(L("pendingNet"))}</span><span class="s">${money(o.pending_net)}</span></div>` : ""}
        <div class="actions">
          ${o.phone ? `<a class="btn small ghost" href="tel:${esc(o.phone)}">${esc(L("call"))}</a>
          <a class="btn small ghost" href="https://wa.me/${esc(String(o.phone).replace(/[^0-9]/g, ""))}">${esc(L("whatsapp"))}</a>` : ""}
          <button class="btn small primary" data-act="statement" data-id="${o.id}">${esc(L("statement"))}</button>
          <button class="btn small ghost" data-act="edit" data-id="${o.id}">${esc(L("edit"))}</button>
          <button class="btn small ghost" data-act="del" data-id="${o.id}">${esc(L("delete"))}</button>
        </div>
      </div>`).join("") || `<div class="empty">${esc(L("noResults"))}</div>`;
    $("#owner-list").querySelectorAll("[data-act]").forEach((b) => {
      const o = owners.find((x) => x.id === Number(b.dataset.id));
      b.onclick = async () => {
        if (b.dataset.act === "edit") {
          formSheet({
            title: L("edit") + " · " + o.name, kind: "owner", initial: o,
            onSave: async (d) => { await api(`/api/owners/${o.id}`, { method: "PUT", body: d }); toast(L("save")); go("owners"); },
          });
        } else if (b.dataset.act === "del") {
          if (!(await confirmSheet(L("deleteConfirm")))) return;
          try { await api(`/api/owners/${o.id}`, { method: "DELETE" }); toast(L("delete")); go("owners"); }
          catch (err) { toast(err.message, true); }
        } else if (b.dataset.act === "statement") {
          ownerStatementSheet(o);
        }
      };
    });
  };
  draw();
  $("#owner-search").oninput = (e) => draw(e.target.value);
  $("#owner-add").onclick = () => formSheet({
    title: L("addOwner"), kind: "owner", initial: { commission_pct: "0" },
    onSave: async (d) => { await api("/api/owners", { method: "POST", body: d }); toast(L("save")); go("owners"); },
  });
}

function currentPeriod() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

async function ownerStatementSheet(owner, period) {
  period = period || S.cache.ownerPeriod || currentPeriod();
  S.cache.ownerPeriod = period;
  let stmt;
  try {
    stmt = await api(`/api/owners/${owner.id}/statement?period=${encodeURIComponent(period)}`);
  } catch (err) { toast(err.message, true); return; }
  const lines = stmt.payments.map((p) => `<div class="pay-row">
      <div><div style="font-weight:700">${esc(p.property || "")} · ${esc(p.unit_no || "")}</div>
        <div class="muted" style="font-size:12px">${esc(p.party || "")} · ${esc(p.contract_no || "")} · ${esc(fmtDate(p.pay_date))}</div></div>
      <div style="text-align:end"><div class="a">${money(p.amount)}</div>
        <div class="muted" style="font-size:11px">${esc(p.method_label || "")}</div></div>
    </div>`).join("");
  const history = (stmt.existing_payouts || []).map((p) => `<div class="pay-row">
      <div><div style="font-weight:700">${esc(p.period)} · ${money(p.net)}</div>
        <div class="muted" style="font-size:12px">${esc(p.status_label)} · ${esc(p.method_label)}${p.reference ? " · " + esc(p.reference) : ""} · ${esc(fmtDate(p.pay_date))}</div></div>
      <div class="actions" style="margin:0">
        ${p.status !== "تم الصرف" ? `<button class="btn small primary" data-paid="${p.id}">${esc(L("markPaid"))}</button>` : ""}
        <button class="btn small ghost" data-payout-del="${p.id}">${esc(L("delete"))}</button>
      </div>
    </div>`).join("");
  const el = sheet(`
    <h3>${esc(L("statement"))} · ${esc(owner.name)}</h3>
    <label class="lbl">${esc(L("period"))}</label>
    <input id="own-period" type="month" value="${esc(period)}">
    <div class="card" style="margin-top:10px">
      <div class="kpi-line"><span class="muted">${esc(L("grossCollected"))}</span><span class="v" style="color:var(--green)">${money(stmt.gross)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("commission"))} (${stmt.owner.commission_pct}%)</span><span class="v" style="color:var(--red)">${money(stmt.commission)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("netPayable"))}</span><span class="v">${money(stmt.net)}</span></div>
    </div>
    ${lines ? `<div class="card">${lines}</div>` : `<div class="empty">${esc(L("noResults"))}</div>`}
    ${history ? `<div class="section-title"><h2>${esc(L("payoutHistory"))}</h2></div><div class="card">${history}</div>` : ""}
    <div class="form-actions">
      <button class="btn primary" id="own-payout">${esc(L("recordPayout"))}</button>
      <button class="btn green" id="own-pdf">PDF</button>
      <button class="btn ghost" data-close>${esc(L("close"))}</button>
    </div>`);
  el.querySelector("#own-period").onchange = (e) => {
    if (e.target.value) ownerStatementSheet(owner, e.target.value);
  };
  el.querySelector("#own-pdf").onclick = () => {
    download(`/api/export/pdf?kind=owner-statement&id=${owner.id}&period=${encodeURIComponent(period)}`);
    toast(L("exported"));
  };
  el.querySelector("#own-payout").onclick = () => recordPayoutSheet(owner, stmt);
  el.querySelectorAll("[data-paid]").forEach((b) => {
    b.onclick = async () => {
      try {
        await api(`/api/payouts/${b.dataset.paid}/status`, { method: "POST", body: { status: "تم الصرف" } });
        toast(L("save")); ownerStatementSheet(owner, period); go("owners");
      } catch (err) { toast(err.message, true); }
    };
  });
  el.querySelectorAll("[data-payout-del]").forEach((b) => {
    b.onclick = async () => {
      if (!(await confirmSheet(L("deleteConfirm")))) return;
      try {
        await api(`/api/payouts/${b.dataset.payoutDel}`, { method: "DELETE" });
        toast(L("delete")); ownerStatementSheet(owner, period); go("owners");
      } catch (err) { toast(err.message, true); }
    };
  });
}

function recordPayoutSheet(owner, stmt) {
  const dedRow = (i) => `
    <div class="period-bar">
      <div><label class="lbl">${esc(L("deductionLabel"))} ${i + 1}</label><input data-ded-label="${i}"></div>
      <div><label class="lbl">${esc(L("amount"))}</label><input data-ded-amount="${i}" inputmode="decimal" value="0"></div>
    </div>`;
  const el = sheet(`
    <h3>${esc(L("recordPayout"))} · ${esc(owner.name)}</h3>
    <div class="sheet-sub">${esc(stmt.period)} · ${esc(L("grossCollected"))} ${money(stmt.gross)} · ${esc(L("commission"))} ${money(stmt.commission)}</div>
    ${dedRow(0)}${dedRow(1)}${dedRow(2)}
    <label class="lbl">${esc(L("payoutMethod"))}</label>
    <select id="pay-method">
      <option value="تحويل بنكي">${esc(L("transfer"))}</option>
      <option value="نقدي">${esc(L("cash"))}</option>
      <option value="شيك">${esc(L("cheque"))}</option>
    </select>
    <label class="lbl">${esc(L("reference"))}</label><input id="pay-ref">
    <label class="lbl">${esc(L("date"))}</label><input id="pay-date" type="date" value="${esc(fmtDate(S.boot.today))}">
    <label class="lbl">${esc(L("notes"))}</label><textarea id="pay-notes"></textarea>
    <div class="sheet-sub" id="pay-net" aria-live="polite"></div>
    <div class="form-actions">
      <button class="btn primary" id="pay-save">${esc(L("save"))}</button>
      <button class="btn ghost" data-close>${esc(L("cancel"))}</button>
    </div>`);
  const netEl = el.querySelector("#pay-net");
  const updateNet = () => {
    let ded = 0;
    el.querySelectorAll("[data-ded-amount]").forEach((i) => { ded += Number(i.value || 0) || 0; });
    netEl.textContent = `${L("netPayable")}: ${money(stmt.gross - stmt.commission - ded)}`;
  };
  el.querySelectorAll("[data-ded-amount]").forEach((i) => i.addEventListener("input", updateNet));
  updateNet();
  el.querySelector("#pay-save").onclick = async (e) => {
    const deductions = [];
    el.querySelectorAll("[data-ded-amount]").forEach((input) => {
      const amount = Number(input.value || 0) || 0;
      if (amount > 0) {
        const label = el.querySelector(`[data-ded-label="${input.dataset.dedAmount}"]`).value.trim();
        deductions.push({ label: label || L("deductions"), amount });
      }
    });
    const body = {
      period: stmt.period, deductions,
      method: el.querySelector("#pay-method").value,
      reference: el.querySelector("#pay-ref").value.trim(),
      pay_date: el.querySelector("#pay-date").value,
      notes: el.querySelector("#pay-notes").value.trim(),
    };
    const btn = e.currentTarget;
    btn.disabled = true;
    try {
      await api(`/api/owners/${owner.id}/payouts`, { method: "POST", body });
      toast(L("save")); closeSheet(); go("owners");
    } catch (err) {
      btn.disabled = false;
      if ((stmt.existing_payouts || []).length && await confirmSheet(L("dupPayoutAsk"), false)) {
        try {
          await api(`/api/owners/${owner.id}/payouts`, { method: "POST", body: { ...body, allow_duplicate: true } });
          toast(L("save")); closeSheet(); go("owners");
          return;
        } catch (err2) { toast(err2.message, true); return; }
      }
      toast(err.message, true);
    }
  };
}

async function renderReports() {
  setTitle(L("reports"));
  const kind = S.cache.repKind || "summary";
  const scope = S.cache.repScope || "";
  const from = S.cache.repFrom || "";
  const to = S.cache.repTo || "";
  const qs = new URLSearchParams({ kind, from, to });
  if (scope) qs.set("scope", scope);
  if (S.cache.repYear) qs.set("year", S.cache.repYear);
  const d = await api(`/api/reports?${qs}`);
  if (d.scope_id !== null && d.scope_id !== undefined) S.cache.repScope = d.scope_id;
  const kinds = [
    ["summary", L("rep_summary")], ["tenant", L("rep_tenant")],
    ["property", L("rep_property")], ["contract", L("rep_contract")],
  ];
  const subjects = d.subjects.map((s) => `<option value="${s.value}" ${s.value === d.scope_id ? "selected" : ""}>${esc(s.label)}</option>`).join("");
  const years = [`<option value="all" ${!d.year ? "selected" : ""}>${esc(L("all_years"))}</option>`]
    .concat(d.years.map((y) => `<option value="${y}" ${y === d.year ? "selected" : ""}>${y}</option>`)).join("");
  const rep = d.report;
  const repBlock = rep ? `
    <div class="kpis" style="margin-top:10px">
      <div class="kpi"><div class="k">${esc(L("remaining"))}</div><div class="v amber" style="direction:ltr">${money(rep.remaining)}</div></div>
      <div class="kpi"><div class="k">${esc(L("overdue"))}</div><div class="v red" style="direction:ltr">${money(rep.overdue)}</div></div>
      <div class="kpi"><div class="k">${esc(L("paid"))}</div><div class="v green" style="direction:ltr">${money(rep.paid)}</div></div>
      <div class="kpi"><div class="k">${esc(L("credit"))}</div><div class="v" style="direction:ltr;color:var(--violet)">${money(rep.credit)}</div></div>
    </div>
    <div class="card">
      ${rep.lines.map((ln) => `<div class="pay-row">
        <div><div style="font-weight:700">${esc(ln.contract_no || "")}</div>
          <div class="muted" style="font-size:12px">${esc(ln.party || "")} · ${esc(ln.unit || "")}</div></div>
        <div style="text-align: end"><div class="a">${money(ln.remaining)}</div>
          <div class="muted" style="font-size:11px">${esc(ln.status || "")}</div></div>
      </div>`).join("") || `<div class="empty">${esc(L("noResults"))}</div>`}
    </div>` : "";
  const view = $("#view");
  view.innerHTML = `
    <div class="chips" style="margin-top:0">${kinds.map(([k, lbl]) => `<button class="chip ${k === kind ? "active" : ""}" data-kind="${k}">${esc(lbl)}</button>`).join("")}</div>
    ${kind !== "summary" ? `<label class="lbl">${esc(L("subject"))}</label><select id="rep-subject">${subjects}</select>` : ""}
    <label class="lbl">${esc(L("year"))}</label><select id="rep-year">${years}</select>
    <div class="period-bar">
      <div><label class="lbl">${esc(L("from_date"))}</label><input id="rep-from" type="date" value="${esc(from)}"></div>
      <div><label class="lbl">${esc(L("to_date"))}</label><input id="rep-to" type="date" value="${esc(to)}"></div>
    </div>
    <div class="muted" style="margin-top:8px;font-size:12.5px">📅 ${esc(d.period)}</div>
    <div class="card" style="margin-top:12px">
      <div class="kpi-line"><span class="muted">${esc(L("revenue_exvat"))}</span><span class="v" style="color:var(--green)">${money(d.totals.rev_net)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("expense_exvat"))}</span><span class="v" style="color:var(--red)">${money(d.totals.exp_net)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("net_income_exvat"))}</span><span class="v">${money(d.totals.rev_net - d.totals.exp_net)}</span></div>
      <div class="kpi-line"><span class="muted">${esc(L("vat_payable"))}</span><span class="v" style="color:var(--cyan)">${money(d.totals.vat_payable)}</span></div>
    </div>
    ${repBlock}
    <div class="section-title"><h2>${esc(L("exportPdf"))} / ${esc(L("exportExcel"))}</h2></div>
    <div class="export-grid">
      ${kind !== "summary" && d.scope_id ? `<button class="btn green" data-pdf="${{ tenant: "tenant-statement", property: "property-statement", contract: "contract-statement" }[kind]}">${esc(L("report_scoped_pdf"))}</button>` : ""}
      <button class="btn green" data-pdf="financial">${esc(L("export_financial"))}</button>
      <button class="btn ghost" data-pdf="contracts">${esc(L("export_contracts"))}</button>
      <button class="btn ghost" data-pdf="payments">${esc(L("export_payments"))}</button>
      <button class="btn ghost" data-pdf="tenants">${esc(L("export_tenants"))}</button>
      <button class="btn ghost" data-pdf="units">${esc(L("export_units"))}</button>
      <button class="btn primary" data-xlsx="1">${esc(L("export_excel_all"))}</button>
    </div>`;
  view.querySelectorAll("[data-kind]").forEach((b) => {
    b.onclick = () => { S.cache.repKind = b.dataset.kind; S.cache.repScope = ""; go("reports"); };
  });
  const subj = $("#rep-subject");
  if (subj) subj.onchange = () => { S.cache.repScope = subj.value; go("reports"); };
  $("#rep-year").onchange = (e) => {
    S.cache.repYear = e.target.value === "all" ? "all" : (e.target.value ? Number(e.target.value) : "");
    go("reports");
  };
  $("#rep-from").onchange = (e) => { S.cache.repFrom = e.target.value; go("reports"); };
  $("#rep-to").onchange = (e) => { S.cache.repTo = e.target.value; go("reports"); };
  view.querySelectorAll("[data-pdf]").forEach((b) => {
    b.onclick = () => {
      const q = new URLSearchParams({ kind: b.dataset.pdf });
      if (S.cache.repYear) q.set("year", S.cache.repYear);
      if (S.cache.repFrom) q.set("from", S.cache.repFrom);
      if (S.cache.repTo) q.set("to", S.cache.repTo);
      if (d.scope_id) q.set("id", d.scope_id);
      download(`/api/export/pdf?${q}`);
      toast(L("exported"));
    };
  });
  view.querySelector("[data-xlsx]").onclick = () => { download("/api/export/xlsx"); toast(L("exported")); };
}

async function renderSettings() {
  setTitle(L("settings"));
  const view = $("#view");
  let cloud = {};
  try { cloud = await api("/api/cloud"); } catch (e) { /* optional */ }
  const themes = (S.boot.themes || []).map((t) => `<option value="${t.value}" ${t.value === S.boot.theme ? "selected" : ""}>${esc(t.label)}</option>`).join("");
  const years = (S.boot.years || []).map((y) => `<option value="${y.year}" ${y.year === S.boot.active_year ? "selected" : ""}>${y.year}</option>`).join("");
  view.innerHTML = `
    <div class="card">
      <div class="rowline"><span class="t">${esc(S.user.name || S.user.username)}</span><span class="badge blue">${esc(S.user.role)}</span></div>
      <div class="actions">
        <button class="btn small ghost" id="set-pass">${esc(L("changePassword"))}</button>
      </div>
    </div>
    <div class="card">
      <label class="lbl">${esc(L("appLanguage"))}</label>
      <div class="chips">
        <button class="chip ${S.lang === "ar" ? "active" : ""}" data-lang="ar">العربية</button>
        <button class="chip ${S.lang === "en" ? "active" : ""}" data-lang="en">English</button>
      </div>
      <label class="lbl">${esc(L("theme"))}</label>
      <select id="set-theme">${themes}</select>
      <label class="lbl">${esc(L("vat"))}</label>
      <input id="set-vat" inputmode="decimal" value="${esc(S.boot.vat_rate)}">
      <label class="lbl">${esc(L("expiry"))}</label>
      <select id="set-expiry">
        ${[30, 60, 90].map((n) => `<option value="${n}" ${n === S.boot.expiry_days ? "selected" : ""}>${n}</option>`).join("")}
      </select>
      <label class="lbl">${esc(L("activeYear"))}</label>
      <select id="set-year"><option value="">${esc(L("all_years"))}</option>${years}</select>
      <div class="form-actions"><button class="btn primary" id="set-save">${esc(L("save"))}</button></div>
    </div>
    <div class="card">
      <div class="rowline"><span class="t">${esc(L("bioTitle"))}</span>
        <span class="badge ${bioEnabled() ? "green" : "gray"}">${esc(bioEnabled() ? L("on") : L("off"))}</span></div>
      <div class="actions" style="margin-top:6px">
        <button class="btn small ${bioEnabled() ? "ghost" : "primary"}" id="set-bio">${esc(bioEnabled() ? L("disable") : L("enable"))}</button>
      </div>
    </div>
    <div class="card">
      <div class="rowline"><span class="t">${esc(L("updates"))}</span>
        <span class="badge gray" dir="ltr">${esc(S.boot.app.version)}</span></div>
      <div class="s" id="upd-status">${esc(L("upd_hint"))}</div>
      <div class="actions" style="margin-top:6px">
        <button class="btn small primary" id="upd-check">${esc(L("upd_check"))}</button>
        <button class="btn small green hidden" id="upd-install">${esc(L("upd_install"))}</button>
      </div>
    </div>
    <div class="card">
      <div class="rowline"><span class="t">${esc(L("cloud"))}</span>
        <span class="badge ${cloud.connected ? "green" : "gray"}">${esc(cloud.connected ? L("connected") : L("notConnected"))}</span></div>
      ${cloud.email ? `<div class="rowline" style="margin-top:3px"><span class="s">${esc(cloud.email)}</span>
        <span class="s">${esc(L("lastSync"))}: ${esc(cloud.last_sync || "—")}</span></div>` : ""}
      <label class="lbl">${esc(L("cloudUrl"))}</label><input id="cl-url" dir="ltr" value="${esc(cloud.auto_url || "")}">
      <label class="lbl">${esc(L("cloudKey"))}</label><input id="cl-key" dir="ltr" value="${esc(cloud.key || "")}">
      <label class="lbl">${esc(L("cloudEmail"))}</label><input id="cl-email" dir="ltr" value="${esc(cloud.email || "")}" autocomplete="username">
      <label class="lbl">${esc(L("cloudPassword"))}</label><input id="cl-pass" type="password" autocomplete="off" placeholder="${cloud.has_password ? "••••••••" : ""}">
      <div class="actions">
        <button class="btn small primary" id="cl-connect">${esc(L("connect"))}</button>
        <button class="btn small ghost" id="cl-sync">${esc(L("syncNow"))}</button>
      </div>
    </div>
    <div class="fab-row" style="margin-top:6px">
      <button class="btn red" id="set-logout">${esc(L("logout"))}</button>
    </div>
    <div class="empty" style="padding:10px">${esc(S.boot.app.version)}</div>`;

  view.querySelectorAll("[data-lang]").forEach((b) => {
    b.onclick = async () => {
      const r = await api("/api/preferences", { method: "POST", body: { lang: b.dataset.lang } });
      S.boot = r.boot; S.lang = S.boot.lang; applyTheme(); go("settings");
    };
  });
  $("#set-theme").onchange = async (e) => {
    try {
      const r = await api("/api/preferences", { method: "POST", body: { theme: e.target.value } });
      S.boot = r.boot; applyTheme();
    } catch (err) { toast(err.message, true); }
  };
  $("#set-save").onclick = async () => {
    const body = {
      theme: $("#set-theme").value,
      vat_rate: $("#set-vat").value,
      expiry_days: $("#set-expiry").value,
    };
    const year = $("#set-year").value;
    try {
      const r = await api("/api/preferences", { method: "POST", body });
      S.boot = r.boot;
      await api("/api/active-year", { method: "POST", body: { year: year ? Number(year) : null } });
      S.boot.active_year = year ? Number(year) : null;
      applyTheme();
      toast(L("save"));
      go("settings");
    } catch (err) { toast(err.message, true); }
  };
  $("#set-pass").onclick = () => passwordSheet(false);
  $("#set-bio").onclick = () => { if (bioEnabled()) disableBio(); else enableBio(); };
  $("#upd-check").onclick = async () => {
    busy(true);
    try {
      const r = await api("/api/update_check");
      if (r.available) {
        $("#upd-status").textContent = `${L("upd_available")} · v${r.latest}`;
        const b = $("#upd-install");
        b.classList.remove("hidden");
        b.onclick = () => {
          window.__updateDone = () => {
            $("#upd-status").textContent = L("upd_ready");
            toast(L("upd_ready"));
          };
          window.__updateFail = (m) => {
            $("#upd-status").textContent = L("upd_failed");
            toast(`${L("upd_failed")}: ${m}`, true);
          };
          if (window.RentoApp && window.RentoApp.installUpdate) {
            $("#upd-status").textContent = L("upd_downloading");
            window.RentoApp.installUpdate(r.url, r.name || "Rento-update.apk");
          } else {
            download(r.url);
          }
        };
      } else {
        $("#upd-status").textContent = r.latest
          ? `${L("upd_current")} · v${r.latest}` : L("upd_hint");
        $("#upd-install").classList.add("hidden");
      }
    } catch (err) {
      $("#upd-status").textContent = L("upd_hint");
      toast(err.message, true);
    } finally {
      busy(false);
    }
  };
  $("#set-logout").onclick = doLogout;
  $("#cl-connect").onclick = async () => {
    busy(true);
    try {
      const r = await api("/api/cloud/connect", { method: "POST", body: {
        url: $("#cl-url").value.trim(), key: $("#cl-key").value.trim(),
        email: $("#cl-email").value.trim(), password: $("#cl-pass").value,
      } });
      toast(`✓ ${L("cloud_ok") || "Sync OK"} · ${r.pulled ?? 0}/${r.pushed ?? 0}${r.conflicts ? " · ⚠ " + r.conflicts : ""}`);
      go("settings");
    } catch (err) { toast(err.message, true); } finally { busy(false); }
  };
  $("#cl-sync").onclick = async () => {
    busy(true);
    try {
      const r = await api("/api/cloud/sync", { method: "POST", body: {} });
      toast(`✓ ${L("cloud_ok") || "Sync OK"} · ${r.pulled ?? 0}/${r.pushed ?? 0}${r.conflicts ? " · ⚠ " + r.conflicts : ""}`);
      go("settings");
    } catch (err) { toast(err.message, true); } finally { busy(false); }
  };
}

function passwordSheet(forced) {
  const el = sheet(`
    <h3>${esc(L("changePassword"))}</h3>
    ${forced ? `<div class="sheet-sub">${esc(L("must_change_msg") || "")}</div>` : ""}
    <label class="lbl">${esc(L("oldPassword"))}</label><input id="pw-old" type="password" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false">
    <label class="lbl">${esc(L("newPassword"))}</label><input id="pw-new" type="password" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false">
    <div class="form-actions">
      <button class="btn primary" id="pw-save">${esc(L("save"))}</button>
      ${forced ? "" : `<button class="btn ghost" data-close>${esc(L("cancel"))}</button>`}
    </div>`);
  el.querySelector("#pw-save").onclick = async () => {
    try {
      await api("/api/password", { method: "POST", body: { old: el.querySelector("#pw-old").value, new: el.querySelector("#pw-new").value } });
      toast(L("save"));
      S.user.must_change = false;
      closeSheet();
      go("dashboard");
    } catch (err) { toast(err.message, true); }
  };
  sheet._onClose = forced ? () => { if (S.user && S.user.must_change) passwordSheet(true); } : null;
}

/* ------------------------------------------------------------------ boot */

const Bio = {
  native() { return window.RentoBio || null; },
  ok() { try { const n = this.native(); return !!(n && n.available()); } catch (e) { return false; } },
  hasKey() { try { const n = this.native(); return !!(n && n.hasKey()); } catch (e) { return false; } },
  key() { try { const n = this.native(); return (n && n.getKey()) || ""; } catch (e) { return ""; } },
  auth(onOk, onFail) {
    window.__bioOk = () => { onOk(); };
    window.__bioFail = (msg) => { onFail(msg || "error"); };
    try { this.native().authenticate(L("bioTitle"), L("bioScan"), L("cancel")); } catch (e) { onFail("error"); }
  },
};

function bioEnabled() {
  try { return localStorage.getItem("rento_bio") === "1" && Bio.ok() && Bio.hasKey(); }
  catch (e) { return false; }
}

async function bioLogin() {
  busy(true);
  try {
    let me;
    try {
      me = await api("/api/me");
    } catch (e) {
      me = await api("/api/login_device", { method: "POST", body: { key: Bio.key() } });
    }
    S.user = me.user;
    const boot = await api("/api/boot");
    S.boot = boot; S.lang = boot.lang;
    applyTheme();
    showApp();
    if (S.user.must_change) setTimeout(() => passwordSheet(true), 300);
  } catch (err) {
    toast(err.message, true);
    showLogin();
  } finally {
    busy(false);
  }
}

function bioPrompt() {
  if (!bioEnabled()) return;
  Bio.auth(
    () => { bioLogin(); },
    (why) => { if (why !== "cancel") toast(L("bioCancelled")); },
  );
}

function enableBio() {
  if (!Bio.ok()) { toast(L("bioUnavailable"), true); return; }
  Bio.auth(async () => {
    try {
      const r = await api("/api/device_key", { method: "POST", body: {} });
      Bio.native().saveKey(r.key);
      try { localStorage.setItem("rento_bio", "1"); localStorage.removeItem("rento_bio_off"); } catch (e) { /* ignore */ }
      toast(L("bioEnabled"));
      if (location.hash.startsWith("#/settings")) go("settings");
    } catch (err) { toast(err.message, true); }
  }, (why) => { if (why !== "cancel") toast(L("bioCancelled"), true); });
}

async function disableBio() {
  try {
    const key = Bio.key();
    if (key) {
      try { await api("/api/device_key/revoke", { method: "POST", body: { key } }); } catch (e) { /* ignore */ }
    }
  } finally {
    try { Bio.native().clearKey(); } catch (e) { /* ignore */ }
    try { localStorage.removeItem("rento_bio"); } catch (e) { /* ignore */ }
    toast(L("bioDisabled"));
    go("settings");
  }
}

function showLogin() {
  S.user = null;
  $("#app").classList.add("hidden");
  $("#login").classList.remove("hidden");
  $("#login-lang").textContent = S.lang === "ar" ? "English" : "العربية";
  $("#login-sub").textContent = S.lang === "ar" ? "إدارة العقارات والإيجارات" : "Property & rent management";
  if (S.boot) $("#login-ver").textContent = S.boot.app.version;
  const bio = bioEnabled();
  $("#login-bio").classList.toggle("hidden", !bio);
  if (bio) $("#login-bio").textContent = L("bioUnlock");
  applyTheme();
}

function showApp() {
  $("#login").classList.add("hidden");
  $("#app").classList.remove("hidden");
  $("#btn-settings").innerHTML = ICONS.settings;
  $("#btn-logout").innerHTML = ICONS.logout;
  $("#btn-settings").onclick = () => { location.hash = "#/settings"; };
  $("#btn-logout").onclick = doLogout;
  api("/api/cloud").then((c) => {
    $("#sync-pill").textContent = c.last_sync ? `☁ ${c.last_sync}` : "";
  }).catch(() => {});
  if (S.user && S.user.must_change) {
    setTitle(L("dashboard"));
    $("#view").innerHTML = "";
    return;
  }
  const page = currentRoute();
  go(page);
}

async function doLogout() {
  try { await api("/api/logout", { method: "POST", body: {} }); } catch (e) { /* ignore */ }
  showLogin();
}

/* ------------------------------------------------------------------ exit */

function nativeExit() {
  try {
    if (window.RentoApp && window.RentoApp.exitApp) { window.RentoApp.exitApp(); return; }
  } catch (e) { /* not on Android */ }
  closeSheet();
}

async function showExitSheet() {
  let cloud = {};
  try { cloud = await api("/api/cloud"); } catch (e) { /* optional */ }
  if (!cloud.email) { nativeExit(); return; }
  let syncing = false;
  const el = sheet(`
    <h3>${esc(L("exitTitle"))}</h3>
    <p class="sheet-sub">${esc(L("exitAsk"))}</p>
    <div class="form-actions" style="flex-direction:column;align-items:stretch">
      <button class="btn primary" id="ex-sync">☁ ${esc(L("exitSync"))}</button>
      <button class="btn ghost" id="ex-skip">${esc(L("exitSkip"))}</button>
      <button class="btn ghost" data-close>${esc(L("exitStay"))}</button>
    </div>`);
  el.querySelector("#ex-skip").onclick = () => { closeSheet(); nativeExit(); };
  el.querySelector("#ex-sync").onclick = async () => {
    if (syncing) return;
    syncing = true;
    const b = el.querySelector("#ex-sync");
    b.disabled = true;
    b.textContent = L("exitSyncing");
    try {
      const r = await api("/api/cloud/sync", { method: "POST", body: {} });
      toast(`✓ ${L("cloud_ok")} · ${r.pulled ?? 0}/${r.pushed ?? 0}${r.conflicts ? " · ⚠ " + r.conflicts : ""}`);
      closeSheet();
      nativeExit();
    } catch (err) {
      toast(err.message, true);
      b.disabled = false;
      b.textContent = `☁ ${L("exitSync")}`;
    } finally { syncing = false; }
  };
}

window.__onBack = () => {
  const backdrop = $("#sheet-backdrop");
  if (backdrop && !backdrop.classList.contains("hidden")) { closeSheet(); return "handled"; }
  if (!S.user) return "exit";
  const page = currentRoute();
  if (page !== "dashboard") { location.hash = "#/dashboard"; return "handled"; }
  showExitSheet();
  return "handled";
};

async function bootLogin() {
  busy(true);
  try {
    const boot = await api("/api/boot");
    S.boot = boot;
    S.lang = boot.lang;
    applyTheme();
    if (bioEnabled()) {
      showLogin();
      setTimeout(bioPrompt, 400);
      return;
    }
    try {
      const me = await api("/api/me");
      S.user = me.user;
      showApp();
      if (S.user.must_change) setTimeout(() => passwordSheet(true), 300);
      return;
    } catch (e) { /* no saved session -> login screen */ }
    showLogin();
  } catch (err) {
    toast(err.message, true);
  } finally {
    busy(false);
  }
}

$("#login-bio").onclick = () => bioPrompt();

$("#login-form").onsubmit = async (e) => {
  e.preventDefault();
  busy(true);
  try {
    const r = await api("/api/login", { method: "POST", body: {
      password: $("#login-pass").value,
    } });
    S.user = r.user;
    S.boot = r.boot;
    S.lang = r.boot.lang;
    applyTheme();
    $("#login-pass").value = "";
    showApp();
    if (S.user.must_change) setTimeout(() => passwordSheet(true), 300);
    if (!S.user.must_change && !bioEnabled() && Bio.ok() && !localStorage.getItem("rento_bio_off")) {
      setTimeout(async () => {
        if (await confirmSheet(L("bioOffer"), false)) enableBio();
        else localStorage.setItem("rento_bio_off", "1");
      }, 500);
    }
  } catch (err) {
    toast(err.message, true);
  } finally {
    busy(false);
  }
};

document.addEventListener("focusin", (e) => {
  const t = e.target;
  if (!t || !/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) return;
  const reveal = () => { try { t.scrollIntoView({ block: "center", behavior: "smooth" }); } catch (err) { t.scrollIntoView(); } };
  setTimeout(reveal, 250);
  setTimeout(reveal, 600);
});

$("#login-lang").onclick = async () => {
  const next = S.lang === "ar" ? "en" : "ar";
  try {
    const r = await api("/api/preferences", { method: "POST", body: { lang: next } });
    S.boot = r.boot; S.lang = r.boot.lang;
    showLogin();
  } catch (err) { toast(err.message, true); }
};

bootLogin();

