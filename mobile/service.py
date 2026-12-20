"""Service layer for the Rento Android app (and the browser dev server).

Wraps rento_core so the HTTP layer stays thin. All accounting rules,
validation and SQL live here or in rento_core – the phone shows the same
numbers as the desktop app.
"""
import base64
import hashlib
import json
import tempfile
import os
import secrets
import sys
from datetime import date, timedelta
from decimal import Decimal

try:
    import rento_core as core
except ImportError:  # running from an unusual cwd
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import rento_core as core

try:
    # On Android there is no Windows DPAPI; use the Android Keystore instead so
    # the sync password and refresh token are still stored encrypted.
    from java import jclass as _jclass
    _SecretStore = _jclass("com.rento.mobile.SecretStore")

    def _keystore_encrypt(text):
        return _SecretStore.encrypt(text) if text else ""

    def _keystore_decrypt(encoded):
        return _SecretStore.decrypt(encoded) if encoded else ""

    core.dpapi_encrypt = _keystore_encrypt
    core.dpapi_decrypt = _keystore_decrypt
except ImportError:
    pass


APP_VERSION = "4.1.7-android"
class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def update_check():
    try:
        return core.github_update_info(APP_VERSION, ".apk", user_agent="Rento-Android")
    except Exception as exc:
        raise ApiError(f"GitHub: {exc}", 502)


def setup(db_path):
    core.DB = db_path
    core.init_db()


def jsonable(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, date):
        return value.isoformat()
    return value


def row(value):
    return jsonable({k: value[k] for k in value.keys()}) if value is not None else None


def rows(sql, params=()):
    return [row(r) for r in core.q(sql, params)]


def money(value):
    return core.fmt_money(core.D(value or 0))


# ---------------------------------------------------------------- auth

def _user_dict(u):
    return {"id": u["id"], "username": u["username"], "name": u["full_name"],
            "role": u["role"], "must_change": bool(u["must_change"])}


def login(username, password):
    u = core.q1(
        "SELECT * FROM users WHERE username=? AND COALESCE(deleted,0)=0 AND COALESCE(active,1)=1",
        ((username or "").strip(),))
    if not u or not core.verify_password(password or "", u["password"]):
        return None
    return _user_dict(u)


def login_password(password):
    password = password or ""
    if not password:
        return None
    users = core.q("SELECT * FROM users WHERE COALESCE(deleted,0)=0 AND COALESCE(active,1)=1")
    matches = [u for u in users if core.verify_password(password, u["password"])]
    if not matches:
        return None
    matches.sort(key=lambda u: 0 if u["role"] == "admin" else 1)
    return _user_dict(matches[0])


def _device_keys():
    try:
        m = json.loads(core.setting_get("mobile_device_keys", "{}"))
        return m if isinstance(m, dict) else {}
    except ValueError:
        return {}


def device_key_create(user_id):
    key = secrets.token_urlsafe(32)
    m = _device_keys()
    m[hashlib.sha256(key.encode()).hexdigest()] = {"uid": user_id, "created": core.now()}
    core.setting_set("mobile_device_keys", json.dumps(m))
    return key


def device_key_user(key):
    if not key:
        return None
    entry = _device_keys().get(hashlib.sha256(key.encode()).hexdigest())
    if not entry:
        return None
    u = core.q1("SELECT * FROM users WHERE id=? AND COALESCE(deleted,0)=0 AND COALESCE(active,1)=1",
                (entry.get("uid"),))
    return _user_dict(u) if u else None


def device_key_revoke(key):
    m = _device_keys()
    if m.pop(hashlib.sha256((key or "").encode()).hexdigest(), None) is not None:
        core.setting_set("mobile_device_keys", json.dumps(m))


def change_password(user_id, old_password, new_password):
    u = core.q1("SELECT * FROM users WHERE id=?", (user_id,))
    if not u:
        raise ApiError(core.t("no_data"), 404)
    if not core.verify_password(old_password or "", u["password"]):
        raise ApiError(core.t("old_password_wrong"))
    new_password = new_password or ""
    if len(new_password) < 6:
        raise ApiError(core.t("password_short") if "password_short" in core.TRANSLATIONS.get(
            core.CURRENT_LANG, {}) else "Password must be at least 6 characters")
    core.ex("UPDATE users SET password=?, must_change=0 WHERE id=?", (core.hp(new_password), user_id))
    core.audit(user_id, "تغيير كلمة المرور", u["username"])
    return True


# ---------------------------------------------------------------- bootstrap

def _options(pairs):
    return [{"value": v, "label": label} for label, v in pairs]


def _fields(spec):
    out = []
    for f in spec:
        item = {k: f[k] for k in ("key", "label", "type") if k in f}
        if "options" in f:
            item["options"] = _options(f["options"])
        for extra in ("default", "optional"):
            if extra in f:
                item[extra] = f[extra]
        out.append(item)
    return out


