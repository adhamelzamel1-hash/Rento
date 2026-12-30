#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sqlite3, hashlib, os, sys, subprocess, shutil, re, glob, secrets, calendar, json, uuid, threading, queue, base64, ctypes, bisect, time
import logging, logging.handlers
import csv, io, zipfile, unicodedata, posixpath
import xml.etree.ElementTree as ET
import urllib.request, urllib.error, urllib.parse
import ssl
import webbrowser
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

sqlite3.register_adapter(Decimal, float)

# --- دعم تشكيل الحروف العربية (للـ PDF والرسوم البيانية) ---
try:
    import arabic_reshaper
    try:
        from bidi import get_display            # python-bidi الإصدارات الجديدة (0.5+)
    except ImportError:
        from bidi.algorithm import get_display  # الإصدارات القديمة
    HAS_BIDI = True
except ImportError:
    HAS_BIDI = False

_AR_RE = re.compile(r'[\u0600-\u06FF]')

_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")

def shape_ar(text):
    text = _EMOJI_RE.sub("", "" if text is None else str(text)).strip()
    if HAS_BIDI and _AR_RE.search(text):
        return get_display(arabic_reshaper.reshape(text))
    return text

# --- حل مشكلة المسار عند تحويل البرنامج لـ EXE ---
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB = os.path.join(BASE_DIR, "rpms.db")

LOG_DIR = os.path.join(BASE_DIR, "logs")
log = logging.getLogger("rento")
log.setLevel(logging.INFO)
log.propagate = False
try:
    os.makedirs(LOG_DIR, exist_ok=True)
    _log_handler = logging.handlers.RotatingFileHandler(
        os.path.join(LOG_DIR, "rento.log"), maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    _log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(_log_handler)
except Exception:
    log.addHandler(logging.NullHandler())

def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


# ============================================================
#  الإعدادات والترجمة
# ============================================================
CURRENT_LANG = "ar"
CURRENT_CURRENCY = "SAR"
CURRENT_FONT_SIZE = "Medium"
CURRENT_THEME = "midnight"

_RENTO_LIGHT = {
    "name_ar": "رينتو (فاتح)", "name_en": "Rento (Light)",
    "base": "#0F1E3D", "panel": "#FFFFFF", "bg": "#F4F6F9", "card": "#FFFFFF",
    "card_border": "#E2E8F0", "card_hover": "#F8FAFC",
    "input": "#FFFFFF", "input_border": "#CBD5E1", "border": "#E2E8F0",
    "btn2": "#FFFFFF", "btn2_hover": "#F1F5F9",
    "text": "#0F172A", "text2": "#1E293B", "muted": "#64748B",
    "accent": "#0F1E3D", "accent_hover": "#1B2F5B", "accent_soft": "#1B2F5B",
    "accent_glow": "#E8EEF7",
    "cyan": "#0F1E3D", "cyan_hover": "#1B2F5B",
    "navy": "#0F1E3D", "navy_soft": "#1B2F5B", "gold": "#C9A227", "gold_soft": "#E6C766",
    "sidebar_bg": "#0F1E3D", "sidebar_fg": "#CBD5E1", "sidebar_group": "#94A3B8",
    "sidebar_hover": "#16294F", "sidebar_hover_fg": "#FFFFFF",
    "sidebar_active": "#1B2F5B", "sidebar_active_fg": "#FFFFFF",
    "sidebar_bar": "#C9A227", "logo_fg": "#FFFFFF",
    "topbar_bg": "#FFFFFF", "topbar_border": "#E2E8F0",
    "success": "#15803D", "warning": "#B45309", "danger": "#B91C1C",
    "table_head_bg": "#EEF2F7", "table_head_fg": "#0F1E3D",
    "table_zebra": "#F8FAFC", "table_sel_bg": "#E8EEF7", "table_sel_fg": "#0F1E3D",
    "table_hover": "#F1F5F9",
    "pill_success_bg": "#DCFCE7", "pill_success_fg": "#15803D",
    "pill_danger_bg": "#FEE2E2", "pill_danger_fg": "#B91C1C",
    "pill_warn_bg": "#FEF3C7", "pill_warn_fg": "#B45309",
    "pill_muted_bg": "#E2E8F0", "pill_muted_fg": "#64748B",
    "is_dark": False,
}
_RENTO_DARK = {
    "name_ar": "رينتو (داكن)", "name_en": "Rento (Dark)",
    "base": "#0A1730", "panel": "#111C30", "bg": "#0B1220", "card": "#111C30",
    "card_border": "#1E2A44", "card_hover": "#16233D",
    "input": "#16233D", "input_border": "#24365A", "border": "#1E2A44",
    "btn2": "#1A2942", "btn2_hover": "#24365A",
    "text": "#E6EDF7", "text2": "#CBD5E1", "muted": "#94A3B8",
    "accent": "#1B2F5B", "accent_hover": "#24407A", "accent_soft": "#E6C766",
    "accent_glow": "#1B2F5B",
    "cyan": "#1B2F5B", "cyan_hover": "#24407A",
    "navy": "#0F1E3D", "navy_soft": "#1B2F5B", "gold": "#C9A227", "gold_soft": "#E6C766",
    "sidebar_bg": "#0A1730", "sidebar_fg": "#CBD5E1", "sidebar_group": "#7C8BA3",
    "sidebar_hover": "#12264A", "sidebar_hover_fg": "#FFFFFF",
    "sidebar_active": "#1B2F5B", "sidebar_active_fg": "#FFFFFF",
    "sidebar_bar": "#C9A227", "logo_fg": "#FFFFFF",
    "topbar_bg": "#111C30", "topbar_border": "#1E2A44",
    "success": "#4ADE80", "warning": "#FBBF24", "danger": "#F87171",
    "table_head_bg": "#17243D", "table_head_fg": "#E6EDF7",
    "table_zebra": "#0E182A", "table_sel_bg": "#1E3560", "table_sel_fg": "#FFFFFF",
    "table_hover": "#16233D",
    "pill_success_bg": "#123524", "pill_success_fg": "#4ADE80",
    "pill_danger_bg": "#3A1717", "pill_danger_fg": "#F87171",
    "pill_warn_bg": "#3A2A10", "pill_warn_fg": "#FBBF24",
    "pill_muted_bg": "#1E2A44", "pill_muted_fg": "#94A3B8",
    "is_dark": True,
}
THEMES = {
    "midnight": dict(_RENTO_LIGHT),
    "dark": dict(_RENTO_DARK),
}
NAVY = "#0F1E3D"
NAVY_SOFT = "#1B2F5B"
GOLD = "#C9A227"
GOLD_SOFT = "#E6C766"
TH = THEMES[CURRENT_THEME]

def theme_label(key=None):
    th = THEMES.get(key or CURRENT_THEME, THEMES["midnight"])
    return th["name_ar"] if CURRENT_LANG == "ar" else th["name_en"]

def theme_from_label(label):
    legacy = {"منتصف الليل": "midnight", "Midnight": "midnight",
              "زمردي داكن": "dark", "Emerald": "dark",
              "بنفسجي داكن": "dark", "Purple": "dark",
              "فاتح": "midnight", "Light": "midnight", "light": "midnight",
              "studio": "dark", "emerald": "dark", "purple": "dark",
              "فاتح حديث (نهاري)": "midnight", "Light Clean": "midnight"}
    if label in legacy: return legacy[label]
    for key, th in THEMES.items():
        if label in (th["name_ar"], th["name_en"], key):
            return key
    return CURRENT_THEME

def theme_is_light():
    bg = TH.get("bg", "#000000").lstrip("#")
    r, g, b = int(bg[0:2], 16), int(bg[2:4], 16), int(bg[4:6], 16)
    return (0.299 * r + 0.587 * g + 0.114 * b) > 128

def blend_color(color, base, ratio):
    """Mix `color` over `base` at `ratio` (0..1); returns a hex string."""
    a = color.lstrip("#"); b = base.lstrip("#")
    ar, ag, ab = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
    br, bg_, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
    return "#%02X%02X%02X" % (round(br + (ar - br) * ratio),
                              round(bg_ + (ag - bg_) * ratio),
                              round(bb + (ab - bb) * ratio))

# ============================================================
#  أدوات الحسابات المالية (Decimal لتفادي أخطاء التقريب)
# ============================================================
VAT_RATE_PCT = Decimal("15")
D0 = Decimal("0.00")
CENT = Decimal("0.01")

def apply_runtime_settings(lang, currency, font_size, theme, vat_rate):
    global CURRENT_LANG, CURRENT_CURRENCY, CURRENT_FONT_SIZE, CURRENT_THEME, TH, VAT_RATE_PCT
    CURRENT_LANG = lang
    CURRENT_CURRENCY = currency
    CURRENT_FONT_SIZE = font_size
    CURRENT_THEME = theme
    TH = THEMES.get(theme, THEMES["midnight"])
    VAT_RATE_PCT = vat_rate

def D(x):
    if x is None or x == "": return D0
    return Decimal(str(x)).quantize(CENT, ROUND_HALF_UP)

def pct_text(v):
    return format(D(v).normalize(), "f")

def pm(s):
    txt = str(s if s not in (None, "") else "0").strip().replace(",", "")
    try:
        return float(D(txt))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{t('invalid_number')} {txt}")

def contract_amounts(rent, apply_vat, vat_inclusive, vat_rate=None):
    rent = D(rent)
    if apply_vat == "نعم":
        rate = D(15 if vat_rate in (None, "") else vat_rate) / Decimal("100")
        if vat_inclusive == "شامل":
            net = D(rent / (1 + rate)); return net, rent - net, rent
        vat = D(rent * rate); return rent, vat, rent + vat
    return rent, D0, rent

def contract_financials_locked(cid, rent, start_date, end_date, apply_vat, vat_inclusive, contract_type, vat_rate):
    if not q1("SELECT 1 FROM payments WHERE contract_id=? AND COALESCE(voided,0)=0", (cid,)) and \
            not q1("SELECT 1 FROM discounts WHERE contract_id=? AND COALESCE(voided,0)=0", (cid,)): return False
    o = q1("SELECT contract_type FROM contracts WHERE id=?", (cid,))
    if not o: return False
    # Modifying rent amount, dates, and VAT is fully permitted. Only contract_type (revenue vs expense) remains locked if active payments exist.
    return o["contract_type"] != (contract_type or "")

CYCLE_MONTHS = {"شهري": 1, "ربعسنوي": 3, "كل3شهور": 3, "كل3أشهر": 3, "كل٣شهور": 3,
                "كل4أشهر": 4, "كل4اشهر": 4, "كل4شهور": 4, "كل٤أشهر": 4, "نصفسنوي": 6, "سنوي": 12,
                "monthly": 1, "quarterly": 3, "every3months": 3, "every4months": 4, "threetimesayear": 4,
                "semiannual": 6, "halfyearly": 6, "annual": 12, "yearly": 12}

def cycle_months(cycle):
    s = str(cycle or "").strip().lower().replace("ى", "ي").replace("ـ", "")
    s = re.sub(r"[\s\-_/]+", "", s)
    return CYCLE_MONTHS.get(s, 12)

def add_months(d, n):
    y = d.year + (d.month - 1 + n) // 12
    m = (d.month - 1 + n) % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y%m%d")

def parse_date(x):
    if not x: return None
    s = str(x).strip()
    if not s: return None
    try: return date.fromisoformat(s[:10])
    except (ValueError, TypeError): pass
    for fmt in DATE_FORMATS:
        try: return datetime.strptime(s[:10], fmt).date()
        except ValueError: pass
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:\s|$)", s)
    if m:
        try: return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError: pass
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        try: return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError: pass
    return None

def norm_date(x):
    d = parse_date(x)
    return d.isoformat() if d else None

def build_schedule(start_s, end_s, cycle, gross, due_timing="بداية الفترة"):
    gross = D(gross)
    start = parse_date(start_s)
    if not start: return []
    end = parse_date(end_s)
    step = cycle_months(cycle)
    if not end:
        end = add_months(start, 12) - timedelta(days=1)
    dates = [start]
    if end and end > start:
        k = 1
        while True:
            nd = add_months(start, k * step)
            if nd >= end: break
            dates.append(nd); k += 1
    # A period cut short by the contract end earns only its share of a full period,
    # so a term that isn't a multiple of the cycle never bills a full amount for a short tail.
    weights = []
    for k, period_start in enumerate(dates):
        full_end = add_months(start, (k + 1) * step)
        period_days = (min(full_end, end + timedelta(days=1)) - period_start).days
        full_days = (full_end - period_start).days
        weights.append(Decimal(max(1, period_days)) / Decimal(max(1, full_days)))
    total_weight = sum(weights, Decimal(0))
    n = len(dates)
    amounts = [D(gross * w / total_weight) for w in weights]
    amounts[-1] = gross - sum(amounts[:-1], D0)
    if due_timing == "نهاية الفترة":
        ends = []
        for k in range(len(dates)):
            period_end = add_months(start, (k + 1) * step) - timedelta(days=1)
            if period_end > end: period_end = end
            ends.append(period_end)
        dates = ends
    return [(dates[i].isoformat(), amounts[i]) for i in range(n)]

CURRENCIES = {"SAR": "ريال سعودي (SAR)", "USD": "دولار أمريكي (USD)", "EUR": "يورو (EUR)", "AED": "درهم إماراتي (AED)", "EGP": "جنيه مصري (EGP)"}

TRANSLATIONS = {
    "ar": {
        "app_title": "RENTO", "dashboard": "لوحة التحكم", "properties": "العقارات",
        "units": "الوحدات", "tenants": "المستأجرين", "contracts": "العقود", "payments": "المدفوعات",
        "live_balances": "الرصيد المباشر", "tickets": "الصيانة", "reports": "التقارير",
        "users": "المستخدمين", "settings": "الإعدادات", "audit_logs": "سجل النشاط", "logout": "خروج",
        "fullscreen": "ملء الشاشة", "windowed": "وضع النافذة", "exit_app": "إغلاق التطبيق",
        "exit_app_confirm": "هل تريد إغلاق التطبيق الآن؟",
        "exit_sync_confirm": "هل تريد مزامنة البيانات الآن قبل إغلاق التطبيق؟",
        "exit_sync_failed": "تعذرت المزامنة.\n%s\n\nهل تريد إغلاق التطبيق على أي حال؟",
        "cloud_auto_sync": "مزامنة تلقائية كل",
        "minutes": "دقائق",
        "add": "إضافة", "edit": "تعديل", "delete": "حذف", "save": "حفظ", "cancel": "إلغاء", "search": "بحث في الجدول...",
        "total": "الإجمالي", "paid": "المدفوع", "remaining": "المتبقي", "due": "المستحق",
        "life_due": "إجمالي العقد", "life_paid": "إجمالي المدفوع", "life_remaining": "إجمالي المتبقي",
        "life_scope": "إجماليات العقد المحدد:",
        "status": "الحالة", "type": "النوع", "date": "التاريخ", "name": "الاسم", "phone": "الجوال",
        "email": "البريد", "property": "العقار", "unit": "الوحدة", "amount": "المبلغ",
        "contract": "رقم العقد", "party": "الطرف الآخر", "revenue": "إيراد", "expense": "مصروف",
        "all": "الكل", "font_size": "حجم الخط", "language": "اللغة", "currency": "العملة", "theme": "السمة",
        "apply": "تطبيق", "confirm": "تأكيد", "login": "دخول",
        "username": "اسم المستخدم", "password": "كلمة المرور", "reports_pdf": "تقارير PDF",
        "export_units": "كشف الوحدات", "export_tenant": "كشف حساب مستأجر", "export_financial": "التقرير المالي الشامل",
        "export_contracts": "كشف العقود", "export_payments": "كشف المدفوعات", "export_tenants": "كشف المستأجرين",
        "net_income": "صافي الدخل", "net_collected": "صافي المحصل", "count": "العدد",
        "id": "#", "address": "العنوان", "city": "المدينة", "region": "المنطقة", "notes": "ملاحظات",
        "details": "التفاصيل", "priority": "الأولوية", "role": "الدور", "enabled": "مفعل",
        "unit_no": "رقم الوحدة", "floor": "الطابق", "area": "المساحة (م²)", "bedrooms": "الغرف",
        "bathrooms": "الحمامات", "id_no": "رقم الهوية", "work": "جهة العمل", "start_date": "تاريخ البداية",
        "end_date": "تاريخ النهاية", "landlord_name": "اسم المالك", "cycle": "دورة السداد", "due_timing": "موعد استحقاق الدفعة",
        "deposit": "التأمين", "receipt_no": "رقم السند", "method": "طريقة الدفع", "ticket_no": "رقم التذكرة",
        "description": "الوصف", "assigned_to": "الفني/المقاول", "est_cost": "التكلفة التقديرية",
        "act_cost": "التكلفة الفعلية", "due_date": "الاستحقاق", "vat": "الضريبة",
        "apply_vat": "تطبيق ضريبة القيمة المضافة", "opening_balance": "رصيد سابق",
        "total_after_vat": "الإجمالي بعد الضريبة", "amount_before_vat": "المبلغ قبل الضريبة",
        "period": "الفترة",
        "tenant": "المستأجر", "subject": "الموضوع",
        "report_type": "نوع التقرير", "rep_summary": "ملخص عام", "rep_tenant": "تقرير مستأجر",
        "rep_property": "تقرير مبنى", "rep_contract": "تقرير عقد",
        "from_date": "من تاريخ", "to_date": "إلى تاريخ", "all_periods": "كل الفترات",
        "period_hint": "اترك التاريخين فارغين لاستخدام السنة المالية",
        "clear_period": "مسح الفترة", "bad_period": "تاريخ غير صحيح. استخدم YYYY-MM-DD.",
        "period_reversed": "تاريخ البداية بعد تاريخ النهاية.",
        "report_scoped_pdf": "تقرير حسب الفلتر", "contracts_total": "إجمالي العقود بعد الضريبة",
        "empty_units": "لا توجد وحدات في هذا المبنى.", "empty_contracts": "لا توجد عقود.",
        "paid_full": "مسدد بالكامل", "add_unit": "إضافة وحدة", "unit_details": "تفاصيل الوحدة", "new_property": "مبنى جديد",
        "tenant_type": "نوع المستأجر", "individual": "فرد", "company": "شركة",
        "representative": "اسم الممثل", "rep_phone": "جوال الممثل", "rep_id_no": "هوية الممثل",
        "tenant_representative": "ممثل المستأجر",

        "message_tenants": "رسالة للمستأجرين",
        "message_text": "نص الرسالة",
        "message_default": "عزيزي المستأجر، نرجو التواصل معنا بشأن تجديد عقد إيجار الوحدة في %s نظراً لقرب انتهاء مدة العقد. شكراً لتعاونكم.",
        "message_required": "اكتب نص الرسالة أولاً.",
        "send": "إرسال",
        "next": "التالي",
        "finish": "إنهاء",
        "no_tenant_phones": "لا توجد أرقام هاتف لمستأجري هذا المبنى.",
        "recipients_count": "المستلمون: %d",
        "tpl_renewal": "تجديد عقد",
        "tpl_due_rent": "إيجار متأخر",
        "tpl_installment": "تذكير بقسط",
        "tpl_thanks": "شكر على السداد",
        "tpl_demand": "مطالبة عامة",
        "tmpl_due_rent": "عزيزي المستأجر، نود التذكير بأن إيجار الوحدة في %s مستحق السداد. نرجو التكرم بالسداد في أقرب وقت. شكراً لتعاونكم.",
        "tmpl_installment": "عزيزي المستأجر، نذكركم بموعد سداد القسط القادم للوحدة في %s. نرجو التكرم بالسداد قبل حلول الموعد. شكراً لتعاونكم.",
        "tmpl_thanks": "شكراً لكم على سداد إيجار الوحدة في %s. تم استلام المبلغ بنجاح. نقدّر تعاونكم.",
        "tmpl_demand": "عزيزي المستأجر، نرجو التواصل معنا بخصوص الرصيد المستحق على الوحدة في %s. شكراً لتعاونكم.",
        "add_recipient": "إضافة مستأجر",
        "remove_recipient": "حذف المستلم",
        "pick_tenant": "اختر مستأجراً",
        "no_recipients": "أضف مستلماً واحداً على الأقل.",
        "no_more_tenants": "لا يوجد مستأجرون آخرون لديهم أرقام هواتف.",
        "wa_opened_for": "تم فتح واتساب لـ",
        "wa_all_done": "تم فتح واتساب لكل المستلمين.",
        "whatsapp_missing": "تعذر فتح واتساب. تأكد من وجود المتصفح أو تطبيق واتساب.",

        "tenant_statement_title": "كشف حساب مستأجر - تفصيلي (Ledger)",
        "report_datetime": "تاريخ ووقت التقرير",
        "debits_section": "📄 المستحقات (العقود والحركات المدينة)",
        "credits_section": "💰 الدفعات المسددة (الحركات الدائنة)",
        "total_due": "إجمالي المستحقات",
        "total_paid": "إجمالي المدفوعات",
        "final_balance": "الرصيد النهائي (المتبقي)",
        "no_contracts": "لا توجد عقود مسجلة.",
        "no_payments": "لا توجد مدفوعات مسجلة.",
        "sort_by": "ترتيب حسب",
        "sort_entry_order": "الأحدث إدخالاً",
        "sort_pay_desc": "تاريخ الدفع (الأحدث)",
        "sort_pay_asc": "تاريخ الدفع (الأقدم)",

        "need_property": "أضف عقاراً واحداً على الأقل أولاً.",
        "need_unit": "أضف وحدة واحدة على الأقل أولاً.",
        "need_contract": "أضف عقداً واحداً على الأقل أولاً.",
        "tenant_has_contracts": "لا يمكن حذف مستأجر لديه عقود مسجلة.",
        "tenant_has_tickets": "لا يمكن حذف مستأجر لديه تذاكر صيانة.",
        "property_has_contracts": "لا يمكن حذف عقار توجد عقود على وحداته.",
        "property_has_tickets": "لا يمكن حذف عقار توجد تذاكر صيانة على وحداته.",
        "unit_has_contracts": "لا يمكن حذف وحدة عليها عقود.",
        "unit_has_tickets": "لا يمكن حذف وحدة عليها تذاكر صيانة.",
        "contract_has_payments": "لا يمكن حذف عقد عليه دفعات. غيّر حالته إلى «ملغي» بدلاً من الحذف.",

        "fields_required": "اسم المستخدم وكلمة المرور مطلوبان.",
        "username_required": "اسم المستخدم مطلوب.",
        "password_hint": "(اتركها فارغة لعدم التغيير)",
        "cannot_delete_self": "لا يمكنك حذف المستخدم الحالي.",

        "opt_عمارة سكنية": "عمارة سكنية", "opt_مجمع سكني": "مجمع سكني", "opt_فيلا": "فيلا", "opt_مبنى تجاري": "مبنى تجاري",
        "opt_شاغرة": "شاغرة", "opt_مؤجرة": "مؤجرة", "opt_تحت الصيانة": "تحت الصيانة", "opt_محجوزة": "محجوزة",
        "opt_نشط": "نشط", "opt_مجدد": "مجدد", "opt_منتهي": "منتهي", "opt_إنهاء مبكر": "إنهاء مبكر", "opt_ملغي": "ملغي",
        "opt_نقدي": "نقدي", "opt_تحويل بنكي": "تحويل بنكي", "opt_شيك": "شيك", "opt_شبكة": "شبكة",
        "opt_كهرباء": "كهرباء", "opt_سباكة": "سباكة", "opt_تكييف": "تكييف", "opt_نجارة": "نجارة", "opt_أخرى": "أخرى",
        "opt_عاجل": "عاجل", "opt_متوسط": "متوسط", "opt_عادي": "عادي",
        "opt_مفتوحة": "مفتوحة", "opt_قيد التنفيذ": "قيد التنفيذ", "opt_مغلقة": "مغلقة", "opt_ملغية": "ملغية",
        "opt_غير شامل": "غير شامل", "opt_شامل": "شامل", "opt_إيراد": "إيراد", "opt_مصروف": "مصروف", "opt_لا يوجد": "لا يوجد",
        "opt_فرد": "فرد", "opt_شركة": "شركة",
        "opt_نعم": "نعم", "opt_لا": "لا",
        "opt_شهري": "شهري", "opt_ربع سنوي": "ربع سنوي", "opt_كل 3 شهور": "كل 3 شهور", "opt_كل 4 أشهر": "كل 4 أشهر", "opt_نصف سنوي": "نصف سنوي", "opt_سنوي": "سنوي",
        "opt_بداية الفترة": "بداية الفترة", "opt_نهاية الفترة": "نهاية الفترة",
        "role_admin": "مدير النظام", "role_manager": "مدير العقار", "role_accountant": "محاسب", "role_leasing": "موظف تأجير", "role_maintenance": "مشرف صيانة",
        "invalid_login": "بيانات الدخول غير صحيحة", "confirm_logout": "هل تريد تسجيل الخروج؟",
        "confirm_delete": "هل أنت متأكد من الحذف؟", "settings_saved": "تم حفظ الإعدادات وتطبيقها.",
        "error": "خطأ", "success": "تم بنجاح", "no_data": "لا توجد بيانات", "backup": "نسخ احتياطي الآن",
        "backup_success": "تم حفظ النسخة الاحتياطية بنجاح!", "chart_occupancy": "حالة الوحدات (إشغال)",
        "chart_financial": "الإيرادات والمصروفات", "action": "الإجراء", "user": "المستخدم", "timestamp": "الوقت والتاريخ",

        "cloud_sync": "المزامنة السحابية",
        "cloud_setup_hint": "قبل أول استخدام: افتح مشروعك في Supabase ثم SQL Editor، والصق محتوى ملف supabase_setup.sql واضغط Run (مرة واحدة فقط).",
        "cloud_open_sql": "فتح ملف إعداد السيرفر",
        "cloud_url": "رابط المشروع (Project URL)",
        "cloud_key": "المفتاح العام (Publishable key)",
        "cloud_email": "بريد السحابة",
        "cloud_password": "كلمة مرور السحابة",
        "cloud_signin": "تسجيل الدخول والمزامنة",
        "cloud_sync_now": "مزامنة الآن",
        "cloud_signout": "قطع الاتصال",
        "cloud_status": "الحالة",
        "cloud_not_connected": "غير متصل",
        "cloud_connected": "متصل",
        "cloud_last_sync": "آخر مزامنة",
        "cloud_never": "لم تحدث بعد",
        "cloud_syncing": "جاري الاتصال والمزامنة... انتظر قليلاً.",
        "cloud_sync_ok": "تمت المزامنة بنجاح.\nمرفوع إلى السيرفر: %s\nمستلم من السيرفر: %s\nمحذوف: %s\nمتخطى: %s",
        "cloud_conflicts": "تم استبدال تعديلات محلية لم تُرفع بعد بتعديلات أحدث من جهاز آخر: %s",
        "cloud_conflicts_saved": "تعارضات مزامنة حُفظت نسخة احتياطية منها محلياً (sync_conflicts): %s",
        "cloud_keep": "إبقائي مسجلاً للدخول",
        "cloud_remember": "تذكر كلمة المرور على هذا الجهاز",
        "cloud_password_note": "كلمة المرور تُحفظ مشفرة لهذا المستخدم في ويندوز فقط.",
        "cloud_bad_login": "بريد السحابة أو كلمة المرور غير صحيحة.",
        "old_password_wrong": "كلمة المرور الحالية غير صحيحة.",
        "cloud_session_expired": "انتهت جلسة السحابة. سجّل الدخول من جديد.",
        "cloud_need_signin": "سجّل الدخول إلى السحابة أولاً.",
        "cloud_missing_table": "جداول السيرفر غير موجودة. نفّذ ملف supabase_setup.sql في Supabase أولاً.",
        "cloud_network": "تعذر الاتصال بالسيرفر. تحقق من الإنترنت وحاول مرة أخرى.",
        "cloud_required": "أدخل رابط المشروع والمفتاح والبريد وكلمة المرور.",
        "cloud_signout_confirm": "هل تريد قطع الاتصال بالسحابة؟ بياناتك المحلية ستبقى كما هي.",
        "cloud_setup_missing": "ملف supabase_setup.sql غير موجود بجانب التطبيق.",
        "cloud_admin_only": "المزامنة السحابية متاحة لمدير النظام فقط."
    },
    "en": {
        "app_title": "RENTO", "dashboard": "Dashboard", "properties": "Properties",
        "units": "Units", "tenants": "Tenants", "contracts": "Contracts", "payments": "Payments",
        "live_balances": "Live Balances", "tickets": "Maintenance", "reports": "Reports",
        "users": "Users", "settings": "Settings", "audit_logs": "Audit Logs", "logout": "Logout",
        "fullscreen": "Full Screen", "windowed": "Windowed", "exit_app": "Exit App",
        "exit_app_confirm": "Do you want to close the app now?",
        "exit_sync_confirm": "Do you want to sync now before closing?",
        "exit_sync_failed": "Sync failed.\n%s\n\nClose the app anyway?",
        "cloud_auto_sync": "Auto sync every",
        "minutes": "minutes",
        "add": "Add", "edit": "Edit", "delete": "Delete", "save": "Save", "cancel": "Cancel", "search": "Search table...",
        "total": "Total", "paid": "Paid", "remaining": "Remaining", "due": "Due",
        "life_due": "Contract total", "life_paid": "Total paid", "life_remaining": "Total remaining",
        "life_scope": "Selected contract totals:",
        "status": "Status", "type": "Type", "date": "Date", "name": "Name", "phone": "Phone",
        "email": "Email", "property": "Property", "unit": "Unit", "amount": "Amount",
        "contract": "Contract", "party": "Party", "revenue": "Revenue", "expense": "Expense",
        "all": "All", "font_size": "Font Size", "language": "Language", "currency": "Currency", "theme": "Theme",
        "apply": "Apply", "confirm": "Confirm", "login": "Login",
        "username": "Username", "password": "Password", "reports_pdf": "PDF Reports",
        "export_units": "Units Report", "export_tenant": "Tenant Statement", "export_financial": "Financial Summary",
        "export_contracts": "Contracts Report", "export_payments": "Payments Report", "export_tenants": "Tenants Report",
        "net_income": "Net Income", "net_collected": "Net Collected", "count": "Count",
        "id": "#", "address": "Address", "city": "City", "region": "Region", "notes": "Notes",
        "details": "Details", "priority": "Priority", "role": "Role", "enabled": "Enabled",
        "unit_no": "Unit No.", "floor": "Floor", "area": "Area (m²)", "bedrooms": "Bedrooms",
        "bathrooms": "Bathrooms", "id_no": "ID No.", "work": "Workplace", "start_date": "Start Date",
        "end_date": "End Date", "landlord_name": "Landlord Name", "cycle": "Payment Cycle", "due_timing": "Payment Due",
        "deposit": "Deposit", "receipt_no": "Receipt No.", "method": "Payment Method", "ticket_no": "Ticket No.",
        "description": "Description", "assigned_to": "Technician", "est_cost": "Est. Cost",
        "act_cost": "Actual Cost", "due_date": "Due Date", "vat": "VAT",
        "apply_vat": "Apply VAT", "opening_balance": "Opening Balance",
        "total_after_vat": "Total incl. VAT", "amount_before_vat": "Amount before VAT",
        "period": "Period",
        "tenant": "Tenant", "subject": "Subject",
        "report_type": "Report type", "rep_summary": "General summary", "rep_tenant": "Tenant report",
        "rep_property": "Property report", "rep_contract": "Contract report",
        "from_date": "From date", "to_date": "To date", "all_periods": "All periods",
        "period_hint": "Leave both dates empty to use the fiscal year",
        "clear_period": "Clear period", "bad_period": "Invalid date. Use YYYY-MM-DD.",
        "period_reversed": "Start date is after end date.",
        "report_scoped_pdf": "Filtered report", "contracts_total": "Contracts total incl. VAT",
        "empty_units": "No units in this building.", "empty_contracts": "No contracts.",
        "paid_full": "Fully paid", "add_unit": "Add unit", "unit_details": "Unit details", "new_property": "New building",
        "tenant_type": "Tenant type", "individual": "Individual", "company": "Company",
        "representative": "Representative", "rep_phone": "Rep. phone", "rep_id_no": "Rep. ID no.",
        "tenant_representative": "Tenant representative",

        "message_tenants": "Message tenants",
        "message_text": "Message text",
        "message_default": "Dear tenant, please contact us about renewing your unit lease in %s, as the contract term is ending soon. Thank you.",
        "message_required": "Enter the message text first.",
        "send": "Send",
        "next": "Next",
        "finish": "Finish",
        "no_tenant_phones": "No tenant phone numbers in this building.",
        "recipients_count": "Recipients: %d",
        "tpl_renewal": "Contract renewal",
        "tpl_due_rent": "Rent due",
        "tpl_installment": "Installment reminder",
        "tpl_thanks": "Payment thanks",
        "tpl_demand": "General demand",
        "tmpl_due_rent": "Dear tenant, this is a reminder that the rent for your unit in %s is due. Please arrange the payment at your earliest convenience. Thank you for your cooperation.",
        "tmpl_installment": "Dear tenant, this is a reminder that your next installment for the unit in %s is due soon. Please settle it before the due date. Thank you for your cooperation.",
        "tmpl_thanks": "Thank you for paying the rent for your unit in %s. The amount has been received. We appreciate your cooperation.",
        "tmpl_demand": "Dear tenant, please contact us regarding the outstanding balance on your unit in %s. Thank you for your cooperation.",
        "add_recipient": "Add tenant",
        "remove_recipient": "Remove recipient",
        "pick_tenant": "Choose a tenant",
        "no_recipients": "Add at least one recipient.",
        "no_more_tenants": "No other tenants with a phone number.",
        "wa_opened_for": "WhatsApp opened for",
        "wa_all_done": "WhatsApp opened for all recipients.",
        "whatsapp_missing": "Could not open WhatsApp. Check that a browser or the WhatsApp app is available.",

        "tenant_statement_title": "Tenant Statement - Detailed (Ledger)",
        "report_datetime": "Report Date & Time",
        "debits_section": "📄 Debits (Contracts & Charges)",
        "credits_section": "💰 Credits (Payments)",
        "total_due": "Total Debits",
        "total_paid": "Total Credits",
        "final_balance": "Final Balance (Remaining)",
        "no_contracts": "No contracts found.",
        "no_payments": "No payments found.",
        "sort_by": "Sort by",
        "sort_entry_order": "Newest entry",
        "sort_pay_desc": "Payment date (newest)",
        "sort_pay_asc": "Payment date (oldest)",

        "need_property": "Please add at least one property first.",
        "need_unit": "Please add at least one unit first.",
        "need_contract": "Please add at least one contract first.",
        "tenant_has_contracts": "Cannot delete a tenant who has contracts.",
        "tenant_has_tickets": "Cannot delete a tenant who has maintenance tickets.",
        "property_has_contracts": "Cannot delete a property whose units have contracts.",
        "property_has_tickets": "Cannot delete a property whose units have maintenance tickets.",
        "unit_has_contracts": "Cannot delete a unit that has contracts.",
        "unit_has_tickets": "Cannot delete a unit that has maintenance tickets.",
        "contract_has_payments": "Cannot delete a contract that has payments. Set its status to Cancelled instead.",

        "fields_required": "Username and password are required.",
        "username_required": "Username is required.",
        "password_hint": "(leave empty to keep current)",
        "cannot_delete_self": "You cannot delete the current user.",

        "opt_عمارة سكنية": "Residential Building", "opt_مجمع سكني": "Compound", "opt_فيلا": "Villa", "opt_مبنى تجاري": "Commercial",
        "opt_شاغرة": "Vacant", "opt_مؤجرة": "Rented", "opt_تحت الصيانة": "Under Maintenance", "opt_محجوزة": "Reserved",
        "opt_نشط": "Active", "opt_مجدد": "Renewed", "opt_منتهي": "Expired", "opt_إنهاء مبكر": "Terminated", "opt_ملغي": "Cancelled",
        "opt_نقدي": "Cash", "opt_تحويل بنكي": "Bank Transfer", "opt_شيك": "Cheque", "opt_شبكة": "Network",
        "opt_كهرباء": "Electricity", "opt_سباكة": "Plumbing", "opt_تكييف": "AC", "opt_نجارة": "Carpentry", "opt_أخرى": "Other",
        "opt_عاجل": "High", "opt_متوسط": "Medium", "opt_عادي": "Low",
        "opt_مفتوحة": "Open", "opt_قيد التنفيذ": "In Progress", "opt_مغلقة": "Closed", "opt_ملغية": "Cancelled",
        "opt_غير شامل": "Exclusive", "opt_شامل": "Inclusive", "opt_إيراد": "Revenue", "opt_مصروف": "Expense", "opt_لا يوجد": "None",
        "opt_فرد": "Individual", "opt_شركة": "Company",
        "opt_نعم": "Yes", "opt_لا": "No",
        "opt_شهري": "Monthly", "opt_ربع سنوي": "Quarterly", "opt_كل 3 شهور": "Every 3 months", "opt_كل 4 أشهر": "Every 4 months", "opt_نصف سنوي": "Semi-annual", "opt_سنوي": "Annual",
        "opt_بداية الفترة": "Start of period", "opt_نهاية الفترة": "End of period",
        "role_admin": "Admin", "role_manager": "Property Manager", "role_accountant": "Accountant", "role_leasing": "Leasing Agent", "role_maintenance": "Maintenance Supervisor",
        "invalid_login": "Invalid credentials", "confirm_logout": "Do you want to logout?",
        "confirm_delete": "Are you sure you want to delete?", "settings_saved": "Settings saved and applied.",
        "error": "Error", "success": "Success", "no_data": "No data found", "backup": "Backup Now",
        "backup_success": "Backup saved successfully!", "chart_occupancy": "Units Occupancy",
        "chart_financial": "Revenue vs Expenses", "action": "Action", "user": "User", "timestamp": "Timestamp",

        "cloud_sync": "Cloud Sync",
        "cloud_setup_hint": "First time only: open your Supabase project, go to SQL Editor, paste the contents of supabase_setup.sql and press Run.",
        "cloud_open_sql": "Open server setup file",
        "cloud_url": "Project URL",
        "cloud_key": "Publishable key",
        "cloud_email": "Cloud email",
        "cloud_password": "Cloud password",
        "cloud_signin": "Sign in & Sync",
        "cloud_sync_now": "Sync now",
        "cloud_signout": "Disconnect",
        "cloud_status": "Status",
        "cloud_not_connected": "Not connected",
        "cloud_connected": "Connected",
        "cloud_last_sync": "Last sync",
        "cloud_never": "Never",
        "cloud_syncing": "Connecting and syncing... please wait.",
        "cloud_sync_ok": "Synced successfully.\nUploaded: %s\nDownloaded: %s\nDeleted: %s\nSkipped: %s",
        "cloud_conflicts": "Unpushed local edits replaced by newer changes from another device: %s",
        "cloud_conflicts_saved": "Sync conflicts backed up locally (sync_conflicts): %s",
        "cloud_keep": "Keep me signed in",
        "cloud_remember": "Remember password on this PC",
        "cloud_password_note": "The password is stored encrypted for this Windows user only.",
        "cloud_bad_login": "Wrong cloud email or password.",
        "old_password_wrong": "Current password is incorrect.",
        "cloud_session_expired": "Cloud session expired. Please sign in again.",
        "cloud_need_signin": "Sign in to the cloud first.",
        "cloud_missing_table": "Server tables are missing. Run supabase_setup.sql in Supabase first.",
        "cloud_network": "Could not reach the server. Check your internet and try again.",
        "cloud_required": "Enter the project URL, key, email and password.",
        "cloud_signout_confirm": "Disconnect from the cloud? Your local data stays as it is.",
        "cloud_setup_missing": "supabase_setup.sql was not found next to the app.",
        "cloud_admin_only": "Cloud sync is available to the system admin only."
    }
}

TRANSLATIONS["ar"].update({
    "installments": "الأقساط والتأخيرات", "inst_paid": "مسدد", "inst_partial": "مسدد جزئياً",
    "inst_overdue": "متأخر", "inst_upcoming": "قادم", "seq": "رقم القسط", "days_late": "أيام التأخير",
    "overdue": "المتأخر", "aging": "أعمار الديون المتأخرة (يوم)", "upcoming_30": "مستحق خلال 30 يوم",
    "revenue_exvat": "إيراد العقود (بدون ضريبة)", "expense_exvat": "مصروف العقود (بدون ضريبة)",
    "net_income_exvat": "صافي الدخل (بدون ضريبة)", "vat_payable": "ضريبة القيمة المضافة المستحقة (صافي)",
    "net_collected": "صافي المحصل (نقدي)", "overdue_total": "إجمالي المتأخر (أقساط)",
    "chart_financial": "الإيرادات والمصروفات (بدون ضريبة)",
    "void": "إلغاء الدفعة", "void_reason": "اكتب سبب إلغاء الدفعة:", "voided_status": "ملغاة", "active_status": "فعّالة",
    "voided_no_edit": "لا يمكن تعديل دفعة ملغاة.", "amount_positive": "يجب أن يكون المبلغ أكبر من صفر.",
    "invalid_number": "قيمة رقمية غير صحيحة:", "bad_dates": "تاريخ النهاية يجب ألا يسبق تاريخ البداية.",
    "overlap": "يوجد عقد إيراد نشط آخر لنفس الوحدة في نفس الفترة", "dup_contract": "رقم العقد مستخدم من قبل.",
    "contract_no_required": "رقم العقد مطلوب.", "dup_username": "اسم المستخدم مستخدم من قبل.",
    "pw_short": "كلمة المرور يجب ألا تقل عن 8 أحرف.", "pw_mismatch": "كلمتا المرور غير متطابقتين.",
    "pw_weak": "اختر كلمة مرور مختلفة عن الافتراضية.", "change_password": "تغيير كلمة المرور",
    "new_password": "كلمة المرور الجديدة", "confirm_password": "تأكيد كلمة المرور",
    "must_change_msg": "لازم تغيّر كلمة المرور قبل المتابعة.", "invalid_date": "تاريخ غير صالح.",
    "open_ended": "بدون تاريخ نهاية", "dup_id_no": "رقم الهوية مستخدم من قبل.",
    "dup_ticket": "رقم التذكرة مستخدم من قبل.", "dup_unit": "رقم الوحدة مستخدم في نفس العقار.",
    "fiscal_years": "السنوات المالية", "year": "السنة", "all_years": "كل السنوات",
    "create_year": "إنشاء سنة", "carry_forward": "ترحيل الأرصدة", "set_active": "تفعيل السنة",
    "carry_confirm": "سيتم حساب الأرصدة المتبقية حتى اليوم السابق لبداية السنة واستبدال أي ترحيل سابق لها. متابعة؟",
    "carry_done": "تم ترحيل الأرصدة", "carried_contracts": "عقود مرحّلة", "carried_balances": "أرصدة مرحّلة",
    "carried_opening": "الرصيد المرحّل", "year_exists": "هذه السنة أو الفترة متداخلة مع سنة مالية موجودة.",
    "invalid_year": "أدخل سنة صحيحة (مثال: 2026).", "bad_year_dates": "تاريخ نهاية السنة يجب أن يكون بعد تاريخ البداية.",
    "active": "نشطة", "vat_rate": "نسبة الضريبة %", "vat_rate_invalid": "أدخل نسبة ضريبة بين 0 و100.",
    "vat_type": "نوع الضريبة (شامل / غير شامل)",
    "contract_locked": "لا يمكن تغيير نوع العقد (إيراد / مصروف) لعقد عليه دفعات مسجلة. ألغِ الدفعات أو أنشئ عقداً جديداً.",
    "due_timing_invalid": "موعد استحقاق الدفعة غير صحيح",
    "renew_contract": "تجديد العقد", "renew_need_end": "العقد الحالي بدون تاريخ نهاية. حدد تاريخ نهاية له أولاً ثم أعد المحاولة.",
    "cannot_renew_cancelled": "لا يمكن تجديد عقد ملغي.",
    "credit": "رصيد دائن",
    "vat_report": "تقرير ضريبة القيمة المضافة", "output_vat": "ضريبة المخرجات (مبيعات)",
    "input_vat": "ضريبة المدخلات (مشتريات)", "vat_net_due": "صافي الضريبة المستحقة",
    "net_amount": "الصافي (بدون ضريبة)",
    "amount_excl_vat": "المبلغ غير شامل الضريبة", "remaining_installments": "الأقساط المتبقية",
    "export_vat": "تقرير الضريبة PDF",
    "no_vat_contracts": "لا توجد عقود خاضعة للضريبة في هذه الفترة.", "vat_period": "فترة التقرير"
})
TRANSLATIONS["en"].update({
    "installments": "Installments & Aging", "inst_paid": "Paid", "inst_partial": "Partial",
    "inst_overdue": "Overdue", "inst_upcoming": "Upcoming", "seq": "Inst. #", "days_late": "Days Late",
    "overdue": "Overdue", "aging": "Overdue Aging (days)", "upcoming_30": "Due in 30 days",
    "revenue_exvat": "Contract Revenue (ex-VAT)", "expense_exvat": "Contract Expense (ex-VAT)",
    "net_income_exvat": "Net Income (ex-VAT)", "vat_payable": "Net VAT Payable",
    "net_collected": "Net Collected (Cash)", "overdue_total": "Total Overdue (Installments)",
    "chart_financial": "Revenue vs Expenses (ex-VAT)",
    "void": "Void Payment", "void_reason": "Enter the reason for voiding:", "voided_status": "Voided", "active_status": "Active",
    "voided_no_edit": "A voided payment cannot be edited.", "amount_positive": "Amount must be greater than zero.",
    "invalid_number": "Invalid number:", "bad_dates": "End date must not be before start date.",
    "overlap": "Another active revenue contract overlaps on this unit", "dup_contract": "Contract number already exists.",
    "contract_no_required": "Contract number is required.", "dup_username": "Username already exists.",
    "pw_short": "Password must be at least 8 characters.", "pw_mismatch": "Passwords do not match.",
    "pw_weak": "Choose a password different from the default.", "change_password": "Change Password",
    "new_password": "New password", "confirm_password": "Confirm password",
    "must_change_msg": "You must change your password before continuing.", "invalid_date": "Invalid date.",
    "open_ended": "No end date", "dup_id_no": "ID number already exists.",
    "dup_ticket": "Ticket number already exists.", "dup_unit": "Unit number already exists in this property.",
    "fiscal_years": "Fiscal Years", "year": "Year", "all_years": "All years",
    "create_year": "Create Year", "carry_forward": "Carry Forward", "set_active": "Set Active",
    "carry_confirm": "Outstanding balances up to the day before the year starts will be carried forward, replacing any previous carry for this year. Continue?",
    "carry_done": "Balances carried forward", "carried_contracts": "Carried contracts", "carried_balances": "Carried balances",
    "carried_opening": "Carried balance", "year_exists": "This year or period overlaps an existing fiscal year.",
    "invalid_year": "Enter a valid year (e.g., 2026).", "bad_year_dates": "The year end date must be after the start date.",
    "active": "Active", "vat_rate": "VAT Rate %", "vat_rate_invalid": "Enter a VAT rate between 0 and 100.",
    "vat_type": "VAT type (Inclusive / Exclusive)",
    "contract_locked": "Cannot change contract type (revenue / expense) for a contract that has payments. Void the payments or create a new contract.",
    "due_timing_invalid": "Invalid payment due option",
    "renew_contract": "Renew Contract", "renew_need_end": "The current contract has no end date. Set an end date first, then try again.",
    "cannot_renew_cancelled": "A cancelled contract cannot be renewed.",
    "credit": "Credit",
    "vat_report": "VAT Report", "output_vat": "Output VAT (Sales)",
    "input_vat": "Input VAT (Purchases)", "vat_net_due": "Net VAT Due",
    "net_amount": "Net (ex-VAT)",
    "amount_excl_vat": "Amount excluding VAT", "remaining_installments": "Remaining installments",
    "export_vat": "VAT Report PDF",
    "no_vat_contracts": "No VAT contracts in this period.", "vat_period": "Report period",
    "audit_تسجيل دخول": "Login", "audit_نسخ احتياطي يدوي": "Manual backup",
    "audit_إنشاء سنة مالية": "Create fiscal year", "audit_ترحيل أرصدة": "Carry balances",
    "audit_تفعيل سنة مالية": "Activate fiscal year", "audit_حذف سنة مالية": "Delete fiscal year",
    "audit_إضافة عقار": "Add property", "audit_تعديل عقار": "Edit property", "audit_حذف عقار": "Delete property",
    "audit_إضافة وحدة": "Add unit", "audit_تعديل وحدة": "Edit unit", "audit_حذف وحدة": "Delete unit",
    "audit_إضافة مستأجر": "Add tenant", "audit_تعديل مستأجر": "Edit tenant", "audit_حذف مستأجر": "Delete tenant",
    "audit_تعديل رصيد سابق": "Edit opening balance",
    "audit_إنشاء عقد": "Create contract", "audit_تعديل عقد": "Edit contract",
    "audit_تجديد عقد": "Renew contract", "audit_حذف عقد": "Delete contract",
    "audit_تسجيل دفعة": "Record payment", "audit_تعديل دفعة": "Edit payment", "audit_إلغاء دفعة": "Void payment",
    "audit_طلب صيانة": "Maintenance request", "audit_تعديل صيانة": "Edit maintenance", "audit_حذف تذكرة": "Delete ticket",
    "audit_إضافة مستخدم": "Add user", "audit_تغيير كلمة مرور": "Change password",
    "audit_تعديل مستخدم": "Edit user", "audit_حذف مستخدم": "Delete user"
})
TRANSLATIONS["ar"].update({
    "data_tools": "البيانات والاستيراد", "export_excel": "تصدير Excel", "export_excel_all": "تصدير Excel (كل البيانات)",
    "import_data": "استيراد CSV / Excel", "import_title": "استيراد بيانات من نظام آخر",
    "import_hint": "أول صف يجب أن يحتوي على أسماء الأعمدة. يدعم CSV و Excel (xlsx). صيغة التاريخ المفضلة YYYY-MM-DD.",
    "import_order_hint": "رتّب الاستيراد: العقارات، الوحدات، المستأجرون، العقود، المدفوعات، الصيانة.",
    "file_saved": "تم حفظ الملف:\n%s",
    "data_type": "نوع البيانات", "file": "الملف", "browse": "اختيار ملف", "preview": "معاينة",
    "import_start": "استيراد", "import_done": "تم الاستيراد",
    "import_result": "تم استيراد %s · تخطي %s · فشل %s",
    "import_missing": "أعمدة مطلوبة غير موجودة: %s", "import_headers": "الأعمدة المكتشفة: %s",
    "import_bad_file": "تعذر قراءة الملف:\n%s", "import_nothing": "الملف لا يحتوي على صفوف بيانات.",
    "import_errors": "أول الأخطاء:", "import_errors_more": "… و%s خطأ آخر.",
    "download_template": "تنزيل قالب", "template_saved": "تم حفظ القالب.",
    "choose_file": "اختر ملف CSV أو Excel أولاً.",
    "sheet_summary": "الملخص", "year_openings": "أرصدة بداية السنوات", "metric": "البند", "value": "القيمة",
    "row_n": "الصف %s: %s",
    "import_bad_value": "قيمة غير صالحة في العمود %s: %s", "import_bad_number": "رقم غير صالح: %s",
    "import_bad_date": "تاريخ غير صالح: %s", "import_missing_value": "قيمة مطلوبة مفقودة: %s",
    "import_ref_missing": "لم يتم العثور على %s: %s", "import_unknown_table": "نوع البيانات غير معروف.",
    "expiring_contracts": "عقود تنتهي قريباً", "expiring_none": "لا توجد عقود تنتهي خلال %s يوم.",
    "days_left": "المتبقي (يوم)", "renew_selected": "تجديد المحدد", "expiry_window": "المدة",
    "double_click_renew": "انقر نقراً مزدوجاً على عقد لتجديده.",
    "renew_many": "تجديد عدة عقود",
    "renew_many_confirm": "تجديد %s عقد بالمحدد؟ سيُنشأ لكل عقد مجدد بنفس الشروط.",
    "renew_many_none": "لا يوجد عقد صالح للتجديد في التحديد.",
    "renew_many_done": "تم تجديد %s عقد.",
    "renew_many_failed": "%s عقد لم يُجدَّد:\n%s",
    "pick_hint": "علّم ✓ على العقود اللي عايز تجددها ثم اضغط «تجديد عدة عقود»",
    "audit_تصدير Excel": "تصدير Excel", "audit_استيراد بيانات": "استيراد بيانات"
})
TRANSLATIONS["en"].update({
    "data_tools": "Data & Import", "export_excel": "Export Excel", "export_excel_all": "Export Excel (all data)",
    "import_data": "Import CSV / Excel", "import_title": "Import data from another system",
    "import_hint": "The first row must contain column names. CSV and Excel (.xlsx) are supported. Preferred date format: YYYY-MM-DD.",
    "import_order_hint": "Import order: properties, units, tenants, contracts, payments, maintenance.",
    "file_saved": "File saved:\n%s",
    "data_type": "Data type", "file": "File", "browse": "Browse", "preview": "Preview",
    "import_start": "Import", "import_done": "Import complete",
    "import_result": "Imported %s · skipped %s · failed %s",
    "import_missing": "Required columns not found: %s", "import_headers": "Detected columns: %s",
    "import_bad_file": "Could not read the file:\n%s", "import_nothing": "The file has no data rows.",
    "import_errors": "First errors:", "import_errors_more": "… and %s more errors.",
    "download_template": "Download template", "template_saved": "Template saved.",
    "choose_file": "Choose a CSV or Excel file first.",
    "sheet_summary": "Summary", "year_openings": "Year Openings", "metric": "Item", "value": "Value",
    "row_n": "Row %s: %s",
    "expiring_contracts": "Contracts expiring soon", "expiring_none": "No contracts expire within %s days.",
    "days_left": "Days left", "renew_selected": "Renew selected", "expiry_window": "Window",
    "double_click_renew": "Double-click a contract to renew it.",
    "renew_many": "Renew multiple",
    "renew_many_confirm": "Renew %s selected contracts? Each gets a new renewed contract with the same terms.",
    "renew_many_none": "No renewable contract in the selection.",
    "renew_many_done": "Renewed %s contracts.",
    "renew_many_failed": "%s contracts were not renewed:\n%s",
    "pick_hint": "Tick ✓ the contracts to renew, then click Renew multiple",
    "audit_تصدير Excel": "Export Excel", "audit_استيراد بيانات": "Import data"
})

TRANSLATIONS["ar"].update({
    "pdf_branding": "الختم والتوقيع",
    "pdf_branding_hint": "اختر صورة الختم وصورة التوقيع (PNG أو JPG) لتظهر في نهاية تقارير PDF. تُحفظ نسخة داخل مجلد التطبيق، فتقدر تنقل الصورة الأصلية بعد كده.",
    "choose_stamp": "اختيار صورة الختم", "choose_sign": "اختيار صورة التوقيع",
    "remove_image": "إزالة", "pdf_stamp_show": "إظهار الختم والتوقيع في تقارير PDF",
    "pdf_doc_mode": "المطبوع في التقرير",
    "pdf_doc_both": "الختم والتوقيع", "pdf_doc_stamp": "الختم فقط",
    "stamp_label": "الختم", "sign_label": "التوقيع", "no_image": "لا توجد صورة",
    "image_bad": "تعذر قراءة الصورة. اختر صورة PNG أو JPG واضحة.",
    "image_ready": "جاهزة — %s×%s بكسل",
    "stamp_saved": "تم حفظ صورة الختم.", "sign_saved": "تم حفظ صورة التوقيع.",
    "image_removed": "تمت إزالة الصورة."
})
TRANSLATIONS["en"].update({
    "pdf_branding": "Stamp & Signature",
    "pdf_branding_hint": "Pick a stamp image and a signature image (PNG or JPG) to print at the end of PDF reports. A copy is kept next to the app, so the original file can be moved afterwards.",
    "choose_stamp": "Choose stamp image", "choose_sign": "Choose signature image",
    "remove_image": "Remove", "pdf_stamp_show": "Show stamp & signature on PDF reports",
    "pdf_doc_mode": "Printed in the report",
    "pdf_doc_both": "Stamp and signature", "pdf_doc_stamp": "Stamp only",
    "stamp_label": "Stamp", "sign_label": "Signature", "no_image": "No image",
    "image_bad": "Could not read the image. Choose a clear PNG or JPG.",
    "image_ready": "Ready — %s×%s px",
    "stamp_saved": "Stamp image saved.", "sign_saved": "Signature image saved.",
    "image_removed": "Image removed.",
    "audit_تحديث الختم والتوقيع": "Update stamp and signature"
})

TRANSLATIONS["ar"].update({
    "rent_collected": "الإيجارات المحصّلة",
    "overdue_installments": "أقساط متأخرة",
    "due_within_7": "مستحقة خلال ٧ أيام",
    "needs_followup": "مطلوب متابعتها",
    "upcoming_group": "قادمة (خلال ٧ أيام)",
    "due_today": "مستحق اليوم",
    "opening_balance_included": "يشمل الرصيد الافتتاحي للمستأجرين",
    "opening_balance_due": "رصيد افتتاحي مستحق",
    "tenant_account": "حساب المستأجر",
    "record_payment": "تسجيل دفعة",
    "remind_whatsapp": "تذكير واتساب",
    "wa_reminder_title": "تذكير واتساب",
    "wa_reminder_hint": "راجع الرسالة وعدّلها قبل الإرسال. الإرسال النهائي يتم من واتساب.",
    "wa_reminder_msg": "عزيزي {party}،\nنود تذكيركم بأن قسط الإيجار للوحدة {unit} بموجب العقد {contract_no} بمبلغ {amount} مستحق السداد بتاريخ {due_date}.\nنرجو التكرم بالسداد في أقرب وقت. شكراً لتعاونكم.",
    "open_whatsapp": "فتح واتساب",
    "no_wa_number": "لا يوجد رقم واتساب صالح لهذا المستأجر.",
    "account_current_balance": "الرصيد الحالي",
    "opening_balance_label": "الرصيد الافتتاحي",
    "payment_history": "سجل الدفعات",
    "timeline": "السجل الزمني",
    "invoice_installment": "قسط",
    "payment_receipt": "دفعة",
    "voided_label": "ملغاة",
    "no_dues": "لا توجد مستحقات مفتوحة.",
    "installment_label": "القسط",
    "installment_of": "قسط %s من %s",
    "contract_remaining_total": "إجمالي متبقي العقد",
    "no_payments_period": "لا توجد دفعات في هذه الفترة.",
    "collect_oldest_first": "لا يمكن تحصيل هذا القسط مباشرة — سدّد أقدم قسط مفتوح في العقد أولاً.",
    "collect_opening_first": "سدّد الرصيد الافتتاحي أولاً — هو أقدم مبلغ مستحق على المستأجر.",
    "opening_balance_stale": "تغيّر الرصيد الافتتاحي منذ فتح النموذج. حدّث البيانات ثم أعد المحاولة.",
    "remaining_after": "المتبقي بعد الدفعة",
    "payment_saved": "تم تسجيل الدفعة.",
    "no_collectable": "لا يوجد قسط قابل للتحصيل حالياً.",
    "expense_contract_label": "عقد مصروف",
    "period": "الفترة",
    "back": "رجوع",
    "view_all": "عرض الكل",
    "stale_form": "تغير الرصيد منذ فتح النموذج. أغلق النموذج وحدّث البيانات ثم أعد المحاولة.",

    "owners": "الملاك", "owner": "المالك", "owner_statement": "كشف حساب مالك",
    "owner_payouts": "صرفيات الملاك", "commission_pct": "نسبة العمولة %",
    "commission": "العمولة", "gross_collected": "إجمالي المحصل",
    "deductions": "الخصومات", "deduction": "خصم", "net_payable": "الصافي المستحق للمالك",
    "record_payout": "تسجيل صرفية", "payout_period": "فترة الصرفية (شهر)",
    "payout_date": "تاريخ الصرف", "payout_method": "طريقة الصرف",
    "reference": "المرجع", "pending_status": "قيد الصرف", "paid_status": "تم الصرف",
    "mark_paid": "تأكيد الصرف", "dup_payout": "توجد صرفية مسجلة لهذا المالك عن نفس الفترة",
    "owner_has_properties": "لا يمكن حذف مالك مرتبط بعقارات",
    "owner_has_payouts": "لا يمكن حذف مالك له صرفيات مسجلة",
    "commission_invalid": "نسبة العمولة يجب أن تكون بين 0 و100",
    "payout_negative": "العمولة والخصومات أكبر من إجمالي المحصل",
    "period_invalid": "الفترة غير صحيحة. استخدم YYYY-MM",
    "no_owner": "بدون مالك", "opt_نقدي": "نقدي", "opt_تحويل بنكي": "تحويل بنكي",
    "opt_شيك": "شيك", "opt_قيد الصرف": "قيد الصرف", "opt_تم الصرف": "تم الصرف",
    "app_update": "تحديث التطبيق",
    "update_hint": "يتحقق من أحدث إصدار منشور على GitHub ثم ينزّله ويثبّته.",
    "update_check_btn": "التحقق من التحديث",
    "update_install_btn": "تنزيل التحديث وتثبيته",
    "update_checking": "جارٍ التحقق من التحديثات...",
    "update_available": "يتوفر إصدار جديد: v%s",
    "update_current": "أنت على أحدث إصدار (v%s)",
    "update_downloading": "جارٍ تنزيل التحديث... %s",
    "update_ready": "تم تنزيل التحديث. سيعاد تشغيل التطبيق لتثبيته.",
    "update_failed": "فشل التحديث: %s",
    "update_saved_manual": "تم تنزيل التحديث في:\n%s\nشغّله يدوياً لاستبدال النسخة الحالية.",
    "update_no_permission": "تم تنزيل التحديث في:\n%s\nلكن مجلد التطبيق غير قابل للكتابة. شغّل التحديث من مكانه أو انقل التطبيق لمجلد آخر.",
    "update_bad_file": "الملف الذي تم تنزيله ليس برنامجاً صالحاً.",
})
TRANSLATIONS["en"].update({
    "rent_collected": "Rent collected",
    "overdue_installments": "Overdue installments",
    "due_within_7": "Due within 7 days",
    "needs_followup": "Needs follow-up",
    "upcoming_group": "Upcoming (within 7 days)",
    "due_today": "Due today",
    "opening_balance_included": "Includes tenant opening balances",
    "opening_balance_due": "Opening balance due",
    "tenant_account": "Tenant account",
    "record_payment": "Record payment",
    "remind_whatsapp": "Remind on WhatsApp",
    "wa_reminder_title": "WhatsApp reminder",
    "wa_reminder_hint": "Review and edit the message before sending. The final send happens in WhatsApp.",
    "wa_reminder_msg": "Dear {party},\nThis is a reminder that the rent installment for unit {unit} under contract {contract_no}, amounting to {amount}, was due on {due_date}.\nKindly arrange payment as soon as possible. Thank you.",
    "open_whatsapp": "Open WhatsApp",
    "no_wa_number": "This tenant has no usable WhatsApp number.",
    "account_current_balance": "Current balance",
    "opening_balance_label": "Opening balance",
    "payment_history": "Payment history",
    "timeline": "Timeline",
    "invoice_installment": "Installment",
    "payment_receipt": "Payment",
    "voided_label": "Voided",
    "no_dues": "No open dues.",
    "installment_label": "Installment",
    "installment_of": "Installment %s of %s",
    "contract_remaining_total": "Contract total remaining",
    "no_payments_period": "No payments in this period.",
    "collect_oldest_first": "This installment can't be collected directly — collect the oldest unpaid installment first.",
    "collect_opening_first": "Settle the opening balance first — it is the tenant's oldest amount due.",
    "opening_balance_stale": "The opening balance changed since this form was opened. Refresh, then try again.",
    "remaining_after": "Remaining after payment",
    "payment_saved": "Payment recorded.",
    "no_collectable": "No installment is collectable right now.",
    "expense_contract_label": "Expense contract",
    "period": "Period",
    "back": "Back",
    "view_all": "View all",
    "stale_form": "The balance changed since this form was opened. Close the form, refresh, and try again.",
    "owners": "Owners", "owner": "Owner", "owner_statement": "Owner statement",
    "owner_payouts": "Owner payouts", "commission_pct": "Commission %",
    "commission": "Commission", "gross_collected": "Gross collected",
    "deductions": "Deductions", "deduction": "Deduction", "net_payable": "Net payable to owner",
    "record_payout": "Record payout", "payout_period": "Payout period (month)",
    "payout_date": "Payout date", "payout_method": "Payout method",
    "reference": "Reference", "pending_status": "Pending", "paid_status": "Paid",
    "mark_paid": "Mark paid", "dup_payout": "A payout already exists for this owner and period",
    "owner_has_properties": "Cannot delete an owner linked to properties",
    "owner_has_payouts": "Cannot delete an owner with recorded payouts",
    "commission_invalid": "Commission % must be between 0 and 100",
    "payout_negative": "Commission and deductions exceed gross collected",
    "period_invalid": "Invalid period. Use YYYY-MM",
    "no_owner": "No owner", "opt_نقدي": "Cash", "opt_تحويل بنكي": "Bank transfer",
    "opt_شيك": "Cheque", "opt_قيد الصرف": "Pending", "opt_تم الصرف": "Paid",
    "audit_إضافة مالك": "Add owner", "audit_تعديل مالك": "Edit owner",
    "audit_حذف مالك": "Delete owner", "audit_تسجيل صرفية مالك": "Record owner payout",
    "audit_حذف صرفية مالك": "Delete owner payout",
    "app_update": "App update",
    "update_hint": "Checks GitHub for the latest published release, then downloads and installs it.",
    "update_check_btn": "Check for update",
    "update_install_btn": "Download & install update",
    "update_checking": "Checking for updates...",
    "update_available": "New version available: v%s",
    "update_current": "You are on the latest version (v%s)",
    "update_downloading": "Downloading update... %s",
    "update_ready": "Update downloaded. The app will restart to finish installing.",
    "update_failed": "Update failed: %s",
    "update_saved_manual": "The update was downloaded to:\n%s\nRun it manually to replace the current version.",
    "update_no_permission": "The update was downloaded to:\n%s\nBut the app folder is not writable. Run the update from there or move the app to a writable folder.",
    "update_bad_file": "The downloaded file is not a valid application.",
})

TRANSLATIONS["ar"].update({
    "followup_log": "متابعة التحصيل", "followup_note": "ملاحظة المتابعة",
    "promise_date": "تاريخ وعد السداد", "last_contact": "آخر تواصل",
    "reminder_count": "عدد التذكيرات", "mark_contacted": "تم التواصل مع المستأجر",
    "followup_saved": "تم حفظ المتابعة.", "followup_none": "لا توجد متابعة مسجلة.",
    "followup_promise": "وعد بالسداد", "filter_property": "تصفية بالعقار",
    "all_properties": "كل العقارات", "search_followup": "بحث بالاسم أو العقد أو الوحدة...",
    "aging_report": "أعمار الديون المتأخرة", "bucket": "الفئة العمرية", "aging_1_30": "1-30 يوم",
    "aging_31_60": "31-60 يوم", "aging_61_90": "61-90 يوم", "aging_90_plus": "أكثر من 90 يوم",
    "as_of": "كما في", "export_aging": "تصدير أعمار الديون PDF",
    "opening_balances": "أرصدة افتتاحية للمستأجرين",
    "opening_balance_updated": "تم تحديث الرصيد الافتتاحي.",
    "import_choose_file": "اختر ملف CSV أو Excel أولاً.", "import_too_large": "حجم الملف كبير جداً (الحد 8 ميجابايت).",
    "import_preview": "معاينة الاستيراد", "import_apply": "تأكيد الاستيراد",
    "backup_restore": "استعادة نسخة احتياطية",
    "restore_confirm": "سيتم استبدال البيانات الحالية بمحتوى النسخة الاحتياطية. سيتم حفظ نسخة أمان تلقائياً قبل الاستعادة. متابعة؟",
    "restore_done": "تمت استعادة النسخة الاحتياطية بنجاح.", "restore_invalid": "الملف المختار ليس نسخة احتياطية صالحة من Rento.",
    "restore_missing": "النسخة الاحتياطية غير موجودة.", "backups": "النسخ الاحتياطية",
    "backup_create": "إنشاء نسخة احتياطية الآن", "backup_created": "تم إنشاء النسخة الاحتياطية.",
    "auto_backup_note": "نسخة احتياطية تلقائية يومياً (يُحتفظ بآخر 20 نسخة).",
    "no_backups": "لا توجد نسخ احتياطية بعد.", "restore": "استعادة", "auto_daily": "تلقائي يومي",
    "new_ticket": "طلب صيانة جديد", "no_tickets": "لا توجد طلبات صيانة.",
    "issue_type": "نوع المشكلة", "ticket_no": "رقم التذكرة",
    "expiring_alert": "عقود تنتهي خلال %s يوم: %s",
    "audit_استعادة نسخة احتياطية": "Restore backup", "audit_إنشاء نسخة احتياطية": "Create backup",
    "audit_حفظ متابعة تحصيل": "Save collection follow-up",
})
TRANSLATIONS["en"].update({
    "followup_log": "Collection follow-up", "followup_note": "Follow-up note",
    "promise_date": "Promised payment date", "last_contact": "Last contact",
    "reminder_count": "Reminders", "mark_contacted": "Contacted the tenant",
    "followup_saved": "Follow-up saved.", "followup_none": "No follow-up recorded yet.",
    "followup_promise": "Promised", "filter_property": "Filter by property",
    "all_properties": "All properties", "search_followup": "Search by name, contract or unit...",
    "aging_report": "Overdue aging", "bucket": "Age bucket", "aging_1_30": "1-30 days",
    "aging_31_60": "31-60 days", "aging_61_90": "61-90 days", "aging_90_plus": "Over 90 days",
    "as_of": "As of", "export_aging": "Export aging PDF",
    "opening_balances": "Tenant opening balances",
    "opening_balance_updated": "Opening balance updated.",
    "import_choose_file": "Choose a CSV or Excel file first.", "import_too_large": "File is too large (max 8 MB).",
    "import_preview": "Import preview", "import_apply": "Confirm import",
    "backup_restore": "Restore backup",
    "restore_confirm": "Current data will be replaced with the backup contents. A safety backup is saved automatically first. Continue?",
    "restore_done": "Backup restored successfully.", "restore_invalid": "The selected file is not a valid Rento backup.",
    "restore_missing": "Backup not found.", "backups": "Backups",
    "backup_create": "Create backup now", "backup_created": "Backup created.",
    "auto_backup_note": "Automatic daily backup (last 20 copies kept).",
    "no_backups": "No backups yet.", "restore": "Restore", "auto_daily": "Daily auto",
    "new_ticket": "New maintenance ticket", "no_tickets": "No maintenance tickets.",
    "issue_type": "Issue type", "ticket_no": "Ticket no",
    "expiring_alert": "Contracts expiring within %s days: %s",
    "audit_استعادة نسخة احتياطية": "Restore backup", "audit_إنشاء نسخة احتياطية": "Create backup",
    "audit_حفظ متابعة تحصيل": "Save collection follow-up",
})