def forms():
    props = core.q("SELECT id, name FROM properties ORDER BY name")
    owners = core.q("SELECT id, name FROM owners ORDER BY name")
    units = core.q("SELECT u.id, p.name || ' - ' || u.unit_no AS label FROM units u LEFT JOIN properties p ON u.property_id=p.id ORDER BY p.name, u.unit_no")
    tenants = core.q("SELECT id, name, COALESCE(tenant_type,'فرد') AS tenant_type FROM tenants ORDER BY name")
    contracts = core.q("""SELECT c.id, c.contract_no, c.contract_type,
                                 COALESCE(t.name, c.landlord_name, '—') AS party
                          FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id ORDER BY c.id DESC""")
    cycles = [("شهري", "شهري"), ("كل 3 شهور", "كل 3 شهور"), ("كل 4 أشهر", "كل 4 أشهر"),
              ("نصف سنوي", "نصف سنوي"), ("سنوي", "سنوي")]
    return {
        "property": _fields([
            {"key": "name", "label": core.t('name'), "type": "entry"},
            {"key": "type", "label": core.t('type'), "type": "combo", "options": [("عمارة سكنية", "عمارة سكنية"), ("مجمع سكني", "مجمع سكني"), ("فيلا", "فيلا"), ("مبنى تجاري", "مبنى تجاري")]},
            {"key": "address", "label": core.t('address'), "type": "entry"},
            {"key": "city", "label": core.t('city'), "type": "entry"},
            {"key": "region", "label": core.t('region'), "type": "entry"},
            {"key": "owner_id", "label": core.t('owner'), "type": "combo", "optional": True,
             "options": [(core.t('no_owner'), None)] + [(o["name"], o["id"]) for o in owners]},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "owner": _fields([
            {"key": "name", "label": core.t('name'), "type": "entry"},
            {"key": "phone", "label": core.t('phone'), "type": "tel"},
            {"key": "email", "label": core.t('email'), "type": "email"},
            {"key": "commission_pct", "label": core.t('commission_pct'), "type": "entry", "default": "0"},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "unit": _fields([
            {"key": "property_id", "label": core.t('property'), "type": "combo",
             "options": [(p["name"], p["id"]) for p in props]},
            {"key": "unit_no", "label": core.t('unit_no'), "type": "entry"},
            {"key": "floor", "label": core.t('floor'), "type": "entry"},
            {"key": "area", "label": core.t('area'), "type": "entry", "default": "0"},
            {"key": "bedrooms", "label": core.t('bedrooms'), "type": "entry", "default": "0"},
            {"key": "bathrooms", "label": core.t('bathrooms'), "type": "entry", "default": "0"},
            {"key": "rent", "label": core.t('amount'), "type": "entry", "default": "0"},
            {"key": "status", "label": core.t('status'), "type": "combo",
             "options": [("شاغرة", "شاغرة"), ("مؤجرة", "مؤجرة"), ("تحت الصيانة", "تحت الصيانة"), ("محجوزة", "محجوزة")]},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "tenant": _fields([
            {"key": "name", "label": core.t('name'), "type": "entry"},
            {"key": "tenant_type", "label": core.t('tenant_type'), "type": "combo",
             "options": [("فرد", "فرد"), ("شركة", "شركة")], "default": "فرد"},
            {"key": "id_no", "label": core.t('id_no'), "type": "entry"},
            {"key": "phone", "label": core.t('phone'), "type": "tel"},
            {"key": "email", "label": core.t('email'), "type": "email"},
            {"key": "address", "label": core.t('address'), "type": "entry"},
            {"key": "work", "label": core.t('work'), "type": "entry"},
            {"key": "representative", "label": core.t('representative'), "type": "entry"},
            {"key": "rep_phone", "label": core.t('rep_phone'), "type": "tel"},
            {"key": "rep_id_no", "label": core.t('rep_id_no'), "type": "entry"},
            {"key": "opening_balance", "label": core.t('opening_balance'), "type": "entry", "default": "0"},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "contract": _fields([
            {"key": "contract_no", "label": core.t('contract'), "type": "entry"},
            {"key": "contract_type", "label": core.t('type'), "type": "combo",
             "options": [("إيراد", "إيراد"), ("مصروف", "مصروف")]},
            {"key": "unit_id", "label": core.t('unit'), "type": "combo",
             "options": [(u["label"], u["id"]) for u in units]},
            {"key": "tenant_id", "label": core.t('tenants'), "type": "combo",
             "options": [("لا يوجد", None)] + [
                 (f"{r['name']} · {core.t_option('شركة')} (#{r['id']})" if r["tenant_type"] == "شركة"
                  else f"{r['name']} (#{r['id']})", r["id"]) for r in tenants]},
            {"key": "landlord_name", "label": core.t('landlord_name'), "type": "entry"},
            {"key": "start_date", "label": core.t('start_date'), "type": "date", "default": core.today_s()},
            {"key": "end_date", "label": core.t('end_date'), "type": "date", "optional": True,
             "default": (core.add_months(date.today(), 12) - timedelta(days=1)).isoformat()},
            {"key": "rent", "label": core.t('amount'), "type": "entry", "default": "0"},
            {"key": "apply_vat", "label": core.t('apply_vat'), "type": "combo",
             "options": [("نعم", "نعم"), ("لا", "لا")]},
            {"key": "vat_inclusive", "label": core.t('vat_type'), "type": "combo",
             "options": [("غير شامل", "غير شامل"), ("شامل", "شامل")]},
            {"key": "vat_rate", "label": core.t('vat_rate'), "type": "entry", "default": core.pct_text(core.VAT_RATE_PCT)},
            {"key": "cycle", "label": core.t('cycle'), "type": "combo", "options": cycles},
            {"key": "due_timing", "label": core.t('due_timing'), "type": "combo", "default": "بداية الفترة",
             "options": [("بداية الفترة", "بداية الفترة"), ("نهاية الفترة", "نهاية الفترة")]},
            {"key": "deposit", "label": core.t('deposit'), "type": "entry", "default": "0"},
            {"key": "status", "label": core.t('status'), "type": "combo",
             "options": [("نشط", "نشط"), ("مجدد", "مجدد"), ("منتهي", "منتهي"), ("إنهاء مبكر", "إنهاء مبكر"), ("ملغي", "ملغي")]},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "payment": _fields([
            {"key": "contract_id", "label": core.t('contract'), "type": "combo",
             "options": [(f"{c['party']} · {c['contract_no']} ({core.t_type(c['contract_type'])})"
                          if c["party"] and c["party"] != "—" else
                          f"{c['contract_no']} ({core.t_type(c['contract_type'])})", c["id"]) for c in contracts]},
            {"key": "amount", "label": core.t('amount'), "type": "entry", "default": "0"},
            {"key": "pay_date", "label": core.t('date'), "type": "date", "default": core.today_s()},
            {"key": "due_date", "label": core.t('due_date'), "type": "date", "optional": True},
            {"key": "discount", "label": core.t('discount'), "type": "entry"},
            {"key": "discount_reason", "label": core.t('discount_reason'), "type": "entry"},
            {"key": "method", "label": core.t('method'), "type": "combo",
             "options": [("نقدي", "نقدي"), ("تحويل بنكي", "تحويل بنكي"), ("شيك", "شيك"), ("شبكة", "شبكة")], "default": "نقدي"},
            {"key": "receipt_no", "label": core.t('receipt_no'), "type": "entry"},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "discount": _fields([
            {"key": "amount", "label": core.t('discount_amount'), "type": "entry"},
            {"key": "discount_date", "label": core.t('discount_date'), "type": "date", "default": core.today_s()},
            {"key": "reason", "label": core.t('discount_reason'), "type": "entry", "optional": True},
            {"key": "notes", "label": core.t('notes'), "type": "text"},
        ]),
        "ticket": _fields([
            {"key": "ticket_no", "label": core.t('ticket_no'), "type": "entry"},
            {"key": "unit_id", "label": core.t('unit'), "type": "combo",
             "options": [(u["label"], u["id"]) for u in units]},
            {"key": "tenant_id", "label": core.t('tenants'), "type": "combo", "optional": True,
             "options": [(core.t('no_owner'), None)] + [(r["name"], r["id"]) for r in tenants]},
            {"key": "issue_type", "label": core.t('issue_type'), "type": "combo",
             "options": [("كهرباء", "كهرباء"), ("سباكة", "سباكة"), ("تكييف", "تكييف"), ("نجارة", "نجارة"), ("أخرى", "أخرى")]},
            {"key": "description", "label": core.t('description'), "type": "text"},
            {"key": "priority", "label": core.t('priority'), "type": "combo", "default": "متوسط",
             "options": [("عاجل", "عاجل"), ("متوسط", "متوسط"), ("عادي", "عادي")]},
            {"key": "status", "label": core.t('status'), "type": "combo", "default": "مفتوحة",
             "options": [("مفتوحة", "مفتوحة"), ("قيد التنفيذ", "قيد التنفيذ"), ("مغلقة", "مغلقة"), ("ملغية", "ملغية")]},
            {"key": "assigned_to", "label": core.t('assigned_to'), "type": "entry"},
            {"key": "est_cost", "label": core.t('est_cost'), "type": "entry", "default": "0"},
            {"key": "act_cost", "label": core.t('act_cost'), "type": "entry", "default": "0"},
        ]),
    }


UI_LABEL_KEYS = (
    "dashboard properties units tenants contracts payments reports settings live_balances "
    "login logout save cancel delete edit add close search all all_years year from_date to_date "
    "apply clear_period rep_summary rep_tenant rep_property rep_contract subject period_hint "
    "revenue_exvat expense_exvat net_income_exvat vat_payable net_collected overdue_total "
    "overdue remaining credit paid due total_after_vat vat party unit property contract tenants "
    "status type amount date due_date method receipt_no notes phone email id_no work address city "
    "region name tenant_type representative rep_phone rep_id_no opening_balance carried_opening "
    "expiring_contracts days_left expiry_window renew_contract renew_selected add_unit new_property "
    "confirm_delete confirm error need_contract need_unit need_property dup_unit dup_id_no "
    "dup_contract contract_has_payments unit_has_contracts unit_has_tickets tenant_has_contracts "
    "tenant_has_tickets property_has_contracts property_has_tickets void void_reason voided_no_edit "
    "amount_positive invalid_date bad_dates contract_no_required vat_rate_invalid contract_locked "
    "overlap invalid_number dup_ticket due_timing_invalid sort_by export_units export_tenant "
    "export_financial export_vat export_contracts export_payments export_tenants export_excel_all "
    "reports_pdf report_scoped_pdf data_tools no_data landed_name landlord_name start_date end_date "
    "cycle due_timing deposit vat_rate vat_type apply_vat tenant opening_balance tenant_statement "
    "contract_balances life_scope life_due life_paid life_remaining paid_full voided_status "
    "active_status overdue credit due_timing_ok password login_title sync_now sync_status "
    "cloud_signin cloud_email cloud_password cloud_url cloud_key cloud_remember cloud_keep "
    "cloud_last_sync cloud_ok cloud_fail year currency theme language font_size vat_rate_setting "
    "change_password old_password new_password must_change_msg sync_signin_needed phone_call whatsapp "
    "rent_collected overdue_installments due_within_7 needs_followup upcoming_group due_today "
    "opening_balance_included opening_balance_due tenant_account record_payment remind_whatsapp "
    "wa_reminder_title wa_reminder_hint open_whatsapp no_wa_number account_current_balance "
    "opening_balance_label payment_history timeline invoice_installment payment_receipt voided_label "
    "no_dues no_payments_period collect_oldest_first collect_opening_first opening_balance_stale remaining_after payment_saved no_collectable "
    "installment_label installment_of contract_remaining_total "
    "record_discount discount discounts discount_amount discount_date discount_reason reason discounts_total "
    "discount_saved discount_voided void_discount discount_void_confirm remaining_after_pay_discount "
    "remaining_after_discount no_discounts discount_positive discount_exceeds_remaining "
    "payment_discount_exceeds discount_stale void_reason_required "
    "expense_contract_label period back view_all stale_form "
    "inst_paid inst_partial inst_overdue inst_upcoming "
    "owners owner owner_statement owner_payouts commission_pct commission gross_collected "
    "deductions deduction net_payable record_payout payout_period payout_date payout_method "
    "reference pending_status paid_status mark_paid no_owner "
    "followup_log followup_note promise_date last_contact reminder_count mark_contacted "
    "followup_saved followup_none followup_promise filter_property all_properties search_followup "
    "aging_report aging_1_30 aging_31_60 aging_61_90 aging_90_plus as_of export_aging "
    "opening_balances import_choose_file import_too_large import_preview import_apply "
    "backup_restore restore_confirm restore_done restore_invalid restore_missing backups "
    "backup_create backup_created auto_backup_note no_backups restore auto_daily "
    "new_ticket no_tickets issue_type ticket_no expiring_alert "
    "excel_format file_cancel modify confirm_delete "
    "tickets import_data import_hint data_type file count browse preview aging_title"
).split()


def _expiry_days():
    try:
        value = int(core.setting_get("expiry_days", "30"))
    except (TypeError, ValueError):
        return 30
    return value if value in (30, 60, 90) else 30


def bootstrap(public=False):
    labels = {}
    for key in UI_LABEL_KEYS:
        value = core.t(key)
        if value != key:
            labels[key] = value
    years = [{"year": r["year"], "start": r["start_date"], "end": r["end_date"]}
             for r in core.fiscal_years_list()]
    boot = {
        "app": {"name": "Rento", "version": APP_VERSION},
        "lang": core.CURRENT_LANG,
        "currency": core.get_currency_symbol(),
        "theme": core.CURRENT_THEME,
        "theme_palette": dict(core.TH),
        "themes": [{"value": k, "label": (v.get("name_ar") if core.CURRENT_LANG == "ar" else v.get("name_en")) or k}
                   for k, v in core.THEMES.items()],
        "today": core.today_s(),
        "labels": labels,
        "forms": {},
    }
    if public:
        # Pre-login boot: only what the login screen needs. No property /
        # unit / tenant / contract names (forms), tax or fiscal settings.
        return boot
    boot.update({
        "vat_rate": core.pct_text(core.VAT_RATE_PCT),
        "expiry_days": _expiry_days(),
        "years": years,
        "active_year": core.get_active_year(),
        "forms": forms(),
    })
    return boot


# ---------------------------------------------------------------- dashboard

def dashboard(year=None):
    core.expire_contracts()
    years = core.fiscal_years_list()
    valid = [r["year"] for r in years]
    if year == "ALL":
        year = None
    elif year not in valid:
        year = core.get_active_year()
    totals = core.financial_totals(year)
    overview = core.collection_overview(year)
    overdue = overview["overdue_total"]
    try:
        expiry_days = _expiry_days()
    except Exception:
        expiry_days = 30
    expiring = core.expiring_contracts(expiry_days)
    units = core.q("SELECT status, COUNT(*) AS count FROM units GROUP BY status ORDER BY count DESC, status")
    unit_total = sum(r["count"] for r in units)
    return {
        "year": year,
        "years": valid,
        "metrics": {
            "cash_in": float(totals["cash_in"]),
            "cash_out": float(totals["cash_out"]),
            "overdue": float(overdue),
            "net": float(totals["cash_in"] - totals["cash_out"]),
            "rev_net": float(totals["rev_net"]),
            "exp_net": float(totals["exp_net"]),
            "vat_payable": float(totals["vat_payable"]),
            "discounts": float(totals["discounts"]),
        },
        "expiring": jsonable([{
            "id": r["id"], "contract_no": r["contract_no"], "party": r["party"],
            "unit": " - ".join(x for x in (r["prop"], r["unit_no"]) if x) or "—",
            "end_date": r["end_date"], "days_left": r["days_left"], "rent": float(r["gross"]),
        } for r in expiring]),
        "expiry_days": expiry_days,
        "followup_props": [{"id": r["id"], "name": r["name"]} for r in core.q(
            "SELECT id, name FROM properties ORDER BY name")],
        "collection": jsonable([{
            **row,
            "unit": row["unit"] or "—",
        } for row in overview["rows"]]),
        "collection_totals": {
            "overdue": float(overview["overdue_total"]),
            "overdue_sum": float(overview["overdue_sum"]),
            "upcoming": float(overview["upcoming_total"]),
            "overdue_count": overview["overdue_count"],
            "upcoming_count": overview["upcoming_count"],
            "opening_total": float(overview["opening_total"]),
            "has_opening": overview["has_opening"],
            "horizon": overview["horizon"],
        },
        "occupancy": [{"status": r["status"], "label": core.t_status(r["status"]),
                       "count": r["count"], "pct": (r["count"] / unit_total) if unit_total else 0}
                      for r in units],
        "counts": {
            "properties": core.q1("SELECT COUNT(*) AS n FROM properties")["n"],
            "units": unit_total,
            "tenants": core.q1("SELECT COUNT(*) AS n FROM tenants")["n"],
            "contracts": core.q1("SELECT COUNT(*) AS n FROM contracts")["n"],
            "payments": core.q1("SELECT COUNT(*) AS n FROM payments WHERE COALESCE(voided,0)=0")["n"],
        },
    }


def collection_payments(year=None):
    if year == "ALL":
        year = None
    return jsonable(core.collection_payments(year))


def tenant_account(tid, year=None):
    if year == "ALL":
        year = None
    try:
        return jsonable(core.tenant_account(tid, year))
    except ValueError as exc:
        raise ApiError(str(exc), 404)


# ---------------------------------------------------------------- properties & units

def properties():
    props = core.q("SELECT * FROM properties ORDER BY name")
    by_prop = {}
    for u in core.q("SELECT * FROM units ORDER BY property_id, CAST(unit_no AS INTEGER), unit_no"):
        by_prop.setdefault(u["property_id"], []).append(u)
    active = {}
    for c in core.q("""SELECT c.id, c.unit_id, c.contract_no, c.status,
                              COALESCE(t.name, c.landlord_name, '—') AS party
                       FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                       WHERE c.status IN ('نشط','مجدد') AND c.contract_type != 'مصروف'
                       ORDER BY c.start_date"""):
        if c["unit_id"] is not None:
            active[c["unit_id"]] = c
    balances = core.contract_balances(with_carried=True)
    owner_names = {o["id"]: o["name"] for o in core.q("SELECT id, name FROM owners")}
    out = []
    for p in props:
        units = []
        rented = vacant = maint = reserved = 0
        for u in by_prop.get(p["id"], []):
            c = active.get(u["id"])
            if c:
                rented += 1
                b = balances.get(c["id"]) or {}
                units.append({"id": u["id"], "unit_no": u["unit_no"], "status": "مؤجرة",
                              "status_label": core.t_status("مؤجرة"), "contract_id": c["id"],
                              "contract_no": c["contract_no"], "party": c["party"],
                              "remaining": float(b.get("remaining", core.D0)),
                              "overdue": float(b.get("overdue", core.D0))})
            else:
                if u["status"] == "تحت الصيانة": maint += 1
                elif u["status"] == "محجوزة": reserved += 1
                else: vacant += 1
                units.append({"id": u["id"], "unit_no": u["unit_no"], "status": u["status"],
                              "status_label": core.t_status(u["status"]), "contract_id": None})
        out.append({
            "id": p["id"], "name": p["name"], "type": p["type"], "type_label": core.t_option(p["type"]),
            "owner_id": p["owner_id"] if "owner_id" in p.keys() else None,
            "owner": owner_names.get(p["owner_id"]) if "owner_id" in p.keys() else None,
            "address": p["address"], "city": p["city"], "region": p["region"], "notes": p["notes"],
            "units": jsonable(units),
            "stats": {"rented": rented, "vacant": vacant, "maintenance": maint, "reserved": reserved,
                      "total": len(units)},
        })
    return out


def save_property(d, user_id, pid=None):
    name = (d.get("name") or "").strip()
    if not name:
        raise ApiError(core.t("name") + "?")
    owner_id = d.get("owner_id") or None
    if owner_id is not None and not core.q1("SELECT 1 FROM owners WHERE id=?", (owner_id,)):
        owner_id = None
    vals = (name, d.get("type") or "", d.get("address") or "", d.get("city") or "",
            d.get("region") or "", d.get("notes") or "", owner_id)
    if pid is None:
        core.ex("INSERT INTO properties(name,type,address,city,region,notes,owner_id,created_at) VALUES(?,?,?,?,?,?,?,?)",
                vals + (core.now(),))
        core.audit(user_id, "إضافة عقار", name)
    else:
        core.ex("UPDATE properties SET name=?,type=?,address=?,city=?,region=?,notes=?,owner_id=? WHERE id=?",
                vals + (pid,))
        core.audit(user_id, "تعديل عقار", name)
    return True


def delete_property(pid, user_id):
    if core.q1("SELECT 1 FROM contracts c JOIN units u ON c.unit_id = u.id WHERE u.property_id = ?", (pid,)):
        raise ApiError(core.t("property_has_contracts"))
    if core.q1("SELECT 1 FROM tickets t JOIN units u ON t.unit_id = u.id WHERE u.property_id = ?", (pid,)):
        raise ApiError(core.t("property_has_tickets"))
    pr = core.q1("SELECT name FROM properties WHERE id=?", (pid,))
    con = core.get_db_connection()
    try:
        con.execute("DELETE FROM units WHERE property_id=?", (pid,))
        con.execute("DELETE FROM properties WHERE id=?", (pid,))
        core.audit(user_id, "حذف عقار", f"{pr['name'] if pr else ''} (#{pid})", con=con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return True


def units():
    return jsonable([{
        "id": r["id"], "property_id": r["property_id"], "property": r["prop"],
        "unit_no": r["unit_no"], "floor": r["floor"],
        "area": r["area"], "bedrooms": r["bedrooms"], "bathrooms": r["bathrooms"],
        "rent": r["rent"], "status": r["status"], "status_label": core.t_status(r["status"]),
        "notes": r["notes"],
    } for r in core.q("""SELECT u.*, p.name AS prop FROM units u
                         LEFT JOIN properties p ON u.property_id=p.id
                         ORDER BY p.name, CAST(u.unit_no AS INTEGER), u.unit_no""")])


def save_unit(d, user_id, uid=None):
    unit_no = (d.get("unit_no") or "").strip()
    if unit_no and core.q1("SELECT id FROM units WHERE property_id=? AND TRIM(unit_no)=? AND id != ?",
                           (d.get("property_id"), unit_no, uid or 0)):
        raise ApiError(core.t("dup_unit"))
    vals = (int(d["property_id"]), unit_no, d.get("floor") or "", float(d.get("area") or 0),
            int(d.get("bedrooms") or 0), int(d.get("bathrooms") or 0), core.pm(d.get("rent")),
            d.get("status") or "شاغرة", d.get("notes") or "")
    if uid is None:
        core.ex("INSERT INTO units(property_id,unit_no,floor,area,bedrooms,bathrooms,rent,status,notes) "
                "VALUES(?,?,?,?,?,?,?,?,?)", vals)
        core.audit(user_id, "إضافة وحدة", unit_no)
    else:
        core.ex("UPDATE units SET property_id=?,unit_no=?,floor=?,area=?,bedrooms=?,bathrooms=?,rent=?,"
                "status=?,notes=? WHERE id=?", vals + (uid,))
        core.audit(user_id, "تعديل وحدة", unit_no)
    return True


def delete_unit(uid, user_id):
    if core.q1("SELECT 1 FROM contracts WHERE unit_id=?", (uid,)):
        raise ApiError(core.t("unit_has_contracts"))
    if core.q1("SELECT 1 FROM tickets WHERE unit_id=?", (uid,)):
        raise ApiError(core.t("unit_has_tickets"))
    un = core.q1("SELECT unit_no FROM units WHERE id=?", (uid,))
    con = core.get_db_connection()
    try:
        con.execute("DELETE FROM units WHERE id=?", (uid,))
        core.audit(user_id, "حذف وحدة", f"{un['unit_no'] if un else ''} (#{uid})", con=con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return True


# ---------------------------------------------------------------- tenants

def tenants():
    return jsonable([{
        "id": r["id"], "name": r["name"], "type": r["tenant_type"] or "فرد",
        "representative": r["representative"], "rep_phone": r["rep_phone"],
        "rep_id_no": r["rep_id_no"], "id_no": r["id_no"], "phone": r["phone"],
        "email": r["email"], "work": r["work"], "address": r["address"],
        "opening_balance": r["opening_balance"], "notes": r["notes"],
        "contracts": r["n"],
    } for r in core.q("""SELECT t.*, (SELECT COUNT(*) FROM contracts WHERE tenant_id=t.id) AS n
                         FROM tenants t ORDER BY t.name""")])


def save_tenant(d, user_id, tid=None):
    name = (d.get("name") or "").strip()
    if not name:
        raise ApiError(core.t("name") + "?")
    id_no = (d.get("id_no") or "").strip() or None
    vals = (name, id_no, d.get("phone") or "", d.get("email") or "", d.get("address") or "",
            d.get("work") or "", core.pm(d.get("opening_balance")), d.get("notes") or "",
            d.get("tenant_type") or "فرد", d.get("representative") or "",
            d.get("rep_phone") or "", d.get("rep_id_no") or "")
    try:
        if tid is None:
            core.ex("INSERT INTO tenants(name,id_no,phone,email,address,work,opening_balance,notes,"
                    "tenant_type,representative,rep_phone,rep_id_no,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", vals + (core.now(),))
            core.audit(user_id, "إضافة مستأجر", name)
        else:
            core.ex("UPDATE tenants SET name=?,id_no=?,phone=?,email=?,address=?,work=?,opening_balance=?,"
                    "notes=?,tenant_type=?,representative=?,rep_phone=?,rep_id_no=? WHERE id=?",
                    vals + (tid,))
            core.audit(user_id, "تعديل مستأجر", name)
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise ApiError(core.t("dup_id_no"))
        raise
    return True


def delete_tenant(tid, user_id):
    if core.q1("SELECT id FROM contracts WHERE tenant_id=?", (tid,)):
        raise ApiError(core.t("tenant_has_contracts"))
    if core.q1("SELECT id FROM tickets WHERE tenant_id=?", (tid,)):
        raise ApiError(core.t("tenant_has_tickets"))
    con = core.get_db_connection()
    try:
        con.execute("DELETE FROM tenants WHERE id=?", (tid,))
        core.audit(user_id, "حذف مستأجر", str(tid), con=con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return True


def set_opening_balance(tid, amount, user_id):
    r = core.q1("SELECT name FROM tenants WHERE id=?", (tid,))
    core.ex("UPDATE tenants SET opening_balance=? WHERE id=?", (core.pm(amount), tid))
    core.audit(user_id, "تعديل رصيد سابق", r["name"] if r else str(tid))
    return True


# ---------------------------------------------------------------- contracts

CONTRACT_SELECT = """
    SELECT c.*, COALESCE(t.name, c.landlord_name, '—') AS party,
           COALESCE(t.tenant_type, 'فرد') AS tenant_type, t.representative,
           u.unit_no, p.name AS prop
    FROM contracts c
    LEFT JOIN tenants t ON c.tenant_id=t.id
    LEFT JOIN units u ON c.unit_id=u.id
    LEFT JOIN properties p ON u.property_id=p.id
"""


def contracts():
    out = []
    for r in core.q(CONTRACT_SELECT + " ORDER BY c.id DESC"):
        net, vat, total = core.contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])
        out.append({
            "id": r["id"], "contract_no": r["contract_no"], "type": r["contract_type"],
            "type_label": core.t_type(r["contract_type"]), "party": r["party"],
            "unit": r["unit_no"], "property": r["prop"], "start_date": r["start_date"],
            "end_date": r["end_date"], "rent": r["rent"], "net": float(net), "vat": float(vat),
            "total": float(total), "status": r["status"], "status_label": core.t_status(r["status"]),
            "cycle": r["cycle"], "apply_vat": r["apply_vat"], "vat_inclusive": r["vat_inclusive"],
            "vat_rate": r["vat_rate"], "tenant_id": r["tenant_id"], "unit_id": r["unit_id"],
        })
    return jsonable(out)


def contract_detail(cid):
    r = core.q1(CONTRACT_SELECT + " WHERE c.id=?", (cid,))
    if not r:
        raise ApiError(core.t("no_data"), 404)
    net, vat, total = core.contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])
    pays = core.q("""SELECT p.*, COALESCE(p.voided,0) AS voided FROM payments p
                     WHERE p.contract_id=? ORDER BY p.pay_date DESC, p.id DESC""", (cid,))
    sched = core.q("SELECT * FROM installments WHERE contract_id=? ORDER BY seq", (cid,))
    discs = core.q("""SELECT d.*, COALESCE(d.voided,0) AS voided FROM discounts d
                      WHERE d.contract_id=? ORDER BY d.discount_date DESC, d.id DESC""", (cid,))
    paid = sum((core.D(p["amount"]) for p in pays if not p["voided"]), core.D0)
    disc_total = sum((core.D(d["amount"]) for d in discs if not d["voided"]), core.D0)
    bal = core.contract_balances(with_carried=True).get(cid) or {}
    remaining = bal.get("remaining", max(core.D0, total - paid - disc_total))
    return jsonable({
        "contract": {"id": r["id"], "contract_no": r["contract_no"], "contract_type": r["contract_type"],
                     "type_label": core.t_type(r["contract_type"]), "unit_id": r["unit_id"],
                     "tenant_id": r["tenant_id"], "landlord_name": r["landlord_name"],
                     "start_date": r["start_date"], "end_date": r["end_date"], "rent": r["rent"],
                     "cycle": r["cycle"], "due_timing": r["due_timing"], "deposit": r["deposit"],
                     "status": r["status"], "status_label": core.t_status(r["status"]),
                     "notes": r["notes"], "apply_vat": r["apply_vat"],
                     "vat_inclusive": r["vat_inclusive"], "vat_rate": r["vat_rate"],
                     "party": r["party"], "unit_no": r["unit_no"], "prop": r["prop"]},
        "amounts": {"net": float(net), "vat": float(vat), "total": float(total),
                    "paid": float(paid), "discount": float(disc_total),
                    "remaining": float(remaining)},
        "payments": [{"id": p["id"], "amount": p["amount"], "pay_date": p["pay_date"],
                      "due_date": p["due_date"], "method": p["method"], "receipt_no": p["receipt_no"],
                      "voided": bool(p["voided"]), "void_reason": p["void_reason"]} for p in pays],
        "discounts": [{"id": d["id"], "amount": d["amount"], "discount_date": d["discount_date"],
                       "reason": d["reason"] or "", "notes": d["notes"] or "",
                       "voided": bool(d["voided"]), "void_reason": d["void_reason"]} for d in discs],
        "schedule": [{"seq": s["seq"], "due_date": s["due_date"], "amount": s["amount"]} for s in sched],
    })


def save_contract(d, user_id, cid=None):
    payload = {k: d.get(k) for k in (
        "contract_no", "contract_type", "unit_id", "tenant_id", "landlord_name", "start_date",
        "end_date", "rent", "apply_vat", "vat_inclusive", "vat_rate", "cycle", "due_timing",
        "deposit", "status", "notes")}
    for key in ("landlord_name", "notes"):
        payload[key] = payload.get(key) or ""
    if payload.get("tenant_id") in (None, "", "0"):
        payload["tenant_id"] = None
    try:
        return core.save_contract_record(payload, user_id, cid)
    except ValueError as exc:
        raise ApiError(str(exc))


def delete_contract(cid, user_id):
    r = core.q1("SELECT * FROM contracts WHERE id=?", (cid,))
    if not r:
        raise ApiError(core.t("no_data"), 404)
    if core.q1("SELECT 1 FROM payments WHERE contract_id=?", (cid,)) or \
            core.q1("SELECT 1 FROM discounts WHERE contract_id=?", (cid,)):
        raise ApiError(core.t("contract_has_payments"))
    con = core.get_db_connection()
    try:
        con.execute("DELETE FROM discounts WHERE contract_id=?", (cid,))
        con.execute("DELETE FROM installments WHERE contract_id=?", (cid,))
        con.execute("DELETE FROM year_openings WHERE contract_id=?", (cid,))
        con.execute("DELETE FROM contracts WHERE id=?", (cid,))
        core.audit(user_id, "حذف عقد", f"{r['contract_no']} | {core.fmt_money(core.D(r['rent']))}", con=con)
        core.refresh_unit_status(r["unit_id"], con=con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return True


def renew_contract(cid, user_id):
    r = core.q1("SELECT * FROM contracts WHERE id=?", (cid,))
    if not r:
        raise ApiError(core.t("no_data"), 404)
    if r["status"] == "ملغي":
        raise ApiError(core.t("cannot_renew_cancelled"))
    plan = core.renewal_plan(r)
    if not plan:
        raise ApiError(core.t("renew_need_end"))
    payload = {k: r[k] for k in (
        "contract_type", "unit_id", "tenant_id", "landlord_name", "rent", "apply_vat",
        "vat_inclusive", "vat_rate", "cycle", "due_timing", "deposit", "notes")}
    payload.update(plan)
    payload["status"] = "نشط"
    try:
        return core.save_contract_record(payload, user_id, None, renewed_from=r["uid"])
    except ValueError as exc:
        raise ApiError(str(exc))


# ---------------------------------------------------------------- payments

def payments(limit=500):
    return jsonable([{
        "id": r["id"], "contract_id": r["contract_id"], "contract_no": r["contract_no"],
        "type": r["contract_type"], "party": r["party"], "amount": r["amount"],
        "pay_date": r["pay_date"], "due_date": r["due_date"], "method": r["method"],
        "receipt_no": r["receipt_no"], "notes": r["notes"], "voided": bool(r["voided"]),
        "void_reason": r["void_reason"],
    } for r in core.q(f"""SELECT p.*, c.contract_no, c.contract_type,
                                 COALESCE(t.name, c.landlord_name, '—') AS party
                          FROM payments p LEFT JOIN contracts c ON p.contract_id=c.id
                          LEFT JOIN tenants t ON c.tenant_id=t.id
                          ORDER BY p.pay_date DESC, p.id DESC LIMIT {int(limit)}""")])


def save_payment(d, user_id, pid=None):
    payload = {k: d.get(k) for k in (
        "contract_id", "amount", "pay_date", "due_date", "method", "receipt_no", "notes")}
    payload["notes"] = payload.get("notes") or ""
    payload["receipt_no"] = payload.get("receipt_no") or ""
    payload["due_date"] = payload.get("due_date") or ""
    try:
        seq = d.get("installment_seq")
        expected = d.get("expected_remaining")
        if seq is not None and (not (type(seq) is int or seq == "opening")
                                or type(payload["contract_id"]) is not int
                                or type(expected) not in (int, float)):
            raise ValueError(core.t("invalid_number"))
        disc = d.get("discount")
        if disc in (None, ""):
            disc = None
        core.save_payment_record(payload, user_id, pid, installment_seq=seq, expected_remaining=expected,
                                 discount=disc, discount_reason=d.get("discount_reason") or "")
    except ValueError as exc:
        raise ApiError(str(exc))
    return True


def void_payment(pid, reason, user_id):
    reason = (reason or "").strip()
    if not reason:
        raise ApiError(core.t("void_reason"))
    r = core.q1("SELECT * FROM payments WHERE id=?", (pid,))
    if not r:
        raise ApiError(core.t("no_data"), 404)
    if r["voided"]:
        raise ApiError(core.t("voided_no_edit"))
    con = core.get_db_connection()
    try:
        con.execute("UPDATE payments SET voided=1, void_reason=?, voided_at=?, voided_by=? WHERE id=?",
                    (reason, core.now(), user_id, pid))
        core.audit(user_id, "إلغاء دفعة",
                   f"{r['receipt_no']} | {core.fmt_money(core.D(r['amount']))} | {reason}", con=con)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    return True


def save_discount(d, user_id):
    payload = {
        "contract_id": d.get("contract_id"), "amount": d.get("amount"),
        "discount_date": d.get("discount_date") or core.today_s(),
        "reason": d.get("reason") or "", "notes": d.get("notes") or "",
        "due_date": d.get("due_date") or "",
    }
    seq = d.get("installment_seq")
    expected = d.get("expected_remaining")
    if not (type(seq) is int or seq == "opening") or type(payload["contract_id"]) is not int \
            or type(expected) not in (int, float):
        raise ApiError(core.t("invalid_number"))
    try:
        did = core.save_discount_record(payload, user_id, installment_seq=seq, expected_remaining=expected)
    except ValueError as exc:
        raise ApiError(str(exc))
    return {"id": did}


def void_discount(did, reason, user_id):
    try:
        core.void_discount_record(did, reason, user_id)
    except ValueError as exc:
        raise ApiError(str(exc), 404 if str(exc) == core.t("no_data") else 400)
    return True


# ---------------------------------------------------------------- balances

def balances():
    life = core.lifetime_totals()
    carried = core.contract_balances(with_carried=True)
    out = []
    for r in core.q(CONTRACT_SELECT + " ORDER BY c.id DESC"):
        lt = life.get(r["uid"]) or (core.D0, core.D0, core.D0, core.D0)
        b = carried.get(r["id"]) or {}
        out.append({
            "id": r["id"], "contract_no": r["contract_no"], "type": r["contract_type"],
            "type_label": core.t_type(r["contract_type"]), "party": r["party"],
            "unit": r["unit_no"], "property": r["prop"], "status": r["status"],
            "status_label": core.t_status(r["status"]),
            "life_due": float(lt[0]), "life_paid": float(lt[1]),
            "life_remaining": float(lt[2]), "life_credit": float(lt[3]),
            "remaining": float(b.get("remaining", core.D0)),
            "discount": float(b.get("discount", core.D0)),
            "credit": float(b.get("credit", core.D0)),
            "overdue": float(b.get("overdue", core.D0)),
            "carried": float(b.get("carried", core.D0)),
        })
    return jsonable(out)


# ---------------------------------------------------------------- reports

def _subjects(kind):
    if kind == "tenant":
        opts = [(r["name"] or f"#{r['id']}", r["id"]) for r in core.q("SELECT id, name FROM tenants ORDER BY name")]
    elif kind == "property":
        opts = [(r["name"] or f"#{r['id']}", r["id"]) for r in core.q("SELECT id, name FROM properties ORDER BY name")]
    elif kind == "contract":
        opts = [(f"{r['contract_no']} · {r['party']}" if r["party"] else r["contract_no"], r["id"])
                for r in core.q("""SELECT c.id, c.contract_no, COALESCE(t.name, c.landlord_name, '') AS party
                                    FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                                    ORDER BY c.contract_no""")]
    else:
        return []
    return [{"value": v, "label": label} for label, v in opts]


# ---------------------------------------------------------------- owners & payouts

def _owner_out(r):
    return {"id": r["id"], "name": r["name"], "phone": r["phone"], "email": r["email"],
            "commission_pct": float(core.D(r["commission_pct"] or 0)),
            "notes": r["notes"], "properties": r["properties"],
            "pending_net": float(core.D(r["pending_net"] or 0))}


def owners():
    return jsonable([_owner_out(r) for r in core.owners_list()])


def save_owner(d, user_id, oid=None):
    try:
        return core.save_owner(d, user_id, oid)
    except ValueError as exc:
        raise ApiError(str(exc))


def delete_owner(oid, user_id):
    try:
        return core.delete_owner(oid, user_id)
    except ValueError as exc:
        raise ApiError(str(exc))


def _payout_out(r):
    try:
        lines = json.loads(r["deduction_lines"] or "[]")
    except ValueError:
        lines = []
    return {"id": r["id"], "owner_id": r["owner_id"],
            "owner_name": r["owner_name"] if "owner_name" in r.keys() else None,
            "period": r["period"], "gross": float(core.D(r["gross"])),
            "commission_pct": float(core.D(r["commission_pct"] or 0)),
            "commission": float(core.D(r["commission"])),
            "deductions": float(core.D(r["deductions"])), "deduction_lines": lines,
            "net": float(core.D(r["net"])), "pay_date": r["pay_date"],
            "method": r["method"], "method_label": core.t_option(r["method"]),
            "reference": r["reference"], "status": r["status"],
            "status_label": core.t_option(r["status"]), "notes": r["notes"]}


def owner_statement(owner_id, period):
    try:
        stmt = core.owner_statement(owner_id, period)
    except ValueError as exc:
        raise ApiError(str(exc))
    return jsonable({
        "owner": {"id": stmt["owner"]["id"], "name": stmt["owner"]["name"],
                  "phone": stmt["owner"]["phone"], "email": stmt["owner"]["email"],
                  "commission_pct": float(stmt["commission_pct"])},
        "period": stmt["period"], "from": stmt["from"], "to": stmt["to"],
        "gross": float(stmt["gross"]), "commission": float(stmt["commission"]),
        "net": float(stmt["net"]),
        "by_property": [{"property_id": b["property_id"], "property": b["property"],
                         "collected": float(b["collected"]), "payments": b["payments"]}
                        for b in stmt["by_property"]],
        "payments": [{"id": p["id"], "pay_date": p["pay_date"],
                      "amount": float(core.D(p["amount"])), "method": p["method"],
                      "method_label": core.t_option(p["method"]),
                      "receipt_no": p["receipt_no"], "contract_no": p["contract_no"],
                      "unit_no": p["unit_no"], "property": p["property"],
                      "party": p["party"]} for p in stmt["payments"]],
        "existing_payouts": [_payout_out(r) for r in stmt["existing_payouts"]],
    })


def record_payout(owner_id, d, user_id):
    try:
        pid = core.record_owner_payout(
            owner_id, d.get("period"), deductions=d.get("deductions"),
            method=d.get("method") or "تحويل بنكي", reference=d.get("reference") or "",
            status=d.get("status") or "قيد الصرف", pay_date=d.get("pay_date"),
            notes=d.get("notes") or "", commission_pct=d.get("commission_pct"),
            allow_duplicate=bool(d.get("allow_duplicate")), user_id=user_id)
    except ValueError as exc:
        raise ApiError(str(exc), 409 if str(exc) == core.t("dup_payout") else 400)
    return {"id": pid}


def owner_payouts(owner_id=None):
    return jsonable([_payout_out(r) for r in core.owner_payouts_list(owner_id)])


def set_payout_status(pid, status, user_id):
    try:
        return core.set_payout_status(pid, status, user_id)
    except ValueError as exc:
        raise ApiError(str(exc))


def delete_payout(pid, user_id):
    return core.delete_owner_payout(pid, user_id)


def reports(kind="summary", scope_id=None, year=None, from_s=None, to_s=None):
    if kind not in ("summary", "tenant", "property", "contract", "aging"):
        kind = "summary"
    valid = [r["year"] for r in core.fiscal_years_list()]
    if year == "ALL":
        year = None
    elif year not in valid:
        year = core.get_active_year()
    custom = bool(from_s or to_s)
    subjects = _subjects(kind)
    if kind != "summary" and scope_id not in [s["value"] for s in subjects]:
        scope_id = subjects[0]["value"] if subjects else None
    totals = core.financial_totals(None if custom else year, from_s or None, to_s or None)
    data = {
        "kind": kind, "year": year, "years": valid, "scope_id": scope_id,
        "subjects": subjects, "from": from_s or "", "to": to_s or "",
        "period": core.report_period_text(None if custom else year, from_s, to_s),
        "totals": {"rev_net": float(totals["rev_net"]), "exp_net": float(totals["exp_net"]),
                   "vat_payable": float(totals["vat_payable"]),
                   "discounts": float(totals["discounts"])},
    }
    if kind == "aging":
        data["aging"] = jsonable(core.aging_report(year))
    if kind not in ("summary", "aging") and scope_id is not None:
        rep = core.scoped_report(kind, scope_id, year, from_s or None, to_s or None)
        data["report"] = jsonable({
            "total": rep["total"], "paid": rep["paid"], "discount": rep["discount"],
            "remaining": rep["remaining"],
            "credit": rep["credit"], "overdue": rep["overdue"], "carried": rep["carried"],
            "standing": rep["standing"], "has_period": rep["has_period"],
            "count": len(rep["lines"]),
            "lines": [{k: line[k] for k in ("contract_no", "party", "unit", "status",
                                            "total", "paid", "discount", "remaining", "credit", "overdue")
                       if k in line} for line in rep["lines"]],
            "pays": [{k: p[k] for k in ("contract_no", "pay_date", "amount", "method",
                                        "receipt_no", "voided")
                     if k in p.keys()} for p in rep["pays"]],
            "discounts": [{k: p[k] for k in ("contract_no", "discount_date", "amount", "reason",
                                             "notes", "party")
                           if k in p.keys()} for p in rep["discounts"]],
        })
    return data


# ---------------------------------------------------------------- follow-up, aging, tickets

def save_followup(contract_id, data, user_id):
    try:
        return jsonable(core.save_followup(contract_id, data.get("note") or "",
                                           data.get("promise_date") or "",
                                           bool(data.get("contacted")), user_id))
    except ValueError as exc:
        raise ApiError(str(exc))


def aging(year=None):
    if year == "ALL":
        year = None
    return jsonable(core.aging_report(year))


def tickets():
    rows = core.q("""SELECT tk.id, tk.ticket_no, tk.unit_id, tk.tenant_id, tk.issue_type,
                            tk.description, tk.priority, tk.status, tk.assigned_to,
                            tk.est_cost, tk.act_cost, tk.created_at, tk.resolved_at,
                            COALESCE(u.unit_no, '') AS unit_no,
                            COALESCE(p.name, '') AS prop,
                            COALESCE(t.name, '') AS tenant_name
                     FROM tickets tk
                     LEFT JOIN units u ON tk.unit_id = u.id
                     LEFT JOIN properties p ON u.property_id = p.id
                     LEFT JOIN tenants t ON tk.tenant_id = t.id
                     ORDER BY tk.id DESC""")
    return jsonable([{**dict(r), "unit": " - ".join(x for x in (r["prop"], r["unit_no"]) if x) or "—"}
                     for r in rows])


def save_ticket(d, user_id, tid=None):
    if d.get("unit_id") in (None, ""):
        raise ApiError(core.t("need_unit"))
    if not str(d.get("description") or "").strip():
        raise ApiError(core.t("import_missing_value") % core.t('description'))
    try:
        est = core.pm(d.get("est_cost") or 0)
        act = core.pm(d.get("act_cost") or 0)
    except Exception:
        raise ApiError(core.t("invalid_number"))
    payload = {
        "ticket_no": str(d.get("ticket_no") or "").strip(),
        "unit_id": d.get("unit_id"), "tenant_id": d.get("tenant_id"),
        "issue_type": d.get("issue_type") or "أخرى",
        "description": str(d.get("description") or "").strip(),
        "priority": d.get("priority") or "متوسط", "status": d.get("status") or "مفتوحة",
        "assigned_to": str(d.get("assigned_to") or "").strip(),
        "est_cost": est, "act_cost": act,
    }
    try:
        core.save_ticket_record(payload, user_id, tid)
    except ValueError as exc:
        raise ApiError(str(exc))
    return True


def delete_ticket(tid, user_id):
    core.ex("DELETE FROM tickets WHERE id=?", (tid,))
    core.audit(user_id, "حذف تذكرة", f"#{tid}")
    return True


# ---------------------------------------------------------------- import / backup

def _decode_import_file(filename, content_b64):
    name = str(filename or "").lower()
    ext = os.path.splitext(name)[1]
    if ext not in (".csv", ".xlsx", ".xlsm", ".txt"):
        raise ApiError(core.t("import_bad_file") % ext)
    try:
        raw = base64.b64decode(content_b64 or "", validate=True)
    except Exception:
        raise ApiError(core.t("import_bad_file") % "base64")
    if len(raw) > 8 * 1024 * 1024:
        raise ApiError(core.t("import_too_large"))
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        data = core.read_table_file(path)
    except Exception as exc:
        raise ApiError(core.t("import_bad_file") % exc)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    data = [row for row in data if any(str(cell or "").strip() for cell in row)]
    if len(data) < 2:
        raise ApiError(core.t("import_nothing"))
    headers = [str(cell or "").strip() for cell in data[0]]
    while headers and not headers[-1]:
        headers.pop()
    if not headers:
        raise ApiError(core.t("import_nothing"))
    rows = [list(row[:len(headers)]) for row in data[1:]]
    return headers, rows


def import_preview(table, filename, content_b64):
    if table not in core.IMPORT_TABLES:
        raise ApiError(core.t("import_unknown_table"))
    headers, rows = _decode_import_file(filename, content_b64)
    try:
        return jsonable(core.import_preview(table, headers, rows))
    except ValueError as exc:
        raise ApiError(str(exc))


def import_apply(table, filename, content_b64, user_id):
    if table not in core.IMPORT_TABLES:
        raise ApiError(core.t("import_unknown_table"))
    headers, rows = _decode_import_file(filename, content_b64)
    try:
        data = core.import_dataset(table, headers, rows, user_id)
    except ValueError as exc:
        raise ApiError(str(exc))
    return jsonable({"table": table, **{k: data[k] for k in ("imported", "skipped", "failed", "errors")}})


def backups():
    return jsonable({"backups": core.list_backups(), "auto_note": core.t("auto_backup_note")})


def create_backup(user_id):
    from datetime import datetime as _dt
    folder = core.backups_dir()
    os.makedirs(folder, exist_ok=True)
    stamp = _dt.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"rpms_backup_{stamp}.db")
    n = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"rpms_backup_{stamp}_{n}.db")
        n += 1
    core.backup_db(path)
    core.audit(user_id, "إنشاء نسخة احتياطية", os.path.basename(path))
    for f in sorted(core.glob.glob(os.path.join(folder, "rpms_backup_*.db")))[:-20]:
        try:
            os.remove(f)
        except OSError:
            pass
    return backups()


def restore_backup(name, user_id):
    try:
        result = core.restore_backup(name, user_id)
    except ValueError as exc:
        raise ApiError(str(exc))
    return jsonable(result)


# ---------------------------------------------------------------- misc

def fiscal_years():
    return jsonable([{"year": r["year"], "start": r["start_date"], "end": r["end_date"]}
                     for r in core.fiscal_years_list()])


def set_active_year(year):
    core.set_active_year(year)
    return core.get_active_year()


def set_preferences(lang=None, theme=None, vat_rate=None, expiry_days=None, public=False):
    if lang in ("ar", "en"):
        core.setting_set("lang", lang)
    if theme in core.THEMES:
        core.setting_set("theme", theme)
    if vat_rate not in (None, ""):
        v = core.D(core.pm(vat_rate))
        if v < 0 or v > 100:
            raise ApiError(core.t("vat_rate_invalid"))
        core.setting_set("vat_rate", core.pct_text(v))
    if expiry_days is not None:
        if int(expiry_days) not in (30, 60, 90):
            raise ApiError(core.t("error"))
        core.setting_set("expiry_days", str(int(expiry_days)))
    core.apply_runtime_settings(
        core.setting_get("lang", core.CURRENT_LANG),
        core.setting_get("currency", core.CURRENT_CURRENCY),
        core.setting_get("font_size", core.CURRENT_FONT_SIZE),
        core.setting_get("theme", core.CURRENT_THEME),
        core.D(core.setting_get("vat_rate", core.pct_text(core.VAT_RATE_PCT))))
    return bootstrap(public=public)


def cloud_status():
    return {
        "email": core.setting_get("sync_email"),
        "key": core.setting_get("sync_key") or getattr(core, "SYNC_DEFAULT_KEY", ""),
        "url_set": bool(core.setting_get("sync_url")),
        "has_password": bool(core.cloud_saved_password()),
        "connected": bool(core.setting_get("sync_email")) and bool(
            core.refresh_token_get() or core.cloud_saved_password()),
        "last_sync": core.setting_get("sync_last_sync"),
        "auto_url": core.setting_get("sync_url", core.SYNC_DEFAULT_URL) if hasattr(core, "SYNC_DEFAULT_URL") else "",
    }


def cloud_connect(url, key, email, password, remember=True, keep=True):
    url = (url or "").strip() or core.setting_get("sync_url", getattr(core, "SYNC_DEFAULT_URL", ""))
    key = (key or "").strip() or core.setting_get("sync_key") or getattr(core, "SYNC_DEFAULT_KEY", "")
    email = (email or "").strip() or core.setting_get("sync_email")
    password = password or core.cloud_saved_password()
    try:
        return jsonable(core.cloud_connect(url, key, email, password,
                                           remember=remember, keep=keep))
    except core.CloudError as exc:
        raise ApiError(core.cloud_error_text(exc))


def cloud_sync():
    try:
        return jsonable(core.cloud_sync_now())
    except core.CloudError as exc:
        raise ApiError(core.cloud_error_text(exc))


def export_dir(root):
    path = os.path.join(root, "exports")
    os.makedirs(path, exist_ok=True)
    return path