TRANSLATIONS["ar"].update({
    "more_menu": "المزيد",
    "kpi_units_total": "إجمالي الوحدات", "kpi_rented": "مؤجرة", "kpi_vacant": "شاغرة", "kpi_total_rent": "إجمالي الإيجارات",
    "kpi_tenants_total": "إجمالي المستأجرين", "kpi_linked_contracts": "عقود مرتبطة", "kpi_opening_total": "إجمالي الأرصدة الافتتاحية",
    "kpi_contracts_total": "إجمالي العقود", "kpi_contracts_active": "عقود نشطة", "kpi_contracts_expense": "عقود مصروفات",
    "kpi_contracts_value": "إجمالي قيمة العقود",
    "kpi_payments_count": "عدد الدفعات", "kpi_collected_total": "إجمالي المحصّل", "kpi_voided_count": "دفعات ملغاة",
    "kpi_tickets_total": "إجمالي التذاكر", "kpi_tickets_open": "مفتوحة / قيد التنفيذ", "kpi_tickets_closed": "مغلقة",
    "kpi_users_total": "إجمالي المستخدمين", "kpi_users_active": "مستخدمون نشطون",
})
TRANSLATIONS["en"].update({
    "more_menu": "More",
    "kpi_units_total": "Total units", "kpi_rented": "Rented", "kpi_vacant": "Vacant", "kpi_total_rent": "Total rent",
    "kpi_tenants_total": "Total tenants", "kpi_linked_contracts": "Linked contracts", "kpi_opening_total": "Total opening balance",
    "kpi_contracts_total": "Total contracts", "kpi_contracts_active": "Active contracts", "kpi_contracts_expense": "Expense contracts",
    "kpi_contracts_value": "Total contract value",
    "kpi_payments_count": "Payments", "kpi_collected_total": "Total collected", "kpi_voided_count": "Voided payments",
    "kpi_tickets_total": "Total tickets", "kpi_tickets_open": "Open / In progress", "kpi_tickets_closed": "Closed",
    "kpi_users_total": "Total users", "kpi_users_active": "Active users",
})
TRANSLATIONS["ar"].update({
    "group_main": "الرئيسية", "group_properties": "العقارات", "group_finance": "المالية", "group_system": "النظام",
    "empty_state": "لا توجد بيانات بعد", "selected_count": "تم تحديد %s",
    "sync_online": "متصل", "sync_offline": "غير متصل", "syncing": "جاري المزامنة...",
    "dark_mode": "الوضع الداكن", "light_mode": "الوضع الفاتح",
    "expenses_paid": "مدفوعات المصروفات", "view_payments": "عرض الدفعات",
    "installment_unit": "قسط", "net_after_expenses": "بعد خصم المصروفات",
    "kpi_owners_total": "إجمالي الملاك", "kpi_owners_properties": "عقارات مرتبطة",
    "kpi_owners_pending": "صافي مستحق للصرف",
    "owner_properties": "العقارات", "owner_pending": "مستحق الصرف",
    "export_pdf": "تصدير PDF", "payout_history": "سجل الصرفيات",
    "total_deductions": "إجمالي الخصومات", "owner_add": "إضافة مالك", "owner_edit": "تعديل مالك",
    "owner_payout_recorded": "تم تسجيل الصرفية بنجاح", "owner_delete_confirm": "هل تريد حذف هذا المالك؟",
    "owner_statement_hint": "اختر الشهر لعرض المحصّل والعمولة والصافي المستحق للمالك.",
    "mark_paid_confirm": "تأكيد صرف هذه الصرفية؟", "payout_delete_confirm": "حذف هذه الصرفية؟",
    "no_payouts": "لا توجد صرفيات مسجلة", "deduction_note": "خصم",
    "form_required_hint": "الحقول المعلّمة بـ * مطلوبة",
    "by_property": "حسب العقار", "payouts_recorded": "الصرفيات المسجلة",
    "close": "إغلاق", "number_invalid": "أدخل رقمًا صحيحًا",
    "more_rows": "+{n} أخرى",
    "select_row_hint": "اختر صفًا من الجدول لعرض التفاصيل",
    "contract_details": "تفاصيل العقد", "owner_details": "تفاصيل المالك",
    "record_discount": "تسجيل خصم", "discount": "خصم", "discounts": "الخصومات",
    "discount_amount": "مبلغ الخصم", "discount_date": "تاريخ الخصم",
    "discount_reason": "سبب الخصم (اختياري)", "reason": "السبب",
    "discounts_total": "إجمالي الخصومات",
    "discount_positive": "مبلغ الخصم يجب أن يكون أكبر من صفر",
    "discount_exceeds_remaining": "مبلغ الخصم أكبر من المتبقي على القسط",
    "payment_discount_exceeds": "مبلغ الدفعة مع الخصم أكبر من المتبقي",
    "discount_stale": "تغيّر رصيد المستأجر — راجع أحدث رصيد ثم أعد المحاولة",
    "discount_saved": "تم تسجيل الخصم", "discount_voided": "تم إلغاء الخصم",
    "void_discount": "إلغاء الخصم", "discount_void_confirm": "إلغاء هذا الخصم؟",
    "void_reason_required": "اكتب سبب الإلغاء",
    "remaining_after_pay_discount": "المتبقي بعد الدفعة والخصم",
    "remaining_after_discount": "المتبقي بعد الخصم",
    "export_discounts": "تصدير الخصومات",
    "no_discounts": "لا توجد خصومات",
    "discount_opening_label": "خصم على الرصيد الافتتاحي",
    "discount_on_installment": "خصم على القسط", "discount_modal_title": "خصم للمستأجر",
    "discount_hint": "الخصم يخفّض المتبقي على المستأجر بنفس ترتيب الدفعات: الرصيد الافتتاحي أولاً ثم الأقساط بالأقدم. لا يُسجَّل ككاش.",
})
TRANSLATIONS["en"].update({
    "group_main": "Main", "group_properties": "Properties", "group_finance": "Finance", "group_system": "System",
    "empty_state": "No data yet", "selected_count": "%s selected",
    "sync_online": "Online", "sync_offline": "Offline", "syncing": "Syncing...",
    "dark_mode": "Dark mode", "light_mode": "Light mode",
    "expenses_paid": "Expenses paid", "view_payments": "View payments",
    "installment_unit": "items", "net_after_expenses": "After expenses",
    "kpi_owners_total": "Total owners", "kpi_owners_properties": "Linked properties",
    "kpi_owners_pending": "Net pending payout",
    "owner_properties": "Properties", "owner_pending": "Pending payout",
    "export_pdf": "Export PDF", "payout_history": "Payout history",
    "total_deductions": "Total deductions", "owner_add": "Add owner", "owner_edit": "Edit owner",
    "owner_payout_recorded": "Payout recorded successfully", "owner_delete_confirm": "Delete this owner?",
    "owner_statement_hint": "Pick a month to see collected rent, commission and net payable to the owner.",
    "mark_paid_confirm": "Mark this payout as paid?", "payout_delete_confirm": "Delete this payout?",
    "no_payouts": "No payouts recorded", "deduction_note": "Deduction",
    "form_required_hint": "Fields marked * are required",
    "by_property": "By property", "payouts_recorded": "Recorded payouts",
    "close": "Close", "number_invalid": "Enter a valid number",
    "more_rows": "+{n} more",
    "select_row_hint": "Select a row in the table to see details",
    "contract_details": "Contract details", "owner_details": "Owner details",
    "record_discount": "Record discount", "discount": "Discount", "discounts": "Discounts",
    "discount_amount": "Discount amount", "discount_date": "Discount date",
    "discount_reason": "Discount reason (optional)", "reason": "Reason",
    "discounts_total": "Total discounts",
    "discount_positive": "Discount amount must be greater than zero",
    "discount_exceeds_remaining": "Discount is more than the remaining installment amount",
    "payment_discount_exceeds": "Payment plus discount is more than the remaining amount",
    "discount_stale": "The tenant balance has changed — review the latest balance and try again",
    "discount_saved": "Discount recorded", "discount_voided": "Discount voided",
    "void_discount": "Void discount", "discount_void_confirm": "Void this discount?",
    "void_reason_required": "Enter a void reason",
    "remaining_after_pay_discount": "Remaining after payment and discount",
    "remaining_after_discount": "Remaining after discount",
    "export_discounts": "Export discounts",
    "no_discounts": "No discounts",
    "discount_opening_label": "Discount on opening balance",
    "discount_on_installment": "Discount on installment", "discount_modal_title": "Discount for tenant",
    "discount_hint": "A discount lowers what the tenant owes in the same order as payments: opening balance first, then oldest installments. It is not cash.",
})

def t(key): return TRANSLATIONS.get(CURRENT_LANG, TRANSLATIONS["ar"]).get(key, key)
def t_role(r): return t(f"role_{r}")

def t_option(opt):
    if opt is None or opt == "": return ""
    d = TRANSLATIONS.get(CURRENT_LANG, TRANSLATIONS["ar"])
    for k in (f"opt_{opt}", f"role_{opt}"):
        if k in d: return d[k]
    return str(opt)

def t_status(s): return t_option(s)
def t_type(typ): return t_option(typ or "إيراد")

def t_audit(action):
    if CURRENT_LANG == "ar": return action
    d = TRANSLATIONS.get(CURRENT_LANG, {})
    return d.get(f"audit_{action}", action)

def get_font_size(base_size):
    if CURRENT_FONT_SIZE == "Small": return max(8, base_size - 2)
    elif CURRENT_FONT_SIZE == "Large": return base_size + 4
    return base_size

def get_currency_symbol():
    if CURRENT_LANG == "en":
        symbols = {"SAR": "SAR", "USD": "USD", "EUR": "EUR", "AED": "AED", "EGP": "EGP"}
    else:
        symbols = {"SAR": "ر.س", "USD": "$", "EUR": "€", "AED": "د.إ", "EGP": "ج.م"}
    return symbols.get(CURRENT_CURRENCY, "SAR" if CURRENT_LANG == "en" else "ر.س")

def fmt_money(val):
    if val is None: return f"0.00 {get_currency_symbol()}"
    return f"{val:,.2f} {get_currency_symbol()}"

def fmt_money_pdf(val):
    if val is None: return f"0.00&nbsp;{get_currency_symbol()}"
    return f"{val:,.2f}&nbsp;{get_currency_symbol()}"

PBKDF2_ITER = 200_000

def legacy_hash(p): return hashlib.sha256(p.encode()).hexdigest()

def hp(p):
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(salt), PBKDF2_ITER).hex()
    return f"pbkdf2${PBKDF2_ITER}${salt}${h}"

def verify_password(p, stored):
    stored = stored or ""
    if stored.startswith("pbkdf2$"):
        try:
            _, it, salt, h = stored.split("$")
            calc = hashlib.pbkdf2_hmac("sha256", p.encode(), bytes.fromhex(salt), int(it)).hex()
            return secrets.compare_digest(calc, h)
        except ValueError:
            return False
    return secrets.compare_digest(legacy_hash(p), stored)

def now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def today_s(): return date.today().isoformat()

# --- التقويم الهجري (أم القرى) — جدول مضغوط لبدايات الأشهر 1343-1500هـ ---
_HIJRI_STARTS_B64 = "pqmoZWZmZieapWlppWlaZqY1ZqaymWWaZlaaZmZmppmWmWlmZmaaZaZlZmammmVpapZlZmamZmZmZmZmZmamZiZqZmamZmZmZmZmZmamZqZpZmZmZpmpmVmmmZmZZqalZmZpWWpmlpmmZmZmmZmZZmZmpllmpmmZmWZmZmZmpmVqWmamZWamaWZmZmamZqZZZmamZWamZmWmZmZppllmpmaZmWZmZqaZmZlpmmWmmVlmamaZqZllaWqWpWlmZmaamZmZZmaZppllpmaWmaZZlqZmWZqmZZmamWWaZmaZZppZZmpmmWmaWaaaZaWalpWaZpaZpllmpplmmWmaZaZplqWmWZamaZmZaWaWqZlZpmlmmWlaZmaamZmZpmWWppZlpmaWmZpZZppmmZlmZmammZaZqVmWqWlZpmZmmaaZZaZpZplpmmVmapaZqWVmqZmZpZlmlpmaWZamZlmammVpmpmlmWZmZmaaWaZpZpmpmWWpZpaZpllmppmZpWlalmZqWaZpZpZppllmmmaZmZplmZqWZZpalmmaWWaaaZmZaZplpmmWpalZlqZpWZqpZWammVmmaWaZqZllpmmWmWmmZWaallmaWpaZmllmamaZaVpmZpqZmZlpWpap"
_HIJRI_OFFSET = 1342 * 12
_HIJRI_STARTS = None

HIJRI_MONTHS_AR = ("محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
                   "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة")
HIJRI_MONTHS_EN = ("Muharram", "Safar", "Rabi al-Awwal", "Rabi al-Thani", "Jumada al-Ula",
                   "Jumada al-Akhirah", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
                   "Dhu al-Qa'dah", "Dhu al-Hijjah")
GREG_MONTHS_AR = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
                  "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")
GREG_MONTHS_EN = ("January", "February", "March", "April", "May", "June", "July", "August",
                  "September", "October", "November", "December")
WEEKDAYS_AR = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")
WEEKDAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

def _hijri_starts():
    global _HIJRI_STARTS
    if _HIJRI_STARTS is None:
        raw = base64.b64decode(_HIJRI_STARTS_B64)
        starts = [23999]
        for i in range(len(raw) * 4):
            starts.append(starts[-1] + 28 + ((raw[i // 4] >> ((i % 4) * 2)) & 3))
        _HIJRI_STARTS = starts
    return _HIJRI_STARTS

def gregorian_to_hijri(d):
    starts = _hijri_starts()
    rjd = d.toordinal() + 1721425 - 2400000
    if rjd < starts[0] or rjd >= starts[-1]:
        return None
    idx = bisect.bisect_right(starts, rjd) - 1
    months = idx + _HIJRI_OFFSET
    years = months // 12
    return years + 1, months - years * 12 + 1, rjd - starts[idx] + 1

def clock_time_text(dt=None):
    dt = dt or datetime.now()
    ampm = ("ص" if dt.hour < 12 else "م") if CURRENT_LANG == "ar" else dt.strftime("%p")
    return f"🕐 {dt.strftime('%I:%M:%S').lstrip('0')} {ampm}"

def clock_date_text(dt=None):
    dt = dt or datetime.now()
    g = dt.date()
    hijri = gregorian_to_hijri(g)
    if CURRENT_LANG == "ar":
        greg = f"{WEEKDAYS_AR[g.weekday()]} {g.day} {GREG_MONTHS_AR[g.month - 1]} {g.year} م"
        if not hijri:
            return f"📅 {greg}"
        hy, hm, hd = hijri
        # علامة LTR قبل الأرقام حتى تظهر بالأرقام اللاتينية داخل النص العربي
        return f"📅 {WEEKDAYS_AR[g.weekday()]} \u200e{hd} {HIJRI_MONTHS_AR[hm - 1]} \u200e{hy} هـ  •  \u200e{g.day} {GREG_MONTHS_AR[g.month - 1]} \u200e{g.year} م"
    greg = f"{WEEKDAYS_EN[g.weekday()]}, {g.day} {GREG_MONTHS_EN[g.month - 1]} {g.year}"
    if not hijri:
        return f"📅 {greg}"
    hy, hm, hd = hijri
    return f"📅 {WEEKDAYS_EN[g.weekday()]}, {hd} {HIJRI_MONTHS_EN[hm - 1]} {hy} AH  •  {g.day} {GREG_MONTHS_EN[g.month - 1]} {g.year}"

def open_file(path):
    try:
        if os.name == "nt": os.startfile(path)
        elif sys.platform == "darwin": subprocess.Popen(["open", path])
        else: subprocess.Popen(["xdg-open", path])
    except Exception:
        log.exception("Could not open file: %s", path)

def center_window(win, w, h):
    win.update_idletasks()
    x = (win.winfo_screenwidth() // 2) - (w // 2)
    y = (win.winfo_screenheight() // 2) - (h // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")

def clear_root(win):
    for w in win.winfo_children():
        w.destroy()

# ============================================================
#  قاعدة البيانات والنسخ الاحتياطي
# ============================================================
def get_db_connection():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    return con

def init_db():
    global CURRENT_LANG, CURRENT_CURRENCY, CURRENT_FONT_SIZE, CURRENT_THEME, TH, VAT_RATE_PCT
    con = get_db_connection(); c = con.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, full_name TEXT, role TEXT, active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS properties(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, type TEXT, address TEXT, city TEXT, region TEXT, notes TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS units(id INTEGER PRIMARY KEY AUTOINCREMENT, property_id INTEGER, unit_no TEXT, floor TEXT, area REAL, bedrooms INTEGER, bathrooms INTEGER, rent REAL, status TEXT DEFAULT 'شاغرة', notes TEXT, FOREIGN KEY(property_id) REFERENCES properties(id));
    CREATE TABLE IF NOT EXISTS tenants(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, id_no TEXT UNIQUE, phone TEXT, email TEXT, address TEXT, work TEXT, notes TEXT, opening_balance REAL DEFAULT 0, tenant_type TEXT DEFAULT 'فرد', representative TEXT, rep_phone TEXT, rep_id_no TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS contracts(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_no TEXT UNIQUE, unit_id INTEGER, tenant_id INTEGER, start_date TEXT, end_date TEXT, rent REAL, cycle TEXT, due_timing TEXT DEFAULT 'بداية الفترة', deposit REAL, status TEXT DEFAULT 'نشط', vat_inclusive TEXT DEFAULT 'غير شامل', apply_vat TEXT DEFAULT 'لا', contract_type TEXT DEFAULT 'إيراد', landlord_name TEXT, notes TEXT, created_at TEXT, vat_rate REAL DEFAULT 15, FOREIGN KEY(unit_id) REFERENCES units(id), FOREIGN KEY(tenant_id) REFERENCES tenants(id));
    CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, amount REAL, pay_date TEXT, due_date TEXT, method TEXT, receipt_no TEXT, notes TEXT, created_at TEXT, voided INTEGER DEFAULT 0, void_reason TEXT, voided_at TEXT, voided_by INTEGER, FOREIGN KEY(contract_id) REFERENCES contracts(id));
    CREATE TABLE IF NOT EXISTS installments(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, seq INTEGER, due_date TEXT, amount REAL, FOREIGN KEY(contract_id) REFERENCES contracts(id));
    CREATE TABLE IF NOT EXISTS discounts(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, amount REAL, discount_date TEXT, reason TEXT, notes TEXT, created_at TEXT, voided INTEGER DEFAULT 0, void_reason TEXT, voided_at TEXT, voided_by INTEGER, FOREIGN KEY(contract_id) REFERENCES contracts(id));
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_no TEXT UNIQUE, unit_id INTEGER, tenant_id INTEGER, issue_type TEXT, description TEXT, priority TEXT, status TEXT DEFAULT 'مفتوحة', assigned_to TEXT, est_cost REAL, act_cost REAL, created_at TEXT, resolved_at TEXT, FOREIGN KEY(unit_id) REFERENCES units(id), FOREIGN KEY(tenant_id) REFERENCES tenants(id));
    CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, entity TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS fiscal_years(year INTEGER PRIMARY KEY, start_date TEXT, end_date TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS year_openings(year INTEGER, contract_id INTEGER, amount REAL DEFAULT 0, PRIMARY KEY(year, contract_id));
    CREATE TABLE IF NOT EXISTS owners(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phone TEXT, email TEXT, commission_pct REAL DEFAULT 0, notes TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS owner_payouts(id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, period TEXT, gross REAL DEFAULT 0, commission_pct REAL DEFAULT 0, commission REAL DEFAULT 0, deductions REAL DEFAULT 0, deduction_lines TEXT, net REAL DEFAULT 0, pay_date TEXT, method TEXT, reference TEXT, status TEXT DEFAULT 'قيد الصرف', notes TEXT, created_at TEXT, FOREIGN KEY(owner_id) REFERENCES owners(id));
    CREATE INDEX IF NOT EXISTS idx_inst_contract ON installments(contract_id);
    CREATE INDEX IF NOT EXISTS idx_pay_contract ON payments(contract_id);
    CREATE INDEX IF NOT EXISTS idx_disc_contract ON discounts(contract_id);
    CREATE INDEX IF NOT EXISTS idx_year_openings ON year_openings(year);
    CREATE TABLE IF NOT EXISTS followup_notes(contract_id INTEGER PRIMARY KEY, note TEXT, promise_date TEXT, last_contacted_at TEXT, reminder_count INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
    """)
    for stmt in (
        "ALTER TABLE contracts ADD COLUMN vat_inclusive TEXT DEFAULT 'غير شامل'",
        "ALTER TABLE contracts ADD COLUMN apply_vat TEXT DEFAULT 'لا'",
        "ALTER TABLE contracts ADD COLUMN contract_type TEXT DEFAULT 'إيراد'",
        "ALTER TABLE contracts ADD COLUMN landlord_name TEXT",
        "ALTER TABLE tenants ADD COLUMN opening_balance REAL DEFAULT 0",
        "ALTER TABLE tenants ADD COLUMN tenant_type TEXT DEFAULT 'فرد'",
        "ALTER TABLE tenants ADD COLUMN representative TEXT",
        "ALTER TABLE tenants ADD COLUMN rep_phone TEXT",
        "ALTER TABLE tenants ADD COLUMN rep_id_no TEXT",
        "ALTER TABLE payments ADD COLUMN voided INTEGER DEFAULT 0",
        "ALTER TABLE payments ADD COLUMN void_reason TEXT",
        "ALTER TABLE payments ADD COLUMN voided_at TEXT",
        "ALTER TABLE payments ADD COLUMN voided_by INTEGER",
        "ALTER TABLE users ADD COLUMN must_change INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN deleted INTEGER DEFAULT 0",
        "ALTER TABLE contracts ADD COLUMN vat_rate REAL DEFAULT 15",
        "ALTER TABLE contracts ADD COLUMN due_timing TEXT DEFAULT 'بداية الفترة'",
        "ALTER TABLE properties ADD COLUMN owner_id INTEGER",
    ):
        try: c.execute(stmt)
        except sqlite3.OperationalError: pass

    try:
        for row in c.execute("SELECT key, value FROM settings").fetchall():
            if row[0] == 'lang': CURRENT_LANG = row[1]
            elif row[0] == 'currency': CURRENT_CURRENCY = row[1]
            elif row[0] == 'font_size': CURRENT_FONT_SIZE = row[1]
            elif row[0] == 'theme': CURRENT_THEME = row[1]
            elif row[0] == 'vat_rate': VAT_RATE_PCT = D(row[1])
    except Exception:
        log.exception("Could not load settings")
    TH = THEMES.get(CURRENT_THEME, THEMES["midnight"])

    c.execute("UPDATE users SET must_change=1 WHERE username='admin' AND password=?", (legacy_hash("admin123"),))
    c.execute("SELECT id FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users(username,password,full_name,role,must_change) VALUES(?,?,?,?,1)", ("admin", hp("admin123"), "مدير النظام", "admin"))
    con.commit(); con.close()
    ensure_installments()
    _migrate_foreign_keys()
    _ensure_extended_schema()
    normalize_db_dates()
    expire_contracts()
    ensure_sync_schema()

def _ensure_extended_schema():
    try: ex("ALTER TABLE contracts ADD COLUMN vat_rate REAL DEFAULT 15")
    except sqlite3.OperationalError: pass
    try: ex("ALTER TABLE contracts ADD COLUMN renewed_from TEXT")
    except sqlite3.OperationalError: pass
    try: ex("ALTER TABLE contracts ADD COLUMN due_timing TEXT DEFAULT 'بداية الفترة'")
    except sqlite3.OperationalError: pass
    for stmt in ("ALTER TABLE tenants ADD COLUMN tenant_type TEXT DEFAULT 'فرد'",
                 "ALTER TABLE tenants ADD COLUMN representative TEXT",
                 "ALTER TABLE tenants ADD COLUMN rep_phone TEXT",
                 "ALTER TABLE tenants ADD COLUMN rep_id_no TEXT"):
        try: ex(stmt)
        except sqlite3.OperationalError: pass
    ex("UPDATE tenants SET tenant_type='فرد' WHERE tenant_type IS NULL OR tenant_type=''")
    ex("UPDATE contracts SET vat_rate=15 WHERE vat_rate IS NULL")
    ex("UPDATE contracts SET due_timing='بداية الفترة' WHERE due_timing IS NULL OR due_timing=''")
    ex("CREATE TABLE IF NOT EXISTS fiscal_years(year INTEGER PRIMARY KEY, start_date TEXT, end_date TEXT, created_at TEXT)")
    ex("CREATE TABLE IF NOT EXISTS year_openings(year INTEGER, contract_id INTEGER, amount REAL DEFAULT 0, PRIMARY KEY(year, contract_id))")
    ex("CREATE INDEX IF NOT EXISTS idx_year_openings ON year_openings(year)")
    ex("CREATE TABLE IF NOT EXISTS owners(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, phone TEXT, email TEXT, commission_pct REAL DEFAULT 0, notes TEXT, created_at TEXT)")
    ex("CREATE TABLE IF NOT EXISTS owner_payouts(id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, period TEXT, gross REAL DEFAULT 0, commission_pct REAL DEFAULT 0, commission REAL DEFAULT 0, deductions REAL DEFAULT 0, deduction_lines TEXT, net REAL DEFAULT 0, pay_date TEXT, method TEXT, reference TEXT, status TEXT DEFAULT 'قيد الصرف', notes TEXT, created_at TEXT, FOREIGN KEY(owner_id) REFERENCES owners(id))")
    ex("CREATE TABLE IF NOT EXISTS discounts(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, amount REAL, discount_date TEXT, reason TEXT, notes TEXT, created_at TEXT, voided INTEGER DEFAULT 0, void_reason TEXT, voided_at TEXT, voided_by INTEGER, FOREIGN KEY(contract_id) REFERENCES contracts(id))")
    ex("CREATE INDEX IF NOT EXISTS idx_disc_contract ON discounts(contract_id)")
    try: ex("ALTER TABLE properties ADD COLUMN owner_id INTEGER")
    except sqlite3.OperationalError: pass
    ex("CREATE INDEX IF NOT EXISTS idx_payout_owner_period ON owner_payouts(owner_id, period)")

DATE_COLUMNS = (("contracts", "start_date"), ("contracts", "end_date"), ("payments", "pay_date"),
                ("payments", "due_date"), ("discounts", "discount_date"), ("installments", "due_date"),
                ("fiscal_years", "start_date"), ("fiscal_years", "end_date"),
                ("owner_payouts", "pay_date"))

def normalize_db_dates():
    changed = 0
    con = get_db_connection()
    try:
        for table, col in DATE_COLUMNS:
            try:
                rows = con.execute(f"SELECT rowid, {col} FROM {table} WHERE {col} IS NOT NULL AND {col} != ''").fetchall()
            except sqlite3.OperationalError:
                continue
            updates = []
            for rid, val in rows:
                iso = norm_date(val)
                if iso and iso != str(val).strip(): updates.append((iso, rid))
            if updates:
                con.executemany(f"UPDATE {table} SET {col}=? WHERE rowid=?", updates)
                changed += len(updates)
        con.commit()
    finally:
        con.close()
    if changed:
        for r in q("SELECT id FROM contracts WHERE status != 'ملغي'"):
            regenerate_installments(r["id"])
        for fy in fiscal_years_list():
            try: carry_balances(fy["year"])
            except ValueError as exc:
                log.warning("Carry-forward failed for year %s: %s", fy["year"], exc)
    return changed

def _migrate_foreign_keys():
    con = get_db_connection()
    try:
        if len(con.execute("PRAGMA foreign_key_list(units)").fetchall()) == 0:
            orphans = con.execute("PRAGMA foreign_key_check").fetchall()
            if orphans: return
            con.execute("PRAGMA foreign_keys=OFF")
            con.execute("BEGIN TRANSACTION")
            
            con.execute("ALTER TABLE units RENAME TO units_old")
            con.execute("""CREATE TABLE units(id INTEGER PRIMARY KEY AUTOINCREMENT, property_id INTEGER, unit_no TEXT, floor TEXT, area REAL, bedrooms INTEGER, bathrooms INTEGER, rent REAL, status TEXT DEFAULT 'شاغرة', notes TEXT, FOREIGN KEY(property_id) REFERENCES properties(id))""")
            con.execute("INSERT INTO units SELECT id, property_id, unit_no, floor, area, bedrooms, bathrooms, rent, status, notes FROM units_old")
            con.execute("DROP TABLE units_old")

            con.execute("ALTER TABLE contracts RENAME TO contracts_old")
            # Legacy-only: recreated with the original columns; _ensure_extended_schema() re-adds later ones (vat_rate, due_timing, renewed_from, uid, updated_at).
            con.execute("""CREATE TABLE contracts(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_no TEXT UNIQUE, unit_id INTEGER, tenant_id INTEGER, start_date TEXT, end_date TEXT, rent REAL, cycle TEXT, deposit REAL, status TEXT DEFAULT 'نشط', vat_inclusive TEXT DEFAULT 'غير شامل', apply_vat TEXT DEFAULT 'لا', contract_type TEXT DEFAULT 'إيراد', landlord_name TEXT, notes TEXT, created_at TEXT, FOREIGN KEY(unit_id) REFERENCES units(id), FOREIGN KEY(tenant_id) REFERENCES tenants(id))""")
            con.execute("INSERT INTO contracts SELECT id, contract_no, unit_id, tenant_id, start_date, end_date, rent, cycle, deposit, status, vat_inclusive, apply_vat, contract_type, landlord_name, notes, created_at FROM contracts_old")
            con.execute("DROP TABLE contracts_old")

            con.execute("ALTER TABLE payments RENAME TO payments_old")
            con.execute("""CREATE TABLE payments(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, amount REAL, pay_date TEXT, due_date TEXT, method TEXT, receipt_no TEXT, notes TEXT, created_at TEXT, voided INTEGER DEFAULT 0, void_reason TEXT, voided_at TEXT, voided_by INTEGER, FOREIGN KEY(contract_id) REFERENCES contracts(id))""")
            con.execute("INSERT INTO payments SELECT id, contract_id, amount, pay_date, due_date, method, receipt_no, notes, created_at, voided, void_reason, voided_at, voided_by FROM payments_old")
            con.execute("DROP TABLE payments_old")

            con.execute("ALTER TABLE installments RENAME TO installments_old")
            con.execute("""CREATE TABLE installments(id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER, seq INTEGER, due_date TEXT, amount REAL, FOREIGN KEY(contract_id) REFERENCES contracts(id))""")
            con.execute("INSERT INTO installments SELECT id, contract_id, seq, due_date, amount FROM installments_old")
            con.execute("DROP TABLE installments_old")

            con.execute("ALTER TABLE tickets RENAME TO tickets_old")
            con.execute("""CREATE TABLE tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_no TEXT UNIQUE, unit_id INTEGER, tenant_id INTEGER, issue_type TEXT, description TEXT, priority TEXT, status TEXT DEFAULT 'مفتوحة', assigned_to TEXT, est_cost REAL, act_cost REAL, created_at TEXT, resolved_at TEXT, FOREIGN KEY(unit_id) REFERENCES units(id), FOREIGN KEY(tenant_id) REFERENCES tenants(id))""")
            con.execute("INSERT INTO tickets SELECT id, ticket_no, unit_id, tenant_id, issue_type, description, priority, status, assigned_to, est_cost, act_cost, created_at, resolved_at FROM tickets_old")
            con.execute("DROP TABLE tickets_old")
            
            con.commit()
    except Exception:
        log.exception("Foreign-key migration failed")
        try: con.rollback()
        except Exception: log.exception("Rollback also failed")
    finally:
        con.execute("PRAGMA foreign_keys=ON")
        con.close()

def q(sql, params=()):
    con = get_db_connection()
    try:
        con.row_factory = sqlite3.Row
        c = con.cursor(); c.execute(sql, params)
        return c.fetchall()
    finally:
        con.close()

def q1(sql, params=()):
    r = q(sql, params); return r[0] if r else None

def wa_number(raw):
    digits = "".join(ch for ch in (raw or "") if "0" <= ch <= "9")
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 9 and digits.startswith("5"):
        return "966" + digits
    if digits.startswith("0"):
        return "966" + digits[1:]
    return digits

def tenant_wa_number(tenant):
    return wa_number(tenant["phone"]) or wa_number(tenant["rep_phone"])

def wa_display(number):
    return "0" + number[3:] if number.startswith("966") else number

def property_message_recipients(property_id):
    rows = q("""SELECT t.id, t.name, t.phone, t.rep_phone
                FROM contracts c JOIN units u ON c.unit_id = u.id
                JOIN tenants t ON c.tenant_id = t.id
                WHERE u.property_id = ? AND c.status IN ('نشط','مجدد') AND c.contract_type != 'مصروف'
                ORDER BY c.start_date DESC""", (property_id,))
    people, seen = [], []
    for r in rows:
        number = tenant_wa_number(r)
        if not number or r["id"] in seen:
            continue
        seen.append(r["id"])
        people.append({"id": r["id"], "name": r["name"] or "—", "number": number})
    return people

def message_tenant_candidates(excluded):
    candidates = []
    for r in q("SELECT id, name, phone, rep_phone FROM tenants"):
        if r["id"] in excluded:
            continue
        number = tenant_wa_number(r)
        if number:
            candidates.append({"id": r["id"], "name": r["name"] or "—", "number": number})
    candidates.sort(key=lambda p: p["name"].casefold())
    return candidates

def ex(sql, params=()):
    con = get_db_connection()
    try:
        c = con.cursor(); c.execute(sql, params); con.commit()
        return c.lastrowid
    except Exception as e:
        con.rollback()
        raise e
    finally:
        con.close()

def audit(uid, action, entity="", con=None):
    if con is not None:
        con.execute("INSERT INTO audit_logs(user_id,action,entity,created_at) VALUES(?,?,?,?)", (uid, action, entity, now()))
    else:
        ex("INSERT INTO audit_logs(user_id,action,entity,created_at) VALUES(?,?,?,?)", (uid, action, entity, now()))

def next_ticket_no(con=None):
    def fetch(sql):
        return con.execute(sql).fetchone() if con is not None else q1(sql)
    seq_row = fetch("SELECT value FROM settings WHERE key='ticket_seq'")
    seq = int((seq_row[0] if seq_row and seq_row[0] is not None else 0) or 0)
    r = fetch("SELECT COALESCE(MAX(CAST(SUBSTR(ticket_no, 5) AS INTEGER)), 0) AS n FROM tickets "
              "WHERE UPPER(ticket_no) GLOB 'TKT-[0-9]*'")
    n = max(seq, int(r[0] or 0)) + 1
    if con is not None:
        con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('ticket_seq',?)", (str(n),))
    else:
        setting_set("ticket_seq", str(n))
    return f"TKT-{n:05d}"

def backup_db(dest):
    src = get_db_connection(); dst = sqlite3.connect(dest)
    try: src.backup(dst)
    finally: dst.close(); src.close()

def backups_dir():
    return os.path.join(os.path.dirname(os.path.abspath(DB)), "backups")

def auto_backup(keep=20):
    """Daily automatic backup; skips if today's backup was already taken."""
    if not os.path.exists(DB): return None
    backup_dir = backups_dir()
    try:
        os.makedirs(backup_dir, exist_ok=True)
        if setting_get("last_auto_backup", "") == today_s():
            return None
        dest = os.path.join(backup_dir, f"rpms_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
        backup_db(dest)
        setting_set("last_auto_backup", today_s())
    except Exception:
        log.exception("Automatic backup failed")
        return None
    for f in sorted(glob.glob(os.path.join(backup_dir, "rpms_backup_*.db")))[:-keep]:
        try: os.remove(f)
        except OSError: pass
    return dest

def list_backups():
    folder = backups_dir()
    if not os.path.isdir(folder): return []
    out = []
    for name in os.listdir(folder):
        if not name.lower().endswith(".db"): continue
        path = os.path.join(folder, name)
        if not os.path.isfile(path): continue
        st = os.stat(path)
        out.append({"name": name, "size": st.st_size,
                    "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "kind": "pre_restore" if name.startswith("rpms_pre_restore_") else "backup"})
    out.sort(key=lambda r: r["name"], reverse=True)
    return out

def _valid_backup(path):
    if not os.path.isfile(path) or os.path.getsize(path) < 1024:
        return False
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                return False
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            return {"users", "contracts", "properties", "settings"}.issubset(tables)
        finally:
            con.close()
    except sqlite3.Error:
        return False

def restore_backup(source, user_id=None):
    """Replace the live DB with a backup after validating it and saving a safety copy."""
    folder = os.path.abspath(backups_dir())
    if os.path.isabs(source):
        path = os.path.abspath(source)
    else:
        path = os.path.abspath(os.path.join(folder, os.path.basename(source)))
        if os.path.dirname(path) != folder:
            raise ValueError(t("restore_missing"))
    if not os.path.isfile(path):
        raise ValueError(t("restore_missing"))
    if not _valid_backup(path):
        raise ValueError(t("restore_invalid"))
    os.makedirs(folder, exist_ok=True)
    safety = os.path.join(folder, f"rpms_pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
    if os.path.exists(DB):
        backup_db(safety)
    src = sqlite3.connect(path)
    dst = sqlite3.connect(DB)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            if os.path.exists(DB + suffix): os.remove(DB + suffix)
        except OSError:
            pass
    init_db()
    if user_id:
        audit(user_id, "استعادة نسخة احتياطية", os.path.basename(path))
    return {"restored": os.path.basename(path), "safety": os.path.basename(safety)}

# ---------- ختم وتوقيع تقارير PDF ----------
DOC_ASSET_DIR = os.path.join(BASE_DIR, "assets")

def _tone_stretch(img, cutoff_pct):
    """Uniform luminance percentile stretch: keeps a red stamp red, unlike per-channel autocontrast."""
    gray = img.convert("L")
    hist = gray.histogram()
    total = sum(hist)
    if not total: return img
    low_edge = total * cutoff_pct / 100.0
    acc = 0
    lo = 0
    for v in range(256):
        acc += hist[v]
        if acc > low_edge:
            lo = v
            break
    acc = 0
    hi = 255
    for v in range(255, -1, -1):
        acc += hist[v]
        if acc > low_edge:
            hi = v
            break
    if hi - lo < 40: return img
    scale = 255.0 / (hi - lo)

    def remap(v):
        x = int((v - lo) * scale + 0.5)
        return 0 if x < 0 else (255 if x > 255 else x)

    return img.point(remap)


def prepare_document_image(src, dest_name, max_px=900):
    """Normalize a stamp/signature photo for PDFs and keep a copy beside the app."""
    from PIL import Image, ImageOps
    img = Image.open(src)
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    mask = img.convert("L").point(lambda v: 255 if v < 240 else 0)
    bbox = mask.getbbox()
    if bbox:
        pad = 8
        bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                min(img.width, bbox[2] + pad), min(img.height, bbox[3] + pad))
        if bbox[2] - bbox[0] >= 24 and bbox[3] - bbox[1] >= 24:
            img = img.crop(bbox)
    img = _tone_stretch(img, 1.0)
    img.thumbnail((max_px, max_px), Image.LANCZOS)
    os.makedirs(DOC_ASSET_DIR, exist_ok=True)
    dest = os.path.join(DOC_ASSET_DIR, dest_name)
    img.save(dest, "PNG", optimize=True)
    return dest

def stamp_signature_paths():
    """(stamp_path, signature_path) that should be printed, ignoring missing files."""
    if setting_get("pdf_stamp_show", "1") != "1": return (None, None)
    stamp = setting_get("pdf_stamp_img")
    stamp = stamp if stamp and os.path.exists(stamp) else None
    if setting_get("pdf_doc_mode", "both") == "stamp":
        return (stamp, None)
    sign = setting_get("pdf_sign_img")
    sign = sign if sign and os.path.exists(sign) else None
    return (stamp, sign)

def pdf_signature_block(font_name="Helvetica", compact=False):
    stamp, sign = stamp_signature_paths()
    if not stamp and not sign: return []
    from reportlab.platypus import Table, TableStyle, Paragraph, Spacer, Image as RLImage
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from PIL import Image as PILImage

    cap = ParagraphStyle("stampcap", fontName=font_name, fontSize=9,
                         alignment=1, textColor=colors.HexColor("#475569"), spaceBefore=0, spaceAfter=2)

    def cell(path, max_h_cm):
        try:
            with PILImage.open(path) as im:
                w, h = im.size
            if not w or not h: raise ValueError("empty image")
            scale = min(7.2 * cm / w, max_h_cm * cm / h)
            return RLImage(path, width=w * scale, height=h * scale)
        except Exception:
            log.exception("Could not embed stamp/signature image: %s", path)
            return Paragraph("—", cap)

    gap_cm, stamp_h, sign_h = (0.5, 2.4, 2.2) if compact else (0.8, 3.0, 2.6)
    stamp_cell = cell(stamp, stamp_h) if stamp else None
    sign_cell = cell(sign, sign_h) if sign else None

    def box(flowable, label):
        inner = Table([[Paragraph(shape_ar(label), cap)], [flowable]], colWidths=[8.6 * cm])
        inner.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                   ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 4),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        return inner

    if stamp_cell is not None and sign_cell is not None:
        tbl = Table([[box(sign_cell, t("sign_label")), box(stamp_cell, t("stamp_label"))]],
                    colWidths=[9 * cm, 9 * cm], hAlign="CENTER")
    else:
        one, label = (stamp_cell, t("stamp_label")) if stamp_cell is not None else (sign_cell, t("sign_label"))
        tbl = Table([[box(one, label)]], colWidths=[9 * cm], hAlign="CENTER")
    return [Spacer(1, gap_cm * cm), tbl]

def regenerate_installments(contract_id, con=None):
    own = con is None
    if own:
        con = get_db_connection()
        con.row_factory = sqlite3.Row
    try:
        c = con.execute("SELECT * FROM contracts WHERE id=?", (contract_id,)).fetchone()
        con.execute("DELETE FROM installments WHERE contract_id=?", (contract_id,))
        if c and c["status"] != "ملغي":
            gross = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])[2]
            if gross > 0:
                for i, (due, amt) in enumerate(build_schedule(c["start_date"], c["end_date"], c["cycle"], gross, c["due_timing"] or "بداية الفترة"), 1):
                    con.execute("INSERT INTO installments(contract_id,seq,due_date,amount) VALUES(?,?,?,?)", (contract_id, i, due, float(amt)))
        if own: con.commit()
    except Exception:
        if own: con.rollback()
        raise
    finally:
        if own: con.close()

def ensure_installments():
    for r in q("SELECT c.id FROM contracts c WHERE c.status != 'ملغي' AND NOT EXISTS (SELECT 1 FROM installments i WHERE i.contract_id = c.id)"):
        regenerate_installments(r["id"])
    if not q1("SELECT 1 FROM settings WHERE key='open_end_fix'"):
        for r in q("SELECT id FROM contracts WHERE status != 'ملغي' AND COALESCE(end_date,'')=''"):
            regenerate_installments(r["id"])
        ex("INSERT OR REPLACE INTO settings(key,value) VALUES('open_end_fix','1')")
    heal_installments()

def heal_installments():
    stored = {}
    for r in q("SELECT contract_id, seq, COALESCE(due_date,'') AS due_date, amount FROM installments ORDER BY contract_id, seq"):
        stored.setdefault(r["contract_id"], []).append(r)
    for c in q("SELECT * FROM contracts WHERE status != 'ملغي'"):
        gross = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])[2]
        expected = build_schedule(c["start_date"], c["end_date"], c["cycle"], gross, c["due_timing"] or "بداية الفترة") if gross > 0 else []
        rows = stored.get(c["id"], [])
        ok = len(rows) == len(expected)
        if ok:
            for row, (due, amt) in zip(rows, expected):
                if row["due_date"] != due or abs(D(row["amount"]) - D(amt)) > Decimal("0.005"):
                    ok = False
                    break
        if not ok:
            regenerate_installments(c["id"])

def all_installment_rows(tenant_id=None, *, contract_id=None, con=None):
    sql = """SELECT i.contract_id, i.seq, i.due_date, i.amount, c.contract_no, c.contract_type, c.tenant_id,
                    COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop, u.unit_no
             FROM installments i JOIN contracts c ON i.contract_id = c.id
             LEFT JOIN tenants t ON c.tenant_id = t.id
             LEFT JOIN units u ON c.unit_id = u.id
             LEFT JOIN properties p ON u.property_id = p.id
             WHERE c.status != 'ملغي'"""
    params = []
    if tenant_id: sql += " AND c.tenant_id = ?"; params.append(tenant_id)
    paid_sql = "SELECT contract_id, SUM(amount) AS s FROM payments WHERE COALESCE(voided,0) = 0"
    disc_sql = "SELECT contract_id, SUM(amount) AS s FROM discounts WHERE COALESCE(voided,0) = 0"
    paid_params = ()
    if contract_id is not None:
        sql += " AND i.contract_id = ?"
        params.append(contract_id)
        paid_sql += " AND contract_id = ?"
        disc_sql += " AND contract_id = ?"
        paid_params = (contract_id,)
    sql += " ORDER BY i.contract_id, i.due_date, i.seq"
    paid_sql += " GROUP BY contract_id"
    disc_sql += " GROUP BY contract_id"
    if con is not None:
        con.row_factory = sqlite3.Row
        read = con.execute
    else:
        read = q
    # Each contract's credit is cash payments plus discounts; the opening balance
    # takes cash first, then discounts, before any installment sees a pound.
    pool = {}
    for r in read(paid_sql, paid_params):
        pool[r["contract_id"]] = [D(r["s"]), D0]
    for r in read(disc_sql, paid_params):
        pool.setdefault(r["contract_id"], [D0, D0])[1] = D(r["s"])
    for cid, extra in _standing_openings(con).items():
        if extra > 0 and cid in pool:
            cash, disc = pool[cid]
            use = min(cash, extra)
            cash -= use; extra -= use
            use = min(disc, extra) if extra > 0 else D0
            pool[cid] = [cash, disc - use]
    today = date.today(); out = []
    for r in read(sql, params):
        amt = D(r["amount"]); cash, disc = pool.get(r["contract_id"], (D0, D0))
        alloc = min(cash, amt) if cash > 0 else D0
        disc_alloc = min(disc, amt - alloc) if disc > 0 else D0
        pool[r["contract_id"]] = [cash - alloc, disc - disc_alloc]
        rem = amt - alloc - disc_alloc
        due_dt = parse_date(r["due_date"]) or today
        late = (today - due_dt).days
        if rem <= Decimal("0.005"): status = "paid"
        elif late > 0: status = "overdue"
        elif alloc + disc_alloc > 0: status = "partial"
        else: status = "upcoming"
        out.append({"contract_id": r["contract_id"], "contract_no": r["contract_no"], "contract_type": r["contract_type"],
                    "tenant_id": r["tenant_id"], "party": r["party"], "prop": r["prop"], "unit_no": r["unit_no"],
                    "seq": r["seq"], "due_date": r["due_date"], "due_dt": due_dt, "amount": amt, "paid": alloc,
                    "discount": disc_alloc, "remaining": rem, "status": status, "days_late": late if status == "overdue" else 0})
    return out

def collection_followup(year=None):
    """Open rent installments due through the next seven calendar days."""
    today = date.today()
    horizon = today + timedelta(days=7)
    start, end = report_period(year)
    rows = []
    seen = set()
    for row in all_installment_rows():
        if row["status"] == "paid" or row["contract_type"] == "مصروف":
            continue
        cid = row["contract_id"]
        first_open = cid not in seen
        seen.add(cid)
        due = row["due_dt"]
        if due > horizon or (start and due < start) or (end and due > end):
            continue
        rows.append({**row, "can_collect": first_open, "overdue": due < today})
    return sorted(rows, key=lambda row: (row["due_dt"], row["contract_id"], row["seq"]))

_DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")

def wa_usable(number):
    return bool(number) and len(number) >= 9 and len(number) <= 15

def _unit_label(prop, unit_no):
    return " · ".join(str(x) for x in (prop, unit_no) if x) or "—"

def _collection_contacts():
    """Contract id -> tenant/contact info used by the collection worklist."""
    out = {}
    for r in q("""SELECT c.id, c.tenant_id, c.start_date, u.property_id,
                         COALESCE(t.name, c.landlord_name, '—') AS party,
                         COALESCE(t.phone, '') AS phone, COALESCE(t.rep_phone, '') AS rep_phone
                  FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                  LEFT JOIN units u ON c.unit_id = u.id"""):
        wa = tenant_wa_number(r)
        out[r["id"]] = {"tenant_id": r["tenant_id"], "start_date": r["start_date"],
                        "property_id": r["property_id"],
                        "party": r["party"], "phone": r["phone"] or r["rep_phone"] or "",
                        "wa": wa if wa_usable(wa) else ""}
    return out

def followup_map():
    out = {}
    try:
        rows = q("SELECT * FROM followup_notes")
    except sqlite3.OperationalError:
        return out
    for r in rows:
        out[r["contract_id"]] = {
            "note": r["note"] or "", "promise_date": r["promise_date"] or "",
            "last_contacted_at": r["last_contacted_at"] or "",
            "reminder_count": int(r["reminder_count"] or 0),
        }
    return out

def save_followup(contract_id, note="", promise_date="", contacted=False, user_id=None):
    c = q1("SELECT id, contract_no FROM contracts WHERE id=?", (contract_id,))
    if not c:
        raise ValueError(t("no_data"))
    promise = ""
    if str(promise_date or "").strip():
        promise = norm_date(str(promise_date).strip())
        if not promise:
            raise ValueError(t("invalid_date"))
    stamp = now()
    con = get_db_connection()
    try:
        prev = con.execute("SELECT last_contacted_at, reminder_count FROM followup_notes WHERE contract_id=?",
                           (contract_id,)).fetchone()
        count = int((prev[1] if prev else 0) or 0) + (1 if contacted else 0)
        last_contact = stamp if contacted else (prev[0] if prev else "")
        con.execute("""INSERT INTO followup_notes(contract_id, note, promise_date, last_contacted_at, reminder_count, created_at, updated_at)
                       VALUES(?,?,?,?,?,?,?)
                       ON CONFLICT(contract_id) DO UPDATE SET note=excluded.note, promise_date=excluded.promise_date,
                         last_contacted_at=excluded.last_contacted_at, reminder_count=excluded.reminder_count,
                         updated_at=excluded.updated_at""",
                    (contract_id, str(note or "").strip(), promise, last_contact, count, stamp, stamp))
        con.commit()
    finally:
        con.close()
    if user_id:
        audit(user_id, "حفظ متابعة تحصيل", c["contract_no"] + (f" · {promise}" if promise else ""))
    return followup_map().get(contract_id, {})

def collection_overview(year=None):
    """Overdue + due-within-7 worklist plus the totals it reconciles against.

    Overdue rows add up exactly to the dashboard overdue figure: without a year that is
    open overdue installments + the overdue part of tenant opening balances; with a fiscal
    year it is year_overdue_total(year). Expense contracts are excluded, rows are sorted
    oldest due date first, and due-today installments stay in the upcoming group.
    """
    today = date.today()
    horizon = today + timedelta(days=7)
    contacts = _collection_contacts()
    followups = followup_map()
    all_rows = all_installment_rows()
    balances = contract_balances(with_carried=True)
    first_open = {}
    for row in all_rows:
        if row["contract_type"] == "مصروف" or row["status"] == "paid":
            continue
        first_open.setdefault(row["contract_id"], row)
    # A positive tenant opening is settled before any installment, so while it is
    # unpaid the contract's installments cannot be collected directly.
    opening_left = {}
    for cid, extra in standing_carried().items():
        b = balances.get(cid)
        if extra > 0 and b is not None and not b["expense"]:
            left = max(D0, extra - b["paid"] - b["discount"])
            if left > Decimal("0.005"):
                opening_left[cid] = left

    def add_row(base, **kw):
        if not isinstance(base, dict):
            base = dict(base)
        cid = base["contract_id"] if "contract_id" in base else base["id"]
        info = contacts.get(cid, {})
        bal = balances.get(cid) or {}
        return {
            "kind": kw.get("kind", "installment"), "contract_id": cid,
            "contract_no": base["contract_no"],
            "tenant_id": kw.get("tenant_id", base.get("tenant_id", info.get("tenant_id"))),
            "party": base.get("party") or info.get("party") or "—",
            "prop": base.get("prop"), "unit_no": base.get("unit_no"),
            "unit": _unit_label(base.get("prop"), base.get("unit_no")),
            "seq": kw.get("seq", base.get("seq")),
            "due_date": kw.get("due_date", base.get("due_date")),
            "amount": kw.get("amount", base.get("amount", D0)),
            "paid": kw.get("paid", base.get("paid", D0)),
            "discount": kw.get("discount", base.get("discount", D0)),
            "remaining": kw.get("remaining", base.get("remaining", D0)),
            "overdue": bool(kw["overdue"]), "days_late": kw.get("days_late", 0),
            "status": kw.get("status", base.get("status", "upcoming")),
            "can_collect": bool(kw.get("can_collect", False)),
            "phone": info.get("phone", ""), "wa": info.get("wa", ""),
            "property_id": info.get("property_id"),
            "followup": followups.get(cid, {}),
            "installment_count": int(bal.get("installments") or 0),
            "contract_remaining": D(bal.get("remaining", kw.get("remaining", base.get("remaining", D0)))),
        }

    rows = []
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
    start_dt = parse_date(fy["start_date"]) if fy else None
    end_dt = parse_date(fy["end_date"]) if fy else None
    if year is None or not fy:
        for row in all_rows:
            if row["contract_type"] == "مصروف" or row["remaining"] <= Decimal("0.005"):
                continue
            due = row["due_dt"]
            if due > horizon:
                continue
            first = first_open.get(row["contract_id"])
            rows.append(add_row(row, overdue=due < today,
                                days_late=max(0, (today - due).days),
                                can_collect=bool(first is not None and first["contract_id"] == row["contract_id"]
                                                 and first["seq"] == row["seq"]
                                                 and first["due_date"] == row["due_date"]
                                                 and row["contract_id"] not in opening_left)))
        for cid, extra in standing_carried().items():
            if extra <= 0:
                continue
            b = balances.get(cid)
            if b is None or b["expense"]:
                continue
            left = max(D0, extra - b["paid"] - b["discount"])
            if left <= Decimal("0.005"):
                continue
            c = q1("""SELECT c.id, c.contract_no, c.tenant_id, c.start_date,
                             COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop, u.unit_no
                      FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                      LEFT JOIN units u ON c.unit_id = u.id LEFT JOIN properties p ON u.property_id = p.id
                      WHERE c.id=?""", (cid,))
            if not c:
                continue
            sd = parse_date(c["start_date"])
            rows.append(add_row(c, kind="opening", seq=None,
                                due_date=(sd - timedelta(days=1)).isoformat() if sd else "",
                                amount=left, paid=D0, remaining=left, overdue=True,
                                days_late=max(0, (today - sd).days) if sd else 0,
                                status="overdue", can_collect=True))
    else:
        if start_dt and start_dt <= today:
            start_s, end_s, today_ = fy["start_date"], fy["end_date"], today_s()
            life = {(r["contract_id"], r["seq"]): r for r in all_rows if r["contract_type"] != "مصروف"}
            contract_sql = """SELECT c.id, c.contract_no, c.tenant_id, c.start_date,
                   COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop, u.unit_no,
                   COALESCE(yo.amount,
                            COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date < ?), 0)
                            - COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.contract_id=c.id AND COALESCE(p.voided,0)=0 AND p.pay_date < ?), 0)
                            - COALESCE((SELECT SUM(d.amount) FROM discounts d WHERE d.contract_id=c.id AND COALESCE(d.voided,0)=0 AND d.discount_date < ?), 0)
                           ) AS opening,
                   COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date BETWEEN ? AND ? AND i.due_date < ?), 0) AS due_past,
                   (COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.contract_id=c.id AND COALESCE(p.voided,0)=0 AND p.pay_date BETWEEN ? AND ? AND p.pay_date <= ?), 0)
                    + COALESCE((SELECT SUM(d.amount) FROM discounts d WHERE d.contract_id=c.id AND COALESCE(d.voided,0)=0 AND d.discount_date BETWEEN ? AND ? AND d.discount_date <= ?), 0)) AS paid_past
            FROM contracts c
            LEFT JOIN tenants t ON c.tenant_id = t.id
            LEFT JOIN units u ON c.unit_id = u.id
            LEFT JOIN properties p ON u.property_id = p.id
            LEFT JOIN year_openings yo ON yo.year=? AND yo.contract_id=c.id
            WHERE c.status != 'ملغي' AND c.contract_type != 'مصروف'
            ORDER BY c.id"""
            for c in q(contract_sql, (start_s, start_s, start_s, start_s, end_s, today_,
                                      start_s, end_s, today_, start_s, end_s, today_, year)):
                opening = D(c["opening"])
                due_past = D(c["due_past"])
                paid_past = D(c["paid_past"])
                open_pos = max(D0, opening)
                available = paid_past + max(D0, -opening)
                if max(D0, open_pos + due_past - available) <= Decimal("0.005"):
                    continue
                rem_avail = available
                paid_open = min(open_pos, rem_avail)
                rem_avail -= paid_open
                open_left = open_pos - paid_open
                life_first = first_open.get(c["id"])
                if open_left > Decimal("0.005"):
                    sd = parse_date(c["start_date"])
                    rows.append(add_row(c, kind="opening", seq=None,
                                        due_date=(sd - timedelta(days=1)).isoformat() if sd else "",
                                        amount=open_left, paid=D0, remaining=open_left, overdue=True,
                                        days_late=max(0, (today - sd).days) if sd else 0,
                                        status="overdue",
                                        can_collect=bool(c["id"] in opening_left
                                                         and abs(open_left - opening_left[c["id"]]) <= Decimal("0.005"))))
                insts = q("""SELECT seq, due_date, amount FROM installments
                             WHERE contract_id=? AND due_date BETWEEN ? AND ? AND due_date < ?
                             ORDER BY due_date, seq""", (c["id"], start_s, end_s, today_))
                for inst in insts:
                    amt = D(inst["amount"])
                    use = min(amt, rem_avail) if rem_avail > 0 else D0
                    rem_avail -= use
                    left = amt - use
                    if left <= Decimal("0.005"):
                        continue
                    lr = life.get((c["id"], inst["seq"]))
                    can = bool(life_first is not None and lr is not None and lr is life_first
                               and lr["due_date"] == inst["due_date"]
                               and abs(lr["remaining"] - left) <= Decimal("0.005")
                               and c["id"] not in opening_left)
                    due_dt = parse_date(inst["due_date"]) or today
                    rows.append(add_row(c, seq=inst["seq"], due_date=inst["due_date"], amount=amt,
                                        paid=use, remaining=left, overdue=True,
                                        days_late=max(0, (today - due_dt).days), status="overdue",
                                        can_collect=can))
        for row in all_rows:
            if row["contract_type"] == "مصروف" or row["remaining"] <= Decimal("0.005"):
                continue
            due = row["due_dt"]
            if due < today or due > horizon:
                continue
            if start_dt and due < start_dt:
                continue
            if end_dt and due > end_dt:
                continue
            first = first_open.get(row["contract_id"])
            rows.append(add_row(row, overdue=False, days_late=0,
                                can_collect=bool(first is not None and first is row
                                                 and row["contract_id"] not in opening_left)))
    rows.sort(key=lambda r: (r["due_date"] or "9999-12-31", r["contract_id"], r["seq"] or 0,
                             0 if r["kind"] == "opening" else 1))
    for r in rows:
        r["opening_first"] = r["kind"] != "opening" and r["contract_id"] in opening_left
    overdue_rows = [r for r in rows if r["overdue"]]
    upcoming_rows = [r for r in rows if not r["overdue"]]
    for r in overdue_rows:
        r["wa_text"] = reminder_message(r) if r["wa"] else ""
    overdue_sum = sum((r["remaining"] for r in overdue_rows), D0)
    opening_total = sum((r["remaining"] for r in overdue_rows if r["kind"] == "opening"), D0)
    overdue_total = overdue_sum if (year is None or not fy) else year_overdue_total(year)
    return {
        "year": year if fy else None, "today": today.isoformat(), "horizon": horizon.isoformat(),
        "rows": rows,
        "overdue_total": overdue_total, "overdue_sum": overdue_sum,
        "upcoming_total": sum((r["remaining"] for r in upcoming_rows), D0),
        "overdue_count": len(overdue_rows), "upcoming_count": len(upcoming_rows),
        "opening_total": opening_total, "has_opening": opening_total > Decimal("0.005"),
    }

AGING_BUCKETS = (("1_30", 1, 30), ("31_60", 31, 60), ("61_90", 61, 90), ("90_plus", 91, None))

def aging_report(year=None):
    """Overdue worklist grouped into 1-30 / 31-60 / 61-90 / 90+ day buckets."""
    ov = collection_overview(year)
    rows = [r for r in ov["rows"] if r["overdue"]]
    buckets = []
    for key, lo, hi in AGING_BUCKETS:
        part = [r for r in rows if r["days_late"] >= lo and (hi is None or r["days_late"] <= hi)]
        buckets.append({"key": key, "label": t(f"aging_{key}"), "count": len(part),
                        "amount": sum((r["remaining"] for r in part), D0)})
    for r in rows:
        for key, lo, hi in AGING_BUCKETS:
            if r["days_late"] >= lo and (hi is None or r["days_late"] <= hi):
                r["bucket"] = key
                r["bucket_label"] = t(f"aging_{key}")
                break
    return {
        "as_of": date.today().isoformat(), "year": ov["year"], "rows": rows,
        "buckets": buckets,
        "total": sum((r["remaining"] for r in rows), D0),
        "count": len(rows),
        "followup_pending": sum(1 for r in rows if (r.get("followup") or {}).get("promise_date")),
    }

def collection_payments(year=None):
    """Non-voided rent payment records for a reporting period; total equals cash_in."""
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
    if year is not None and not fy:
        return {"year": year, "rows": [], "total": D0, "period": report_period_text(year)}
    contacts = _collection_contacts()
    sql = """SELECT p.id, p.contract_id, p.amount, p.pay_date, p.due_date, p.method, p.receipt_no, p.notes,
                    c.contract_no, c.tenant_id, COALESCE(t.name, c.landlord_name, '—') AS party,
                    p2.name AS prop, u.unit_no
             FROM payments p JOIN contracts c ON p.contract_id = c.id
             LEFT JOIN tenants t ON c.tenant_id = t.id
             LEFT JOIN units u ON c.unit_id = u.id
             LEFT JOIN properties p2 ON u.property_id = p2.id
             WHERE COALESCE(p.voided,0)=0 AND COALESCE(c.contract_type,'إيراد') != 'مصروف'"""
    params = []
    if fy:
        sql += " AND p.pay_date BETWEEN ? AND ?"
        params = [fy["start_date"], fy["end_date"]]
    sql += " ORDER BY p.pay_date DESC, p.id DESC"
    out = []
    for r in q(sql, tuple(params)):
        info = contacts.get(r["contract_id"], {})
        out.append({
            "id": r["id"], "contract_id": r["contract_id"], "contract_no": r["contract_no"],
            "tenant_id": r["tenant_id"], "party": r["party"], "prop": r["prop"], "unit_no": r["unit_no"],
            "unit": _unit_label(r["prop"], r["unit_no"]), "amount": D(r["amount"]),
            "pay_date": r["pay_date"], "due_date": r["due_date"], "method": r["method"],
            "method_label": t_option(r["method"]), "receipt_no": r["receipt_no"], "notes": r["notes"],
            "wa": info.get("wa", ""),
        })
    return {"year": year if fy else None, "rows": out,
            "total": sum((r["amount"] for r in out), D0),
            "period": report_period_text(year if fy else None)}

def reminder_message(row, lang=None):
    """Default WhatsApp reminder text in the UI language, using app currency/date formatting."""
    key = "wa_reminder_msg"
    lang = lang or CURRENT_LANG
    tpl = TRANSLATIONS.get(lang, TRANSLATIONS["ar"]).get(key, TRANSLATIONS["ar"][key])
    due = row.get("due_date") or ""
    if row.get("kind") == "opening":
        due = ""
    unit = row.get("unit") or _unit_label(row.get("prop"), row.get("unit_no"))
    party = row.get("party") or "—"
    amount = fmt_money(D(row.get("remaining") or row.get("amount") or 0))
    if lang == "ar":
        if not due:
            tpl = tpl.replace(" مستحق السداد بتاريخ {due_date}", " مستحق السداد").replace(" was due on {due_date}", "")
        due_label = due or ""
    else:
        if not due:
            tpl = tpl.replace(", was due on {due_date}", "")
        due_label = due or ""
    return (tpl.replace("{party}", party).replace("{unit}", unit)
               .replace("{contract_no}", str(row.get("contract_no") or "—"))
               .replace("{amount}", amount).replace("{due_date}", due_label))

def whatsapp_url(number, text):
    from urllib.parse import quote
    return f"https://wa.me/{number}?text={quote(text or '')}"

def tenant_wa_usable(tenant):
    number = tenant_wa_number(tenant)
    return number if wa_usable(number) else ""

def tenant_account(tenant_id, year=None):
    """Tenant account page data; balance figures come from scoped_report (statement source)."""
    tenant = q1("SELECT * FROM tenants WHERE id=?", (tenant_id,))
    if not tenant:
        raise ValueError(t("no_data"))
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
    use_year = year if fy else None
    rep = scoped_report("tenant", tenant_id, use_year)
    contacts = _collection_contacts()
    inst_rows = all_installment_rows(tenant_id=tenant_id)
    first_open = {}
    for row in inst_rows:
        if row["contract_type"] == "مصروف" or row["status"] == "paid":
            continue
        first_open.setdefault(row["contract_id"], row)
    carrier_id = tenant_carrier_map().get(tenant_id)
    balances = contract_balances()
    extra = standing_carried().get(carrier_id, D0) if carrier_id else D0
    opening_overdue = D0
    if carrier_id and extra > 0:
        b = balances.get(carrier_id)
        if b is not None and not b["expense"]:
            opening_overdue = max(D0, extra - b["paid"] - b["discount"])
    scope_ids = [ln["id"] for ln in rep["lines"]]
    contracts_out = []
    for ln in rep["lines"]:
        contracts_out.append({
            "id": ln["id"], "contract_no": ln["contract_no"],
            "contract_type": ln["contract_type"], "type_label": t_type(ln["contract_type"]),
            "expense": ln["contract_type"] == "مصروف",
            "status": ln["status"], "status_label": t_status(ln["status"]),
            "start_date": ln["start_date"], "end_date": ln["end_date"],
            "prop": ln["prop_name"], "unit_no": ln["unit_no"],
            "unit": _unit_label(ln["prop_name"], ln["unit_no"]),
            "net": ln["net"], "vat": ln["vat"], "total": ln["total"],
            "paid": ln["paid"], "discount": ln["discount"], "remaining": ln["remaining"],
            "credit": ln["credit"], "overdue": ln["overdue"],
            "carried": ln["carried"],
        })
    installments = []
    for r in inst_rows:
        info = contacts.get(r["contract_id"], {})
        installments.append({
            "contract_id": r["contract_id"], "contract_no": r["contract_no"],
            "contract_type": r["contract_type"], "expense": r["contract_type"] == "مصروف",
            "prop": r["prop"], "unit_no": r["unit_no"],
            "unit": _unit_label(r["prop"], r["unit_no"]),
            "seq": r["seq"], "due_date": r["due_date"], "amount": r["amount"],
            "paid": r["paid"], "discount": r["discount"], "remaining": r["remaining"], "status": r["status"],
            "overdue": r["status"] == "overdue", "days_late": r["days_late"],
            "can_collect": bool(first_open.get(r["contract_id"]) is r)
                           and not (r["contract_id"] == carrier_id and opening_overdue > Decimal("0.005")),
            "opening_first": bool(r["contract_id"] == carrier_id and opening_overdue > Decimal("0.005")
                                  and r["status"] != "paid"),
            "wa": info.get("wa", ""),
            "wa_text": reminder_message({**r, "party": tenant["name"]}) if (r["status"] != "paid" and info.get("wa")) else "",
        })
    pays = []
    for r in q("""SELECT p.id, p.contract_id, p.amount, p.pay_date, p.due_date, p.method, p.receipt_no,
                         p.notes, COALESCE(p.voided,0) AS voided, p.void_reason, p.created_at,
                         c.contract_no, COALESCE(t.name, c.landlord_name, '—') AS party,
                         p2.name AS prop, u.unit_no
                  FROM payments p JOIN contracts c ON p.contract_id = c.id
                  LEFT JOIN tenants t ON c.tenant_id = t.id
                  LEFT JOIN units u ON c.unit_id = u.id
                  LEFT JOIN properties p2 ON u.property_id = p2.id
                  WHERE c.tenant_id=? ORDER BY p.pay_date, p.id""", (tenant_id,)):
        if r["contract_id"] not in scope_ids:
            continue
        info = contacts.get(r["contract_id"], {})
        pays.append({
            "id": r["id"], "contract_id": r["contract_id"], "contract_no": r["contract_no"],
            "unit": _unit_label(r["prop"], r["unit_no"]), "amount": D(r["amount"]),
            "pay_date": r["pay_date"], "due_date": r["due_date"], "method": r["method"],
            "method_label": t_option(r["method"]), "receipt_no": r["receipt_no"],
            "notes": r["notes"], "voided": bool(r["voided"]), "void_reason": r["void_reason"],
            "created_at": r["created_at"], "wa": info.get("wa", ""),
        })
    discounts = []
    for r in q("""SELECT d.id, d.contract_id, d.amount, d.discount_date, d.reason, d.notes,
                         COALESCE(d.voided,0) AS voided, d.void_reason, d.created_at,
                         c.contract_no, p2.name AS prop, u.unit_no
                  FROM discounts d JOIN contracts c ON d.contract_id = c.id
                  LEFT JOIN units u ON c.unit_id = u.id
                  LEFT JOIN properties p2 ON u.property_id = p2.id
                  WHERE c.tenant_id=? ORDER BY d.discount_date, d.id""", (tenant_id,)):
        if r["contract_id"] not in scope_ids:
            continue
        discounts.append({
            "id": r["id"], "contract_id": r["contract_id"], "contract_no": r["contract_no"],
            "unit": _unit_label(r["prop"], r["unit_no"]), "amount": D(r["amount"]),
            "discount_date": r["discount_date"], "reason": r["reason"] or "",
            "notes": r["notes"] or "", "voided": bool(r["voided"]),
            "void_reason": r["void_reason"], "created_at": r["created_at"],
        })
    number = tenant_wa_usable(tenant)
    opening_bal = D(tenant["opening_balance"]) if tenant["opening_balance"] not in (None, "") else D0
    carrier_ln = next((ln for ln in contracts_out if ln["id"] == carrier_id), None)
    opening_wa_text = ""
    if number and opening_overdue > Decimal("0.005"):
        opening_wa_text = reminder_message({
            "kind": "opening", "party": tenant["name"], "contract_no": carrier_ln["contract_no"] if carrier_ln else "",
            "unit": carrier_ln["unit"] if carrier_ln else "", "prop": carrier_ln["prop"] if carrier_ln else "",
            "unit_no": carrier_ln["unit_no"] if carrier_ln else "", "remaining": opening_overdue,
        })
    return {
        "tenant_id": tenant_id, "name": tenant["name"] or "—",
        "phone": tenant["phone"] or tenant["rep_phone"] or "",
        "wa": number, "wa_usable": bool(number),
        "opening_balance": opening_bal, "has_opening": abs(opening_bal) >= Decimal("0.005"),
        "opening_overdue": opening_overdue, "opening_wa_text": opening_wa_text,
        "carrier_contract_id": carrier_id if extra > 0 or opening_bal > 0 else None,
        "year": use_year, "period": report_period_text(use_year),
        "has_period": rep["has_period"],
        "balance": {"total": rep["total"], "paid": rep["paid"], "discount": rep["discount"],
                    "remaining": rep["remaining"],
                    "credit": rep["credit"], "overdue": rep["overdue"],
                    "carried": rep["carried"], "standing": rep["standing"]},
        "contracts": contracts_out, "installments": installments, "payments": pays,
        "discounts": discounts,
    }

def report_period(year=None, start_s=None, end_s=None):
    """Fiscal-year window, unless explicit from/to dates are given."""
    if (start_s or "").strip() or (end_s or "").strip():
        return parse_date(start_s), parse_date(end_s)
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
    if not fy:
        return None, None
    return parse_date(fy["start_date"]), parse_date(fy["end_date"])

def report_period_text(year=None, start_s=None, end_s=None):
    if start_s or end_s:
        lo, hi = start_s or "…", end_s or "…"
        return f"من {lo} إلى {hi}" if CURRENT_LANG == "ar" else f"{lo} → {hi}"
    return str(year) if year is not None else t("all_years")

def _standing_openings(con=None):
    """standing_carried() against an existing connection when given."""
    if con is not None:
        con.row_factory = sqlite3.Row
        read = con.execute
    else:
        read = q
    carriers = {}
    for r in read("SELECT id, tenant_id, status FROM contracts WHERE tenant_id IS NOT NULL AND (contract_type='إيراد' OR contract_type IS NULL) ORDER BY id DESC"):
        cur = carriers.get(r["tenant_id"])
        if cur is None or (cur[1] == "ملغي" and r["status"] != "ملغي"):
            carriers[r["tenant_id"]] = (r["id"], r["status"])
    out = {}
    for tid, (cid, status) in carriers.items():
        if status == "ملغي":
            continue
        row = next(iter(read("SELECT opening_balance FROM tenants WHERE id=?", (tid,))), None)
        if not row or row["opening_balance"] in (None, ""):
            continue
        bal = D(row["opening_balance"])
        if abs(bal) >= Decimal("0.005"):
            out[cid] = bal
    return out

def standing_carried():
    """Tenant opening balances folded into their carrier contract, keyed by contract id.

    This money belongs to no contract, so every contract-level figure (reports, statements,
    tiles, dashboard) has to add it on top of the contract total — exactly once.
    """
    return _standing_openings()

def contract_balances(with_carried=False):
    """Whole-contract net/VAT/total/paid/remaining/credit/overdue keyed by contract id.

    with_carried folds each carrier contract's standing opening balance into
    remaining/credit/overdue and exposes it as "carried".
    """
    out = {}
    for r in q("""SELECT c.id, c.rent, c.apply_vat, c.vat_inclusive, c.vat_rate, c.contract_type,
                         (SELECT COUNT(*) FROM installments i WHERE i.contract_id=c.id) AS installments
                  FROM contracts c"""):
        net, vat, total = contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])
        out[r["id"]] = {"net": net, "vat": vat, "total": total, "paid": D0,
                        "discount": D0, "remaining": total, "credit": D0, "overdue": D0,
                        "installments": r["installments"] or 0, "open_installments": 0,
                        "expense": r["contract_type"] == "مصروف"}
    for r in q("SELECT contract_id, SUM(amount) AS s FROM payments WHERE COALESCE(voided,0)=0 GROUP BY contract_id"):
        b = out.get(r["contract_id"])
        if b is None: continue
        b["paid"] = D(r["s"])
    for r in q("SELECT contract_id, SUM(amount) AS s FROM discounts WHERE COALESCE(voided,0)=0 GROUP BY contract_id"):
        b = out.get(r["contract_id"])
        if b is None: continue
        b["discount"] = D(r["s"])
    for b in out.values():
        b["remaining"] = max(D0, b["total"] - b["paid"] - b["discount"])
        b["credit"] = max(D0, b["paid"] + b["discount"] - b["total"])
    for i in all_installment_rows():
        b = out.get(i["contract_id"])
        if b is None: continue
        if i["remaining"] > Decimal("0.005"):
            b["open_installments"] += 1
        if i["status"] == "overdue" and not b["expense"]:
            b["overdue"] += i["remaining"]
    if with_carried:
        for cid, extra in standing_carried().items():
            b = out.get(cid)
            if b is None:
                continue
            due = b["total"] + extra
            b["carried"] = extra
            b["remaining"] = max(D0, due - b["paid"] - b["discount"])
            b["credit"] = max(D0, b["paid"] + b["discount"] - due)
            if extra > 0:
                b["overdue"] += max(D0, extra - b["paid"] - b["discount"])
    return out

def standing_overdue():
    """Overdue part of the standing opening balances (the Balance page's opening_left)."""
    out = D0
    balances = contract_balances()
    for cid, extra in standing_carried().items():
        b = balances.get(cid)
        if b is None or b["expense"] or extra <= 0:
            continue
        out += max(D0, extra - b["paid"] - b["discount"])
    return out

def carried_openings(start_dt, year=None):
    """Signed balance carried into a period starting at start_dt, keyed by contract id."""
    if start_dt is None: return {}
    carry_date = (start_dt - timedelta(days=1)).isoformat()
    stored = {}
    if year is not None:
        stored = {r["contract_id"]: D(r["amount"])
                  for r in q("SELECT contract_id, amount FROM year_openings WHERE year=?", (year,))}
    carriers = tenant_carrier_map()
    out = {}
    for c in q("SELECT id, tenant_id, contract_type FROM contracts WHERE status != 'ملغي'"):
        if c["id"] in stored:
            amount = stored[c["id"]]
        else:
            amount = contract_carry_amount(c["id"], carry_date)
            if c["contract_type"] != "مصروف" and c["tenant_id"] and carriers.get(c["tenant_id"]) == c["id"]:
                tn = q1("SELECT opening_balance FROM tenants WHERE id=?", (c["tenant_id"],))
                if tn: amount += D(tn["opening_balance"])
        if abs(amount) >= Decimal("0.005"):
            out[c["id"]] = amount
    return out

def scoped_report(kind="summary", scope_id=None, year=None, start_s=None, end_s=None):
    """Whole-contract figures for a tenant/property/contract; the period only limits the payments ledger."""
    p_from, p_to = report_period(year, start_s, end_s)
    openings = carried_openings(p_from, year if not (start_s or end_s) else None)
    balances = contract_balances(with_carried=True)
    rep = {"lines": [], "pays": [], "discounts": [], "total": D0, "paid": D0, "discount": D0,
           "remaining": D0, "credit": D0, "overdue": D0,
           "carried": D0, "standing": D0, "has_period": p_from is not None}
    in_scope = set()
    for r in q("""SELECT c.id, c.contract_no, c.contract_type, c.status, c.start_date, c.end_date,
                         c.tenant_id, u.unit_no, u.property_id AS prop_id, p.name AS prop_name,
                         COALESCE(t.name, c.landlord_name, '—') AS party
                  FROM contracts c
                  LEFT JOIN tenants t ON c.tenant_id = t.id
                  LEFT JOIN units u ON c.unit_id = u.id
                  LEFT JOIN properties p ON u.property_id = p.id
                  ORDER BY c.id"""):
        if r["status"] == "ملغي": continue
        if kind == "tenant" and r["tenant_id"] != scope_id: continue
        if kind == "property" and r["prop_id"] != scope_id: continue
        if kind == "contract" and r["id"] != scope_id: continue
        b = balances.get(r["id"])
        if b is None: continue
        in_scope.add(r["id"])
        line = dict(r); line.update(b)
        line["opening"] = openings.get(r["id"], D0)
        line["carried"] = b.get("carried", D0)
        rep["lines"].append(line)
        rep["carried"] += line["opening"]
        rep["standing"] += line["carried"]
        for key in ("total", "paid", "discount", "remaining", "credit", "overdue"):
            rep[key] += line[key]
    pays = []
    for p in q("""SELECT p.id, p.contract_id, p.amount, p.pay_date, p.method, p.receipt_no,
                         c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—') AS party
                  FROM payments p JOIN contracts c ON p.contract_id = c.id
                  LEFT JOIN tenants t ON c.tenant_id = t.id
                  WHERE COALESCE(p.voided,0)=0 ORDER BY p.pay_date, p.id"""):
        if p["contract_id"] not in in_scope: continue
        pd = parse_date(p["pay_date"])
        if p_from and (pd is None or pd < p_from): continue
        if p_to and (pd is None or pd > p_to): continue
        pays.append(p)
    rep["pays"] = pays
    discounts = []
    for p in q("""SELECT d.id, d.contract_id, d.amount, d.discount_date, d.reason, d.notes,
                         c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—') AS party
                  FROM discounts d JOIN contracts c ON d.contract_id = c.id
                  LEFT JOIN tenants t ON c.tenant_id = t.id
                  WHERE COALESCE(d.voided,0)=0 ORDER BY d.discount_date, d.id"""):
        if p["contract_id"] not in in_scope: continue
        pd = parse_date(p["discount_date"])
        if p_from and (pd is None or pd < p_from): continue
        if p_to and (pd is None or pd > p_to): continue
        discounts.append(p)
    rep["discounts"] = discounts
    return rep

def refresh_unit_status(unit_id, con=None):
    if not unit_id: return
    own = con is None
    if own:
        con = get_db_connection()
        con.row_factory = sqlite3.Row
    try:
        u = con.execute("SELECT status FROM units WHERE id=?", (unit_id,)).fetchone()
        if not u: return
        active = con.execute("SELECT 1 FROM contracts WHERE unit_id=? AND status IN ('نشط','مجدد') AND (contract_type='إيراد' OR contract_type IS NULL)", (unit_id,)).fetchone()
        # Only "مؤجرة" is tracked automatically; maintenance/reserved are manual choices and outrank it.
        if active:
            new = u["status"] if u["status"] in ("تحت الصيانة", "محجوزة") else "مؤجرة"
        else:
            new = "شاغرة" if u["status"] == "مؤجرة" else u["status"]
        if new != u["status"]:
            con.execute("UPDATE units SET status=? WHERE id=?", (new, unit_id))
        if own: con.commit()
    except Exception:
        if own: con.rollback()
        raise
    finally:
        if own: con.close()

# ============================================================
#  Excel / CSV: قراءة وكتابة بدون مكتبات خارجية
# ============================================================
XLSX_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XLSX_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XLSX_CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"

def _xq(tag):
    return f"{{{XLSX_NS}}}{tag}"

def _xml_escape(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))

def _xlsx_clean(value):
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)

def xlsx_col_letter(n):
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out

def _xlsx_sheet_name(name, used):
    base = re.sub(r"[\[\]:*?/\\]", " ", str(name or "Sheet")).strip() or "Sheet"
    base = base[:31]
    candidate, n = base, 2
    while candidate.casefold() in used:
        suffix = f" ({n})"
        candidate = base[:31 - len(suffix)] + suffix
        n += 1
    used.add(candidate.casefold())
    return candidate

def _xlsx_widths(headers, rows):
    widths = []
    for i, head in enumerate(headers):
        best = len(str(head))
        for row in rows[:300]:
            if i < len(row):
                cell = str("" if row[i] is None else row[i])
                best = max(best, max((len(part) for part in cell.split("\n")), default=0))
        widths.append(min(max(best + 2, 10), 45))
    return widths

def _xlsx_cell(ref, value, style=None):
    attrs = f'r="{ref}"' + (f' s="{style}"' if style is not None else "")
    if value is None or value == "":
        return f"<c {attrs}/>"
    if isinstance(value, bool):
        value = 1 if value else 0
    if isinstance(value, (int, float, Decimal)):
        try:
            num = float(value)
            if num == num and abs(num) != float("inf"):
                text = str(value) if isinstance(value, int) else str(num)
                return f"<c {attrs}><v>{text}</v></c>"
        except (TypeError, ValueError, OverflowError):
            pass
    return f'<c {attrs} t="inlineStr"><is><t xml:space="preserve">{_xml_escape(_xlsx_clean(value))}</t></is></c>'

def _xlsx_sheet_xml(headers, rows):
    rtl = ' rightToLeft="1"' if CURRENT_LANG == "ar" else ""
    cols = "".join(
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(_xlsx_widths(headers, rows), 1))
    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<worksheet xmlns="{XLSX_NS}">',
        f'<sheetViews><sheetView workbookViewId="0"{rtl}>'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>',
        '<sheetFormatPr defaultRowHeight="15"/>',
    ]
    if cols: parts.append(f"<cols>{cols}</cols>")
    parts.append("<sheetData>")
    head_cells = "".join(_xlsx_cell(f"{xlsx_col_letter(i)}1", h, 1) for i, h in enumerate(headers, 1))
    parts.append(f'<row r="1">{head_cells}</row>')
    for rn, row in enumerate(rows, 2):
        cells = "".join(
            _xlsx_cell(f"{xlsx_col_letter(ci)}{rn}", row[ci - 1] if ci - 1 < len(row) else "")
            for ci in range(1, len(headers) + 1))
        parts.append(f'<row r="{rn}">{cells}</row>')
    parts.append("</sheetData></worksheet>")
    return "".join(parts)

XLSX_STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    f'<styleSheet xmlns="{XLSX_NS}">'
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
    '<fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills>'
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    '</styleSheet>'
)

def write_xlsx(path, sheets):
    prepared, used = [], set()
    for name, headers, rows in sheets:
        headers = ["" if h is None else str(h) for h in headers]
        if not headers: continue
        prepared.append((_xlsx_sheet_name(name, used), headers, [tuple(r) for r in rows]))
    if not prepared: raise ValueError(t("no_data"))
    n = len(prepared)
    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, n + 1))
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Types xmlns="{XLSX_CT_NS}">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        f'{overrides}'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>')
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{XLSX_PKG_REL_NS}">'
        f'<Relationship Id="rId1" Type="{XLSX_REL_NS}/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>')
    wb_sheets = "".join(
        f'<sheet name="{_xml_escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, (name, _, _) in enumerate(prepared, 1))
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{XLSX_NS}" xmlns:r="{XLSX_REL_NS}">'
        f'<sheets>{wb_sheets}</sheets></workbook>')
    wb_rels = "".join(
        f'<Relationship Id="rId{i}" Type="{XLSX_REL_NS}/worksheet" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, n + 1))
    wb_rels += f'<Relationship Id="rId{n + 1}" Type="{XLSX_REL_NS}/styles" Target="styles.xml"/>'
    wb_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               f'<Relationships xmlns="{XLSX_PKG_REL_NS}">{wb_rels}</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/styles.xml", XLSX_STYLES)
        for i, (_, headers, rows) in enumerate(prepared, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _xlsx_sheet_xml(headers, rows))

def _xlsx_decode(raw):
    for enc in ("utf-8-sig", "cp1256", "cp1252", "latin-1"):
        try: return raw.decode(enc)
        except UnicodeDecodeError: continue
    return raw.decode("utf-8", "replace")

def read_csv_rows(path):
    with open(path, "rb") as f:
        text = _xlsx_decode(f.read())
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [[("" if c is None else str(c).strip()) for c in row]
            for row in csv.reader(io.StringIO(text), dialect)]

def _xlsx_col_index(ref):
    n = 0
    for ch in str(ref or ""):
        if "A" <= ch <= "Z": n = n * 26 + ord(ch) - 64
        elif "a" <= ch <= "z": n = n * 26 + ord(ch) - 96
        else: break
    return max(n - 1, 0)

def _xlsx_has_time_format(code):
    plain = re.sub(r'"[^"]*"', "", str(code or "").lower())
    plain = re.sub(r"\[[^\]]*\]", "", plain)
    return bool(re.search(r"[ymdhs]", plain))

def _xlsx_date_styles(z, names):
    if "xl/styles.xml" not in names: return set()
    try: root = ET.fromstring(z.read("xl/styles.xml"))
    except ET.ParseError: return set()
    custom = {}
    for fmt in root.iter(_xq("numFmt")):
        try: custom[int(fmt.get("numFmtId"))] = fmt.get("formatCode") or ""
        except (TypeError, ValueError): continue
    builtin = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 48)) | set(range(50, 59))
    styles = set()
    xfs = root.find(_xq("cellXfs"))
    if xfs is not None:
        for i, xf in enumerate(xfs.findall(_xq("xf"))):
            try: nid = int(xf.get("numFmtId") or 0)
            except (TypeError, ValueError): nid = 0
            if nid in builtin or (nid in custom and _xlsx_has_time_format(custom[nid])):
                styles.add(str(i))
    return styles

def _xlsx_cell_value(cell, shared, date_styles, date_offset=0):
    kind = cell.get("t")
    if kind == "inlineStr":
        node = cell.find(_xq("is"))
        return "".join(x.text or "" for x in node.iter(_xq("t"))) if node is not None else ""
    if kind == "s":
        v = cell.find(_xq("v"))
        try: return shared[int(v.text)]
        except (AttributeError, TypeError, ValueError, IndexError): return ""
    v = cell.find(_xq("v"))
    if v is None or v.text is None: return ""
    text = v.text.strip()
    if kind == "b": return "1" if text == "1" else "0"
    if kind in ("str", "e"): return text if kind == "str" else ""
    if cell.get("s") in date_styles:
        try: serial = float(text)
        except (TypeError, ValueError): return text
        if 1 <= serial < 2958466:
            try: return (date(1899, 12, 30) + timedelta(days=int(serial) + date_offset)).isoformat()
            except (OverflowError, ValueError): return text
    return text

def _xlsx_sheet_path(z, names, workbook):
    if workbook is not None:
        sheets = workbook.find(_xq("sheets"))
        sheet = sheets.find(_xq("sheet")) if sheets is not None else None
        rid = sheet.get(f"{{{XLSX_REL_NS}}}id") if sheet is not None else None
        rel_path = "xl/_rels/workbook.xml.rels"
        if rid and rel_path in names:
            try: rels = ET.fromstring(z.read(rel_path))
            except ET.ParseError: rels = None
            if rels is not None:
                for rel in rels:
                    if rel.get("Id") != rid or not rel.get("Target"): continue
                    target = rel.get("Target").lstrip("/")
                    if not target.startswith("xl/"):
                        target = posixpath.normpath(posixpath.join("xl", target))
                    if target in names: return target
    if "xl/worksheets/sheet1.xml" in names: return "xl/worksheets/sheet1.xml"
    found = sorted(n for n in names if n.startswith("xl/worksheets/") and n.endswith(".xml"))
    if not found: raise ValueError(t("import_bad_file") % "worksheet")
    return found[0]

def read_xlsx_rows(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            try: root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            except ET.ParseError: root = None
            if root is not None:
                for si in root.findall(_xq("si")):
                    shared.append("".join(x.text or "" for x in si.iter(_xq("t"))))
        workbook, date_offset = None, 0
        if "xl/workbook.xml" in names:
            try: workbook = ET.fromstring(z.read("xl/workbook.xml"))
            except ET.ParseError: workbook = None
            if workbook is not None:
                prop = workbook.find(_xq("workbookPr"))
                if prop is not None and str(prop.get("date1904", "")).lower() in ("1", "true"):
                    date_offset = 1462
        date_styles = _xlsx_date_styles(z, names)
        sheet_path = _xlsx_sheet_path(z, names, workbook)
        try: sheet = ET.fromstring(z.read(sheet_path))
        except ET.ParseError as e: raise ValueError(t("import_bad_file") % e)
        out = []
        for row in sheet.iter(_xq("row")):
            values = []
            for cell in row.findall(_xq("c")):
                idx = _xlsx_col_index(cell.get("r"))
                while len(values) <= idx: values.append("")
                values[idx] = _xlsx_cell_value(cell, shared, date_styles, date_offset)
            out.append(values)
        return out

def read_table_file(path):
    ext = os.path.splitext(str(path))[1].lower()
    if ext in (".xlsx", ".xlsm"): return read_xlsx_rows(path)
    if ext in (".csv", ".txt", ".tsv"): return read_csv_rows(path)
    raise ValueError(t("import_bad_file") % ext)

# ============================================================
#  استيراد البيانات من CSV / Excel
# ============================================================
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

def header_key(value):
    text = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    text = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", text)
    text = (text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
            .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي"))
    return re.sub(r"[^0-9a-z\u0600-\u06ff]+", "", text)

def name_key(value):
    return " ".join(str(value or "").strip().split()).casefold()

IMPORT_TABLES = ("properties", "units", "tenants", "contracts", "payments", "tickets", "opening_balances")

IMPORT_TABLE_FIELDS = {
    "properties": {
        "required": ("name",),
        "fields": [
            ("name", ("اسم العقار", "العقار", "الاسم", "اسم"), ("property name", "property", "name")),
            ("type", ("نوع العقار", "النوع"), ("property type", "type")),
            ("address", ("العنوان",), ("address",)),
            ("city", ("المدينة",), ("city",)),
            ("region", ("المنطقة", "الحي"), ("region", "district")),
            ("notes", ("ملاحظات", "الملاحظات"), ("notes", "note")),
        ],
    },
    "units": {
        "required": ("property", "unit_no"),
        "fields": [
            ("property", ("العقار", "اسم العقار", "المبنى"), ("property", "property name", "building")),
            ("unit_no", ("رقم الوحدة", "الوحدة"), ("unit no", "unit_no", "unit number", "unit")),
            ("floor", ("الطابق",), ("floor",)),
            ("area", ("المساحة", "المساحة (م²)", "مساحة الوحدة"), ("area", "size", "sqm")),
            ("bedrooms", ("الغرف", "عدد الغرف"), ("bedrooms", "rooms", "bed rooms")),
            ("bathrooms", ("الحمامات", "عدد الحمامات"), ("bathrooms", "baths", "bath rooms")),
            ("rent", ("الإيجار", "قيمة الإيجار", "المبلغ"), ("rent", "amount", "price")),
            ("status", ("الحالة",), ("status",)),
            ("notes", ("ملاحظات", "الملاحظات"), ("notes", "note")),
        ],
    },
    "tenants": {
        "required": ("name",),
        "fields": [
            ("name", ("اسم المستأجر", "الاسم", "المستأجر"), ("tenant name", "name", "tenant")),
            ("tenant_type", ("نوع المستأجر", "النوع"), ("tenant type", "type")),
            ("representative", ("اسم الممثل", "الممثل", "ممثل المستأجر"), ("representative", "rep name", "agent")),
            ("rep_phone", ("جوال الممثل", "هاتف الممثل"), ("rep phone", "representative phone")),
            ("rep_id_no", ("هوية الممثل", "رقم هوية الممثل"), ("rep id no", "representative id")),
            ("id_no", ("رقم الهوية", "الهوية", "رقم الهوية الوطنية"), ("id no", "id_no", "id number", "national id", "iqama")),
            ("phone", ("الجوال", "الهاتف", "رقم الجوال"), ("phone", "mobile", "phone number")),
            ("email", ("البريد", "البريد الإلكتروني"), ("email", "e-mail")),
            ("address", ("العنوان",), ("address",)),
            ("work", ("جهة العمل", "العمل", "الشركة"), ("work", "employer", "company")),
            ("opening_balance", ("رصيد سابق", "الرصيد السابق", "رصيد افتتاحي"), ("opening balance", "opening_balance", "previous balance")),
            ("notes", ("ملاحظات", "الملاحظات"), ("notes", "note")),
        ],
    },
    "contracts": {
        "required": ("contract_no", "unit_no", "start_date", "rent"),
        "fields": [
            ("contract_no", ("رقم العقد", "رقم عقد الإيجار", "العقد"), ("contract no", "contract_no", "contract number", "contract")),
            ("property", ("العقار", "اسم العقار", "المبنى"), ("property", "property name", "building")),
            ("unit_no", ("رقم الوحدة", "الوحدة"), ("unit no", "unit_no", "unit number", "unit")),
            ("tenant", ("المستأجر", "اسم المستأجر"), ("tenant", "tenant name")),
            ("start_date", ("تاريخ البداية", "تاريخ البدء", "من تاريخ"), ("start date", "start_date", "from")),
            ("end_date", ("تاريخ النهاية", "تاريخ الانتهاء", "إلى تاريخ"), ("end date", "end_date", "to")),
            ("rent", ("قيمة الإيجار", "الإيجار", "المبلغ"), ("rent", "amount", "value")),
            ("cycle", ("دورة السداد", "الدورة", "دورة الدفع"), ("cycle", "payment cycle", "frequency")),
            ("due_timing", ("موعد استحقاق الدفعة", "موعد الدفع"), ("due timing", "due_timing", "payment timing")),
            ("deposit", ("التأمين", "مبلغ التأمين"), ("deposit", "security deposit")),
            ("status", ("الحالة",), ("status",)),
            ("apply_vat", ("تطبيق ضريبة القيمة المضافة", "ضريبة القيمة المضافة"), ("apply vat", "apply_vat", "vat")),
            ("vat_inclusive", ("نوع الضريبة", "شامل الضريبة"), ("vat type", "vat_inclusive", "vat inclusive")),
            ("vat_rate", ("نسبة الضريبة", "نسبة الضريبة %"), ("vat rate", "vat_rate", "vat %")),
            ("contract_type", ("نوع العقد", "النوع"), ("contract type", "contract_type", "type")),
            ("landlord_name", ("اسم المالك", "المالك"), ("landlord name", "landlord", "owner")),
            ("notes", ("ملاحظات", "الملاحظات"), ("notes", "note")),
        ],
    },
    "payments": {
        "required": ("contract_no", "amount", "pay_date"),
        "fields": [
            ("contract_no", ("رقم العقد", "العقد"), ("contract no", "contract_no", "contract number", "contract")),
            ("amount", ("المبلغ", "مبلغ الدفعة"), ("amount", "payment amount", "value")),
            ("pay_date", ("تاريخ الدفع", "تاريخ السداد", "التاريخ"), ("payment date", "pay date", "pay_date", "date")),
            ("due_date", ("تاريخ الاستحقاق", "الاستحقاق"), ("due date", "due_date")),
            ("method", ("طريقة الدفع", "طريقة السداد"), ("method", "payment method")),
            ("receipt_no", ("رقم السند", "السند", "رقم الإيصال"), ("receipt no", "receipt_no", "receipt number", "receipt")),
            ("notes", ("ملاحظات", "الملاحظات"), ("notes", "note")),
            ("voided", ("ملغاة", "ملغي"), ("voided", "void", "cancelled")),
            ("void_reason", ("سبب الإلغاء",), ("void reason", "void_reason")),
        ],
    },
    "opening_balances": {
        "required": ("tenant", "opening_balance"),
        "fields": [
            ("tenant", ("المستأجر", "اسم المستأجر", "المستاجر"), ("tenant", "tenant name")),
            ("opening_balance", ("الرصيد الافتتاحي", "رصيد سابق", "الرصيد السابق", "المبلغ", "الرصيد"), ("opening balance", "opening_balance", "balance", "amount")),
        ],
    },
    "tickets": {
        "required": ("unit_no", "description"),
        "fields": [
            ("ticket_no", ("رقم التذكرة", "التذكرة"), ("ticket no", "ticket_no", "ticket number", "ticket")),
            ("property", ("العقار", "اسم العقار", "المبنى"), ("property", "property name", "building")),
            ("unit_no", ("رقم الوحدة", "الوحدة"), ("unit no", "unit_no", "unit number", "unit")),
            ("tenant", ("المستأجر", "اسم المستأجر"), ("tenant", "tenant name")),
            ("issue_type", ("نوع المشكلة", "نوع الصيانة", "النوع"), ("issue type", "issue_type", "type", "category")),
            ("description", ("الوصف", "المشكلة", "تفاصيل المشكلة"), ("description", "issue", "details")),
            ("priority", ("الأولوية",), ("priority",)),
            ("status", ("الحالة",), ("status",)),
            ("assigned_to", ("الفني", "الفني/المقاول", "المسؤول"), ("assigned to", "assigned_to", "technician", "contractor")),
            ("est_cost", ("التكلفة التقديرية", "التكلفة المتوقعة"), ("estimated cost", "est_cost", "est cost")),
            ("act_cost", ("التكلفة الفعلية", "التكلفة"), ("actual cost", "act_cost", "act cost", "cost")),
        ],
    },
}

def _option_map(*pairs):
    return {header_key(source): target for source, target in pairs}

IMPORT_VALUE_MAPS = {
    "property_type": _option_map(
        ("عمارة سكنية", "عمارة سكنية"), ("عماره سكنيه", "عمارة سكنية"), ("سكني", "عمارة سكنية"),
        ("residential building", "عمارة سكنية"), ("residential", "عمارة سكنية"),
        ("مجمع سكني", "مجمع سكني"), ("مجمع", "مجمع سكني"), ("compound", "مجمع سكني"),
        ("فيلا", "فيلا"), ("villa", "فيلا"),
        ("مبنى تجاري", "مبنى تجاري"), ("تجاري", "مبنى تجاري"),
        ("commercial", "مبنى تجاري"), ("commercial building", "مبنى تجاري")),
    "unit_status": _option_map(
        ("شاغرة", "شاغرة"), ("vacant", "شاغرة"),
        ("مؤجرة", "مؤجرة"), ("rented", "مؤجرة"), ("occupied", "مؤجرة"),
        ("تحت الصيانة", "تحت الصيانة"), ("صيانة", "تحت الصيانة"),
        ("under maintenance", "تحت الصيانة"), ("maintenance", "تحت الصيانة"),
        ("محجوزة", "محجوزة"), ("reserved", "محجوزة")),
    "tenant_type": _option_map(
        ("فرد", "فرد"), ("individual", "فرد"), ("person", "فرد"),
        ("شركة", "شركة"), ("شركه", "شركة"), ("company", "شركة"), ("corporate", "شركة")),
    "contract_status": _option_map(
        ("نشط", "نشط"), ("active", "نشط"),
        ("مجدد", "مجدد"), ("renewed", "مجدد"),
        ("منتهي", "منتهي"), ("expired", "منتهي"), ("ended", "منتهي"),
        ("إنهاء مبكر", "إنهاء مبكر"), ("terminated", "إنهاء مبكر"),
        ("ملغي", "ملغي"), ("cancelled", "ملغي"), ("canceled", "ملغي"), ("void", "ملغي")),
    "contract_type": _option_map(
        ("إيراد", "إيراد"), ("revenue", "إيراد"), ("income", "إيراد"),
        ("مصروف", "مصروف"), ("expense", "مصروف")),
    "cycle": _option_map(
        ("شهري", "شهري"), ("monthly", "شهري"),
        ("ربع سنوي", "ربع سنوي"), ("quarterly", "ربع سنوي"), ("quarter", "ربع سنوي"),
        ("كل 3 شهور", "كل 3 شهور"), ("كل ٣ شهور", "كل 3 شهور"), ("every 3 months", "كل 3 شهور"),
        ("3 months", "كل 3 شهور"),
        ("نصف سنوي", "نصف سنوي"), ("semi-annual", "نصف سنوي"), ("semiannual", "نصف سنوي"),
        ("half-yearly", "نصف سنوي"),
        ("كل 4 أشهر", "كل 4 أشهر"), ("every 4 months", "كل 4 أشهر"), ("4 months", "كل 4 أشهر"),
        ("three times a year", "كل 4 أشهر"),
        ("سنوي", "سنوي"), ("annual", "سنوي"), ("yearly", "سنوي")),
    "due_timing": _option_map(
        ("بداية الفترة", "بداية الفترة"), ("start of period", "بداية الفترة"), ("beginning", "بداية الفترة"),
        ("نهاية الفترة", "نهاية الفترة"), ("end of period", "نهاية الفترة")),
    "vat_inclusive": _option_map(
        ("غير شامل", "غير شامل"), ("exclusive", "غير شامل"), ("plus vat", "غير شامل"),
        ("شامل", "شامل"), ("inclusive", "شامل")),
    "payment_method": _option_map(
        ("نقدي", "نقدي"), ("cash", "نقدي"),
        ("تحويل بنكي", "تحويل بنكي"), ("bank transfer", "تحويل بنكي"), ("transfer", "تحويل بنكي"),
        ("شيك", "شيك"), ("cheque", "شيك"), ("check", "شيك"),
        ("شبكة", "شبكة"), ("network", "شبكة"), ("card", "شبكة"), ("pos", "شبكة")),
    "ticket_issue": _option_map(
        ("كهرباء", "كهرباء"), ("electricity", "كهرباء"), ("electrical", "كهرباء"),
        ("سباكة", "سباكة"), ("plumbing", "سباكة"),
        ("تكييف", "تكييف"), ("ac", "تكييف"), ("hvac", "تكييف"), ("air conditioning", "تكييف"),
        ("نجارة", "نجارة"), ("carpentry", "نجارة"),
        ("أخرى", "أخرى"), ("اخرى", "أخرى"), ("other", "أخرى")),
    "ticket_priority": _option_map(
        ("عاجل", "عاجل"), ("urgent", "عاجل"), ("high", "عاجل"),
        ("متوسط", "متوسط"), ("medium", "متوسط"),
        ("عادي", "عادي"), ("normal", "عادي"), ("low", "عادي")),
    "ticket_status": _option_map(
        ("مفتوحة", "مفتوحة"), ("open", "مفتوحة"), ("opened", "مفتوحة"),
        ("قيد التنفيذ", "قيد التنفيذ"), ("in progress", "قيد التنفيذ"),
        ("مغلقة", "مغلقة"), ("closed", "مغلقة"), ("resolved", "مغلقة"),
        ("ملغية", "ملغية"), ("cancelled", "ملغية"), ("canceled", "ملغية")),
}
IMPORT_YES_NO = _option_map(
    ("نعم", "نعم"), ("yes", "نعم"), ("y", "نعم"), ("true", "نعم"), ("1", "نعم"),
    ("لا", "لا"), ("no", "لا"), ("n", "لا"), ("false", "لا"), ("0", "لا"))

def import_choice(value, map_name, default, label):
    text = str(value if value is not None else "").strip()
    if not text: return default
    found = IMPORT_VALUE_MAPS[map_name].get(header_key(text))
    if found is None:
        raise ValueError(t("import_bad_value") % (label, text))
    return found

def import_yes_no(value, default, label):
    text = str(value if value is not None else "").strip()
    if not text: return default
    found = IMPORT_YES_NO.get(header_key(text))
    if found is None:
        raise ValueError(t("import_bad_value") % (label, text))
    return found

def import_number(value, default=0):
    text = str(value if value not in (None, "") else "").strip()
    if not text: return float(default)
    text = text.translate(AR_DIGITS).replace(",", "").replace("٬", "").replace(" ", "")
    try: return pm(text)
    except ValueError: raise ValueError(t("import_bad_number") % value)

def import_int(value, default=0):
    number = import_number(value, default)
    if int(number) != number: raise ValueError(t("import_bad_number") % value)
    return int(number)

def import_date(value, required=False, label=""):
    text = str(value if value is not None else "").strip()
    if not text:
        if required: raise ValueError(t("import_missing_value") % label)
        return ""
    found = norm_date(text)
    if not found: raise ValueError(t("import_bad_date") % text)
    return found

def import_field_label(table, key):
    for field_key, ar, en in IMPORT_TABLE_FIELDS[table]["fields"]:
        if field_key == key:
            return ar[0] if CURRENT_LANG == "ar" else en[0]
    return key

def import_template_headers(table):
    return [ar[0] if CURRENT_LANG == "ar" else en[0]
            for _, ar, en in IMPORT_TABLE_FIELDS[table]["fields"]]

def import_header_map(table, headers):
    lookup = {}
    for key, ar, en in IMPORT_TABLE_FIELDS[table]["fields"]:
        for label in ar + en:
            lookup[header_key(label)] = key
    mapping, unknown = {}, []
    for idx, head in enumerate(headers):
        key = lookup.get(header_key(head))
        if key and key not in mapping: mapping[key] = idx
        elif not key and str(head or "").strip(): unknown.append(str(head).strip())
    missing = [key for key in IMPORT_TABLE_FIELDS[table]["required"] if key not in mapping]
    return mapping, missing, unknown

def build_import_refs():
    properties = {}
    for r in q("SELECT id, name FROM properties"):
        properties.setdefault(name_key(r["name"]), r["id"])
    units_path, units_no = {}, {}
    for r in q("""SELECT u.id, u.unit_no, p.name AS prop FROM units u
                  LEFT JOIN properties p ON u.property_id = p.id"""):
        units_path[(name_key(r["prop"]), name_key(r["unit_no"]))] = r["id"]
        units_no.setdefault(name_key(r["unit_no"]), []).append(r["id"])
    tenants_name, tenants_id = {}, {}
    for r in q("SELECT id, name, id_no FROM tenants"):
        tenants_name.setdefault(name_key(r["name"]), r["id"])
        if r["id_no"]: tenants_id[name_key(r["id_no"])] = r["id"]
    contracts = {}
    for r in q("SELECT id, contract_no FROM contracts"):
        contracts[name_key(r["contract_no"])] = r["id"]
    return {"properties": properties, "units_path": units_path, "units_no": units_no,
            "tenants_name": tenants_name, "tenants_id": tenants_id, "contracts": contracts}

def _resolve_unit_ref(table, get, refs):
    unit_no, prop = get("unit_no"), get("property")
    if not unit_no:
        raise ValueError(t("import_missing_value") % import_field_label(table, "unit_no"))
    if prop:
        found = refs["units_path"].get((name_key(prop), name_key(unit_no)))
        if found: return found
    found = refs["units_no"].get(name_key(unit_no)) or []
    if len(found) == 1: return found[0]
    if " - " in unit_no:
        left, right = unit_no.split(" - ", 1)
        found = refs["units_path"].get((name_key(left), name_key(right)))
        if found: return found
    raise ValueError(t("import_ref_missing") % (t("unit"), f"{prop} / {unit_no}".strip(" /")))

def _resolve_tenant_ref(table, get, refs):
    value = get("tenant")
    if not value: return None
    found = refs["tenants_name"].get(name_key(value)) or refs["tenants_id"].get(name_key(value))
    if found: return found
    m = re.match(r"^(.*?)\s*\(#\d+\)$", value)
    if m:
        found = refs["tenants_name"].get(name_key(m.group(1)))
        if found: return found
    raise ValueError(t("import_ref_missing") % (t("tenants"), value))

def _resolve_contract_ref(get, refs):
    contract_no = get("contract_no")
    if not contract_no:
        raise ValueError(t("import_missing_value") % import_field_label("payments", "contract_no"))
    found = refs["contracts"].get(name_key(contract_no))
    if not found:
        raise ValueError(t("import_ref_missing") % (t("contract"), contract_no))
    return found

def _imp_property(get, refs, con):
    name = get("name")
    if not name:
        raise ValueError(t("import_missing_value") % import_field_label("properties", "name"))
    if name_key(name) in refs["properties"]: return "skipped"
    ptype = import_choice(get("type"), "property_type", "عمارة سكنية", import_field_label("properties", "type"))
    pid = con.execute("INSERT INTO properties(name,type,address,city,region,notes,created_at) VALUES(?,?,?,?,?,?,?)",
                      (name, ptype, get("address"), get("city"), get("region"), get("notes"), now())).lastrowid
    refs["properties"][name_key(name)] = pid
    return "imported"

def _imp_unit(get, refs, con):
    prop, unit_no = get("property"), get("unit_no")
    if not prop:
        raise ValueError(t("import_missing_value") % import_field_label("units", "property"))
    if not unit_no:
        raise ValueError(t("import_missing_value") % import_field_label("units", "unit_no"))
    pid = refs["properties"].get(name_key(prop))
    if not pid:
        raise ValueError(t("import_ref_missing") % (t("property"), prop))
    key = (name_key(prop), name_key(unit_no))
    if key in refs["units_path"]: return "skipped"
    status = import_choice(get("status"), "unit_status", "شاغرة", import_field_label("units", "status"))
    uid = con.execute("INSERT INTO units(property_id,unit_no,floor,area,bedrooms,bathrooms,rent,status,notes) VALUES(?,?,?,?,?,?,?,?,?)",
                      (pid, unit_no, get("floor"), import_number(get("area")), import_int(get("bedrooms")),
                       import_int(get("bathrooms")), import_number(get("rent")), status, get("notes"))).lastrowid
    refs["units_path"][key] = uid
    refs["units_no"].setdefault(name_key(unit_no), []).append(uid)
    return "imported"

def _imp_tenant(get, refs, con):
    name = get("name")
    if not name:
        raise ValueError(t("import_missing_value") % import_field_label("tenants", "name"))
    id_no = get("id_no")
    if id_no and name_key(id_no) in refs["tenants_id"]: return "skipped"
    if name_key(name) in refs["tenants_name"]: return "skipped"
    try:
        tid = con.execute("INSERT INTO tenants(name,id_no,phone,email,address,work,opening_balance,notes,tenant_type,representative,rep_phone,rep_id_no,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (name, id_no or None, get("phone"), get("email"), get("address"), get("work"),
                           import_number(get("opening_balance")), get("notes"),
                           import_choice(get("tenant_type"), "tenant_type", "فرد", import_field_label("tenants", "tenant_type")),
                           get("representative") or "", get("rep_phone") or "", get("rep_id_no") or "", now())).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError(t("dup_id_no"))
    refs["tenants_name"][name_key(name)] = tid
    if id_no: refs["tenants_id"][name_key(id_no)] = tid
    return "imported"

def _imp_contract(get, refs, con):
    contract_no = get("contract_no")
    if not contract_no:
        raise ValueError(t("import_missing_value") % import_field_label("contracts", "contract_no"))
    if name_key(contract_no) in refs["contracts"]: return "skipped"
    unit_id = _resolve_unit_ref("contracts", get, refs)
    tenant_id = _resolve_tenant_ref("contracts", get, refs)
    start = import_date(get("start_date"), True, import_field_label("contracts", "start_date"))
    end = import_date(get("end_date"), False)
    if end and end < start: raise ValueError(t("bad_dates"))
    rent = import_number(get("rent"))
    if rent < 0: raise ValueError(t("import_bad_number") % get("rent"))
    apply_vat = import_yes_no(get("apply_vat"), "لا", import_field_label("contracts", "apply_vat"))
    vat_inc = import_choice(get("vat_inclusive"), "vat_inclusive", "غير شامل", import_field_label("contracts", "vat_inclusive"))
    vat_rate = import_number(get("vat_rate"), float(VAT_RATE_PCT))
    if vat_rate < 0 or vat_rate > 100: raise ValueError(t("vat_rate_invalid"))
    cycle = import_choice(get("cycle"), "cycle", "سنوي", import_field_label("contracts", "cycle"))
    timing = import_choice(get("due_timing"), "due_timing", "بداية الفترة", import_field_label("contracts", "due_timing"))
    status = import_choice(get("status"), "contract_status", "نشط", import_field_label("contracts", "status"))
    ctype = import_choice(get("contract_type"), "contract_type", "إيراد", import_field_label("contracts", "contract_type"))
    deposit = import_number(get("deposit"))
    try:
        cid = con.execute("""INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,apply_vat,
                    vat_inclusive,vat_rate,contract_type,landlord_name,cycle,due_timing,deposit,status,notes,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (contract_no, unit_id, tenant_id, start, end, rent, apply_vat, vat_inc, vat_rate,
                           ctype, get("landlord_name"), cycle, timing, deposit, status, get("notes"), now())).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError(t("dup_contract"))
    regenerate_installments(cid, con=con)
    refresh_unit_status(unit_id, con=con)
    refs["contracts"][name_key(contract_no)] = cid
    return "imported"

def _imp_payment(get, refs, con):
    cid = _resolve_contract_ref(get, refs)
    amount = import_number(get("amount"))
    if amount <= 0: raise ValueError(t("amount_positive"))
    pay_date = import_date(get("pay_date"), True, import_field_label("payments", "pay_date"))
    due_date = import_date(get("due_date"), False)
    method = import_choice(get("method"), "payment_method", "نقدي", import_field_label("payments", "method"))
    receipt = get("receipt_no")
    voided = import_yes_no(get("voided"), "لا", import_field_label("payments", "voided")) == "نعم"
    if receipt:
        if q1("SELECT 1 FROM payments WHERE receipt_no=?", (receipt,)): return "skipped"
    elif q1("""SELECT 1 FROM payments WHERE contract_id=? AND pay_date=?
               AND ABS(amount-?) < 0.005 AND COALESCE(voided,0)=?""",
            (cid, pay_date, amount, 1 if voided else 0)):
        return "skipped"
    con.execute("""INSERT INTO payments(contract_id,amount,pay_date,due_date,method,receipt_no,notes,created_at,
            voided,void_reason,voided_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (cid, amount, pay_date, due_date, method, receipt, get("notes"), now(),
                 1 if voided else 0, get("void_reason") if voided else "", now() if voided else ""))
    return "imported"

def _imp_ticket(get, refs, con):
    unit_id = _resolve_unit_ref("tickets", get, refs)
    description = get("description")
    if not description:
        raise ValueError(t("import_missing_value") % import_field_label("tickets", "description"))
    ticket_no = get("ticket_no")
    if ticket_no:
        if q1("SELECT 1 FROM tickets WHERE ticket_no=?", (ticket_no,)): return "skipped"
    else:
        ticket_no = next_ticket_no(con=con)
    tenant_id = _resolve_tenant_ref("tickets", get, refs)
    issue = import_choice(get("issue_type"), "ticket_issue", "أخرى", import_field_label("tickets", "issue_type"))
    priority = import_choice(get("priority"), "ticket_priority", "متوسط", import_field_label("tickets", "priority"))
    status = import_choice(get("status"), "ticket_status", "مفتوحة", import_field_label("tickets", "status"))
    con.execute("""INSERT INTO tickets(ticket_no,unit_id,tenant_id,issue_type,description,priority,status,
            assigned_to,est_cost,act_cost,created_at,resolved_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (ticket_no, unit_id, tenant_id, issue, description, priority, status, get("assigned_to"),
                 import_number(get("est_cost")), import_number(get("act_cost")), now(),
                 now() if status == "مغلقة" else None))
    return "imported"

def _imp_opening_balance(get, refs, con):
    tenant = get("tenant")
    if not tenant:
        raise ValueError(t("import_missing_value") % import_field_label("opening_balances", "tenant"))
    tid = refs["tenants_name"].get(name_key(tenant)) or refs["tenants_id"].get(name_key(tenant))
    if not tid:
        raise ValueError(t("import_ref_missing") % (t("tenants"), tenant))
    con.execute("UPDATE tenants SET opening_balance=? WHERE id=?", (import_number(get("opening_balance")), tid))
    return "imported"

def import_dataset(table, headers, rows, user_id):
    if table not in IMPORT_TABLE_FIELDS:
        raise ValueError(t("import_unknown_table"))
    mapping, missing, _ = import_header_map(table, headers)
    if missing:
        raise ValueError(t("import_missing") % ", ".join(import_field_label(table, k) for k in missing))
    handlers = {"properties": _imp_property, "units": _imp_unit, "tenants": _imp_tenant,
                "contracts": _imp_contract, "payments": _imp_payment, "tickets": _imp_ticket,
                "opening_balances": _imp_opening_balance}
    refs = build_import_refs()
    imported = skipped = failed = 0
    errors = []
    for idx, row in enumerate(rows):
        if not any(str(cell or "").strip() for cell in row): continue
        def get(key):
            pos = mapping.get(key)
            if pos is None or pos >= len(row): return ""
            value = row[pos]
            return "" if value is None else str(value).strip()
        con = get_db_connection()
        con.row_factory = sqlite3.Row
        try:
            outcome = handlers[table](get, refs, con)
            con.commit()
            if outcome == "skipped": skipped += 1
            else: imported += 1
        except Exception as e:
            con.rollback()
            failed += 1
            if len(errors) < 50:
                errors.append(t("row_n") % (idx + 2, str(e)))
            log.warning("Import row %s (%s) failed: %s", idx + 2, table, e)
        finally:
            con.close()
    if imported:
        audit(user_id, "استيراد بيانات", f"{t(table)} · {imported}")
    return {"imported": imported, "skipped": skipped, "failed": failed, "errors": errors}

def import_preview(table, headers, rows, limit=8):
    """Validate headers for a table and return mapping status plus sample rows."""
    if table not in IMPORT_TABLE_FIELDS:
        raise ValueError(t("import_unknown_table"))
    mapping, missing, unknown = import_header_map(table, headers)
    data_rows = [list(row) for row in rows if any(str(c or "").strip() for c in row)]
    return {
        "table": table, "headers": headers, "row_count": len(data_rows),
        "missing": missing,
        "missing_labels": [import_field_label(table, k) for k in missing],
        "mapped": {k: headers[v] for k, v in mapping.items() if v < len(headers)},
        "unknown": unknown,
        "sample": [[("" if i >= len(r) or r[i] is None else str(r[i])) for i in range(len(headers))]
                   for r in data_rows[:limit]],
    }

# ============================================================
#  تصدير Excel وتنبيهات انتهاء العقود
# ============================================================
def _export_rows(table, records, translate=()):
    keys = [field[0] for field in IMPORT_TABLE_FIELDS[table]["fields"]]
    out = []
    for record in records:
        row = []
        for key in keys:
            try: value = record[key]
            except (IndexError, KeyError, TypeError): value = ""
            if key in translate: value = t_option(value)
            row.append("" if value is None else value)
        out.append(row)
    return out

def build_export_workbook():
    sheets = []
    active_year = get_active_year()
    tot = financial_totals(active_year)
    installments = all_installment_rows()
    if active_year is None:
        overdue = sum((i["remaining"] for i in installments
                       if i["status"] == "overdue" and i["contract_type"] != "مصروف"), D0)
    else:
        overdue = year_overdue_total(active_year)
    summary = [
        [t("date"), now()],
        [t("year"), active_year if active_year else t("all_years")],
        [t("properties"), q1("SELECT COUNT(*) AS n FROM properties")["n"]],
        [t("units"), q1("SELECT COUNT(*) AS n FROM units")["n"]],
        [t("tenants"), q1("SELECT COUNT(*) AS n FROM tenants")["n"]],
        [t("contracts"), q1("SELECT COUNT(*) AS n FROM contracts")["n"]],
        [t("payments"), q1("SELECT COUNT(*) AS n FROM payments WHERE COALESCE(voided,0)=0")["n"]],
        [t("discounts_total"), float(tot["discounts"])],
        [t("tickets"), q1("SELECT COUNT(*) AS n FROM tickets")["n"]],
        [t("revenue_exvat"), float(tot["rev_net"])],
        [t("expense_exvat"), float(tot["exp_net"])],
        [t("net_income_exvat"), float(tot["rev_net"] - tot["exp_net"])],
        [t("vat_payable"), float(tot["vat_payable"])],
        [t("net_collected"), float(tot["cash_in"] - tot["cash_out"])],
        [t("overdue_total"), float(overdue)],
    ]
    sheets.append((t("sheet_summary"), [t("metric"), t("value")], summary))

    sheets.append((t("properties"), import_template_headers("properties"),
                   _export_rows("properties", q(
                       "SELECT name, type, address, city, region, notes FROM properties ORDER BY name"), ("type",))))
    sheets.append((t("units"), import_template_headers("units"),
                   _export_rows("units", q("""SELECT p.name AS property, u.unit_no, u.floor, u.area,
                       u.bedrooms, u.bathrooms, u.rent, u.status, u.notes
                       FROM units u LEFT JOIN properties p ON u.property_id=p.id
                       ORDER BY p.name, u.unit_no"""), ("status",))))
    sheets.append((t("tenants"), import_template_headers("tenants"),
                   _export_rows("tenants", q("""SELECT name, COALESCE(tenant_type,'فرد') AS tenant_type,
                       representative, rep_phone, rep_id_no, id_no, phone, email, address, work,
                       opening_balance, notes FROM tenants ORDER BY name"""), ("tenant_type",))))
    sheets.append((t("contracts"), import_template_headers("contracts"),
                   _export_rows("contracts", q("""SELECT c.contract_no, p.name AS property, u.unit_no,
                       COALESCE(tt.name, '') AS tenant, c.start_date, c.end_date, c.rent,
                       c.cycle, c.due_timing, c.deposit, c.status, c.apply_vat, c.vat_inclusive,
                       c.vat_rate, c.contract_type, c.landlord_name, c.notes
                       FROM contracts c LEFT JOIN tenants tt ON c.tenant_id=tt.id
                       LEFT JOIN units u ON c.unit_id=u.id LEFT JOIN properties p ON u.property_id=p.id
                       ORDER BY c.start_date, c.contract_no"""),
                       ("cycle", "due_timing", "status", "apply_vat", "vat_inclusive", "contract_type"))))
    sheets.append((t("payments"), import_template_headers("payments"),
                   _export_rows("payments", q("""SELECT c.contract_no, p.amount, p.pay_date, p.due_date,
                       p.method, p.receipt_no, p.notes, COALESCE(p.voided,0) AS voided, p.void_reason
                       FROM payments p LEFT JOIN contracts c ON p.contract_id=c.id
                       ORDER BY p.pay_date, p.id"""), ("method",))))
    sheets.append((t("discounts"), [t("contract"), t("amount"), t("discount_date"), t("reason"),
                   t("notes"), t("status"), t("void_reason")],
                   [[r["contract_no"], float(D(r["amount"])), r["discount_date"], r["reason"] or "",
                     r["notes"] or "", t("voided_status") if r["voided"] else t("active_status"),
                     r["void_reason"] or ""]
                    for r in q("""SELECT c.contract_no, d.amount, d.discount_date, d.reason, d.notes,
                                         COALESCE(d.voided,0) AS voided, d.void_reason
                                  FROM discounts d LEFT JOIN contracts c ON d.contract_id=c.id
                                  ORDER BY d.discount_date, d.id""")]))
    inst_status = {"paid": t("inst_paid"), "partial": t("inst_partial"),
                   "overdue": t("inst_overdue"), "upcoming": t("inst_upcoming")}
    sheets.append((t("installments"), [t("contract"), t("seq"), t("due_date"), t("amount"),
                   t("paid"), t("discount"), t("remaining"), t("status")],
                   [[i["contract_no"], i["seq"], i["due_date"], float(i["amount"]), float(i["paid"]),
                     float(i.get("discount", 0)), float(i["remaining"]),
                     inst_status.get(i["status"], i["status"])] for i in installments]))
    sheets.append((t("tickets"), import_template_headers("tickets"),
                   _export_rows("tickets", q("""SELECT tk.ticket_no, p.name AS property, u.unit_no,
                       COALESCE(tt.name, '') AS tenant, tk.issue_type, tk.description, tk.priority,
                       tk.status, tk.assigned_to, tk.est_cost, tk.act_cost
                       FROM tickets tk LEFT JOIN units u ON tk.unit_id=u.id
                       LEFT JOIN properties p ON u.property_id=p.id
                       LEFT JOIN tenants tt ON tk.tenant_id=tt.id
                       ORDER BY tk.id"""), ("issue_type", "priority", "status"))))
    sheets.append((t("fiscal_years"), [t("year"), t("start_date"), t("end_date"), t("timestamp")],
                   [[r["year"], r["start_date"], r["end_date"], r["created_at"]]
                    for r in q("SELECT year, start_date, end_date, created_at FROM fiscal_years ORDER BY year")]))
    sheets.append((t("year_openings"), [t("year"), t("contract"), t("amount")],
                   [[r["year"], r["contract_no"], r["amount"]]
                    for r in q("""SELECT yo.year, c.contract_no, yo.amount FROM year_openings yo
                                  LEFT JOIN contracts c ON yo.contract_id=c.id
                                  ORDER BY yo.year, c.contract_no""")]))
    vat_rows, vat_tot = vat_report_data(active_year)
    vat_data = [[r["contract_no"], t_type(r["type"]), r["party"], f"{pct_text(r['rate'])}%",
                 float(r["net"]), float(r["vat"]), float(r["gross"])] for r in vat_rows]
    vat_data.extend([
        [t("output_vat"), "", "", "", float(vat_tot["out_net"]), float(vat_tot["out_vat"]),
         float(vat_tot["out_net"] + vat_tot["out_vat"])],
        [t("input_vat"), "", "", "", float(vat_tot["in_net"]), float(vat_tot["in_vat"]),
         float(vat_tot["in_net"] + vat_tot["in_vat"])],
        [t("vat_net_due"), "", "", "", "", float(vat_tot["net_vat"]), ""],
    ])
    sheets.append((t("vat_report"), [t("contract"), t("type"), t("party"), t("vat_rate"),
                   t("net_amount"), t("vat"), t("total")], vat_data))
    sheets.append((t("owners"), [t("name"), t("phone"), t("email"), t("commission_pct"), t("notes")],
                   [[r["name"], r["phone"] or "", r["email"] or "", float(D(r["commission_pct"] or 0)),
                     r["notes"] or ""] for r in q("SELECT * FROM owners ORDER BY name")]))
    sheets.append((t("owner_payouts"),
                   [t("owner"), t("payout_period"), t("gross_collected"), t("commission_pct"),
                    t("commission"), t("deductions"), t("net_payable"), t("payout_date"),
                    t("payout_method"), t("reference"), t("status"), t("notes")],
                   [[r["owner_name"], r["period"], float(D(r["gross"])), float(D(r["commission_pct"] or 0)),
                     float(D(r["commission"])), float(D(r["deductions"])), float(D(r["net"])),
                     r["pay_date"] or "", t_option(r["method"]), r["reference"] or "",
                     t_option(r["status"]), r["notes"] or ""]
                    for r in q("""SELECT p.*, o.name AS owner_name FROM owner_payouts p
                                  LEFT JOIN owners o ON p.owner_id=o.id
                                  ORDER BY p.period DESC, p.id DESC""")]))

    return sheets

def expiring_contracts(days=30):
    try: days = max(0, int(days))
    except (TypeError, ValueError): days = 30
    today = date.today()
    limit = today + timedelta(days=days)
    rows = q("""SELECT c.id, c.contract_no, c.end_date, c.rent, c.apply_vat, c.vat_inclusive,
                       COALESCE(c.vat_rate,15) AS vat_rate,
                       COALESCE(tt.name, c.landlord_name, '—') AS party,
                       p.name AS prop, u.unit_no
                FROM contracts c LEFT JOIN tenants tt ON c.tenant_id=tt.id
                LEFT JOIN units u ON c.unit_id=u.id LEFT JOIN properties p ON u.property_id=p.id
                WHERE c.status IN ('نشط','مجدد') AND COALESCE(c.end_date,'') != ''
                  AND c.end_date BETWEEN ? AND ?
                ORDER BY c.end_date, c.contract_no""", (today.isoformat(), limit.isoformat()))
    out = []
    for r in rows:
        end_dt = parse_date(r["end_date"])
        if not end_dt: continue
        out.append({"id": r["id"], "contract_no": r["contract_no"], "end_date": r["end_date"],
                    "party": r["party"], "prop": r["prop"], "unit_no": r["unit_no"],
                    "days_left": (end_dt - today).days,
                    "gross": contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])[2]})
    return out

# ---------- السنوات المالية والترحيل ----------
def expire_contracts():
    con = get_db_connection()
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute("SELECT id, unit_id FROM contracts WHERE status IN ('نشط','مجدد') AND COALESCE(end_date,'') != '' AND end_date < ?", (today_s(),)).fetchall()
        for r in rows:
            con.execute("UPDATE contracts SET status='منتهي' WHERE id=?", (r["id"],))
            refresh_unit_status(r["unit_id"], con=con)
        con.commit()
    except Exception:
        con.rollback(); log.exception("Expiring contracts failed"); raise
    finally:
        con.close()
    return len(rows)

def fiscal_years_list():
    return q("SELECT * FROM fiscal_years ORDER BY year DESC")

def get_active_year():
    r = q1("SELECT value FROM settings WHERE key='active_year'")
    if not r or not r["value"]: return None
    try: year = int(r["value"])
    except (TypeError, ValueError): return None
    return year if q1("SELECT 1 FROM fiscal_years WHERE year=?", (year,)) else None

def set_active_year(year, con=None):
    sql = "INSERT OR REPLACE INTO settings(key,value) VALUES('active_year', ?)"
    params = ("" if year is None else str(year),)
    if con is not None: con.execute(sql, params)
    else: ex(sql, params)

def tenant_carrier_map():
    carriers = {}
    for r in q("SELECT id, tenant_id, status FROM contracts WHERE tenant_id IS NOT NULL AND (contract_type='إيراد' OR contract_type IS NULL) ORDER BY id DESC"):
        cur = carriers.get(r["tenant_id"])
        if cur is None or (cur[1] == "ملغي" and r["status"] != "ملغي"):
            carriers[r["tenant_id"]] = (r["id"], r["status"])
    return {tid: v[0] for tid, v in carriers.items()}

_RENEWAL_NO = re.compile(r"^(.*?)-R(\d+)$")

def _renewal_parent_map(rows):
    def val(r, key):
        try:
            return r[key]
        except (KeyError, IndexError):
            return None

    by_uid = {}
    for r in rows:
        uid = (val(r, "uid") or "").strip()
        if uid:
            by_uid[uid] = r
    by_no = {}
    for r in rows:
        no = (val(r, "contract_no") or "").strip()
        if no:
            by_no.setdefault(no, []).append(r)
    parent = {}
    for r in rows:
        uid = (val(r, "uid") or "").strip()
        if not uid:
            continue
        old = (val(r, "renewed_from") or "").strip()
        if old and old != uid and old in by_uid:
            parent[uid] = old
            continue
        m = _RENEWAL_NO.match((val(r, "contract_no") or "").strip())
        if not m:
            continue
        start = parse_date(val(r, "start_date") or "")
        if not start:
            continue
        unit_id = val(r, "unit_id")
        candidates = []
        for c in by_no.get(m.group(1).strip(), []):
            cuid = (val(c, "uid") or "").strip()
            if not cuid or cuid == uid:
                continue
            if (val(c, "status") or "") == "ملغي":
                continue
            cend = parse_date(val(c, "end_date") or "")
            if not cend or cend + timedelta(days=1) != start:
                continue
            cunit = val(c, "unit_id")
            if unit_id is not None and cunit is not None and unit_id != cunit:
                continue
            candidates.append(c)
        if candidates:
            best = max(candidates, key=lambda c: val(c, "id") or 0)
            parent[uid] = (val(best, "uid") or "").strip()
    return parent, by_uid, by_no

def renewal_visibility(rows):
    """Expired predecessors of a renewal are hidden; their balance moves to the newest contract."""
    today = today_s()
    parent, by_uid, _ = _renewal_parent_map(rows)
    successor = {}
    for uid, old in parent.items():
        cur = successor.get(old)
        if cur is None or (by_uid[cur]["id"] or 0) < (by_uid[uid]["id"] or 0):
            successor[old] = uid
    hidden = set()
    for uid, r in by_uid.items():
        succ = successor.get(uid)
        if not succ: continue
        if (r["status"] or "") == "ملغي" or (by_uid[succ]["status"] or "") == "ملغي": continue
        end = (r["end_date"] or "").strip()
        if (r["status"] or "") != "منتهي" and not (end and end < today): continue
        hidden.add(uid)
    ancestors = {}
    for uid in by_uid:
        if uid in hidden: continue
        chain, cur, seen = [], parent.get(uid), {uid}
        while cur and cur not in seen and cur in hidden:
            seen.add(cur); chain.append(cur); cur = parent.get(cur)
        if chain: ancestors[uid] = chain
    return hidden, ancestors

def lifetime_totals():
    """Whole-life due/paid/remaining/credit per contract uid, across its renewal chain and the tenant opening."""
    rows = q("""SELECT c.id, c.uid, c.contract_no, c.renewed_from, c.unit_id, c.start_date, c.end_date,
                       c.rent, c.apply_vat, c.vat_inclusive, COALESCE(c.vat_rate, 15) AS vat_rate,
                       c.contract_type, c.tenant_id, c.status, COALESCE(t.opening_balance, 0) AS tenant_opening
                FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                ORDER BY c.id DESC""")
    parent, by_uid, _ = _renewal_parent_map(rows)
    paid = {r["contract_id"]: D(r["s"]) for r in
            q("SELECT contract_id, SUM(amount) AS s FROM payments WHERE COALESCE(voided,0)=0 GROUP BY contract_id")}
    for r in q("SELECT contract_id, SUM(amount) AS s FROM discounts WHERE COALESCE(voided,0)=0 GROUP BY contract_id"):
        paid[r["contract_id"]] = paid.get(r["contract_id"], D0) + D(r["s"])
    due = {r["uid"]: contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])[2] for r in rows}
    paid_by_uid = {uid: paid.get(by_uid[uid]["id"], D0) for uid in by_uid}
    carrier = {}
    for r in rows:
        if r["contract_type"] == "مصروف" or not r["tenant_id"]: continue
        cur = carrier.get(r["tenant_id"])
        if cur is None or (cur[1] == "ملغي" and r["status"] != "ملغي"):
            carrier[r["tenant_id"]] = (r["uid"], r["status"])
    out = {}
    for r in rows:
        uid = r["uid"]
        total_due = due.get(uid, D0)
        total_paid = paid_by_uid.get(uid, D0)
        seen, cur = {uid}, parent.get(uid)
        while cur and cur not in seen:
            seen.add(cur)
            total_due += due.get(cur, D0)
            total_paid += paid_by_uid.get(cur, D0)
            cur = parent.get(cur)
        if r["contract_type"] != "مصروف" and r["tenant_id"] and carrier.get(r["tenant_id"], (None,))[0] == uid:
            total_due += D(r["tenant_opening"])
        if r["status"] == "ملغي":
            out[uid] = (total_due, total_paid, D0, total_paid)
        else:
            diff = total_due - total_paid
            out[uid] = (total_due, total_paid, max(D0, diff), max(D0, -diff))
    return out

def contract_carry_amount(contract_id, carry_date):
    due = q1("SELECT COALESCE(SUM(amount), 0) AS s FROM installments WHERE contract_id=? AND due_date <= ?", (contract_id, carry_date))
    paid = q1("SELECT COALESCE(SUM(amount), 0) AS s FROM payments WHERE contract_id=? AND COALESCE(voided,0)=0 AND pay_date <= ?", (contract_id, carry_date))
    disc = q1("SELECT COALESCE(SUM(amount), 0) AS s FROM discounts WHERE contract_id=? AND COALESCE(voided,0)=0 AND discount_date <= ?", (contract_id, carry_date))
    return D(due["s"]) - D(paid["s"]) - D(disc["s"])

def carry_balances(year, con=None):
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,))
    if not fy: raise ValueError(t("invalid_year"))
    start = parse_date(fy["start_date"])
    if not start: raise ValueError(t("invalid_date"))
    carry_date = (start - timedelta(days=1)).isoformat()
    carriers = tenant_carrier_map()
    openings = {}
    for c in q("SELECT id, tenant_id, contract_type FROM contracts WHERE status != 'ملغي'"):
        amount = contract_carry_amount(c["id"], carry_date)
        if c["contract_type"] != "مصروف" and c["tenant_id"] and carriers.get(c["tenant_id"]) == c["id"]:
            tn = q1("SELECT opening_balance FROM tenants WHERE id=?", (c["tenant_id"],))
            if tn: amount += D(tn["opening_balance"])
        if abs(amount) >= Decimal("0.005"):
            openings[c["id"]] = amount
    own = con is None
    if own: con = get_db_connection()
    try:
        con.execute("DELETE FROM year_openings WHERE year=?", (year,))
        for cid, amount in openings.items():
            con.execute("INSERT INTO year_openings(year, contract_id, amount) VALUES(?,?,?)", (year, cid, float(amount)))
        if own: con.commit()
    except Exception:
        if own: con.rollback()
        raise
    finally:
        if own: con.close()
    return len(openings)

def year_overdue_total(year):
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,))
    if not fy: return D0
    start_dt = parse_date(fy["start_date"])
    if not start_dt or start_dt > date.today(): return D0
    start_s, end_s, today = fy["start_date"], fy["end_date"], today_s()
    rows = q("""SELECT COALESCE(yo.amount,
                              COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date < ?), 0)
                              - COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.contract_id=c.id AND COALESCE(p.voided,0)=0 AND p.pay_date < ?), 0)
                              - COALESCE((SELECT SUM(d.amount) FROM discounts d WHERE d.contract_id=c.id AND COALESCE(d.voided,0)=0 AND d.discount_date < ?), 0)
                             ) AS opening,
                       COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date BETWEEN ? AND ? AND i.due_date < ?), 0) AS due_past,
                       (COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.contract_id=c.id AND COALESCE(p.voided,0)=0 AND p.pay_date BETWEEN ? AND ? AND p.pay_date <= ?), 0)
                        + COALESCE((SELECT SUM(d.amount) FROM discounts d WHERE d.contract_id=c.id AND COALESCE(d.voided,0)=0 AND d.discount_date BETWEEN ? AND ? AND d.discount_date <= ?), 0)) AS paid_past
                FROM contracts c
                LEFT JOIN year_openings yo ON yo.year=? AND yo.contract_id=c.id
                WHERE c.status != 'ملغي' AND c.contract_type != 'مصروف'""",
             (start_s, start_s, start_s, start_s, end_s, today,
              start_s, end_s, today, start_s, end_s, today, year))
    total = D0
    for r in rows:
        opening = D(r["opening"])
        available = D(r["paid_past"]) + max(D0, -opening)
        total += max(D0, max(D0, opening) + D(r["due_past"]) - available)
    return total

def find_overlap(unit_id, start_s, end_s, exclude_id=None):
    s_ = start_s or "0000-01-01"; e_ = end_s or "9999-12-31"
    r = q1("SELECT contract_no FROM contracts WHERE unit_id=? AND status IN ('نشط','مجدد') "
           "AND (contract_type='إيراد' OR contract_type IS NULL) AND id != ? "
           "AND start_date <= ? AND COALESCE(NULLIF(end_date,''),'9999-12-31') >= ?", (unit_id, exclude_id or 0, e_, s_))
    return r["contract_no"] if r else None

def renewal_plan(c):
    old_start = parse_date(c["start_date"]); old_end = parse_date(c["end_date"])
    if not old_end: return None
    new_start = old_end + timedelta(days=1)
    span = None
    if old_start:
        months = (old_end.year - old_start.year) * 12 + (old_end.month - old_start.month)
        for cand in (months, months + 1):
            if cand > 0 and add_months(old_start, cand) - timedelta(days=1) == old_end:
                span = cand; break
    if span:
        new_end = add_months(new_start, span) - timedelta(days=1)
    elif old_start:
        new_end = new_start + timedelta(days=(old_end - old_start).days)
    else:
        new_end = add_months(new_start, cycle_months(c["cycle"])) - timedelta(days=1)
    base = c["contract_no"] or ""
    m = re.match(r"^(.*)-R(\d+)$", base)
    stem, n = (m.group(1), int(m.group(2)) + 1) if m else (base, 1)
    new_no = f"{stem}-R{n}"
    while q1("SELECT 1 FROM contracts WHERE contract_no=?", (new_no,)):
        n += 1; new_no = f"{stem}-R{n}"
    return {"contract_no": new_no, "start_date": new_start.isoformat(), "end_date": new_end.isoformat()}

def save_contract_record(d, user_id, cid=None, renewed_from=None):
    if not d["contract_no"]: raise ValueError(t("contract_no_required"))
    start_s = norm_date(d["start_date"]); end_s = norm_date(d["end_date"]) if d["end_date"] else ""
    if not start_s: raise ValueError(t("invalid_date"))
    if d["end_date"] and not end_s: raise ValueError(t("invalid_date"))
    rent = pm(d["rent"]); deposit = pm(d["deposit"])
    if rent < 0: raise ValueError(f"{t('invalid_number')} {d['rent']}")
    try: vat_rate = D(pm(d.get("vat_rate", pct_text(VAT_RATE_PCT))))
    except ValueError: raise ValueError(t("vat_rate_invalid"))
    if vat_rate < 0 or vat_rate > 100: raise ValueError(t("vat_rate_invalid"))
    if end_s and end_s < start_s: raise ValueError(t("bad_dates"))
    duration = d.get("due_timing") or "بداية الفترة"
    if duration not in ("بداية الفترة", "نهاية الفترة"): raise ValueError(t("due_timing_invalid"))
    if cid is not None and contract_financials_locked(cid, rent, start_s, end_s, d["apply_vat"], d["vat_inclusive"], d["contract_type"], vat_rate):
        raise ValueError(t("contract_locked"))
    if d["contract_type"] != "مصروف" and d["status"] in ("نشط", "مجدد"):
        clash = find_overlap(d["unit_id"], start_s, end_s, cid)
        if clash: raise ValueError(f"{t('overlap')} ({clash})")
    tid = d["tenant_id"] if d["tenant_id"] else None
    vals = (d["contract_no"], d["unit_id"], tid, start_s, end_s, rent, d["apply_vat"], d["vat_inclusive"], vat_rate, d["contract_type"], d["landlord_name"], d["cycle"], duration, deposit, d["status"], d["notes"])
    old_unit = None
    con = get_db_connection()
    con.row_factory = sqlite3.Row
    try:
        if cid is None:
            cur = con.execute("INSERT INTO contracts(contract_no,unit_id,tenant_id,start_date,end_date,rent,apply_vat,vat_inclusive,vat_rate,contract_type,landlord_name,cycle,due_timing,deposit,status,notes,created_at,renewed_from) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", vals + (now(), renewed_from))
            cid = cur.lastrowid
            if renewed_from:
                prev = con.execute("SELECT contract_no FROM contracts WHERE uid=?", (renewed_from,)).fetchone()
                audit(user_id, "تجديد عقد", f"{prev[0] if prev else renewed_from} → {d['contract_no']} | {fmt_money(D(rent))}", con=con)
            else:
                audit(user_id, "إنشاء عقد", f"{d['contract_no']} | {fmt_money(D(rent))}", con=con)
        else:
            o = con.execute("SELECT unit_id, rent, status FROM contracts WHERE id=?", (cid,)).fetchone()
            if not o: raise ValueError(t("no_data"))
            old_unit = o["unit_id"]
            con.execute("UPDATE contracts SET contract_no=?,unit_id=?,tenant_id=?,start_date=?,end_date=?,rent=?,apply_vat=?,vat_inclusive=?,vat_rate=?,contract_type=?,landlord_name=?,cycle=?,due_timing=?,deposit=?,status=?,notes=? WHERE id=?", vals + (cid,))
            audit(user_id, "تعديل عقد", f"{d['contract_no']} | {fmt_money(D(o['rent']))} → {fmt_money(D(rent))} | {o['status']} → {d['status']}", con=con)
        regenerate_installments(cid, con=con)
        refresh_unit_status(d["unit_id"], con=con)
        if old_unit and old_unit != d["unit_id"]: refresh_unit_status(old_unit, con=con)
        con.commit()
    except sqlite3.IntegrityError:
        con.rollback()
        raise ValueError(t("dup_contract"))
    except Exception:
        con.rollback()
        log.exception("Saving contract failed: %s", d.get("contract_no"))
        raise
    finally:
        con.close()
    return cid

def collection_payment_amount(value):
    txt = str(value if value not in (None, "") else "0").translate(_DIGIT_TRANS)
    txt = txt.replace("\u00a0", "").replace(" ", "")
    return pm(txt)


def _credit_totals(con, contract_id):
    """(cash paid, discounts) non-voided for one contract on the given connection."""
    paid_row = con.execute(
        "SELECT COALESCE(SUM(amount),0) AS s FROM payments WHERE contract_id=? AND COALESCE(voided,0)=0",
        (contract_id,)).fetchone()
    disc_row = con.execute(
        "SELECT COALESCE(SUM(amount),0) AS s FROM discounts WHERE contract_id=? AND COALESCE(voided,0)=0",
        (contract_id,)).fetchone()
    return D(paid_row["s"]), D(disc_row["s"])

def _stale_installment_msg():
    return ("راجع أحدث رصيد وابدأ بأقدم قسط مفتوح في العقد."
            if CURRENT_LANG == "ar" else
            "Check the latest balance and start with the oldest unpaid installment.")

def save_payment_record(d, user_id, pid=None, *, installment_seq=None, expected_remaining=None,
                        discount=None, discount_reason=""):
    amount = collection_payment_amount(d["amount"])
    if not 0 < amount < float("inf"): raise ValueError(t("amount_positive"))
    disc = D0
    if discount not in (None, ""):
        disc = D(collection_payment_amount(discount))
        if not 0 < disc < float("inf"): raise ValueError(t("discount_positive"))
    discount_reason = (discount_reason or "").strip()
    if disc > 0 and (pid is not None or installment_seq is None):
        raise ValueError(t("stale_form"))
    pay_s = norm_date(d["pay_date"]); due_s = norm_date(d["due_date"]) if d["due_date"] else ""
    if not pay_s: raise ValueError(t("invalid_date"))
    if d["due_date"] and not due_s: raise ValueError(t("invalid_date"))
    vals = (d["contract_id"], amount, pay_s, due_s, d["method"], d["receipt_no"], d["notes"])
    con = get_db_connection()
    try:
        if installment_seq is not None:
            con.execute("BEGIN IMMEDIATE")
            con.row_factory = sqlite3.Row
            paid, discd = _credit_totals(con, d["contract_id"])
            extra = _standing_openings(con).get(d["contract_id"], D0)
            open_left = max(D0, extra - paid - discd) if extra > 0 else D0
            if installment_seq == "opening":
                if (pid is not None or open_left <= Decimal("0.005") or D(amount) + disc > open_left
                        or open_left != D(expected_remaining)):
                    raise ValueError(t("opening_balance_stale"))
            else:
                if open_left > Decimal("0.005"):
                    raise ValueError(t("collect_opening_first") if pid is None else t("collect_oldest_first"))
                first_open = next(
                    (row for row in all_installment_rows(contract_id=d["contract_id"], con=con)
                     if row["status"] != "paid" and row["contract_type"] != "مصروف"),
                    None,
                )
                remaining = first_open["remaining"] if first_open is not None else D0
                if (pid is not None or first_open is None or first_open["seq"] != installment_seq
                        or first_open["due_date"] != due_s or D(amount) > remaining
                        or remaining != D(expected_remaining)):
                    raise ValueError(_stale_installment_msg())
                if D(amount) + disc > remaining:
                    raise ValueError(t("payment_discount_exceeds"))
        if pid is None:
            con.execute("INSERT INTO payments(contract_id,amount,pay_date,due_date,method,receipt_no,notes,created_at) VALUES(?,?,?,?,?,?,?,?)", vals + (now(),))
            audit(user_id, "تسجيل دفعة", f"{d['receipt_no']} | {fmt_money(D(amount))}", con=con)
            if disc > 0:
                con.execute(
                    "INSERT INTO discounts(contract_id,amount,discount_date,reason,notes,created_at) VALUES(?,?,?,?,?,?)",
                    (d["contract_id"], disc, pay_s, discount_reason, "", now()))
                audit(user_id, "تسجيل خصم", f"{fmt_money(disc)} | {discount_reason} | {d['receipt_no']}", con=con)
        else:
            con.row_factory = sqlite3.Row
            o = con.execute("SELECT amount, COALESCE(voided,0) AS voided FROM payments WHERE id=?", (pid,)).fetchone()
            if not o:
                raise ValueError(t("no_data"))
            if o["voided"]:
                raise ValueError(t("voided_no_edit"))
            con.execute("UPDATE payments SET contract_id=?,amount=?,pay_date=?,due_date=?,method=?,receipt_no=?,notes=? WHERE id=?", vals + (pid,))
            audit(user_id, "تعديل دفعة", f"{d['receipt_no']} | {fmt_money(D(o['amount']))} → {fmt_money(D(amount))}", con=con)
        con.commit()
    except Exception:
        con.rollback(); log.exception("Saving payment failed"); raise
    finally:
        con.close()

def save_discount_record(d, user_id, *, installment_seq=None, expected_remaining=None):
    """Record a discount that lowers what the tenant owes (opening first, then oldest installment)."""
    amount = collection_payment_amount(d["amount"])
    if not 0 < amount < float("inf"): raise ValueError(t("discount_positive"))
    disc_s = norm_date(d["discount_date"])
    if not disc_s: raise ValueError(t("invalid_date"))
    due_s = norm_date(d.get("due_date")) if d.get("due_date") else ""
    if d.get("due_date") and not due_s: raise ValueError(t("invalid_date"))
    cid = d["contract_id"]
    reason = (d.get("reason") or "").strip()
    notes = (d.get("notes") or "").strip()
    con = get_db_connection()
    try:
        if installment_seq is not None:
            con.execute("BEGIN IMMEDIATE")
            con.row_factory = sqlite3.Row
            paid, discd = _credit_totals(con, cid)
            extra = _standing_openings(con).get(cid, D0)
            open_left = max(D0, extra - paid - discd) if extra > 0 else D0
            if installment_seq == "opening":
                if (open_left <= Decimal("0.005") or D(amount) > open_left
                        or open_left != D(expected_remaining)):
                    raise ValueError(t("opening_balance_stale"))
            else:
                if open_left > Decimal("0.005"):
                    raise ValueError(t("collect_opening_first"))
                first_open = next(
                    (row for row in all_installment_rows(contract_id=cid, con=con)
                     if row["status"] != "paid" and row["contract_type"] != "مصروف"),
                    None,
                )
                remaining = first_open["remaining"] if first_open is not None else D0
                if (first_open is None or first_open["seq"] != installment_seq
                        or first_open["due_date"] != due_s
                        or remaining != D(expected_remaining)):
                    raise ValueError(t("discount_stale"))
                if D(amount) > remaining:
                    raise ValueError(t("discount_exceeds_remaining"))
        cur = con.execute(
            "INSERT INTO discounts(contract_id,amount,discount_date,reason,notes,created_at) VALUES(?,?,?,?,?,?)",
            (cid, amount, disc_s, reason, notes, now()))
        did = cur.lastrowid
        audit(user_id, "تسجيل خصم", f"{fmt_money(D(amount))} | {reason}", con=con)
        con.commit()
        return did
    except Exception:
        con.rollback(); log.exception("Saving discount failed"); raise
    finally:
        con.close()

def void_discount_record(did, reason, user_id):
    reason = (reason or "").strip()
    if not reason:
        raise ValueError(t("void_reason_required"))
    r = q1("SELECT * FROM discounts WHERE id=?", (did,))
    if not r:
        raise ValueError(t("no_data"))
    if r["voided"]:
        raise ValueError(t("voided_no_edit"))
    con = get_db_connection()
    try:
        con.execute("UPDATE discounts SET voided=1, void_reason=?, voided_at=?, voided_by=? WHERE id=?",
                    (reason, now(), user_id, did))
        audit(user_id, "إلغاء خصم", f"{fmt_money(D(r['amount']))} | {reason}", con=con)
        con.commit()
    except Exception:
        con.rollback(); raise
    finally:
        con.close()
    return True

def save_ticket_record(d, user_id, tid=None):
    con = get_db_connection()
    try:
        ticket_no = (d.get("ticket_no") or "").strip() or next_ticket_no(con)
        vals = (ticket_no, d["unit_id"], d["tenant_id"] or None, d["issue_type"], d["description"], d["priority"], d["status"], d["assigned_to"], pm(d["est_cost"]), pm(d["act_cost"]))
        if tid is None:
            con.execute("INSERT INTO tickets(ticket_no,unit_id,tenant_id,issue_type,description,priority,status,assigned_to,est_cost,act_cost,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)", vals + (now(),))
            audit(user_id, "طلب صيانة", ticket_no, con=con)
        else:
            con.execute("UPDATE tickets SET ticket_no=?,unit_id=?,tenant_id=?,issue_type=?,description=?,priority=?,status=?,assigned_to=?,est_cost=?,act_cost=?,resolved_at=? WHERE id=?", vals + (now() if d["status"] == "مغلقة" else None, tid))
            audit(user_id, "تعديل صيانة", ticket_no, con=con)
        con.commit()
    except sqlite3.IntegrityError:
        con.rollback(); raise ValueError(t("dup_ticket"))
    except Exception:
        con.rollback(); log.exception("Saving ticket failed"); raise
    finally:
        con.close()

def financial_totals(year=None, start_s=None, end_s=None):
    r = {k: D0 for k in ("rev_net", "rev_vat", "exp_net", "exp_vat", "cash_in", "cash_out", "discounts")}
    custom = bool(start_s or end_s)
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if (year is not None and not custom) else None
    if custom:
        lo, hi = start_s or "0000-01-01", end_s or "9999-12-31"
    elif fy:
        lo, hi = fy["start_date"], fy["end_date"]
    else:
        lo = hi = None
    if lo is None:
        for c in q("SELECT rent, apply_vat, vat_inclusive, contract_type, vat_rate FROM contracts WHERE status IN ('نشط','مجدد')"):
            net, vat, _ = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])
            if c["contract_type"] == "مصروف": r["exp_net"] += net; r["exp_vat"] += vat
            else: r["rev_net"] += net; r["rev_vat"] += vat
        payments = q("SELECT p.amount, c.contract_type FROM payments p JOIN contracts c ON p.contract_id = c.id WHERE COALESCE(p.voided,0) = 0")
        discounts = q("SELECT d.amount, c.contract_type FROM discounts d JOIN contracts c ON d.contract_id = c.id WHERE COALESCE(d.voided,0) = 0")
    else:
        for c in q("SELECT id, rent, apply_vat, vat_inclusive, contract_type, vat_rate FROM contracts WHERE status != 'ملغي'"):
            net, vat, gross = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])
            if gross <= 0: continue
            due = D(q1("SELECT COALESCE(SUM(amount),0) AS s FROM installments WHERE contract_id=? AND due_date BETWEEN ? AND ?", (c["id"], lo, hi))["s"])
            if due <= 0: continue
            net_part = D(due * net / gross)
            vat_part = due - net_part
            if c["contract_type"] == "مصروف": r["exp_net"] += net_part; r["exp_vat"] += vat_part
            else: r["rev_net"] += net_part; r["rev_vat"] += vat_part
        payments = q("SELECT p.amount, c.contract_type FROM payments p JOIN contracts c ON p.contract_id = c.id WHERE COALESCE(p.voided,0) = 0 AND p.pay_date BETWEEN ? AND ?", (lo, hi))
        discounts = q("SELECT d.amount, c.contract_type FROM discounts d JOIN contracts c ON d.contract_id = c.id WHERE COALESCE(d.voided,0) = 0 AND d.discount_date BETWEEN ? AND ?", (lo, hi))
    for p in payments:
        if p["contract_type"] == "مصروف": r["cash_out"] += D(p["amount"])
        else: r["cash_in"] += D(p["amount"])
    for p in discounts:
        if p["contract_type"] != "مصروف": r["discounts"] += D(p["amount"])
    r["vat_payable"] = r["rev_vat"] - r["exp_vat"]
    return r

def vat_report_data(year=None):
    """Per-contract VAT breakdown plus output/input/net totals."""
    fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
    if not fy: year = None
    rows = []
    tot = {"out_net": D0, "out_vat": D0, "in_net": D0, "in_vat": D0}
    if year is None:
        contracts = q("""SELECT c.contract_no, c.contract_type, c.apply_vat, c.vat_inclusive,
                                COALESCE(c.vat_rate, 15) AS vat_rate, c.rent,
                                COALESCE(t.name, c.landlord_name, '—') AS party
                         FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                         WHERE c.status IN ('نشط','مجدد') ORDER BY c.contract_no""")
        for c in contracts:
            net, vat, gross = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])
            if vat <= 0: continue
            rows.append({"contract_no": c["contract_no"], "type": c["contract_type"], "party": c["party"],
                         "rate": D(c["vat_rate"]), "net": net, "vat": vat, "gross": gross})
    else:
        start_s, end_s = fy["start_date"], fy["end_date"]
        contracts = q("""SELECT c.id, c.contract_no, c.contract_type, c.apply_vat, c.vat_inclusive,
                                COALESCE(c.vat_rate, 15) AS vat_rate, c.rent,
                                COALESCE(t.name, c.landlord_name, '—') AS party
                         FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                         WHERE c.status != 'ملغي' ORDER BY c.contract_no""")
        for c in contracts:
            net, vat, gross = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])
            if gross <= 0: continue
            due = D(q1("SELECT COALESCE(SUM(amount),0) AS s FROM installments WHERE contract_id=? AND due_date BETWEEN ? AND ?",
                       (c["id"], start_s, end_s))["s"])
            if due <= 0: continue
            net_part = D(due * net / gross)
            vat_part = due - net_part
            if vat_part <= 0: continue
            rows.append({"contract_no": c["contract_no"], "type": c["contract_type"], "party": c["party"],
                         "rate": D(c["vat_rate"]), "net": net_part, "vat": vat_part, "gross": due})
    for r in rows:
        if r["type"] == "مصروف":
            tot["in_net"] += r["net"]; tot["in_vat"] += r["vat"]
        else:
            tot["out_net"] += r["net"]; tot["out_vat"] += r["vat"]
    tot["net_vat"] = tot["out_vat"] - tot["in_vat"]
    return rows, tot

# ============================================================
#  المزامنة السحابية (Supabase) — تعمل محلياً ثم تُزامن عند الطلب
# ============================================================
SYNC_DEFAULT_URL = "https://aqpvssgnkgizlcvevyvr.supabase.co"
SYNC_DEFAULT_KEY = ""

# ============================================================
#  تحديث التطبيق من GitHub · GitHub Releases updater
# ============================================================
UPDATE_REPO = "adhamelzamel1-hash/Rento"
UPDATE_RELEASES_URL = f"https://api.github.com/repos/{UPDATE_REPO}/releases?per_page=30"


def version_parts(text):
    """Return the numeric version components found in a tag/version string."""
    return tuple(int(x) for x in re.findall(r"\d+", str(text or ""))[:3])


def version_tuple(text):
    """Comparable 3-part version tuple; 4.1 and 4.1.0 compare equal."""
    parts = version_parts(text)
    if not parts:
        return (0, 0, 0)
    return parts + (0,) * (3 - len(parts))


def select_update_release(releases, current_version, asset_ext):
    """Pick the newest non-draft, non-prerelease GitHub release that ships asset_ext."""
    ext = str(asset_ext or "").lower()
    best = None
    for rel in releases if isinstance(releases, list) else []:
        if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
            continue
        asset = next((a for a in (rel.get("assets") or [])
                      if isinstance(a, dict) and str(a.get("name", "")).lower().endswith(ext)), None)
        if not asset:
            continue
        parts = version_parts(rel.get("tag_name"))
        if not parts:
            continue
        ver = version_tuple(rel.get("tag_name"))
        if best is None or ver > best[0]:
            best = (ver, parts, rel, asset)
    current = version_tuple(current_version)
    if not best:
        return {"current": str(current_version), "latest": None, "available": False}
    ver, parts, rel, asset = best
    return {
        "current": str(current_version),
        "latest": ".".join(str(x) for x in parts),
        "available": ver > current,
        "url": asset.get("browser_download_url"),
        "name": asset.get("name"),
        "size": asset.get("size"),
        "digest": asset.get("digest"),
        "url_page": rel.get("html_url"),
        "notes": (rel.get("body") or "")[:4000],
    }


def github_update_info(current_version, asset_ext, api_url=None, user_agent="Rento"):
    """Fetch GitHub releases and return the update status for the given asset type."""
    req = urllib.request.Request(api_url or UPDATE_RELEASES_URL, headers={
        "User-Agent": user_agent,
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=15, context=_ssl_context()) as resp:
        releases = json.loads(resp.read().decode("utf-8"))
    return select_update_release(releases, current_version, asset_ext)


def download_update_file(url, dest, expected_size=None, expected_digest=None,
                         progress=None, timeout=60):
    """Download url to dest atomically, verifying size/sha256 when provided."""
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    part = dest + ".part"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Rento",
        "Accept": "application/octet-stream",
    })
    sha_expected = None
    if expected_digest and str(expected_digest).lower().startswith("sha256:"):
        sha_expected = str(expected_digest).split(":", 1)[1].strip().lower()
    h = hashlib.sha256()
    got = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp, open(part, "wb") as out:
            total = expected_size or 0
            if not total:
                try:
                    total = int(resp.headers.get("Content-Length") or 0)
                except (TypeError, ValueError, AttributeError):
                    total = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if progress:
                    try:
                        progress(got, total)
                    except Exception:
                        pass
        if expected_size and got != expected_size:
            raise ValueError(f"size mismatch: got {got}, expected {expected_size}")
        if sha_expected and h.hexdigest().lower() != sha_expected:
            raise ValueError("checksum mismatch")
        os.replace(part, dest)
        return dest
    except Exception:
        try:
            if os.path.exists(part):
                os.remove(part)
        except OSError:
            pass
        raise


_PYI_ENV_VARS = ("_PYI_ARCHIVE_FILE", "_PYI_APPLICATION_HOME_DIR", "_PYI_PARENT_PROCESS_LEVEL",
                 "_PYI_SPLASH_IPC", "_MEIPASS", "_MEIPASS2")


def update_child_env(env=None):
    """Environment for the update helper/restarted exe, without this process's PyInstaller extraction vars."""
    src = os.environ if env is None else env
    return {k: v for k, v in src.items() if k.upper() not in _PYI_ENV_VARS}


def update_swap_script(current_exe, new_exe):
    """Batch script that waits for the running exe to exit, replaces it, and restarts."""
    lines = [
        "@echo off",
        "setlocal",
        f'set "NEW={new_exe}"',
        f'set "OLD={current_exe}"',
        # Do not let the restarted exe inherit this process's PyInstaller extraction vars,
        # otherwise it reuses our _MEI folder, which is deleted when we exit.
    ] + [f'set "{name}="' for name in _PYI_ENV_VARS] + [
        "for /L %%i in (1,1,90) do (",
        '  move /Y "%NEW%" "%OLD%" >nul 2>&1 && goto done',
        "  ping -n 2 127.0.0.1 >nul",
        ")",
        "goto :eof",
        ":done",
        'start "" "%OLD%"',
        'del "%~f0"',
        "",
    ]
    return "\r\n".join(lines)

# ============================================================
#  الملاك وصرفياتهم · Owners & payouts
# ============================================================

PAYOUT_METHODS = ("نقدي", "تحويل بنكي", "شيك")
PAYOUT_STATUSES = ("قيد الصرف", "تم الصرف")

def _valid_period(period):
    """Return (first_day, last_day) dates for a YYYY-MM period, else raise."""
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(period or "").strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ValueError(t("period_invalid"))
    y, mo = int(m.group(1)), int(m.group(2))
    return date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1])

def owner_payout_calc(gross, commission_pct, deductions=0):
    """Pure payout math: commission on gross collected, minus deductions."""
    gross, pct, ded = D(gross), D(commission_pct), D(deductions)
    if pct < 0 or pct > 100:
        raise ValueError(t("commission_invalid"))
    commission = D(gross * pct / Decimal("100"))
    return {"gross": gross, "commission_pct": pct, "commission": commission,
            "deductions": ded, "net": D(gross - commission - ded)}

def _deduction_lines(deductions):
    """Normalize deduction input to ([{label, amount}], total Decimal).

    Accepts a list of dicts/tuples, a single number, or None. Zero/blank
    lines are dropped; negative lines are rejected.
    """
    lines = []
    if deductions in (None, ""):
        items = []
    elif isinstance(deductions, (list, tuple)):
        items = list(deductions)
    else:
        items = [{"label": t("deductions"), "amount": deductions}]
    for item in items:
        if isinstance(item, dict):
            label, amount = item.get("label") or t("deduction"), item.get("amount")
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            label, amount = item
        else:
            label, amount = t("deduction"), item
        amount = D(amount or 0)
        if amount < 0:
            raise ValueError(t("amount_positive"))
        if amount:
            lines.append({"label": str(label).strip() or t("deduction"),
                          "amount": float(amount)})
    total = sum((D(x["amount"]) for x in lines), D0)
    return lines, D(total)

def owners_list():
    return q("""SELECT o.*,
                (SELECT COUNT(*) FROM properties WHERE owner_id=o.id) AS properties,
                (SELECT COALESCE(SUM(net),0) FROM owner_payouts
                 WHERE owner_id=o.id AND status='قيد الصرف') AS pending_net
                FROM owners o ORDER BY o.name""")

def save_owner(data, user_id=None, owner_id=None):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError(t("name") + "?")
    pct = D(data.get("commission_pct") or 0)
    if pct < 0 or pct > 100:
        raise ValueError(t("commission_invalid"))
    vals = (name, data.get("phone") or "", data.get("email") or "",
            float(pct), data.get("notes") or "")
    if owner_id is None:
        oid = ex("INSERT INTO owners(name,phone,email,commission_pct,notes,created_at) "
                 "VALUES(?,?,?,?,?,?)", vals + (now(),))
        if user_id: audit(user_id, "إضافة مالك", name)
        return oid
    ex("UPDATE owners SET name=?,phone=?,email=?,commission_pct=?,notes=? WHERE id=?",
       vals + (owner_id,))
    if user_id: audit(user_id, "تعديل مالك", name)
    return owner_id

def delete_owner(owner_id, user_id=None):
    if q1("SELECT 1 FROM properties WHERE owner_id=?", (owner_id,)):
        raise ValueError(t("owner_has_properties"))
    if q1("SELECT 1 FROM owner_payouts WHERE owner_id=?", (owner_id,)):
        raise ValueError(t("owner_has_payouts"))
    row = q1("SELECT name FROM owners WHERE id=?", (owner_id,))
    ex("DELETE FROM owners WHERE id=?", (owner_id,))
    if user_id: audit(user_id, "حذف مالك", f"{row['name'] if row else ''} (#{owner_id})")
    return True

def owner_statement(owner_id, period):
    """Collected-rent statement for one owner and YYYY-MM period.

    Gross is actual payments received in the period (pay_date inside the
    month, not voided, income contracts only) on the owner's properties —
    not billed rent. Commission uses the owner's default %.
    """
    owner = q1("SELECT * FROM owners WHERE id=?", (owner_id,))
    if not owner:
        raise ValueError(t("no_data"))
    first, last = _valid_period(period)
    pays = q("""SELECT p.id, p.pay_date, p.amount, p.method, p.receipt_no,
                       c.contract_no, u.unit_no, pr.id AS property_id, pr.name AS property,
                       COALESCE(tn.name, c.landlord_name, '—') AS party
                FROM payments p
                JOIN contracts c ON p.contract_id = c.id
                JOIN units u ON c.unit_id = u.id
                JOIN properties pr ON u.property_id = pr.id
                LEFT JOIN tenants tn ON c.tenant_id = tn.id
                WHERE pr.owner_id = ? AND COALESCE(p.voided,0) = 0
                  AND c.contract_type != 'مصروف'
                  AND p.pay_date >= ? AND p.pay_date <= ?
                ORDER BY p.pay_date, p.id""",
             (owner_id, first.isoformat(), last.isoformat()))
    gross = sum((D(p["amount"]) for p in pays), D0)
    calc = owner_payout_calc(gross, owner["commission_pct"] or 0)
    by_property = {}
    for p in pays:
        entry = by_property.setdefault(p["property_id"],
                                       {"property_id": p["property_id"],
                                        "property": p["property"], "collected": D0, "payments": 0})
        entry["collected"] += D(p["amount"])
        entry["payments"] += 1
    existing = q("""SELECT * FROM owner_payouts WHERE owner_id=? AND period=?
                    ORDER BY id DESC""", (owner_id, str(period).strip()))
    return {"owner": owner, "period": str(period).strip(),
            "from": first.isoformat(), "to": last.isoformat(),
            "payments": pays, "by_property": list(by_property.values()),
            "existing_payouts": existing, **calc}

def record_owner_payout(owner_id, period, deductions=None, method="تحويل بنكي",
                        reference="", status="قيد الصرف", pay_date=None, notes="",
                        commission_pct=None, allow_duplicate=False, user_id=None):
    """Snapshot the statement into a payout row (amounts frozen at record time)."""
    stmt = owner_statement(owner_id, period)
    if stmt["existing_payouts"] and not allow_duplicate:
        raise ValueError(t("dup_payout"))
    lines, ded_total = _deduction_lines(deductions)
    pct = stmt["commission_pct"] if commission_pct in (None, "") else D(commission_pct)
    calc = owner_payout_calc(stmt["gross"], pct, ded_total)
    if calc["net"] < 0:
        raise ValueError(t("payout_negative"))
    if method not in PAYOUT_METHODS:
        method = "تحويل بنكي"
    if status not in PAYOUT_STATUSES:
        status = "قيد الصرف"
    pay_date = norm_date(pay_date) or today_s()
    pid = ex("""INSERT INTO owner_payouts(owner_id,period,gross,commission_pct,commission,
                deductions,deduction_lines,net,pay_date,method,reference,status,notes,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
             (owner_id, stmt["period"], float(calc["gross"]), float(calc["commission_pct"]),
              float(calc["commission"]), float(calc["deductions"]),
              json.dumps(lines, ensure_ascii=False), float(calc["net"]), pay_date,
              method, reference or "", status, notes or "", now()))
    if user_id:
        audit(user_id, "تسجيل صرفية مالك",
              f"{stmt['owner']['name']} · {stmt['period']} · {fmt_money(calc['net'])}")
    return pid

def owner_payouts_list(owner_id=None):
    sql = """SELECT p.*, o.name AS owner_name FROM owner_payouts p
             LEFT JOIN owners o ON p.owner_id=o.id"""
    params = ()
    if owner_id is not None:
        sql += " WHERE p.owner_id=?"
        params = (owner_id,)
    return q(sql + " ORDER BY p.period DESC, p.id DESC", params)

def set_payout_status(payout_id, status, user_id=None):
    if status not in PAYOUT_STATUSES:
        raise ValueError(t("status"))
    ex("UPDATE owner_payouts SET status=? WHERE id=?", (status, payout_id))
    return True

def delete_owner_payout(payout_id, user_id=None):
    row = q1("SELECT period FROM owner_payouts WHERE id=?", (payout_id,))
    ex("DELETE FROM owner_payouts WHERE id=?", (payout_id,))
    if user_id: audit(user_id, "حذف صرفية مالك", f"#{payout_id} · {row['period'] if row else ''}")
    return True

SYNC_LOCK = threading.Lock()
SYNC_PULL_PAGE = 1000
SYNC_PULL_MAX_PAGES = 200
# Incremental pull re-reads this much history before the watermark, because
# updated_at is stamped by each device's clock: a device whose clock runs
# behind can push a record older than our watermark. A full pull at least
# every SYNC_FULL_PULL_DAYS bounds how long such a record can stay unseen.
SYNC_PULL_OVERLAP = timedelta(days=2)
SYNC_FULL_PULL_DAYS = 7

SYNC_TABLES = ("owners", "properties", "units", "tenants", "contracts", "payments", "discounts", "tickets", "owner_payouts", "fiscal_years")
SYNC_FIELDS = {
    "owners": ("name", "phone", "email", "commission_pct", "notes", "created_at"),
    "owner_payouts": ("period", "gross", "commission_pct", "commission", "deductions",
                      "deduction_lines", "net", "pay_date", "method", "reference",
                      "status", "notes", "created_at"),
    "properties": ("name", "type", "address", "city", "region", "notes", "created_at"),
    "units": ("unit_no", "floor", "area", "bedrooms", "bathrooms", "rent", "status", "notes"),
    "tenants": ("name", "id_no", "phone", "email", "address", "work", "notes", "opening_balance",
                "tenant_type", "representative", "rep_phone", "rep_id_no", "created_at"),
    "contracts": ("contract_no", "start_date", "end_date", "rent", "cycle", "due_timing", "deposit", "status", "vat_inclusive",
                  "apply_vat", "contract_type", "landlord_name", "notes", "created_at", "vat_rate", "renewed_from"),
    "payments": ("amount", "pay_date", "due_date", "method", "receipt_no", "notes", "created_at",
                 "voided", "void_reason", "voided_at"),
    "discounts": ("amount", "discount_date", "reason", "notes", "created_at",
                  "voided", "void_reason", "voided_at"),
    "tickets": ("ticket_no", "issue_type", "description", "priority", "status", "assigned_to",
                "est_cost", "act_cost", "created_at", "resolved_at"),
    "fiscal_years": ("start_date", "end_date", "created_at"),
}
SYNC_REFS = {
    "properties": {"owner_id": ("owners", "owner_uid", False)},
    "owner_payouts": {"owner_id": ("owners", "owner_uid", True)},
    "units": {"property_id": ("properties", "property_uid", True)},
    "contracts": {"unit_id": ("units", "unit_uid", True), "tenant_id": ("tenants", "tenant_uid", False)},
    "payments": {"contract_id": ("contracts", "contract_uid", True)},
    "discounts": {"contract_id": ("contracts", "contract_uid", True)},
    "tickets": {"unit_id": ("units", "unit_uid", False), "tenant_id": ("tenants", "tenant_uid", False)},
}

def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

def to_iso(dt):
    if dt is None: return None
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

def parse_ts(s):
    if not s: return None
    try:
        dt = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

def setting_get(key, default=""):
    r = q1("SELECT value FROM settings WHERE key=?", (key,))
    if not r or r["value"] is None: return default
    return r["value"]

def setting_set(key, value):
    ex("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, "" if value is None else str(value)))

class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]

def dpapi_encrypt(text):
    if os.name != "nt" or not text: return ""
    try:
        data = text.encode("utf-8")
        buf = ctypes.create_string_buffer(data)
        in_blob = _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        out_blob = _DataBlob()
        ok = ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob))
        if not ok: return ""
        raw = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out_blob.pbData, ctypes.c_void_p))
        return base64.b64encode(raw).decode("ascii")
    except Exception:
        log.exception("DPAPI encryption failed")
        return ""

def dpapi_decrypt(encoded):
    if os.name != "nt" or not encoded: return ""
    try:
        data = base64.b64decode(encoded)
        buf = ctypes.create_string_buffer(data)
        in_blob = _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        out_blob = _DataBlob()
        ok = ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob))
        if not ok: return ""
        raw = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out_blob.pbData, ctypes.c_void_p))
        return raw.decode("utf-8")
    except Exception:
        log.exception("DPAPI decryption failed")
        return ""

def cloud_store_password(password):
    if password: setting_set("sync_password_enc", dpapi_encrypt(password))
    else: setting_set("sync_password_enc", "")

def cloud_saved_password():
    return dpapi_decrypt(setting_get("sync_password_enc"))

def refresh_token_get():
    enc = setting_get("sync_refresh_token_enc")
    if enc:
        token = dpapi_decrypt(enc)
        if token:
            return token
        log.warning("Stored refresh token could not be decrypted")
    legacy = setting_get("sync_refresh_token")
    if legacy:
        refresh_token_set(legacy)
        return legacy
    return ""

def refresh_token_set(token):
    token = token or ""
    if not token:
        setting_set("sync_refresh_token_enc", "")
        setting_set("sync_refresh_token", "")
        return
    enc = dpapi_encrypt(token)
    if enc:
        setting_set("sync_refresh_token_enc", enc)
        setting_set("sync_refresh_token", "")
    else:
        log.warning("DPAPI unavailable; refresh token stored without encryption")
        setting_set("sync_refresh_token", token)
        setting_set("sync_refresh_token_enc", "")

def _ensure_sync_conflicts_table(con):
    """Local backup of local edits that lost a sync conflict.

    Rows are never synced or auto-deleted; they exist so an overwritten
    unpushed edit can be inspected/recovered by hand instead of vanishing.
    The UNIQUE key makes re-pulling the same conflict (incremental-pull
    overlap) idempotent.
    """
    con.execute("""CREATE TABLE IF NOT EXISTS sync_conflicts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tbl TEXT NOT NULL, uid TEXT NOT NULL, reason TEXT NOT NULL,
        local_updated_at TEXT, remote_updated_at TEXT,
        local_data TEXT, remote_data TEXT, created_at TEXT NOT NULL,
        UNIQUE(tbl, uid, reason, local_updated_at, remote_updated_at))""")

def _backup_sync_conflict(con, tbl, uid, reason, local_row, rec):
    _ensure_sync_conflicts_table(con)
    local_data = dict(local_row) if local_row is not None else None
    cur = con.execute(
        "INSERT OR IGNORE INTO sync_conflicts"
        "(tbl, uid, reason, local_updated_at, remote_updated_at, local_data, remote_data, created_at)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (tbl, uid, reason,
         local_data.get("updated_at") if local_data else None,
         rec.get("updated_at"),
         json.dumps(local_data, ensure_ascii=False, default=str) if local_data else None,
         json.dumps(rec, ensure_ascii=False, default=str),
         utc_now()))
    return cur.rowcount > 0

# --- Pure conflict decisions (unit-tested in tests/test_sync_conflicts.py) ---
def sync_local_is_dirty(local_dt, last_push_dt):
    """True when a local edit has not been pushed yet.

    With no recorded push, every local record is unpushed. Records applied
    from the server carry the remote timestamp, which is <= the push-start
    watermark recorded after that sync, so they do not read as dirty.
    """
    return bool(local_dt) and (last_push_dt is None or local_dt > last_push_dt)

def sync_decide_delete(local_dt, remote_dt, last_push_dt):
    """'apply', 'apply_conflict' (backs up a dirty local edit first),
    'keep_local' (local edit is newer than the delete: resurrect it), or
    'skip' (unusable remote timestamp: never delete on a guess)."""
    if remote_dt is None:
        return "skip"
    if local_dt is not None and local_dt > remote_dt:
        return "keep_local"
    if sync_local_is_dirty(local_dt, last_push_dt):
        return "apply_conflict"
    return "apply"

def sync_decide_live(local_dt, remote_dt, last_push_dt):
    """'apply', 'apply_conflict' (remote wins over a dirty local edit,
    which is backed up first), or 'skip' (local is same/newer)."""
    if remote_dt is None:
        return "skip"
    if local_dt is not None and local_dt >= remote_dt:
        return "skip"
    if sync_local_is_dirty(local_dt, last_push_dt):
        return "apply_conflict"
    return "apply"

def sync_filter_push(records, server_versions):
    """Split outgoing records into (to_push, skipped_older).

    server_versions maps (tbl, uid) -> server updated_at datetime. A record
    is pushed only when it is strictly newer than the server copy (or the
    server has none), so a stale device cannot roll the server back.
    """
    to_push, skipped = [], 0
    for rec in records:
        server_dt = server_versions.get((rec.get("tbl"), rec.get("uid")))
        local_dt = parse_ts(rec.get("updated_at"))
        if server_dt is not None and (local_dt is None or local_dt <= server_dt):
            skipped += 1
            continue
        to_push.append(rec)
    return to_push, skipped

def sync_pull_since(watermark, last_full_pull, now=None):
    """ISO timestamp for an incremental pull, or None for a full pull.

    Full pull when there is no watermark yet or the last full pull is
    older than SYNC_FULL_PULL_DAYS (bounds clock-skew misses); otherwise
    watermark minus the overlap window.
    """
    wm = parse_ts(watermark)
    if wm is None:
        return None
    now = now or datetime.now(timezone.utc)
    full = parse_ts(last_full_pull)
    if full is None or now - full > timedelta(days=SYNC_FULL_PULL_DAYS):
        return None
    return to_iso(wm - SYNC_PULL_OVERLAP)

def ensure_sync_schema():
    con = get_db_connection()
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS sync_tombstones(
            tbl TEXT NOT NULL, uid TEXT NOT NULL, deleted_at TEXT NOT NULL,
            PRIMARY KEY(tbl, uid))""")
        _ensure_sync_conflicts_table(con)
        for tbl in SYNC_TABLES:
            cols = {r[1] for r in con.execute(f"PRAGMA table_info({tbl})").fetchall()}
            if not cols: continue
            if "uid" not in cols: con.execute(f"ALTER TABLE {tbl} ADD COLUMN uid TEXT")
            if "updated_at" not in cols: con.execute(f"ALTER TABLE {tbl} ADD COLUMN updated_at TEXT")
            con.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS ux_sync_{tbl}_uid ON {tbl}(uid)")
            if tbl == "fiscal_years":
                con.execute("UPDATE fiscal_years SET uid = CAST(year AS TEXT) WHERE uid IS NULL OR uid = ''")
                con.execute("UPDATE fiscal_years SET updated_at = ? WHERE updated_at IS NULL OR updated_at = ''", (utc_now(),))
            else:
                for (rid,) in con.execute(f"SELECT id FROM {tbl} WHERE uid IS NULL OR uid = ''").fetchall():
                    con.execute(f"UPDATE {tbl} SET uid = ? WHERE id = ?", (uuid.uuid4().hex, rid))
                con.execute(f"UPDATE {tbl} SET updated_at = ? WHERE updated_at IS NULL OR updated_at = ''", (utc_now(),))

            pk_where = "year = NEW.year" if tbl == "fiscal_years" else "id = NEW.id"
            uid_expr = "CAST(NEW.year AS TEXT)" if tbl == "fiscal_years" else "lower(hex(randomblob(16)))"
            con.execute(f"DROP TRIGGER IF EXISTS trg_sync_{tbl}_ins")
            con.execute(f"""CREATE TRIGGER trg_sync_{tbl}_ins AFTER INSERT ON {tbl}
                WHEN NEW.uid IS NULL
                BEGIN
                    UPDATE {tbl} SET uid = {uid_expr},
                        updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
                    WHERE {pk_where};
                END""")
            con.execute(f"DROP TRIGGER IF EXISTS trg_sync_{tbl}_upd")
            con.execute(f"""CREATE TRIGGER trg_sync_{tbl}_upd AFTER UPDATE ON {tbl}
                WHEN NEW.updated_at IS OLD.updated_at
                BEGIN
                    UPDATE {tbl} SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
                    WHERE {pk_where};
                END""")
            con.execute(f"DROP TRIGGER IF EXISTS trg_sync_{tbl}_del")
            con.execute(f"""CREATE TRIGGER trg_sync_{tbl}_del AFTER DELETE ON {tbl}
                WHEN OLD.uid IS NOT NULL
                BEGIN
                    INSERT OR REPLACE INTO sync_tombstones(tbl, uid, deleted_at)
                    VALUES('{tbl}', OLD.uid, strftime('%Y-%m-%dT%H:%M:%fZ','now'));
                END""")
        # A database upgraded from a build whose SYNC_TABLES lacked a table
        # may have advanced its pull watermark past records the cloud holds
        # for that table (e.g. discounts added in 4.1.6). Force one full pull
        # whenever the synced table set changes.
        tables_sig = ",".join(SYNC_TABLES)
        row = con.execute("SELECT value FROM settings WHERE key='sync_schema_tables'").fetchone()
        if not row or row[0] != tables_sig:
            con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('sync_schema_tables',?)",
                        (tables_sig,))
            con.execute("DELETE FROM settings WHERE key IN ('sync_pull_watermark','sync_last_full_pull')")
        con.commit()
    finally:
        con.close()

def sync_export():
    maps = {}
    for tbl in ("owners", "properties", "units", "tenants", "contracts"):
        maps[tbl] = {r["id"]: r["uid"] for r in q(f"SELECT id, uid FROM {tbl}")}
    out = []
    for tbl in SYNC_TABLES:
        for row in q(f"SELECT * FROM {tbl}"):
            if not row["uid"]: continue
            data = {k: row[k] for k in SYNC_FIELDS[tbl]}
            for col, (reftbl, key, _required) in SYNC_REFS.get(tbl, {}).items():
                ref_id = row[col]
                data[key] = maps[reftbl].get(ref_id) if ref_id else None
            out.append({"tbl": tbl, "uid": row["uid"], "data": data,
                        "updated_at": row["updated_at"], "deleted": False})
    for t in q("SELECT tbl, uid, deleted_at FROM sync_tombstones"):
        out.append({"tbl": t["tbl"], "uid": t["uid"], "data": {}, "updated_at": t["deleted_at"], "deleted": True})
    return out

def sync_collect_push(last_push_at, force=()):
    """Records changed since the last push, plus any (tbl, uid) in force.

    Forced records are local edits that just survived a newer-looking
    server tombstone; they must be re-pushed (resurrected) even if their
    timestamp predates the last-push watermark, or the server would keep
    the delete and every other device would lose the record.
    """
    records = sync_export()
    # A recreated fiscal year can leave both a live row and its old
    # tombstone; sending both would duplicate the primary key in one
    # upsert batch. Keep only the newest record per (tbl, uid).
    newest = {}
    for r in records:
        key = (r["tbl"], r["uid"])
        stamp = parse_ts(r["updated_at"])
        if key not in newest or (stamp is not None and
                                 (parse_ts(newest[key]["updated_at"]) is None
                                  or stamp >= parse_ts(newest[key]["updated_at"]))):
            newest[key] = r
    records = list(newest.values())
    last = parse_ts(last_push_at)
    if not last: return records
    forced = set(force or ())
    return [r for r in records
            if (parse_ts(r["updated_at"]) or last) > last
            or (r["tbl"], r["uid"]) in forced]

def sync_apply_records(records):
    stats = {"applied": 0, "skipped": 0, "deleted": 0, "overwritten": 0,
             "conflicts": 0, "resurrect": []}
    last_push_dt = parse_ts(setting_get("sync_last_push"))
    valid = [r for r in records if isinstance(r, dict) and r.get("tbl") in SYNC_FIELDS and r.get("uid")]
    deletes = sorted([r for r in valid if r.get("deleted")], key=lambda r: -SYNC_TABLES.index(r["tbl"]))
    lives = sorted([r for r in valid if not r.get("deleted")], key=lambda r: SYNC_TABLES.index(r["tbl"]))
    for rec in deletes + lives:
        tbl, uid = rec["tbl"], rec["uid"]
        con = get_db_connection()
        con.row_factory = sqlite3.Row
        try:
            if tbl == "fiscal_years":
                local = con.execute("SELECT * FROM fiscal_years WHERE uid=?", (uid,)).fetchone()
            else:
                local = con.execute(f"SELECT * FROM {tbl} WHERE uid=?", (uid,)).fetchone()
            if rec.get("deleted"):
                if not local: continue
                local_dt = parse_ts(local["updated_at"])
                decision = sync_decide_delete(local_dt, parse_ts(rec.get("updated_at")), last_push_dt)
                if decision == "skip":
                    log.warning("Sync delete without usable timestamp ignored %s/%s", tbl, uid)
                    stats["skipped"] += 1
                    continue
                if decision == "keep_local":
                    # Local edit is newer than the delete: keep it and have
                    # the caller re-push it so the server tombstone is
                    # replaced instead of silently erasing the edit here.
                    if _backup_sync_conflict(con, tbl, uid, "delete_vs_edit", local, rec):
                        stats["conflicts"] += 1
                    con.commit()
                    stats["resurrect"].append((tbl, uid))
                    log.warning("Sync delete older than local edit kept local %s/%s "
                                "(local %s, deleted %s)", tbl, uid,
                                local["updated_at"], rec.get("updated_at"))
                    continue
                if decision == "apply_conflict":
                    # Delete wins, but the local edit was never pushed:
                    # back it up in the same transaction as the delete.
                    if _backup_sync_conflict(con, tbl, uid, "delete_over_dirty", local, rec):
                        stats["conflicts"] += 1
                        stats["overwritten"] += 1
                if tbl == "fiscal_years":
                    year = local["year"]
                    con.execute("DELETE FROM year_openings WHERE year=?", (year,))
                    con.execute("DELETE FROM fiscal_years WHERE year=?", (year,))
                else:
                    if tbl == "contracts":
                        con.execute("DELETE FROM installments WHERE contract_id=?", (local["id"],))
                        con.execute("DELETE FROM year_openings WHERE contract_id=?", (local["id"],))
                        con.execute("DELETE FROM discounts WHERE contract_id=?", (local["id"],))
                    con.execute(f"DELETE FROM {tbl} WHERE uid=?", (uid,))
                con.execute("DELETE FROM sync_tombstones WHERE tbl=? AND uid=?", (tbl, uid))
                if tbl == "contracts": refresh_unit_status(local["unit_id"], con=con)
                con.commit()
                stats["deleted"] += 1
                continue

            remote_dt = parse_ts(rec.get("updated_at"))
            local_dt = parse_ts(local["updated_at"]) if local else None
            decision = sync_decide_live(local_dt, remote_dt, last_push_dt)
            if decision == "skip":
                if not remote_dt: stats["skipped"] += 1
                continue
            overwritten = decision == "apply_conflict"
            if overwritten:
                log.warning("Sync replaced unsynced local edit %s/%s (local %s, remote %s)",
                            tbl, uid, local["updated_at"], rec.get("updated_at"))

            data = rec.get("data") or {}
            if tbl == "contracts" and not data.get("due_timing"):
                data = dict(data)
                data["due_timing"] = "بداية الفترة"
            refs = {}
            missing = False
            for col, (reftbl, key, required) in SYNC_REFS.get(tbl, {}).items():
                ref_uid = data.get(key)
                row_ref = con.execute(f"SELECT id FROM {reftbl} WHERE uid=?", (ref_uid,)).fetchone() if ref_uid else None
                if row_ref: refs[col] = row_ref["id"]
                else:
                    refs[col] = None
                    if required: missing = True
            if missing:
                stats["skipped"] += 1
                continue
            if overwritten and _backup_sync_conflict(con, tbl, uid, "overwrite_dirty", local, rec):
                stats["conflicts"] += 1

            remote_iso = to_iso(remote_dt)
            cols = list(SYNC_FIELDS[tbl]) + list(refs.keys())
            vals = [data.get(k) for k in SYNC_FIELDS[tbl]] + list(refs.values())
            new_id = None
            if tbl == "fiscal_years":
                year = int(uid)
                if local:
                    con.execute("UPDATE fiscal_years SET start_date=?, end_date=?, created_at=?, uid=?, updated_at=? WHERE year=?",
                                vals + [uid, remote_iso, year])
                else:
                    con.execute("INSERT INTO fiscal_years(year, start_date, end_date, created_at, uid, updated_at) VALUES(?,?,?,?,?,?)",
                                [year] + vals + [uid, remote_iso])
            elif local:
                sets = ", ".join(f"{c}=?" for c in cols + ["uid", "updated_at"])
                con.execute(f"UPDATE {tbl} SET {sets} WHERE id=?", vals + [uid, remote_iso, local["id"]])
            else:
                all_cols = cols + ["uid", "updated_at"]
                sql_insert = f"INSERT INTO {tbl}({','.join(all_cols)}) VALUES({','.join('?' * len(all_cols))})"
                try:
                    con.execute(sql_insert, vals + [uid, remote_iso])
                except sqlite3.IntegrityError:
                    if tbl != "tickets": raise
                    data = dict(data)
                    data["ticket_no"] = f"{data.get('ticket_no') or 'TKT'}-{uid[:4].upper()}"
                    vals = [data.get(k) for k in SYNC_FIELDS[tbl]] + list(refs.values())
                    remote_iso = utc_now()
                    con.execute(sql_insert, vals + [uid, remote_iso])
                new_id = con.execute(f"SELECT id FROM {tbl} WHERE uid=?", (uid,)).fetchone()["id"]
            if tbl == "contracts":
                cid = local["id"] if local else new_id
                if cid: regenerate_installments(cid, con=con)
                refresh_unit_status(refs.get("unit_id") or (local["unit_id"] if local else None), con=con)
            # A live record that just won must not keep a stale local
            # tombstone: pushing both would re-delete it (and duplicate
            # the primary key inside one upsert batch).
            con.execute("DELETE FROM sync_tombstones WHERE tbl=? AND uid=?", (tbl, uid))
            con.commit()
            stats["applied"] += 1
            if overwritten: stats["overwritten"] += 1
            if tbl == "fiscal_years":
                # carry reads through its own connection, so it must run after the record commit
                try: carry_balances(int(uid))
                except ValueError as exc:
                    log.warning("Carry-forward failed for year %s: %s", uid, exc)
        except (sqlite3.IntegrityError, sqlite3.OperationalError, ValueError) as exc:
            con.rollback()
            log.warning("Skipped sync record %s/%s: %s", tbl, uid, exc)
            stats["skipped"] += 1
        finally:
            con.close()
    return stats

class CloudError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status

class CloudClient:
    def __init__(self, url=None, key=None):
        self.url = (url if url is not None else setting_get("sync_url", SYNC_DEFAULT_URL)).strip().rstrip("/")
        self.key = (key if key is not None else (setting_get("sync_key") or SYNC_DEFAULT_KEY)).strip()
        # Credentials/tokens go to this URL: HTTPS only, except a local
        # dev server on loopback.
        _u = urllib.parse.urlparse(self.url)
        _local = _u.hostname in ("localhost", "127.0.0.1", "::1")
        if not self.key or not (_u.scheme == "https" or (_u.scheme == "http" and _local)):
            raise CloudError(t("cloud_required"))

    def _request(self, method, path, body=None, token=None, extra_headers=None):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if token: headers["Authorization"] = f"Bearer {token}"
        if extra_headers: headers.update(extra_headers)
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
                raw = resp.read()
                return json.loads(raw.decode("utf-8")) if raw.strip() else None
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try: info = json.loads(raw)
            except ValueError: info = {}
            msg = (info.get("msg") or info.get("message") or info.get("error_description")
                   or info.get("error") or f"HTTP {e.code}")
            raise CloudError(str(msg), e.code)
        except (urllib.error.URLError, OSError):
            raise CloudError(t("cloud_network"), 0)

    def sign_in(self, email, password):
        return self._request("POST", "/auth/v1/token?grant_type=password",
                             {"email": email, "password": password}) or {}

    def refresh(self, refresh_token):
        return self._request("POST", "/auth/v1/token?grant_type=refresh_token",
                             {"refresh_token": refresh_token}) or {}

    def pull(self, token, since=None):
        out, seen, offset = [], set(), 0
        since_filter = ""
        if since:
            since_filter = "&updated_at=gt." + urllib.parse.quote(str(since), safe="")
        for _ in range(SYNC_PULL_MAX_PAGES):
            page = self._request("GET", "/rest/v1/sync_records?select=tbl,uid,data,updated_at,deleted"
                                        + since_filter +
                                        f"&order=updated_at.asc,tbl.asc,uid.asc"
                                        f"&limit={SYNC_PULL_PAGE}&offset={offset}", token=token) or []
            if not isinstance(page, list) or not page: break
            added = 0
            for rec in page:
                if not isinstance(rec, dict): continue
                key = (rec.get("tbl"), rec.get("uid"))
                if not key[1] or key in seen: continue
                seen.add(key); out.append(rec); added += 1
            if added == 0: break
            if len(page) < SYNC_PULL_PAGE: break
            offset += len(page)
        else:
            log.warning("Sync pull stopped after %s pages (%s records); more may remain", SYNC_PULL_MAX_PAGES, len(out))
        return out

    def server_versions(self, token, records):
        """{(tbl, uid): updated_at datetime} for the given records."""
        versions = {}
        uids = sorted({str(r["uid"]) for r in records if r.get("uid")})
        for i in range(0, len(uids), 50):
            chunk = uids[i:i + 50]
            in_list = ",".join('"' + u.replace('"', "") + '"' for u in chunk)
            path = ("/rest/v1/sync_records?select=tbl,uid,updated_at&uid=in.("
                    + urllib.parse.quote(in_list, safe=",()\"") + ")")
            for row in self._request("GET", path, token=token) or []:
                if isinstance(row, dict):
                    versions[(row.get("tbl"), row.get("uid"))] = parse_ts(row.get("updated_at"))
        return versions

    def push(self, token, records):
        """Push newest-wins; returns (pushed, skipped_older).

        Preferred path is the rento_sync_push RPC (supabase_setup.sql),
        whose ON CONFLICT ... WHERE excluded.updated_at > current makes
        the check atomic on the server. Projects that have not re-run the
        setup SQL return 404 for the RPC; then fall back to fetching the
        server versions first and only merge-duplicates records that are
        strictly newer. That fallback narrows, but cannot fully close,
        the race between the version check and the write.
        """
        if not records: return 0, 0
        pushed = skipped = 0
        rpc_available = True
        for i in range(0, len(records), 200):
            chunk = records[i:i + 200]
            if rpc_available:
                try:
                    applied = self._request("POST", "/rest/v1/rpc/rento_sync_push",
                                            {"records": chunk}, token=token)
                except CloudError as e:
                    if e.status != 404:
                        raise
                    rpc_available = False
                    log.warning("rento_sync_push RPC missing; re-run supabase_setup.sql "
                                "for atomic newest-wins push, using checked fallback")
                else:
                    applied = int(applied) if isinstance(applied, (int, float)) else len(chunk)
                    pushed += applied
                    skipped += len(chunk) - applied
                    continue
            to_push, older = sync_filter_push(chunk, self.server_versions(token, chunk))
            skipped += older
            if to_push:
                self._request("POST", "/rest/v1/sync_records?on_conflict=owner,tbl,uid", to_push,
                              token=token,
                              extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"})
                pushed += len(to_push)
        if skipped:
            log.warning("Sync push skipped %s record(s) not newer than the server copy", skipped)
        return pushed, skipped

def cloud_sync_with_token(client, access_token):
    since = sync_pull_since(setting_get("sync_pull_watermark"),
                            setting_get("sync_last_full_pull"))
    remote = client.pull(access_token, since=since)
    stats = sync_apply_records(remote)
    push_start = utc_now()
    outgoing = sync_collect_push(setting_get("sync_last_push"), force=stats["resurrect"])
    pushed, push_skipped = client.push(access_token, outgoing)
    setting_set("sync_last_sync", datetime.now().strftime("%Y-%m-%d %H:%M"))
    setting_set("sync_last_push", push_start)
    # Advance the pull watermark only when nothing was skipped: a skipped
    # record (e.g. missing parent) must be re-pulled next sync, not
    # stranded behind the watermark. Overlap + weekly full pull cover
    # records stamped by a behind-running device clock.
    if stats["skipped"] == 0:
        stamps = [parse_ts(r.get("updated_at")) for r in remote if isinstance(r, dict)]
        stamps = [s for s in stamps if s]
        if stamps:
            setting_set("sync_pull_watermark", to_iso(max(stamps)))
        if since is None:
            setting_set("sync_last_full_pull", push_start)
    ex("DELETE FROM sync_tombstones WHERE deleted_at <= ?", (push_start,))
    return {"pulled": len(remote), "pushed": pushed, "applied": stats["applied"],
            "deleted": stats["deleted"], "skipped": stats["skipped"],
            "overwritten": stats["overwritten"], "conflicts": stats["conflicts"],
            "push_skipped": push_skipped, "resurrected": len(stats["resurrect"])}

def cloud_connect(url, key, email, password, remember=True, keep=True):
    client = CloudClient(url, key)
    try:
        tok = client.sign_in(email, password)
    except CloudError as e:
        if e.status in (400, 401):
            raise CloudError(t("cloud_bad_login"), e.status)
        raise
    if not tok.get("access_token") or not tok.get("refresh_token"):
        raise CloudError(t("cloud_bad_login"))
    old_email = setting_get("sync_email")
    setting_set("sync_url", url.strip())
    setting_set("sync_key", key.strip())
    setting_set("sync_email", email.strip())
    setting_set("sync_remember", "1" if remember else "0")
    setting_set("sync_keep", "1" if keep else "0")
    refresh_token_set(tok["refresh_token"] if keep else "")
    cloud_store_password(password if remember else "")
    if old_email and old_email != email.strip():
        setting_set("sync_last_push", "")
        setting_set("sync_pull_watermark", "")
        setting_set("sync_last_full_pull", "")
    return cloud_sync_with_token(client, tok["access_token"])

def cloud_auto_connect():
    email = setting_get("sync_email")
    password = cloud_saved_password()
    if not email or not password: return None
    return cloud_connect(setting_get("sync_url", SYNC_DEFAULT_URL),
                         setting_get("sync_key") or SYNC_DEFAULT_KEY,
                         email, password, remember=True,
                         keep=setting_get("sync_keep", "1") == "1")

def cloud_sync_now():
    url = setting_get("sync_url", SYNC_DEFAULT_URL)
    key = setting_get("sync_key") or SYNC_DEFAULT_KEY
    rt = refresh_token_get()
    if not rt:
        result = cloud_auto_connect()
        if result is not None: return result
        raise CloudError(t("cloud_need_signin"))
    client = CloudClient(url, key)
    try:
        tok = client.refresh(rt)
    except CloudError as e:
        if e.status in (400, 401, 403):
            refresh_token_set("")
            result = cloud_auto_connect()
            if result is not None: return result
            raise CloudError(t("cloud_session_expired"), 401)
        raise
    if tok.get("refresh_token"):
        refresh_token_set(tok["refresh_token"])
    return cloud_sync_with_token(client, tok["access_token"])

def cloud_error_text(exc):
    if isinstance(exc, CloudError):
        msg = str(exc); low = msg.lower()
        if exc.status == 0: return t("cloud_network")
        if exc.status == 404 or "could not find the table" in low or "schema cache" in low or "does not exist" in low:
            return t("cloud_missing_table")
        if exc.status in (400, 401) and any(w in low for w in ("credential", "invalid login", "password")):
            return t("cloud_bad_login")
        if exc.status in (401, 403): return t("cloud_session_expired")
        return msg
    return str(exc)

ROLE_PAGES = {
    "admin":      ["dashboard","owners","properties","units","tenants","contracts","payments","live_balances","installments","fiscal_years","tickets","reports","users","audit_logs","cloud","settings"],
    "manager":    ["dashboard","owners","properties","units","tenants","contracts","payments","live_balances","installments","fiscal_years","tickets","reports","settings"],
    "accountant": ["dashboard","owners","contracts","payments","live_balances","installments","fiscal_years","reports","settings"],
    "leasing":    ["dashboard","properties","units","tenants","contracts","live_balances","installments","tickets","settings"],
    "maintenance":["dashboard","units","tickets","settings"],
}

# ============================================================
#  شاشة تسجيل الدخول
# ============================================================

def _parse_sort_key(val):
    if val is None:
        return (0, -1e18, "")
    s = str(val).strip()
    if s in ("", "—", "None", "null", "-", "—"):
        return (0, -1e18, "")
    
    # Check date first if it looks like YYYY-MM-DD or DD/MM/YYYY
    if re.match(r'^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}', s):
        try:
            parts = [int(p) for p in re.split(r'[-/.]', s)[:3]]
            return (1, date(parts[0], parts[1], parts[2]).toordinal(), "")
        except Exception:
            pass

    # Financial / Numeric check
    cleaned = s.replace(",", "").replace("٬", "").replace("&nbsp;", " ")
    m = re.search(r'[-+]?\d+(?:\.\d+)?', cleaned)
    if m:
        try:
            num = float(m.group(0))
            if "(" in s and ")" in s and num > 0:
                num = -num
            return (0, num, "")
        except ValueError:
            pass

    return (2, 0, s.casefold())


