#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3, hashlib, os, sys, subprocess, shutil, re, glob, secrets, calendar, json, uuid, threading, queue, base64, ctypes, bisect, time
import logging, logging.handlers
import csv, io, zipfile, unicodedata, posixpath
import xml.etree.ElementTree as ET
import urllib.request, urllib.error, urllib.parse
import webbrowser
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

sqlite3.register_adapter(Decimal, float)

# --- دعم التقويم والرسوم البيانية ---
try:
    from tkcalendar import DateEntry
    HAS_CALENDAR = True
except ImportError:
    HAS_CALENDAR = False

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

# reportlab mirrors bracket glyphs again on top of the bidi output, so the
# displayed parens end up flipped; undoing the mirroring here restores them.
_MIRROR = str.maketrans({"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{", "«": "»", "»": "«"})
_EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")

def shape_ar(text):
    text = _EMOJI_RE.sub("", "" if text is None else str(text)).strip()
    if HAS_BIDI and _AR_RE.search(text):
        return get_display(arabic_reshaper.reshape(text)).translate(_MIRROR)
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

# ============================================================
#  الإعدادات والترجمة
# ============================================================
CURRENT_LANG = "ar"
CURRENT_CURRENCY = "SAR"
CURRENT_FONT_SIZE = "Medium"
CURRENT_THEME = "midnight"

THEMES = {
    "midnight": {
        "name_ar": "منتصف الليل (داكن حديث)", "name_en": "Midnight Dark",
        "base": "#0B1120", "panel": "#0F172A", "bg": "#090D16", "card": "#1E293B",
        "card_border": "#334155", "card_hover": "#26354A",
        "input": "#141E33", "input_border": "#2E3F5B", "border": "#1E293B",
        "btn2": "#334155", "btn2_hover": "#475569",
        "text": "#F8FAFC", "text2": "#E2E8F0", "muted": "#94A3B8",
        "accent": "#3B82F6", "accent_hover": "#2563EB", "accent_soft": "#60A5FA",
        "accent_glow": "#1E3A8A",
        "cyan": "#06B6D4", "cyan_hover": "#0891B2",
        "sidebar_hover": "#1E293B", "sidebar_hover_fg": "#38BDF8",
        "sidebar_active": "#1D4ED8", "sidebar_active_fg": "#FFFFFF",
        "sidebar_group": "#64748B",
    },
    "emerald": {
        "name_ar": "زمردي داكن (فاخر)", "name_en": "Emerald Modern",
        "base": "#03150F", "panel": "#062319", "bg": "#041711", "card": "#0D3326",
        "card_border": "#164E3B", "card_hover": "#134231",
        "input": "#082B1F", "input_border": "#195C46", "border": "#0F3D2E",
        "btn2": "#164E3B", "btn2_hover": "#1D6A50",
        "text": "#ECFDF5", "text2": "#D1FAE5", "muted": "#8FB3A7",
        "accent": "#10B981", "accent_hover": "#059669", "accent_soft": "#6EE7B7",
        "accent_glow": "#064E3B",
        "cyan": "#06B6D4", "cyan_hover": "#0891B2",
        "sidebar_hover": "#0F3D2E", "sidebar_hover_fg": "#6EE7B7",
        "sidebar_active": "#059669", "sidebar_active_fg": "#FFFFFF",
        "sidebar_group": "#5C8C7B",
    },
    "purple": {
        "name_ar": "بنفسجي داكن (أنيق)", "name_en": "Purple Modern",
        "base": "#0E0720", "panel": "#170C33", "bg": "#0A0517", "card": "#24144D",
        "card_border": "#432882", "card_hover": "#311B68",
        "input": "#1C0F3D", "input_border": "#5533A3", "border": "#2E1A5B",
        "btn2": "#432882", "btn2_hover": "#5936AA",
        "text": "#FAF5FF", "text2": "#EDE9FE", "muted": "#AB9BC4",
        "accent": "#8B5CF6", "accent_hover": "#7C3AED", "accent_soft": "#C4B5FD",
        "accent_glow": "#581C87",
        "cyan": "#06B6D4", "cyan_hover": "#0891B2",
        "sidebar_hover": "#2E1A5B", "sidebar_hover_fg": "#C4B5FD",
        "sidebar_active": "#7C3AED", "sidebar_active_fg": "#FFFFFF",
        "sidebar_group": "#8870B2",
    },
    "light": {
        "name_ar": "فاتح حديث (نهاري)", "name_en": "Light Clean",
        "base": "#FFFFFF", "panel": "#F8FAFC", "bg": "#F1F5F9", "card": "#FFFFFF",
        "card_border": "#CBD5E1", "card_hover": "#F8FAFC",
        "input": "#F8FAFC", "input_border": "#CBD5E1", "border": "#E2E8F0",
        "btn2": "#E2E8F0", "btn2_hover": "#CBD5E1",
        "text": "#0F172A", "text2": "#1E293B", "muted": "#64748B",
        "accent": "#2563EB", "accent_hover": "#1D4ED8", "accent_soft": "#3B82F6",
        "accent_glow": "#DBEAFE",
        "cyan": "#0891B2", "cyan_hover": "#0E7490",
        "sidebar_hover": "#E2E8F0", "sidebar_hover_fg": "#0F172A",
        "sidebar_active": "#2563EB", "sidebar_active_fg": "#FFFFFF",
        "sidebar_group": "#94A3B8",
    },
}
THEMES["studio"] = THEMES["midnight"].copy()
THEMES["midnight"] = {
    **THEMES["light"],
    "name_ar": "رينتو (أخضر فاتح)", "name_en": "Rento (Light Green)",
    "base": "#123732", "panel": "#FFFFFF", "bg": "#EEF3F0",
    "card": "#FFFFFF", "card_border": "#D6E2DC", "card_hover": "#F2F7F4",
    "input": "#F1F6F3", "input_border": "#C7D9D0", "border": "#D6E2DC",
    "btn2": "#E6F0EA", "btn2_hover": "#D5E7DC",
    "text": "#152D27", "text2": "#29453B", "muted": "#50695E",
    "accent": "#146751", "accent_hover": "#104E3E", "accent_soft": "#12624D",
    "accent_glow": "#DDF0E6", "cyan": "#13766F", "cyan_hover": "#105F5A",
    "sidebar_hover": "#E6F0EA", "sidebar_hover_fg": "#174C3D",
    "sidebar_active": "#146751", "sidebar_active_fg": "#FFFFFF",
}
TH = THEMES[CURRENT_THEME]

def theme_label(key=None):
    th = THEMES.get(key or CURRENT_THEME, THEMES["midnight"])
    return th["name_ar"] if CURRENT_LANG == "ar" else th["name_en"]

def theme_from_label(label):
    legacy = {"منتصف الليل": "midnight", "Midnight": "midnight",
              "زمردي داكن": "emerald", "Emerald": "emerald",
              "بنفسجي داكن": "purple", "Purple": "purple",
              "فاتح": "light", "Light": "light"}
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
    if not q1("SELECT 1 FROM payments WHERE contract_id=? AND COALESCE(voided,0)=0", (cid,)): return False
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
        "cloud_keep": "إبقائي مسجلاً للدخول",
        "cloud_remember": "تذكر كلمة المرور على هذا الجهاز",
        "cloud_password_note": "كلمة المرور تُحفظ مشفرة لهذا المستخدم في ويندوز فقط.",
        "cloud_bad_login": "بريد السحابة أو كلمة المرور غير صحيحة.",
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
        "cloud_keep": "Keep me signed in",
        "cloud_remember": "Remember password on this PC",
        "cloud_password_note": "The password is stored encrypted for this Windows user only.",
        "cloud_bad_login": "Wrong cloud email or password.",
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
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_no TEXT UNIQUE, unit_id INTEGER, tenant_id INTEGER, issue_type TEXT, description TEXT, priority TEXT, status TEXT DEFAULT 'مفتوحة', assigned_to TEXT, est_cost REAL, act_cost REAL, created_at TEXT, resolved_at TEXT, FOREIGN KEY(unit_id) REFERENCES units(id), FOREIGN KEY(tenant_id) REFERENCES tenants(id));
    CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, entity TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS fiscal_years(year INTEGER PRIMARY KEY, start_date TEXT, end_date TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS year_openings(year INTEGER, contract_id INTEGER, amount REAL DEFAULT 0, PRIMARY KEY(year, contract_id));
    CREATE INDEX IF NOT EXISTS idx_inst_contract ON installments(contract_id);
    CREATE INDEX IF NOT EXISTS idx_pay_contract ON payments(contract_id);
    CREATE INDEX IF NOT EXISTS idx_year_openings ON year_openings(year);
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

DATE_COLUMNS = (("contracts", "start_date"), ("contracts", "end_date"), ("payments", "pay_date"),
                ("payments", "due_date"), ("installments", "due_date"),
                ("fiscal_years", "start_date"), ("fiscal_years", "end_date"))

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

def auto_backup(keep=20):
    if not os.path.exists(DB): return
    backup_dir = os.path.join(BASE_DIR, "backups")
    os.makedirs(backup_dir, exist_ok=True)
    try: backup_db(os.path.join(backup_dir, f"rpms_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"))
    except Exception:
        log.exception("Automatic backup failed")
        return
    for f in sorted(glob.glob(os.path.join(backup_dir, "rpms_backup_*.db")))[:-keep]:
        try: os.remove(f)
        except OSError: pass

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

def all_installment_rows(tenant_id=None):
    sql = """SELECT i.contract_id, i.seq, i.due_date, i.amount, c.contract_no, c.contract_type, c.tenant_id,
                    COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop, u.unit_no
             FROM installments i JOIN contracts c ON i.contract_id = c.id
             LEFT JOIN tenants t ON c.tenant_id = t.id
             LEFT JOIN units u ON c.unit_id = u.id
             LEFT JOIN properties p ON u.property_id = p.id
             WHERE c.status != 'ملغي'"""
    params = []
    if tenant_id: sql += " AND c.tenant_id = ?"; params.append(tenant_id)
    sql += " ORDER BY i.contract_id, i.due_date, i.seq"
    pool = {r["contract_id"]: D(r["s"]) for r in q("SELECT contract_id, SUM(amount) AS s FROM payments WHERE COALESCE(voided,0) = 0 GROUP BY contract_id")}
    today = date.today(); out = []
    for r in q(sql, params):
        amt = D(r["amount"]); avail = pool.get(r["contract_id"], D0)
        alloc = min(avail, amt) if avail > 0 else D0
        pool[r["contract_id"]] = avail - alloc
        rem = amt - alloc
        due_dt = parse_date(r["due_date"]) or today
        late = (today - due_dt).days
        if rem <= Decimal("0.005"): status = "paid"
        elif late > 0: status = "overdue"
        elif alloc > 0: status = "partial"
        else: status = "upcoming"
        out.append({"contract_id": r["contract_id"], "contract_no": r["contract_no"], "contract_type": r["contract_type"],
                    "tenant_id": r["tenant_id"], "party": r["party"], "prop": r["prop"], "unit_no": r["unit_no"],
                    "seq": r["seq"], "due_date": r["due_date"], "due_dt": due_dt, "amount": amt, "paid": alloc,
                    "remaining": rem, "status": status, "days_late": late if status == "overdue" else 0})
    return out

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

def standing_carried():
    """Tenant opening balances folded into their carrier contract, keyed by contract id.

    This money belongs to no contract, so every contract-level figure (reports, statements,
    tiles, dashboard) has to add it on top of the contract total — exactly once.
    """
    carriers = tenant_carrier_map()
    out = {}
    for c in q("SELECT id, tenant_id, contract_type FROM contracts WHERE status != 'ملغي'"):
        if c["contract_type"] == "مصروف" or not c["tenant_id"]:
            continue
        if carriers.get(c["tenant_id"]) != c["id"]:
            continue
        tn = q1("SELECT opening_balance FROM tenants WHERE id=?", (c["tenant_id"],))
        if tn and abs(D(tn["opening_balance"])) >= Decimal("0.005"):
            out[c["id"]] = D(tn["opening_balance"])
    return out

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
                        "remaining": total, "credit": D0, "overdue": D0,
                        "installments": r["installments"] or 0, "open_installments": 0,
                        "expense": r["contract_type"] == "مصروف"}
    for r in q("SELECT contract_id, SUM(amount) AS s FROM payments WHERE COALESCE(voided,0)=0 GROUP BY contract_id"):
        b = out.get(r["contract_id"])
        if b is None: continue
        b["paid"] = D(r["s"])
        b["remaining"] = max(D0, b["total"] - b["paid"])
        b["credit"] = max(D0, b["paid"] - b["total"])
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
            b["remaining"] = max(D0, due - b["paid"])
            b["credit"] = max(D0, b["paid"] - due)
            if extra > 0:
                b["overdue"] += extra
    return out

def standing_overdue():
    """Overdue part of the standing opening balances (the Balance page's opening_left)."""
    out = D0
    balances = contract_balances()
    for cid, extra in standing_carried().items():
        b = balances.get(cid)
        if b is None or b["expense"] or extra <= 0:
            continue
        surplus = max(D0, b["paid"] - b["total"])
        out += max(D0, extra - surplus)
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
    rep = {"lines": [], "pays": [], "total": D0, "paid": D0, "remaining": D0, "credit": D0, "overdue": D0,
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
        for key in ("total", "paid", "remaining", "credit", "overdue"):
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

IMPORT_TABLES = ("properties", "units", "tenants", "contracts", "payments", "tickets")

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

def import_dataset(table, headers, rows, user_id):
    if table not in IMPORT_TABLE_FIELDS:
        raise ValueError(t("import_unknown_table"))
    mapping, missing, _ = import_header_map(table, headers)
    if missing:
        raise ValueError(t("import_missing") % ", ".join(import_field_label(table, k) for k in missing))
    handlers = {"properties": _imp_property, "units": _imp_unit, "tenants": _imp_tenant,
                "contracts": _imp_contract, "payments": _imp_payment, "tickets": _imp_ticket}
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
    inst_status = {"paid": t("inst_paid"), "partial": t("inst_partial"),
                   "overdue": t("inst_overdue"), "upcoming": t("inst_upcoming")}
    sheets.append((t("installments"), [t("contract"), t("seq"), t("due_date"), t("amount"),
                   t("paid"), t("remaining"), t("status")],
                   [[i["contract_no"], i["seq"], i["due_date"], float(i["amount"]), float(i["paid"]),
                     float(i["remaining"]), inst_status.get(i["status"], i["status"])] for i in installments]))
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
    return D(due["s"]) - D(paid["s"])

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
                             ) AS opening,
                       COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date BETWEEN ? AND ? AND i.due_date < ?), 0) AS due_past,
                       COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.contract_id=c.id AND COALESCE(p.voided,0)=0 AND p.pay_date BETWEEN ? AND ? AND p.pay_date <= ?), 0) AS paid_past
                FROM contracts c
                LEFT JOIN year_openings yo ON yo.year=? AND yo.contract_id=c.id
                WHERE c.status != 'ملغي' AND c.contract_type != 'مصروف'""",
             (start_s, start_s, start_s, end_s, today, start_s, end_s, today, year))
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

def save_payment_record(d, user_id, pid=None):
    amount = pm(d["amount"])
    if amount <= 0: raise ValueError(t("amount_positive"))
    pay_s = norm_date(d["pay_date"]); due_s = norm_date(d["due_date"]) if d["due_date"] else ""
    if not pay_s: raise ValueError(t("invalid_date"))
    if d["due_date"] and not due_s: raise ValueError(t("invalid_date"))
    vals = (d["contract_id"], amount, pay_s, due_s, d["method"], d["receipt_no"], d["notes"])
    con = get_db_connection()
    try:
        if pid is None:
            con.execute("INSERT INTO payments(contract_id,amount,pay_date,due_date,method,receipt_no,notes,created_at) VALUES(?,?,?,?,?,?,?,?)", vals + (now(),))
            audit(user_id, "تسجيل دفعة", f"{d['receipt_no']} | {fmt_money(D(amount))}", con=con)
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
    r = {k: D0 for k in ("rev_net", "rev_vat", "exp_net", "exp_vat", "cash_in", "cash_out")}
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
    for p in payments:
        if p["contract_type"] == "مصروف": r["cash_out"] += D(p["amount"])
        else: r["cash_in"] += D(p["amount"])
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
SYNC_DEFAULT_URL = ""
SYNC_DEFAULT_KEY = ""
SYNC_LOCK = threading.Lock()
SYNC_PULL_PAGE = 1000
SYNC_PULL_MAX_PAGES = 200

SYNC_TABLES = ("properties", "units", "tenants", "contracts", "payments", "tickets", "fiscal_years")
SYNC_FIELDS = {
    "properties": ("name", "type", "address", "city", "region", "notes", "created_at"),
    "units": ("unit_no", "floor", "area", "bedrooms", "bathrooms", "rent", "status", "notes"),
    "tenants": ("name", "id_no", "phone", "email", "address", "work", "notes", "opening_balance",
                "tenant_type", "representative", "rep_phone", "rep_id_no", "created_at"),
    "contracts": ("contract_no", "start_date", "end_date", "rent", "cycle", "due_timing", "deposit", "status", "vat_inclusive",
                  "apply_vat", "contract_type", "landlord_name", "notes", "created_at", "vat_rate", "renewed_from"),
    "payments": ("amount", "pay_date", "due_date", "method", "receipt_no", "notes", "created_at",
                 "voided", "void_reason", "voided_at"),
    "tickets": ("ticket_no", "issue_type", "description", "priority", "status", "assigned_to",
                "est_cost", "act_cost", "created_at", "resolved_at"),
    "fiscal_years": ("start_date", "end_date", "created_at"),
}
SYNC_REFS = {
    "units": {"property_id": ("properties", "property_uid", True)},
    "contracts": {"unit_id": ("units", "unit_uid", True), "tenant_id": ("tenants", "tenant_uid", False)},
    "payments": {"contract_id": ("contracts", "contract_uid", True)},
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

def ensure_sync_schema():
    con = get_db_connection()
    try:
        con.execute("""CREATE TABLE IF NOT EXISTS sync_tombstones(
            tbl TEXT NOT NULL, uid TEXT NOT NULL, deleted_at TEXT NOT NULL,
            PRIMARY KEY(tbl, uid))""")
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
        con.commit()
    finally:
        con.close()

def sync_export():
    maps = {}
    for tbl in ("properties", "units", "tenants", "contracts"):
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

def sync_collect_push(last_push_at):
    records = sync_export()
    last = parse_ts(last_push_at)
    if not last: return records
    return [r for r in records if (parse_ts(r["updated_at"]) or last) > last]

def sync_apply_records(records):
    stats = {"applied": 0, "skipped": 0, "deleted": 0, "overwritten": 0}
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
                if tbl == "fiscal_years":
                    year = local["year"]
                    con.execute("DELETE FROM year_openings WHERE year=?", (year,))
                    con.execute("DELETE FROM fiscal_years WHERE year=?", (year,))
                else:
                    if tbl == "contracts":
                        con.execute("DELETE FROM installments WHERE contract_id=?", (local["id"],))
                        con.execute("DELETE FROM year_openings WHERE contract_id=?", (local["id"],))
                    con.execute(f"DELETE FROM {tbl} WHERE uid=?", (uid,))
                con.execute("DELETE FROM sync_tombstones WHERE tbl=? AND uid=?", (tbl, uid))
                if tbl == "contracts": refresh_unit_status(local["unit_id"], con=con)
                con.commit()
                stats["deleted"] += 1
                continue

            remote_dt = parse_ts(rec.get("updated_at"))
            if not remote_dt:
                stats["skipped"] += 1
                continue
            local_dt = parse_ts(local["updated_at"]) if local else None
            if local and local_dt and local_dt >= remote_dt: continue
            overwritten = bool(local and local_dt and last_push_dt and local_dt > last_push_dt)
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
        if not self.url.startswith("http") or not self.key:
            raise CloudError(t("cloud_required"))

    def _request(self, method, path, body=None, token=None, extra_headers=None):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if token: headers["Authorization"] = f"Bearer {token}"
        if extra_headers: headers.update(extra_headers)
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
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

    def pull(self, token):
        out, seen, offset = [], set(), 0
        for _ in range(SYNC_PULL_MAX_PAGES):
            page = self._request("GET", "/rest/v1/sync_records?select=tbl,uid,data,updated_at,deleted"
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

    def push(self, token, records):
        if not records: return 0
        total = 0
        for i in range(0, len(records), 200):
            chunk = records[i:i + 200]
            self._request("POST", "/rest/v1/sync_records?on_conflict=owner,tbl,uid", chunk, token=token,
                          extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"})
            total += len(chunk)
        return total

def cloud_sync_with_token(client, access_token):
    remote = client.pull(access_token)
    stats = sync_apply_records(remote)
    push_start = utc_now()
    outgoing = sync_collect_push(setting_get("sync_last_push"))
    pushed = client.push(access_token, outgoing)
    setting_set("sync_last_sync", datetime.now().strftime("%Y-%m-%d %H:%M"))
    setting_set("sync_last_push", push_start)
    ex("DELETE FROM sync_tombstones WHERE deleted_at <= ?", (push_start,))
    return {"pulled": len(remote), "pushed": pushed, "applied": stats["applied"],
            "deleted": stats["deleted"], "skipped": stats["skipped"],
            "overwritten": stats["overwritten"]}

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
    "admin":      ["dashboard","properties","units","tenants","contracts","payments","live_balances","installments","fiscal_years","tickets","reports","users","audit_logs","cloud","settings"],
    "manager":    ["dashboard","properties","units","tenants","contracts","payments","live_balances","installments","fiscal_years","tickets","reports","settings"],
    "accountant": ["dashboard","contracts","payments","live_balances","installments","fiscal_years","reports","settings"],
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

class LoginWindow:
    def __init__(self, root):
        self.root = root
        arabic = CURRENT_LANG == "ar"
        edge = "right" if arabic else "left"
        anchor = "e" if arabic else "w"
        root.title(f"RENTO - {t('login')}")
        root.configure(bg=TH["panel"])
        root.minsize(1, 1)
        root.resizable(False, False)
        width = min(820, root.winfo_screenwidth() - 48)
        center_window(root, width, 450)
        root.protocol("WM_DELETE_WINDOW", root.destroy)
        root._rpms_auto_sync_app = None
        root.unbind("<F11>")
        root.unbind("<Escape>")

        brand = tk.Frame(root, bg="#123732", width=int(width * 0.42))
        brand.pack(side=edge, fill="y")
        brand.pack_propagate(False)
        title = tk.Frame(brand, bg="#123732")
        title.pack(expand=True, fill="x", padx=28)
        tk.Label(title, text="RENTO", bg="#123732", fg="#FFFFFF",
                 font=("Segoe UI", 36, "bold")).pack(anchor=anchor)
        tk.Label(title, text="إدارة العقارات والإيجارات" if arabic else "Property & rent management",
                 bg="#123732", fg="#B8D9CB", font=("Segoe UI", 12)).pack(anchor=anchor, pady=(4, 18))
        tk.Frame(title, bg="#B8D9CB", width=42, height=3).pack(anchor=anchor)

        form = tk.Frame(root, bg=TH["panel"], padx=34)
        form.pack(fill="x", expand=True)
        tk.Label(form, text=t("login"), bg=TH["panel"], fg=TH["text"],
                 font=("Segoe UI", 23, "bold")).pack(anchor=anchor, pady=(0, 20))

        def entry(label, show=""):
            tk.Label(form, text=label, bg=TH["panel"], fg=TH["text2"],
                     font=("Segoe UI", 10, "bold")).pack(anchor=anchor)
            widget = tk.Entry(form, show=show, justify=edge, bd=0, bg=TH["input"],
                              fg=TH["text"], insertbackground=TH["text"], font=("Segoe UI", 12),
                              highlightthickness=1, highlightbackground=TH["input_border"],
                              highlightcolor=TH["accent"])
            widget.pack(fill="x", pady=(4, 12), ipady=8)
            return widget

        self.u = entry(t("username"))
        self.p = entry(t("password"), "●")
        reveal = tk.BooleanVar(value=False)
        tk.Checkbutton(form, text="إظهار كلمة المرور" if arabic else "Show password",
                       variable=reveal, command=lambda: self.p.configure(show="" if reveal.get() else "●"),
                       bg=TH["panel"], fg=TH["text2"], selectcolor=TH["input"],
                       activebackground=TH["panel"], activeforeground=TH["text"],
                       font=("Segoe UI", 9)).pack(anchor=anchor)
        tk.Button(form, text=t("login"), command=self.login, bg=TH["accent"], fg="white",
                  activebackground=TH["accent_hover"], activeforeground="white", bd=0,
                  font=("Segoe UI", 11, "bold"), pady=10, cursor="hand2"
                  ).pack(fill="x", pady=(14, 0))
        self.u.bind("<Return>", lambda event: self.p.focus_set())
        self.p.bind("<Return>", lambda event: self.login())
        self.u.focus_set()

    def force_change_password(self, user):
        win = tk.Toplevel(self.root); win.title(t("change_password")); win.configure(bg=TH["panel"])
        win.transient(self.root); win.grab_set(); center_window(win, 400, 340)
        tk.Label(win, text=t("must_change_msg"), bg=TH["panel"], fg="#F59E0B", wraplength=340, font=("Segoe UI", get_font_size(10), "bold")).pack(pady=(20, 15))
        entries = []
        for label in (t("new_password"), t("confirm_password")):
            tk.Label(win, text=label, bg=TH["panel"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold")).pack(fill="x", padx=30)
            e = tk.Entry(win, show="●", font=("Segoe UI", get_font_size(11)), bg=TH["input"], fg=TH["text"], bd=0, insertbackground=TH["text"])
            e.pack(fill="x", padx=30, pady=(3, 12), ipady=5); entries.append(e)
        res = {"ok": False}
        def save():
            p1, p2 = entries[0].get(), entries[1].get()
            if len(p1) < 8: messagebox.showerror(t("error"), t("pw_short"), parent=win)
            elif p1 != p2: messagebox.showerror(t("error"), t("pw_mismatch"), parent=win)
            elif p1 == "admin123": messagebox.showerror(t("error"), t("pw_weak"), parent=win)
            else:
                ex("UPDATE users SET password=?, must_change=0 WHERE id=?", (hp(p1), user["id"]))
                res["ok"] = True; win.destroy()
        tk.Button(win, text=t("save"), command=save, bg="#10B981", fg="white", font=("Segoe UI", get_font_size(11), "bold"), bd=0, pady=8, cursor="hand2").pack(fill="x", padx=30, pady=10)
        entries[0].focus(); win.wait_window()
        return res["ok"]

    def login(self):
        u, p = self.u.get().strip(), self.p.get()
        r = q1("SELECT * FROM users WHERE username=? AND active=1 AND deleted=0", (u,))
        if not r or not verify_password(p, r["password"]):
            messagebox.showerror(t("error"), t("invalid_login")); return
        if not (r["password"] or "").startswith("pbkdf2$"):
            ex("UPDATE users SET password=? WHERE id=?", (hp(p), r["id"]))
        if r["must_change"] and not self.force_change_password(r):
            return
        r = q1("SELECT * FROM users WHERE id=? AND deleted=0", (r["id"],))
        audit(r["id"], "تسجيل دخول", "النظام")
        clear_root(self.root)
        RPMSApp(self.root, r)

# ============================================================
#  التطبيق الرئيسي
# ============================================================
class RPMSApp:
    def __init__(self, root, user):
        self.root = root
        self.user = user
        root.title(f"RENTO 3 - {user['full_name']}")
        root.configure(bg=TH["bg"])
        self.fullscreen = bool(root.attributes("-fullscreen"))
        if self.fullscreen:
            root.attributes("-fullscreen", True)
        else:
            geo = getattr(root, "_rpms_windowed_geometry", None)
            if geo:
                root.geometry(geo)
            else:
                root.geometry("1400x850"); center_window(root, 1400, 850)
        root.resizable(True, True)

        style = ttk.Style()
        try: style.theme_use('clam')
        except tk.TclError: pass

        root.option_add('*TCombobox*Listbox.background', TH["input"])
        root.option_add('*TCombobox*Listbox.foreground', TH["text"])
        root.option_add('*TCombobox*Listbox.selectBackground', TH["accent"])
        root.option_add('*TCombobox*Listbox.selectForeground', '#FFFFFF')

        # Modern Treeview styling with 38px comfortable rowheight
        style.configure("Treeview", rowheight=max(30, get_font_size(10) + 19),
                        font=("Segoe UI", get_font_size(10)),
                        background=TH["card"], fieldbackground=TH["card"],
                        foreground=TH["text"], borderwidth=0)
        style.configure("Treeview.Heading", font=("Segoe UI", get_font_size(10), "bold"),
                        background=TH["btn2"], foreground=TH["text"], borderwidth=0, padding=(9, 8))
        style.map("Treeview", background=[('selected', TH["accent"])], foreground=[('selected', '#FFFFFF')])
        style.map("Treeview.Heading", background=[("active", TH["btn2_hover"])])
        style.configure("TCombobox", fieldbackground=TH["input"], background=TH["input"],
                        foreground=TH["text"], arrowcolor=TH["text"],
                        bordercolor=TH.get("card_border", TH["border"]),
                        lightcolor=TH.get("card_border", TH["border"]),
                        darkcolor=TH.get("card_border", TH["border"]))
        style.map("TCombobox", fieldbackground=[("readonly", TH["input"])], foreground=[("readonly", TH["text"])],
                  selectbackground=[("readonly", TH["input"])], selectforeground=[("readonly", TH["text"])])
        style.configure("App.Vertical.TScrollbar", background=TH["border"], troughcolor=TH["bg"],
                        bordercolor=TH["bg"], arrowcolor=TH["muted"], lightcolor=TH["border"],
                        darkcolor=TH["border"], gripcount=0)
        style.map("App.Vertical.TScrollbar", background=[("active", TH["accent"]), ("pressed", TH["accent"])])
        style.configure("App.Horizontal.TScrollbar", background=TH["border"], troughcolor=TH["bg"],
                        bordercolor=TH["bg"], arrowcolor=TH["muted"], lightcolor=TH["border"],
                        darkcolor=TH["border"], gripcount=0)
        style.map("App.Horizontal.TScrollbar", background=[("active", TH["accent"]), ("pressed", TH["accent"])])

        # ----------------- Modern Top Bar (App Header) -----------------
        arabic = CURRENT_LANG == "ar"
        edge = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        root.minsize(min(880, root.winfo_screenwidth() - 48), 550)
        top = tk.Frame(root, bg="#123732", padx=24, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="RENTO", fg="white", bg="#123732",
                 font=("Segoe UI", 18, "bold")).pack(side=edge)
        account = tk.Menubutton(top, text=f"{user['full_name']}  ▾", bg="#204942", fg="white",
                                activebackground="#2B584F", activeforeground="white",
                                bd=0, padx=12, pady=6, font=("Segoe UI", 10))
        account.pack(side=opposite)
        account_menu = tk.Menu(account, tearoff=0)
        account_menu.add_command(label=t("logout"), command=self.logout)
        account_menu.add_command(label=t("exit_app"), command=self.exit_app)
        account.configure(menu=account_menu)
        self.btn_fullscreen = tk.Button(top, command=self.toggle_fullscreen, bd=0,
                                        fg=TH["text"], padx=10, pady=5, font=("Segoe UI", 9))
        self.btn_fullscreen.pack(side=opposite, padx=8)
        self._update_fullscreen_btn()
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self._leave_fullscreen)
        self.clock_date_lbl = tk.Label(top, bg="#123732", fg="#D0E5DC", font=("Segoe UI", 9))
        self.clock_date_lbl.pack(side=opposite, padx=8)

        groups = [
            ("overview", t("dashboard"), [("dashboard", t("dashboard"), self.dashboard)]),
            ("portfolio", "العقارات" if arabic else "Portfolio", [
                ("properties", t("properties"), self.properties),
                ("units", t("units"), self.units),
                ("tenants", t("tenants"), self.tenants),
                ("contracts", t("contracts"), self.contracts),
            ]),
            ("finance", "التحصيل والمالية" if arabic else "Finance", [
                ("payments", t("payments"), self.payments),
                ("live_balances", t("live_balances"), self.live_balances),
                ("installments", t("installments"), self.installments_ui),
                ("fiscal_years", t("fiscal_years"), self.fiscal_years_ui),
            ]),
            ("operations", "التشغيل والتقارير" if arabic else "Operations", [
                ("tickets", t("tickets"), self.tickets),
                ("reports", t("reports"), self.reports),
            ]),
            ("admin", "الإدارة" if arabic else "Administration", [
                ("settings", t("settings"), self.settings),
                ("cloud", t("cloud_sync"), self.cloud_sync_ui),
                ("audit_logs", t("audit_logs"), self.audit_logs_ui),
                ("users", t("users"), self.users),
            ]),
        ]
        allowed = ROLE_PAGES.get(user["role"], ["dashboard"])
        if "cloud" in allowed:
            self.cloud_status_btn = tk.Button(top, command=self.cloud_sync_ui, bd=0,
                                              padx=8, pady=4, font=("Segoe UI", 9))
            self.cloud_status_btn.pack(side=opposite, padx=4)
        self._tick_clock()

        bar = tk.Frame(root, bg=TH["panel"], padx=20)
        bar.pack(fill="x")
        subbar = tk.Frame(root, bg=TH["btn2"], padx=20, pady=4)
        subbar.pack(fill="x")
        self.content = tk.Frame(root, bg=TH["bg"])
        self.content.pack(fill="both", expand=True)
        self.menu_buttons = {}
        self.nav_groups = {}
        self.nav_pages = {}
        self.current_page = "dashboard"
        for group, label, entries in groups:
            visible = [(key, title, command) for key, title, command in entries if key in allowed]
            if not visible:
                continue
            tab = tk.Button(bar, text=label, command=visible[0][2], bg=TH["panel"], fg=TH["text"],
                            activebackground=TH["btn2"], activeforeground=TH["text"], bd=0,
                            padx=15, pady=10, font=("Segoe UI", get_font_size(10), "bold"),
                            cursor="hand2")
            tab.pack(side=edge)
            section = tk.Frame(subbar, bg=TH["btn2"])
            self.nav_groups[group] = (tab, section)
            for key, title, command in visible:
                self.nav_pages[key] = group
                page = tk.Button(section, text=title, command=command, bd=0, padx=12, pady=5,
                                 activebackground=TH["card"], activeforeground=TH["text"],
                                 font=("Segoe UI", get_font_size(9)), cursor="hand2")
                page.pack(side=edge, padx=2)
                self.menu_buttons[key] = page

        self.dashboard()

        self._exiting = False
        self._auto_sync_job = None
        self._auto_sync_last = time.monotonic()
        root._rpms_auto_sync_app = self
        root.protocol("WM_DELETE_WINDOW", self.exit_app)
        self._schedule_auto_sync()

    def set_active_page(self, key):
        self.current_page = key
        current_group = self.nav_pages.get(key)
        for group, (tab, section) in self.nav_groups.items():
            active = group == current_group
            tab.configure(bg=TH["accent"] if active else TH["panel"],
                          fg="white" if active else TH["text"])
            if active:
                section.pack(fill="x")
            else:
                section.pack_forget()
        for page, button in self.menu_buttons.items():
            button.configure(bg=TH["card"] if page == key else TH["btn2"],
                             fg=TH["text"] if page == key else TH["muted"])

    def _update_cloud_pill(self):
        try:
            if not hasattr(self, 'cloud_status_btn') or not self.cloud_status_btn.winfo_exists():
                return
            can_sync = bool(refresh_token_get()) or bool(cloud_saved_password())
            email_now = setting_get("sync_email")
            if SYNC_LOCK.locked():
                self.cloud_status_btn.config(text="🔄 " + ("جاري المزامنة..." if CURRENT_LANG=="ar" else "Syncing..."),
                                             bg="#0284C7", fg="#FFFFFF")
            elif can_sync and email_now:
                self.cloud_status_btn.config(text="🟢 " + ("السحابة متصلة" if CURRENT_LANG=="ar" else "Cloud Connected"),
                                             bg="#064E3B", fg="#6EE7B7")
            else:
                self.cloud_status_btn.config(text="⚪ " + ("غير متصل" if CURRENT_LANG=="ar" else "Offline"),
                                             bg=TH["btn2"], fg=TH["muted"])
        except Exception:
            pass

    def clear(self):
        for w in self.content.winfo_children(): w.destroy()

    def _tick_clock(self):
        try:
            if not self.clock_date_lbl.winfo_exists(): return
            self.clock_date_lbl.config(text=clock_date_text())
            self._update_cloud_pill()
            self.root.after(10000, self._tick_clock)
        except tk.TclError:
            return

    def _update_fullscreen_btn(self):
        try:
            if self.fullscreen:
                self.btn_fullscreen.config(text=t("windowed"), bg=TH["accent"], fg="white")
            else:
                self.btn_fullscreen.config(text=t("fullscreen"), bg=TH["btn2"], fg=TH["text"])
        except tk.TclError:
            pass

    def _fs_hover(self, event=None):
        try:
            self.btn_fullscreen.config(bg=TH["accent_hover"] if self.fullscreen else TH["btn2_hover"])
        except tk.TclError:
            pass

    def _fs_leave(self, event=None):
        try:
            self.btn_fullscreen.config(bg=TH["accent"] if self.fullscreen else TH["btn2"])
        except tk.TclError:
            pass

    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.root._rpms_windowed_geometry = self.root.winfo_geometry()
            self.root.attributes("-fullscreen", True)
        else:
            self.root.attributes("-fullscreen", False)
            self.root.geometry(getattr(self.root, "_rpms_windowed_geometry", "1400x850"))
            self.root.update_idletasks()
        self._update_fullscreen_btn()

    def _leave_fullscreen(self, event=None):
        if self.fullscreen:
            self.toggle_fullscreen()

    def _sync_ready(self):
        return bool(setting_get("sync_email")) and bool(refresh_token_get() or cloud_saved_password())

    def _schedule_auto_sync(self):
        try:
            if getattr(self.root, "_rpms_auto_sync_app", None) is not self: return
            self._auto_sync_job = self.root.after(60000, self._auto_sync_tick)
        except tk.TclError:
            pass

    def _auto_sync_tick(self):
        self._auto_sync_job = None
        try:
            if not self.content.winfo_exists(): return
        except tk.TclError:
            return
        if getattr(self.root, "_rpms_auto_sync_app", None) is not self: return
        if not self._exiting and setting_get("sync_auto", "1") == "1" and self._sync_ready():
            try: mins = max(1, int(setting_get("sync_auto_min", "5")))
            except (TypeError, ValueError): mins = 5
            if time.monotonic() - self._auto_sync_last >= mins * 60:
                self._auto_sync_last = time.monotonic()
                self._auto_sync_background()
        self._schedule_auto_sync()

    def _auto_sync_background(self):
        if SYNC_LOCK.locked(): return
        def work():
            try:
                with SYNC_LOCK:
                    cloud_sync_now()
            except Exception:
                log.exception("Automatic sync failed")
        threading.Thread(target=work, daemon=True).start()

    def _close_app(self):
        if self._auto_sync_job:
            try: self.root.after_cancel(self._auto_sync_job)
            except tk.TclError: pass
            self._auto_sync_job = None
        try: self.root.destroy()
        except tk.TclError: pass

    def exit_app(self):
        if self._exiting: return
        if not self._sync_ready():
            if messagebox.askyesno(t("confirm"), t("exit_app_confirm"), parent=self.root):
                self._close_app()
            return
        answer = messagebox.askyesnocancel(t("exit_app"), t("exit_sync_confirm"), parent=self.root)
        if answer is None: return
        if not answer:
            self._close_app(); return
        self._exiting = True
        busy = tk.Toplevel(self.root)
        busy.title(t("exit_app")); busy.configure(bg=TH["bg"])
        busy.transient(self.root); busy.resizable(False, False)
        busy.protocol("WM_DELETE_WINDOW", lambda: None)
        tk.Label(busy, text=t("cloud_syncing"), bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(10), "bold")).pack(padx=30, pady=22)
        center_window(busy, 360, 100)
        try: busy.grab_set()
        except tk.TclError: pass
        def work():
            with SYNC_LOCK:
                return cloud_sync_now()
        def ok(res):
            self._exiting = False
            self._close_app()
        def err(exc):
            self._exiting = False
            try: busy.destroy()
            except tk.TclError: pass
            if messagebox.askyesno(t("exit_app"), t("exit_sync_failed") % cloud_error_text(exc), parent=self.root):
                self._close_app()
        self._cloud_worker(work, ok, err)

    def scroll_page(self):
        wrap = tk.Frame(self.content, bg=TH["bg"]); wrap.pack(fill="both", expand=True)
        canvas = tk.Canvas(wrap, bg=TH["bg"], highlightthickness=0)
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview, style="App.Vertical.TScrollbar")
        canvas.configure(yscrollcommand=vsb.set)
        vsb_side = "left" if CURRENT_LANG == "ar" else "right"
        canvas_side = "right" if CURRENT_LANG == "ar" else "left"
        vsb.pack(side=vsb_side, fill="y")
        canvas.pack(side=canvas_side, fill="both", expand=True)
        holder = tk.Frame(canvas, bg=TH["bg"])
        window = canvas.create_window((40, 15), window=holder, anchor="nw")
        shown = {"vsb": True}
        def fit(event=None):
            canvas.itemconfigure(window, width=max(200, canvas.winfo_width() - 80))
            needed = holder.winfo_reqheight() + 30
            canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), max(needed, canvas.winfo_height())))
            fits = needed <= canvas.winfo_height()
            if fits and shown["vsb"]:
                vsb.pack_forget(); shown["vsb"] = False
            elif not fits and not shown["vsb"]:
                vsb.pack(side=vsb_side, fill="y"); shown["vsb"] = True
        canvas.bind("<Configure>", fit)
        holder.bind("<Configure>", fit)
        def wheel(e):
            try: canvas.yview_scroll(int(-e.delta / 120), "units")
            except tk.TclError: pass
        def bind_wheel(w):
            w.bind("<MouseWheel>", wheel, add="+")
            for c in w.winfo_children(): bind_wheel(c)
        canvas.after_idle(lambda: bind_wheel(canvas))
        return holder

    def header(self, title, subtitle=None):
        side = "e" if CURRENT_LANG == "ar" else "w"
        layout = tk.Frame(self.content, bg=TH["bg"])
        layout.pack(fill="x", padx=26, pady=(14, 10))
        header = tk.Frame(layout, bg=TH["bg"])
        header.pack(side="right" if side == "e" else "left", fill="x", expand=True)
        title = re.sub(r"^[^\w]+", "", title)
        tk.Label(header, text=title, bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(23), "bold")).pack(anchor=side)
        if subtitle:
            tk.Label(header, text=subtitle, bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(anchor=side)

    def table_shell(self, frame, tree):
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview, style="App.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview, style="App.Horizontal.TScrollbar")
        tree.configure(yscroll=vsb.set, xscroll=hsb.set)
        tree_col = 1 if CURRENT_LANG == "ar" else 0
        bar_col = 0 if CURRENT_LANG == "ar" else 1
        tree.grid(row=0, column=tree_col, sticky="nsew")
        vsb.grid(row=0, column=bar_col, sticky="ns")
        hsb.grid(row=1, column=tree_col, sticky="ew")
        frame.grid_rowconfigure(0, weight=1); frame.grid_columnconfigure(tree_col, weight=1)
        hsb.grid_remove()
        def sync(event=None):
            try:
                visible = tree["displaycolumns"]
                columns = tree["columns"] if visible == ("#all",) else visible
                total = sum(int(tree.column(c, "width")) for c in columns)
            except (tk.TclError, ValueError): return
            if total > tree.winfo_width() + 2:
                if not hsb.winfo_ismapped(): hsb.grid()
            elif hsb.winfo_ismapped():
                hsb.grid_remove()
        tree.bind("<Configure>", sync, add="+")
        return sync

    def enable_tree_sorting(self, tree, all_items_ref=None):
        try:
            cols = list(tree["columns"])
        except tk.TclError:
            return
        if not cols:
            return

        orig_titles = {}
        for col in cols:
            try:
                orig_titles[col] = tree.heading(col, "text")
            except tk.TclError:
                orig_titles[col] = str(col)

        sort_state = {"last_col": None, "reverse": False}

        def do_sort(col_key):
            # Double click: 1st double click sorts descending (big to small), 2nd toggles ascending
            if sort_state["last_col"] == col_key:
                sort_state["reverse"] = not sort_state["reverse"]
            else:
                sort_state["last_col"] = col_key
                sort_state["reverse"] = True  # From big amounts to small first!

            is_rev = sort_state["reverse"]

            # Update heading arrows
            for c in cols:
                try:
                    cur_txt = tree.heading(c, "text") or orig_titles.get(c, str(c))
                    clean_txt = re.sub(r'\s*[▼▲]', '', cur_txt)
                    if c == col_key:
                        arrow = "  ▼" if is_rev else "  ▲"
                        tree.heading(c, text=clean_txt + arrow)
                    else:
                        tree.heading(c, text=clean_txt)
                except tk.TclError:
                    pass

            visible_items = set(tree.get_children(""))
            items = list(all_items_ref) if all_items_ref is not None else list(tree.get_children(""))
            if not items:
                return

            col_idx = cols.index(col_key)

            def item_sort_key(item_id):
                vals = tree.item(item_id, "values")
                raw_val = vals[col_idx] if col_idx < len(vals) else ""
                return _parse_sort_key(raw_val)

            items.sort(key=item_sort_key, reverse=is_rev)

            if all_items_ref is not None:
                all_items_ref[:] = items

            # Re-position items in treeview and reapply zebra tags
            for idx, item_id in enumerate(item for item in items if item in visible_items):
                tree.move(item_id, "", idx)
                tags = list(tree.item(item_id, "tags") or ())
                cleaned_tags = [t for t in tags if t not in ("oddrow", "evenrow")]
                cleaned_tags.append("oddrow" if idx % 2 == 0 else "evenrow")
                tree.item(item_id, tags=tuple(cleaned_tags))

        for col in cols:
            tree.heading(col, command=lambda key=col: do_sort(key))
        return do_sort

    def autofit_tree(self, tree):
        try: keys = tree["columns"]
        except tk.TclError: return
        cell_font = tkfont.Font(root=self.root, family="Segoe UI", size=get_font_size(10))
        head_font = tkfont.Font(root=self.root, family="Segoe UI", size=get_font_size(10), weight="bold")
        values = [tree.item(i, "values") for i in tree.get_children()]
        for idx, key in enumerate(keys):
            need = head_font.measure(str(tree.heading(key, "text")))
            for v in values:
                if idx < len(v): need = max(need, cell_font.measure(str(v[idx])))
            tree.column(key, width=min(max(int(need) + 26, 60), 320))

    def make_table(self, title, columns, rows, on_add=None, on_edit=None, on_delete=None, extra_tree=None, delete_label=None, add_label=None, toolbar_extra=None):
        self.clear()
        self.header(title)
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        toolbar = tk.Frame(self.content, bg=TH["bg"])
        toolbar.pack(fill="x", padx=30, pady=(0, 6))
        search_var = tk.StringVar()
        tk.Label(toolbar, text=t("search"), bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10))).pack(side=side, padx=(4, 8))
        search_entry = tk.Entry(toolbar, textvariable=search_var,
                                font=("Segoe UI", get_font_size(10)),
                                bg=TH["input"], fg=TH["text"], insertbackground=TH["text"],
                                relief="flat", width=24, justify=side)
        search_entry.pack(side=side, ipady=7, padx=(4, 8), fill="x", expand=True)
        tk.Button(toolbar, text="×", command=lambda: search_var.set(""), bd=0,
                  bg=TH["btn2"], fg=TH["text"], padx=8, pady=4).pack(side=side)
        search_entry.bind("<Escape>", lambda event: search_var.set(""))
        if toolbar_extra:
            toolbar_extra(toolbar)

        frame = tk.Frame(self.content, bg=TH["card"],
                         highlightbackground=TH["card_border"], highlightthickness=1)
        actions = tk.Frame(self.content, bg=TH["bg"])
        actions.pack(fill="x", padx=30, pady=(0, 4))
        frame.pack(fill="both", expand=True, padx=30, pady=(0, 12))
        keys = [column[0] for column in columns]
        priority = {
            "no": ("no", "party", "unit", "status", "period", "total", "vat", "type"),
            "pay_date": ("pay_date", "party", "contract", "amount", "status", "method", "receipt", "due_date", "type"),
        }
        ordered = priority["pay_date"] if "pay_date" in keys else (
            priority["no"] if "period" in keys and "vat" in keys else ())
        displayed = [key for key in (*ordered, *keys) if key in keys and key != "id"]
        displayed = list(dict.fromkeys(displayed))
        if arabic:
            displayed.reverse()
        tree = ttk.Treeview(frame, columns=keys, displaycolumns=displayed, show="headings")
        numeric = {"amount", "cost", "rent", "total", "vat", "opening", "contracts", "area", "bed", "bath"}
        text_columns = {"name", "party", "tenant", "prop", "unit", "details", "entity", "representative", "rep", "work", "email"}
        for key, label, width in columns:
            alignment = "e" if key in numeric or (arabic and key in text_columns) else (
                "w" if key in text_columns else "center")
            tree.heading(key, text=label, anchor=alignment)
            tree.column(key, width=width, minwidth=min(width, 60),
                        anchor=alignment, stretch=key in text_columns)
        self.table_shell(frame, tree)

        selection_buttons = []
        def button(label, command, color, needs_selection=False):
            control = tk.Button(actions, text=label, command=command, bg=color,
                                fg="white" if color == TH["accent"] else TH["text"],
                                disabledforeground=TH["muted"], padx=12, pady=5, bd=0,
                                font=("Segoe UI", get_font_size(10)), cursor="hand2",
                                state="disabled" if needs_selection else "normal")
            control.pack(side=side, padx=(4, 0))
            if needs_selection:
                selection_buttons.append(control)

        if on_add:
            button(add_label or t("add"), on_add, TH["accent"])
        if on_edit:
            button(t("edit"), lambda: on_edit(tree), TH["btn2"], True)
            tree.bind("<Return>", lambda event: on_edit(tree) if tree.selection() else None)
            tree.bind("<Double-1>", lambda event: on_edit(tree)
                      if tree.identify_region(event.x, event.y) == "cell" and tree.selection() else None)
        for label, command, _ in extra_tree or ():
            button(label, lambda cmd=command: cmd(tree), TH["btn2"], True)
        if on_delete:
            button(delete_label or t("delete"), lambda: on_delete(tree), TH["btn2"], True)
        if not actions.winfo_children():
            actions.pack_forget()

        def update_actions(event=None):
            state = "normal" if tree.selection() else "disabled"
            for control in selection_buttons:
                control.configure(state=state)
        tree.bind("<<TreeviewSelect>>", update_actions)
        tree.bind("<Control-f>", lambda event: search_entry.focus_set())

        tree.tag_configure("oddrow", background=TH["card"])
        tree.tag_configure("evenrow", background=blend_color(TH["accent"], TH["card"], 0.035))
        searchable = {}
        for index, values in enumerate(rows):
            item = tree.insert("", "end", values=values, tags=("evenrow" if index % 2 else "oddrow",))
            searchable[item] = " ".join(str(value if value is not None else "").casefold() for value in values)
        all_items = list(searchable)
        self.enable_tree_sorting(tree, all_items_ref=all_items)

        footer = tk.Frame(frame, bg=TH["panel"])
        footer.grid(row=2, column=0, columnspan=2, sticky="ew")
        count = tk.Label(footer, bg=TH["panel"], fg=TH["muted"], font=("Segoe UI", get_font_size(9)))
        count.pack(side=side, padx=12, pady=5)
        empty = tk.Label(footer, bg=TH["panel"], fg=TH["muted"], font=("Segoe UI", get_font_size(9)))
        empty.pack(side=opposite, padx=12)

        def filter_tree(*args):
            words = search_var.get().casefold().split()
            visible = [item for item in all_items if all(word in searchable[item] for word in words)]
            hidden_selection = set(tree.selection()).difference(visible)
            if hidden_selection:
                tree.selection_remove(*hidden_selection)
            tree.set_children("", *visible)
            for index, item in enumerate(visible):
                tags = tuple(tag for tag in tree.item(item, "tags") if tag not in ("oddrow", "evenrow"))
                tree.item(item, tags=tags + ("evenrow" if index % 2 else "oddrow",))
            count.configure(text=f"{t('count')}  {len(visible):,} / {len(all_items):,}")
            empty.configure(text=t("no_data") if not visible else "")
            update_actions()

        search_var.trace_add("write", filter_tree)
        filter_tree()
        return tree

    def open_form(self, title, fields, initial, on_save, summary_fn=None):
        win = tk.Toplevel(self.root); win.title(title); win.configure(bg=TH["panel"]); win.transient(self.root); win.grab_set()
        combo_w = max([f.get("combo_width", 20) for f in fields] or [20])
        want_w = max(710, 290 + combo_w * 10)
        want_h = max(285, 145 + ((len(fields) + 1) // 2) * 75)
        w = min(want_w, win.winfo_screenwidth() - 100); h = min(want_h, win.winfo_screenheight() - 140)
        center_window(win, w, h)
        win.minsize(380, 240)

        # Form Header
        hdr = tk.Frame(win, bg=TH["panel"], padx=20, pady=12)
        hdr.pack(side="top", fill="x")
        tk.Label(hdr, text=title, bg=TH["panel"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(17), "bold")).pack(anchor="e" if CURRENT_LANG=="ar" else "w")
        tk.Frame(win, bg=TH.get("card_border", "#334155"), height=1).pack(side="top", fill="x")

        footer = tk.Frame(win, bg=TH["panel"]); footer.pack(side="bottom", fill="x")
        tk.Frame(footer, bg=TH.get("card_border", "#334155"), height=1).pack(side="top", fill="x")

        body = tk.Frame(win, bg=TH["panel"]); body.pack(side="top", fill="both", expand=True)
        canvas = tk.Canvas(body, bg=TH["panel"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg=TH["panel"], padx=16, pady=12)
        inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        anchor_dir = "e" if CURRENT_LANG == "ar" else "w"
        widgets = {}
        wheel_targets = []
        for i, f in enumerate(fields):
            row, column = divmod(i, 2)
            if CURRENT_LANG == "ar":
                column = 1 - column
            field = tk.Frame(inner, bg=TH["panel"])
            field.grid(row=row, column=column, sticky="new", padx=8, pady=6)
            lbl = tk.Label(field, text=f["label"], bg=TH["panel"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold"), anchor=anchor_dir)
            lbl.pack(fill="x", pady=(0, 4))
            wheel_targets.append(lbl)
            val = initial.get(f["key"], f.get("default", ""))
            if val is None: val = ""
            if f["type"] == "date" and val: val = norm_date(val) or val

            if f["type"] == "combo":
                opts_disp = [t_option(o[0]) for o in f["options"]]
                idx = next((j for j, o in enumerate(f["options"]) if str(o[1]) == str(val)), 0)
                var = tk.StringVar(value=opts_disp[idx] if opts_disp else "")
                cb = ttk.Combobox(field, textvariable=var, values=opts_disp, state="readonly", width=f.get("combo_width", 20), font=("Segoe UI", get_font_size(10)))
                cb.pack(fill="x", ipady=5)
                widgets[f["key"]] = ("combo", cb, f["options"], var)
                wheel_targets.append(cb)
            elif f["type"] == "date" and HAS_CALENDAR:
                if f.get("optional"):
                    box = tk.Frame(field, bg=TH["panel"])
                    box.pack(fill="x", ipady=5)
                    de = DateEntry(box, width=12, background=TH["input"], foreground=TH["text"], borderwidth=0, font=("Segoe UI", get_font_size(10)), date_pattern='yyyy-mm-dd')
                    if val: de.set_date(val)
                    de.pack(side="left", fill="x", expand=True, ipady=4)
                    no_end = tk.BooleanVar(value=not bool(val))
                    def sync_end(*_, d=de, v=no_end):
                        d.configure(state="disabled" if v.get() else "normal")
                    chk = tk.Checkbutton(box, text=t('open_ended'), variable=no_end, command=sync_end, bg=TH["panel"], fg=TH["muted"], selectcolor=TH["input"], activebackground=TH["panel"], activeforeground="#FFFFFF", font=("Segoe UI", get_font_size(9)))
                    chk.pack(side="left", padx=(8, 0))
                    wheel_targets.extend([box, de, chk])
                    sync_end()
                    widgets[f["key"]] = ("date_opt", de, no_end)
                else:
                    de = DateEntry(field, width=12, background=TH["input"], foreground=TH["text"], borderwidth=0, font=("Segoe UI", get_font_size(10)), date_pattern='yyyy-mm-dd')
                    if val: de.set_date(val)
                    de.pack(fill="x", ipady=5)
                    widgets[f["key"]] = ("date_entry", de, None)
                    wheel_targets.append(de)
            elif f["type"] == "text":
                txt = tk.Text(field, height=3, font=("Segoe UI", get_font_size(10)), bg=TH["input"], fg=TH["text"], bd=0, insertbackground=TH["text"])
                txt.insert("1.0", str(val))
                txt.pack(fill="x", ipady=5)
                widgets[f["key"]] = ("text", txt, None)
                wheel_targets.append(txt)
            else:
                show = "●" if f["type"] == "password" else ""
                ent = tk.Entry(field, font=("Segoe UI", get_font_size(10)), bg=TH["input"], fg=TH["text"], bd=0, insertbackground=TH["text"], show=show,
                               justify="right" if CURRENT_LANG == "ar" else "left")
                ent.insert(0, str(val))
                ent.pack(fill="x", ipady=5)
                widgets[f["key"]] = ("entry", ent, None)
                wheel_targets.append(ent)
        for column in (0, 1):
            inner.grid_columnconfigure(column, weight=1, uniform="form_fields")

        def sync_scroll(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            if inner.winfo_reqheight() <= canvas.winfo_height(): sb.pack_forget()
            else: sb.pack(side="right", fill="y")
        inner.bind("<Configure>", sync_scroll)

        def sync_width(event):
            canvas.itemconfig(inner_id, width=event.width)
        canvas.bind("<Configure>", sync_width)

        def on_wheel(event):
            try: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except tk.TclError: pass
        for target in wheel_targets + [win, inner, canvas]:
            target.bind("<MouseWheel>", on_wheel)

        def read_values():
            data = {}
            for k, spec in widgets.items():
                typ, w, opts = spec[0], spec[1], spec[2]
                if typ == "combo":
                    idx = w.current()
                    data[k] = opts[idx][1] if 0 <= idx < len(opts) else ""
                    if data[k] is None: data[k] = ""
                elif typ == "date_entry":
                    raw = w.get().strip(); data[k] = norm_date(raw) or raw
                elif typ == "date_opt":
                    raw = "" if opts.get() else w.get().strip(); data[k] = (norm_date(raw) or raw) if raw else ""
                elif typ == "text": data[k] = w.get("1.0", "end").strip()
                else: data[k] = w.get().strip()
            return data

        def save():
            data = read_values()
            try: on_save(data); win.destroy()
            except Exception as e: messagebox.showerror(t("error"), str(e), parent=win)

        if summary_fn:
            sbox = tk.Frame(footer, bg=TH["panel"])
            sbox.pack(side="top", fill="x", padx=16, pady=(6, 2))
            srows = tk.Frame(sbox, bg=TH["panel"]); srows.pack(fill="x")
            src = "right" if CURRENT_LANG == "ar" else "left"

            def refresh_summary(*_):
                try: items = summary_fn(read_values()) or []
                except Exception: items = []
                for ch in srows.winfo_children(): ch.destroy()
                for lbl, val, color in items:
                    rf = tk.Frame(srows, bg=TH["panel"]); rf.pack(fill="x", pady=1)
                    tk.Label(rf, text=val, bg=TH["panel"], fg=color, font=("Segoe UI", get_font_size(10), "bold")).pack(side=src)
                    tk.Label(rf, text=f"{lbl}:", bg=TH["panel"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=src, padx=(0, 10) if src == "right" else (10, 0))

            for spec in widgets.values():
                if spec[0] == "combo": spec[1].bind("<<ComboboxSelected>>", refresh_summary, add="+")
                else: spec[1].bind("<KeyRelease>", refresh_summary, add="+")
            refresh_summary()

        bf = tk.Frame(footer, bg=TH["panel"]); bf.pack(side="right", padx=12, pady=12)
        btn_save = tk.Button(bf, text=t("save"), command=save, bg=TH["accent"], fg="white", font=("Segoe UI", get_font_size(11), "bold"), padx=25, pady=7, bd=0, cursor="hand2")
        btn_save.pack(side="right", padx=6)
        win.bind("<Escape>", lambda event: win.destroy())
        win.bind("<Control-Return>", lambda event: save())
        if widgets:
            next(iter(widgets.values()))[1].focus_set()
        tk.Button(bf, text=t('cancel'), command=win.destroy, bg=TH["btn2"], fg=TH["text"], font=("Segoe UI", get_font_size(11)), padx=25, pady=7, bd=0, cursor="hand2").pack(side="right", padx=6)

    def logout(self):
        if messagebox.askyesno(t("confirm"), t("confirm_logout")):
            if self._auto_sync_job:
                try: self.root.after_cancel(self._auto_sync_job)
                except tk.TclError: pass
                self._auto_sync_job = None
            if self.fullscreen:
                self.root.attributes("-fullscreen", False)
                self.root.geometry(getattr(self.root, "_rpms_windowed_geometry", "1400x850"))
            else:
                self.root._rpms_windowed_geometry = self.root.winfo_geometry()
            clear_root(self.root)
            LoginWindow(self.root)

    # ---------- لوحة التحكم ----------
    def dashboard(self):
        self.set_active_page("dashboard")
        expire_contracts()
        self.clear()
        self.header("نظرة عامة على العقارات" if CURRENT_LANG == "ar" else "Portfolio overview")
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        anc = "e" if arabic else "w"

        toolbar = tk.Frame(self.content, bg=TH["bg"])
        toolbar.pack(fill="x", padx=30, pady=(0, 8))
        years = fiscal_years_list()
        year_opts = [(t("all_years"), None)] + [(str(row["year"]), row["year"]) for row in years]
        year = get_active_year()
        year_idx = next((i for i, (_, value) in enumerate(year_opts) if value == year), 0)
        year = year_opts[year_idx][1]
        tk.Label(toolbar, text=t("year"), bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10))).pack(side=side, padx=(4, 8))
        cmb_year = ttk.Combobox(toolbar, values=[label for label, _ in year_opts],
                                state="readonly", width=13)
        cmb_year.current(year_idx)
        cmb_year.pack(side=side)
        for label, command, primary in (
            (t("payments"), self.payments, True),
            (t("live_balances"), self.live_balances, False),
        ):
            key = "payments" if primary else "live_balances"
            if key not in self.menu_buttons:
                continue
            tk.Button(toolbar, text=label, command=command, bd=0, padx=14, pady=6,
                      bg=TH["accent"] if primary else TH["card"],
                      fg="white" if primary else TH["text"],
                      cursor="hand2", font=("Segoe UI", get_font_size(10), "bold")
                      ).pack(side=opposite, padx=4)

        totals = financial_totals(year)
        if year is None:
            overdue_total = sum((item["remaining"] for item in all_installment_rows()
                                 if item["status"] == "overdue" and item["contract_type"] != "مصروف"), D0)
            overdue_total += standing_overdue()
        else:
            overdue_total = year_overdue_total(year)
        cards = tk.Frame(self.content, bg=TH["bg"])
        cards.pack(fill="x", padx=26, pady=(0, 12))
        metrics = (
            ("الإيجارات المحصّلة" if arabic else "Rent collected", totals["cash_in"], "#10B981"),
            ("مدفوعات المصروفات" if arabic else "Expenses paid", totals["cash_out"], TH["accent"]),
            (t("overdue_total"), overdue_total, "#B96714"),
            (t("net_collected"), totals["cash_in"] - totals["cash_out"], "#13766F"),
        )
        for index, (label, value, color) in enumerate(metrics):
            column = len(metrics) - index - 1 if arabic else index
            cards.grid_columnconfigure(column, weight=1, uniform="metrics")
            card = tk.Frame(cards, bg=TH["card"], padx=14, pady=12,
                            highlightbackground=TH["card_border"], highlightthickness=1)
            card.grid(row=0, column=column, sticky="nsew", padx=4)
            tk.Frame(card, bg=color, width=24, height=3).pack(anchor=anc, pady=(0, 8))
            tk.Label(card, text=label, bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(anchor=anc)
            tk.Label(card, text=fmt_money(value), bg=TH["card"], fg=TH["text"],
                     font=("Segoe UI", get_font_size(17), "bold")).pack(anchor=anc, pady=(4, 0))

        work_area = tk.Frame(self.content, bg=TH["bg"])
        work_area.pack(fill="both", expand=True, padx=26, pady=(2, 14))
        main_column = tk.Frame(work_area, bg=TH["bg"])
        main_column.pack(side=side, fill="both", expand=True, padx=4)
        details_column = tk.Frame(work_area, bg=TH["bg"], width=330)
        details_column.pack(side=opposite, fill="y", padx=4)

        # Contract renewals and current portfolio position.
        expiry_days = setting_get("expiry_days", "30")
        try: expiry_days = int(expiry_days)
        except (TypeError, ValueError): expiry_days = 30
        if expiry_days not in (30, 60, 90): expiry_days = 30
        expiring = expiring_contracts(expiry_days)
        xf = tk.Frame(main_column, bg=TH["card"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
        xf.pack(fill="both", expand=True)
        xh = tk.Frame(xf, bg=TH["card"]); xh.pack(fill="x", padx=14, pady=(10, 6))
        
        tk.Label(xh, text=f"⏳  {t('expiring_contracts')} ({len(expiring)})", bg=TH["card"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)
        opposite = "left" if side == "right" else "right"

        exp_tree = None
        def renew_expiring():
            if exp_tree is None: return
            sel = exp_tree.selection()
            if sel: self.renew_contract_dialog(int(sel[0]), after=self.dashboard)

        btn_renew_exp = tk.Button(xh, text=f"🔄 {t('renew_selected')}", command=renew_expiring,
                                  bg=TH["cyan"], fg="white", padx=12, pady=4, bd=0,
                                  font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2",
                                  state="normal" if expiring else "disabled")
        btn_renew_exp.pack(side=opposite, padx=6)
        cmb_exp = ttk.Combobox(xh, values=["30", "60", "90"], state="readonly", width=5,
                               font=("Segoe UI", get_font_size(9)))
        cmb_exp.set(str(expiry_days)); cmb_exp.pack(side=opposite, padx=(2, 6))
        tk.Label(xh, text=f"{t('expiry_window')}:", bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9), "bold")).pack(side=opposite, padx=(6, 2))

        if expiring:
            exp_wrap = tk.Frame(xf, bg=TH["card"]); exp_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 12))
            exp_tree = ttk.Treeview(exp_wrap, columns=("contract", "party", "unit", "end", "days", "rent"),
                                    displaycolumns=("rent", "days", "end", "unit", "party", "contract") if arabic else ("contract", "party", "unit", "end", "days", "rent"),
                                    show="headings", height=min(8, max(3, len(expiring))))
            exp_heads = {"contract": t('contract'), "party": t('party'), "unit": t('unit'),
                         "end": t('end_date'), "days": t('days_left'), "rent": t('amount')}
            exp_widths = {"contract": 86, "party": 133, "unit": 112, "end": 89, "days": 62, "rent": 90}
            for key in exp_heads:
                exp_tree.heading(key, text=exp_heads[key]); exp_tree.column(key, width=exp_widths[key], anchor="center")
            for r in expiring:
                unit_label = " - ".join(x for x in (r["prop"], r["unit_no"]) if x) or "—"
                exp_tree.insert("", "end", iid=str(r["id"]),
                                values=(r["contract_no"], r["party"], unit_label, r["end_date"],
                                        r["days_left"], fmt_money(r["gross"])),
                                tags=("soon",) if r["days_left"] <= 7 else ())
            exp_tree.tag_configure("soon", foreground="#EF4444")
            self.enable_tree_sorting(exp_tree)
            def on_exp_double(e):
                if exp_tree.identify_region(e.x, e.y) != "heading":
                    renew_expiring()
            exp_tree.bind("<Double-1>", on_exp_double, add="+")
            self.table_shell(exp_wrap, exp_tree)
        else:
            tk.Label(xf, text=t("expiring_none") % expiry_days, bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9))).pack(anchor=anc, padx=14, pady=(0, 12))

        def expiry_changed(event=None):
            setting_set("expiry_days", cmb_exp.get())
            self.dashboard()
        cmb_exp.bind("<<ComboboxSelected>>", expiry_changed)

        overview = details_column

        def summary_panel(title, lines):
            panel = tk.Frame(overview, bg=TH["card"], padx=14, pady=10,
                             highlightbackground=TH["card_border"], highlightthickness=1)
            panel.pack(fill="x", pady=(0, 8))
            tk.Label(panel, text=title, bg=TH["card"], fg=TH["text"],
                     font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anc, pady=(0, 5))
            for label, value in lines:
                row = tk.Frame(panel, bg=TH["card"])
                row.pack(fill="x", pady=2)
                tk.Label(row, text=label, bg=TH["card"], fg=TH["muted"],
                         font=("Segoe UI", get_font_size(10))).pack(side=side)
                tk.Label(row, text=value, bg=TH["card"], fg=TH["text"],
                         font=("Segoe UI", get_font_size(10), "bold")).pack(side=opposite, padx=8)

        summary_panel(t("chart_financial"), [
            (t("revenue_exvat"), fmt_money(totals["rev_net"])),
            (t("expense_exvat"), fmt_money(totals["exp_net"])),
            (t("net_income_exvat"), fmt_money(totals["rev_net"] - totals["exp_net"])),
            (t("vat_payable"), fmt_money(totals["vat_payable"])),
            (t("net_collected"), fmt_money(totals["cash_in"] - totals["cash_out"])),
        ])
        units = q("SELECT status, COUNT(*) AS count FROM units GROUP BY status ORDER BY count DESC, status")
        unit_total = sum(row["count"] for row in units)
        occupancy = [(t_status(row["status"]), f'{row["count"]:,}  ({row["count"] / unit_total:.0%})')
                     for row in units]
        summary_panel(t("chart_occupancy"), occupancy or [(t("no_data"), "—")])

        def on_year_change(event=None):
            set_active_year(year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None)
            self.dashboard()
        cmb_year.bind("<<ComboboxSelected>>", on_year_change)

    # ---------- سجل النشاط ----------
    def audit_logs_ui(self):
        self.set_active_page("audit_logs")
        rows = q("SELECT a.created_at, u.full_name, a.action, a.entity FROM audit_logs a LEFT JOIN users u ON a.user_id = u.id ORDER BY a.id DESC LIMIT 500")
        self.make_table(f"🕵️‍♂️ {t('audit_logs')}", [("timestamp", t('timestamp'), 160), ("user", t('user'), 160), ("action", t('action'), 220), ("entity", t('details'), 280)], [(r[0], r[1], t_audit(r[2]), r[3]) for r in rows])

    # ---------- الإعدادات والنسخ الاحتياطي ----------
    def settings(self):
        self.set_active_page("settings")
        self.clear(); self.header(f"🛠️ {t('settings')}")
        holder = self.scroll_page()
        f = tk.Frame(holder, bg=TH["card"], padx=40, pady=30, highlightbackground=TH["border"], highlightthickness=1); f.pack(fill="x")
        anchor_dir = "e" if CURRENT_LANG == "ar" else "w"

        tk.Label(f, text=f"🌐 {t('language')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x", pady=(0,4))
        lang_var = tk.StringVar(value="العربية" if CURRENT_LANG == "ar" else "English")
        lang_cmb = ttk.Combobox(f, textvariable=lang_var, values=["العربية", "English"], state="readonly", font=("Segoe UI", get_font_size(11)))
        lang_cmb.pack(fill="x", pady=(0, 20), ipady=4)

        tk.Label(f, text=f"💱 {t('currency')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x", pady=(0,4))
        curr_var = tk.StringVar(value=next((v for k, v in CURRENCIES.items() if k == CURRENT_CURRENCY), "ريال سعودي (SAR)"))
        ttk.Combobox(f, textvariable=curr_var, values=list(CURRENCIES.values()), state="readonly", font=("Segoe UI", get_font_size(11))).pack(fill="x", pady=(0, 20), ipady=4)

        tk.Label(f, text=f"🧾 {t('vat_rate')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x", pady=(0,4))
        vat_var = tk.StringVar(value=pct_text(VAT_RATE_PCT))
        tk.Entry(f, textvariable=vat_var, font=("Segoe UI", get_font_size(11)), bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0, justify="right" if CURRENT_LANG=="ar" else "left").pack(fill="x", pady=(0, 20), ipady=6)

        tk.Label(f, text=f"🔠 {t('font_size')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x", pady=(0,4))
        font_var = tk.StringVar(value=CURRENT_FONT_SIZE)
        font_cmb = ttk.Combobox(f, textvariable=font_var, values=["Small", "Medium", "Large"], state="readonly", font=("Segoe UI", get_font_size(11)))
        font_cmb.pack(fill="x", pady=(0, 20), ipady=4)

        tk.Label(f, text=f"🎨 {t('theme')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x", pady=(0,4))
        theme_var = tk.StringVar(value=theme_label())
        theme_cmb = ttk.Combobox(f, textvariable=theme_var, values=[theme_label(k) for k in THEMES], state="readonly", font=("Segoe UI", get_font_size(11)))
        theme_cmb.pack(fill="x", pady=(0, 30), ipady=4)

        def manual_backup():
            path = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"rpms_backup_{today_s()}.db", filetypes=[("Database", "*.db")])
            if path:
                backup_db(path)
                messagebox.showinfo(t("success"), t("backup_success"))
                audit(self.user["id"], "نسخ احتياطي يدوي", "الإعدادات")

        btn_backup = tk.Button(f, text=f"💾 {t('backup')}", command=manual_backup, bg="#D97706", fg="white", font=("Segoe UI", get_font_size(11), "bold"), pady=9, bd=0, cursor="hand2")
        btn_backup.pack(fill="x", pady=10)

        # الختم والتوقيع في تقارير PDF
        pdf_side = "right" if CURRENT_LANG == "ar" else "left"
        pdf_far = "left" if CURRENT_LANG == "ar" else "right"
        brand = tk.Frame(f, bg=TH["card"])
        brand.pack(fill="x", pady=(16, 0))
        tk.Frame(brand, bg=TH["border"], height=1).pack(fill="x", pady=(0, 12))
        tk.Label(brand, text=f"🖋️ {t('pdf_branding')}", bg=TH["card"], fg=TH["text2"],
                 font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(fill="x")
        tk.Label(brand, text=t("pdf_branding_hint"), bg=TH["card"], fg=TH["muted"], wraplength=860,
                 justify="right" if CURRENT_LANG == "ar" else "left",
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor_dir, pady=(3, 10))

        def load_preview(path):
            try:
                from PIL import Image as PILImage, ImageTk
                with PILImage.open(path) as im:
                    im = im.copy()
                im.thumbnail((110, 64))
                return ImageTk.PhotoImage(im)
            except Exception:
                return None

        def image_row(key, choose_label, saved_msg, dest_name):
            row = tk.Frame(brand, bg=TH["card"]); row.pack(fill="x", pady=5)
            path = setting_get(key)
            ok = bool(path) and os.path.exists(path)

            def pick():
                p = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp"), ("All files", "*.*")])
                if not p: return
                try:
                    dest = prepare_document_image(p, dest_name)
                except Exception:
                    log.exception("Could not prepare stamp/signature image")
                    messagebox.showerror(t("error"), t("image_bad"), parent=self.root); return
                setting_set(key, dest)
                setting_set("pdf_stamp_show", "1")
                audit(self.user["id"], "تحديث الختم والتوقيع", os.path.basename(dest))
                messagebox.showinfo(t("success"), saved_msg, parent=self.root)
                self.settings()

            def clear():
                setting_set(key, "")
                try:
                    if path and os.path.exists(path) and os.path.dirname(os.path.abspath(path)) == os.path.abspath(DOC_ASSET_DIR):
                        os.remove(path)
                except OSError:
                    log.exception("Could not delete %s", path)
                audit(self.user["id"], "تحديث الختم والتوقيع", t("image_removed"))
                self.settings()

            btns = tk.Frame(row, bg=TH["card"]); btns.pack(side=pdf_side)
            tk.Button(btns, text=f"🖼️ {choose_label}", command=pick, bg=TH["btn2"], fg=TH["text"], padx=12, pady=6,
                      bd=0, font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2").pack(side=pdf_side, padx=(0, 6))
            if ok:
                tk.Button(btns, text=t("remove_image"), command=clear, bg="#7F1D1D", fg="white", padx=12, pady=6,
                          bd=0, font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2").pack(side=pdf_side)

            info = tk.Frame(row, bg=TH["card"]); info.pack(side=pdf_far, fill="x", expand=True)
            holder = tk.Frame(info, bg=TH["input"], width=116, height=68)
            holder.pack(side=pdf_far, padx=(0, 8))
            holder.pack_propagate(False)
            text_box = tk.Frame(info, bg=TH["card"]); text_box.pack(side=pdf_far, fill="x", expand=True)
            if ok:
                photo = load_preview(path)
                if photo:
                    lb = tk.Label(holder, image=photo, bg=TH["input"], bd=0)
                    lb.image = photo
                    lb.pack(fill="both", expand=True)
                else:
                    tk.Label(holder, text=t("sign_label") if "sign" in key else t("stamp_label"),
                             bg=TH["input"], fg=TH["muted"], font=("Segoe UI", get_font_size(8))).pack(expand=True)
                try:
                    from PIL import Image as PILImageForSize
                    with PILImageForSize.open(path) as im:
                        dims = im.size
                    detail = t("image_ready") % dims
                except Exception:
                    detail = os.path.basename(path)
                tk.Label(text_box, text=detail, bg=TH["card"], fg="#34D399", anchor=anchor_dir,
                         font=("Segoe UI", get_font_size(9), "bold")).pack(fill="x", pady=(14, 2))
                tk.Label(text_box, text=os.path.basename(path), bg=TH["card"], fg=TH["muted"], anchor=anchor_dir,
                         font=("Segoe UI", get_font_size(8))).pack(fill="x")
            else:
                tk.Label(holder, text="—", bg=TH["input"], fg=TH["muted"],
                         font=("Segoe UI", get_font_size(11))).pack(expand=True)
                tk.Label(text_box, text=t("no_image"), bg=TH["card"], fg=TH["muted"], anchor=anchor_dir,
                         font=("Segoe UI", get_font_size(9))).pack(fill="x", pady=(22, 0))

        image_row("pdf_stamp_img", t("choose_stamp"), t("stamp_saved"), "stamp.png")
        image_row("pdf_sign_img", t("choose_sign"), t("sign_saved"), "sign.png")

        show_var = tk.BooleanVar(value=setting_get("pdf_stamp_show", "1") == "1")
        tk.Checkbutton(brand, text=t("pdf_stamp_show"), variable=show_var,
                       command=lambda: setting_set("pdf_stamp_show", "1" if show_var.get() else "0"),
                       bg=TH["card"], fg=TH["text2"], selectcolor=TH["input"],
                       activebackground=TH["card"], activeforeground="#FFFFFF",
                       font=("Segoe UI", get_font_size(10))).pack(anchor=anchor_dir, pady=(8, 0))

        tk.Label(brand, text=f"🖋️ {t('pdf_doc_mode')}:", bg=TH["card"], fg=TH["text2"],
                 font=("Segoe UI", get_font_size(10), "bold"), anchor=anchor_dir).pack(fill="x", pady=(10, 4))
        mode_labels = [t("pdf_doc_both"), t("pdf_doc_stamp")]
        mode_var = tk.StringVar(value=t("pdf_doc_stamp") if setting_get("pdf_doc_mode", "both") == "stamp"
                                else t("pdf_doc_both"))
        mode_cmb = ttk.Combobox(brand, textvariable=mode_var, values=mode_labels, state="readonly",
                                font=("Segoe UI", get_font_size(10)))
        mode_cmb.pack(fill="x", ipady=4)
        mode_cmb.bind("<<ComboboxSelected>>",
                      lambda e: setting_set("pdf_doc_mode", "stamp" if mode_var.get() == t("pdf_doc_stamp") else "both"))

        def persist_settings():
            global CURRENT_LANG, CURRENT_CURRENCY, CURRENT_FONT_SIZE, CURRENT_THEME, TH, VAT_RATE_PCT
            new_lang = "ar" if lang_var.get() == "العربية" else "en"
            new_curr = next((k for k, v in CURRENCIES.items() if v == curr_var.get()), "SAR")
            new_font = font_var.get()
            new_theme = theme_from_label(theme_var.get())
            try:
                new_vat = D(pm(vat_var.get()))
                if new_vat < 0 or new_vat > 100: raise ValueError
            except (ValueError, InvalidOperation):
                messagebox.showerror(t("error"), t("vat_rate_invalid"))
                return False
            try:
                ex("INSERT OR REPLACE INTO settings (key, value) VALUES ('lang', ?)", (new_lang,))
                ex("INSERT OR REPLACE INTO settings (key, value) VALUES ('currency', ?)", (new_curr,))
                ex("INSERT OR REPLACE INTO settings (key, value) VALUES ('font_size', ?)", (new_font,))
                ex("INSERT OR REPLACE INTO settings (key, value) VALUES ('theme', ?)", (new_theme,))
                ex("INSERT OR REPLACE INTO settings (key, value) VALUES ('vat_rate', ?)", (pct_text(new_vat),))
            except Exception as e:
                messagebox.showerror(t("error"), str(e))
                return False
            CURRENT_LANG = new_lang
            CURRENT_CURRENCY = new_curr
            CURRENT_FONT_SIZE = new_font
            CURRENT_THEME = new_theme
            TH = THEMES.get(new_theme, THEMES["midnight"])
            VAT_RATE_PCT = new_vat
            return True

        rebuild_state = {"running": False}
        def rebuild():
            if rebuild_state["running"]:
                return
            rebuild_state["running"] = True
            try:
                clear_root(self.root)
                app = RPMSApp(self.root, self.user)
                app.settings()
            except Exception as e:
                messagebox.showerror(t("error"), str(e))

        def on_language_change(event=None):
            old_lang = CURRENT_LANG
            if not persist_settings():
                lang_var.set("العربية" if old_lang == "ar" else "English")
                return
            if CURRENT_LANG != old_lang:
                self.root.after(100, rebuild)

        def on_font_change(event=None):
            old_font = CURRENT_FONT_SIZE
            if not persist_settings():
                font_var.set(old_font)
                return
            if CURRENT_FONT_SIZE != old_font:
                self.root.after(100, rebuild)

        def on_theme_change(event=None):
            old_theme = CURRENT_THEME
            if not persist_settings():
                theme_var.set(theme_label(old_theme))
                return
            if CURRENT_THEME != old_theme:
                self.root.after(100, rebuild)

        def apply_settings():
            if not persist_settings():
                return
            messagebox.showinfo(t("success"), t("settings_saved"))
            rebuild()

        lang_cmb.bind("<<ComboboxSelected>>", on_language_change)
        font_cmb.bind("<<ComboboxSelected>>", on_font_change)
        theme_cmb.bind("<<ComboboxSelected>>", on_theme_change)
        btn = tk.Button(f, text=f"✔ {t('apply')}", command=apply_settings, bg=TH["accent"], fg="white", font=("Segoe UI", get_font_size(11), "bold"), pady=10, bd=0, cursor="hand2")
        btn.pack(fill="x"); btn.bind("<Enter>", lambda e: btn.config(bg=TH["accent_hover"])); btn.bind("<Leave>", lambda e: btn.config(bg=TH["accent"]))
        if self.user["role"] == "admin":
            cb = tk.Button(f, text=f"☁️ {t('cloud_sync')}", command=self.cloud_sync_ui, bg=TH["cyan"], fg="white", font=("Segoe UI", get_font_size(11), "bold"), pady=9, bd=0, cursor="hand2")
            cb.pack(fill="x", pady=(12, 0))
            cb.bind("<Enter>", lambda e: cb.config(bg=TH["cyan_hover"])); cb.bind("<Leave>", lambda e: cb.config(bg=TH["cyan"]))

    # ---------- المزامنة السحابية ----------
    def _cloud_worker(self, work, on_ok, on_err):
        result = queue.Queue()
        def run():
            try: result.put(("ok", work()))
            except Exception as e: result.put(("err", e))
        threading.Thread(target=run, daemon=True).start()
        def poll():
            try:
                if not self.root.winfo_exists(): return
            except tk.TclError:
                return
            try: kind, val = result.get_nowait()
            except queue.Empty:
                self.root.after(150, poll); return
            if kind == "ok": on_ok(val)
            else: on_err(val)
        self.root.after(150, poll)

    def _open_setup_sql(self):
        path = os.path.join(BASE_DIR, "supabase_setup.sql")
        if os.path.exists(path): open_file(path)
        else: messagebox.showwarning(t("error"), t("cloud_setup_missing"))

    def cloud_sync_ui(self):
        self.set_active_page("cloud")
        if self.user["role"] != "admin":
            messagebox.showwarning(t("error"), t("cloud_admin_only")); return
        self.clear(); self.header(f"☁️ {t('cloud_sync')}")
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        side = "right" if CURRENT_LANG == "ar" else "left"
        holder = self.scroll_page()

        info = tk.Frame(holder, bg=TH["card"], padx=25, pady=18, highlightbackground=TH["border"], highlightthickness=1)
        info.pack(fill="x", pady=(0, 12))
        tk.Label(info, text=t("cloud_setup_hint"), bg=TH["card"], fg=TH["text2"], wraplength=860,
                 justify="right" if CURRENT_LANG == "ar" else "left",
                 font=("Segoe UI", get_font_size(10))).pack(anchor=anchor)
        tk.Button(info, text=f"📄 {t('cloud_open_sql')}", command=self._open_setup_sql, bg=TH["btn2"], fg=TH["text"],
                  font=("Segoe UI", get_font_size(10), "bold"), pady=6, padx=14, bd=0,
                  cursor="hand2").pack(anchor=anchor, pady=(10, 0))

        card = tk.Frame(holder, bg=TH["card"], padx=30, pady=18, highlightbackground=TH["border"], highlightthickness=1)
        card.pack(fill="x")
        card.grid_columnconfigure(0, weight=1)
        entries = {}
        rows = [
            ("url", t("cloud_url"), setting_get("sync_url", SYNC_DEFAULT_URL)),
            ("key", t("cloud_key"), setting_get("sync_key") or SYNC_DEFAULT_KEY),
            ("email", t("cloud_email"), setting_get("sync_email")),
            ("password", t("cloud_password"), cloud_saved_password()),
        ]
        for i, (key_name, label, val) in enumerate(rows):
            tk.Label(card, text=label, bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold"),
                     anchor=anchor).grid(row=i, column=1, sticky="ew", padx=(0, 12), pady=5)
            e = tk.Entry(card, font=("Segoe UI", get_font_size(10)), bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0,
                         show="●" if key_name == "password" else "",
                         justify="right" if CURRENT_LANG == "ar" else "left")
            e.insert(0, val); e.grid(row=i, column=0, sticky="ew", pady=5, ipady=5)
            entries[key_name] = e

        keep_var = tk.BooleanVar(value=setting_get("sync_keep", "1") == "1")
        remember_var = tk.BooleanVar(value=setting_get("sync_remember", "1") == "1")
        status_var = tk.StringVar()
        last_var = tk.StringVar()

        def update_status():
            can_sync = bool(refresh_token_get()) or bool(cloud_saved_password())
            email_now = setting_get("sync_email")
            if can_sync and email_now:
                status_var.set(f"{t('cloud_status')}: {t('cloud_connected')} — {email_now}")
            else:
                status_var.set(f"{t('cloud_status')}: {t('cloud_not_connected')}")
            last_var.set(f"{t('cloud_last_sync')}: {setting_get('sync_last_sync') or t('cloud_never')}")

        def on_pref_change():
            keep = bool(keep_var.get()); remember = bool(remember_var.get())
            setting_set("sync_keep", "1" if keep else "0")
            setting_set("sync_remember", "1" if remember else "0")
            if not keep: refresh_token_set("")
            if remember:
                pw = entries["password"].get()
                if pw: cloud_store_password(pw)
            else:
                setting_set("sync_password_enc", "")
                entries["password"].delete(0, "end")
            update_status()

        opts = tk.Frame(holder, bg=TH["bg"]); opts.pack(fill="x", padx=2, pady=(10, 0))
        for var, label in ((keep_var, t("cloud_keep")), (remember_var, t("cloud_remember"))):
            tk.Checkbutton(opts, text=label, variable=var, command=on_pref_change, bg=TH["bg"], fg=TH["text2"],
                           selectcolor=TH["card"], activebackground=TH["bg"], activeforeground="#FFFFFF",
                           font=("Segoe UI", get_font_size(9))).pack(side=side, padx=(0, 14))
        tk.Label(opts, text=t("cloud_password_note"), bg=TH["bg"], fg="#64748B",
                 font=("Segoe UI", get_font_size(8))).pack(anchor=anchor, pady=(3, 0))

        auto_row = tk.Frame(holder, bg=TH["bg"]); auto_row.pack(fill="x", padx=2, pady=(8, 0))
        auto_var = tk.BooleanVar(value=setting_get("sync_auto", "1") == "1")
        auto_min_var = tk.StringVar(value=setting_get("sync_auto_min", "5"))
        def on_auto_change(*_):
            setting_set("sync_auto", "1" if auto_var.get() else "0")
            try: mins = max(1, int(auto_min_var.get()))
            except ValueError: mins = 5
            setting_set("sync_auto_min", str(mins))
        tk.Checkbutton(auto_row, text=t("cloud_auto_sync"), variable=auto_var, command=on_auto_change, bg=TH["bg"], fg=TH["text2"],
                       selectcolor=TH["card"], activebackground=TH["bg"], activeforeground="#FFFFFF",
                       font=("Segoe UI", get_font_size(9))).pack(side=side)
        auto_min = ttk.Combobox(auto_row, textvariable=auto_min_var, values=("1", "5", "10", "15", "30", "60"), width=4,
                                state="readonly", font=("Segoe UI", get_font_size(9)))
        auto_min.pack(side=side, padx=(4, 2))
        auto_min.bind("<<ComboboxSelected>>", on_auto_change)
        tk.Label(auto_row, text=t("minutes"), bg=TH["bg"], fg=TH["text2"],
                 font=("Segoe UI", get_font_size(9))).pack(side=side, padx=(0, 4))

        update_status()
        status_row = tk.Frame(holder, bg=TH["bg"]); status_row.pack(fill="x", padx=5, pady=(8, 2))
        tk.Label(status_row, textvariable=status_var, bg=TH["bg"], fg="#67E8F9",
                 font=("Segoe UI", get_font_size(10), "bold")).pack(anchor=anchor)
        tk.Label(status_row, textvariable=last_var, bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, pady=(3, 0))

        btns = tk.Frame(holder, bg=TH["bg"]); btns.pack(fill="x", pady=(10, 6))

        def set_busy(busy):
            state = "disabled" if busy else "normal"
            for b in (b_signin, b_sync, b_out):
                if alive(b): b.config(state=state)

        def alive(w):
            try: return bool(w.winfo_exists())
            except tk.TclError: return False

        def show_ok(res):
            set_busy(False)
            if not alive(status_row): return
            update_status()
            if alive(entries["password"]) and not remember_var.get():
                entries["password"].delete(0, "end")
            msg = t("cloud_sync_ok") % (res["pushed"], res["applied"], res["deleted"], res["skipped"])
            if res.get("overwritten"):
                msg += "\n" + t("cloud_conflicts") % res["overwritten"]
            messagebox.showinfo(t("success"), msg, parent=self.root)

        def show_err(exc):
            set_busy(False)
            text = cloud_error_text(exc)
            if alive(status_row): status_var.set(f"{t('cloud_status')}: {text}")
            messagebox.showerror(t("error"), text, parent=self.root)

        def do_connect():
            url = entries["url"].get().strip(); key = entries["key"].get().strip()
            email = entries["email"].get().strip(); pw = entries["password"].get()
            if not url or not key or not email or not pw:
                messagebox.showwarning(t("error"), t("cloud_required"), parent=self.root); return
            keep = bool(keep_var.get()); remember = bool(remember_var.get())
            set_busy(True); status_var.set(t("cloud_syncing"))
            def work():
                with SYNC_LOCK:
                    return cloud_connect(url, key, email, pw, remember=remember, keep=keep)
            self._cloud_worker(work, show_ok, show_err)

        def do_sync():
            on_pref_change()
            set_busy(True); status_var.set(t("cloud_syncing"))
            def work():
                with SYNC_LOCK:
                    return cloud_sync_now()
            self._cloud_worker(work, show_ok, show_err)

        def do_signout():
            if not refresh_token_get() and not cloud_saved_password(): return
            if not messagebox.askyesno(t("confirm"), t("cloud_signout_confirm"), parent=self.root): return
            refresh_token_set("")
            setting_set("sync_password_enc", "")
            setting_set("sync_remember", "0")
            setting_set("sync_last_push", "")
            self.cloud_sync_ui()

        def mkbtn(text, cmd, color, hover):
            b = tk.Button(btns, text=text, command=cmd, bg=color, fg="white", font=("Segoe UI", get_font_size(10), "bold"),
                          padx=18, pady=8, bd=0, cursor="hand2")
            b.pack(side=side, padx=5)
            b.bind("<Enter>", lambda e: b.config(bg=hover)); b.bind("<Leave>", lambda e: b.config(bg=color))
            return b

        b_signin = mkbtn(f"🔐 {t('cloud_signin')}", do_connect, "#059669", "#047857")
        b_sync = mkbtn(f"🔄 {t('cloud_sync_now')}", do_sync, TH["accent"], TH["accent_hover"])
        b_out = mkbtn(f"🚪 {t('cloud_signout')}", do_signout, "#7F1D1D", "#991B1B")

    # ---------- الرصيد المباشر ----------
    def live_balances(self):
        self.set_active_page("live_balances")
        expire_contracts()
        self.clear(); self.header(f"💳 {t('live_balances')}")
        side = "right" if CURRENT_LANG == "ar" else "left"
        filter_frame = tk.Frame(self.content, bg=TH["card"], padx=18, pady=15, highlightbackground=TH["border"], highlightthickness=1); filter_frame.pack(fill="x", padx=30, pady=5)
        filters_row = tk.Frame(filter_frame, bg=TH["card"]); filters_row.pack(fill="x")
        search_row = tk.Frame(filter_frame, bg=TH["card"]); search_row.pack(fill="x", pady=(6, 0))

        props = q("SELECT id, name FROM properties ORDER BY name")
        prop_opts = [(t('all'), None)] + [(p["name"], p["id"]) for p in props]
        years = fiscal_years_list()
        year_opts = [(t('all_years'), None)] + [(str(y["year"]), y["year"]) for y in years]
        active_year = get_active_year()
        year_idx = next((i for i, (_, v) in enumerate(year_opts) if v == active_year), 0)

        tk.Label(filters_row, text=f"{t('year')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_year = ttk.Combobox(filters_row, values=[o[0] for o in year_opts], state="readonly", width=12, font=("Segoe UI", get_font_size(10)))
        cmb_year.current(year_idx); cmb_year.pack(side=side, padx=6)

        tk.Label(filters_row, text=f"{t('property')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_prop = ttk.Combobox(filters_row, values=[o[0] for o in prop_opts], state="readonly", width=18, font=("Segoe UI", get_font_size(10)))
        cmb_prop.current(0); cmb_prop.pack(side=side, padx=6)

        tk.Label(filters_row, text=f"{t('type')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_type = ttk.Combobox(filters_row, values=[t('all'), t_option('إيراد'), t_option('مصروف')], state="readonly", width=10, font=("Segoe UI", get_font_size(10)))
        cmb_type.current(0); cmb_type.pack(side=side, padx=6)

        tk.Label(filters_row, text=f"{t('status')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_status = ttk.Combobox(filters_row, values=[t('all'), t_option('نشط'), t_option('منتهي'), t_option('ملغي')], state="readonly", width=10, font=("Segoe UI", get_font_size(10)))
        cmb_status.current(0); cmb_status.pack(side=side, padx=6)

        tk.Label(search_row, text=f"{t('search')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        ent_search = tk.Entry(search_row, font=("Segoe UI", get_font_size(10)), bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0, width=18, justify="right" if CURRENT_LANG=="ar" else "left")
        ent_search.pack(side=side, padx=6, ipady=3, fill="x", expand=True)

        kpi_frame = tk.Frame(self.content, bg=TH["bg"]); kpi_frame.pack(fill="x", padx=30, pady=5)
        def kpi(color, col):
            card = tk.Frame(kpi_frame, bg=TH["card"], padx=14, pady=8,
                            highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            card.grid(row=0, column=(4 - col) if CURRENT_LANG == "ar" else col, sticky="nsew", padx=4)
            top_bar = tk.Frame(card, bg=color, height=3)
            top_bar.pack(fill="x", pady=(0, 4))
            lb = tk.Label(card, text="", bg=TH["card"], fg=TH["text"], font=("Segoe UI", get_font_size(11), "bold"), justify="center")
            lb.pack(fill="both", expand=True)
            lb.bind("<Configure>", lambda e, x=lb: x.configure(wraplength=max(100, e.width - 28)), add="+")
            card.bind("<Enter>", lambda e, c=card, clr=color: c.config(highlightbackground=clr))
            card.bind("<Leave>", lambda e, c=card: c.config(highlightbackground=TH.get("card_border", "#334155")))
            return lb
        for c_ in range(5): kpi_frame.grid_columnconfigure(c_, weight=1)
        lbl_due = kpi("#3B82F6", 0); lbl_paid = kpi("#10B981", 1); lbl_rem = kpi("#EF4444", 2); lbl_credit = kpi("#06B6D4", 3); lbl_over = kpi("#F59E0B", 4)

        frame = tk.Frame(self.content, bg=TH["card"], highlightbackground=TH["border"], highlightthickness=1); frame.pack(fill="both", expand=True, padx=30, pady=10)

        cols = ("contract_no", "type", "party", "prop", "opening", "total_due", "paid", "remaining", "credit", "overdue", "status")
        headers = {
            "contract_no": (t('contract'), 90), "type": (t('type'), 70), "party": (t('party'), 150),
            "prop": (t('property'), 120), "opening": (t('opening_balance'), 100), "total_due": (t('due'), 105),
            "paid": (t('paid'), 100), "remaining": (t('remaining'), 100), "credit": (t('credit'), 95),
            "overdue": (t('overdue'), 100), "status": (t('status'), 80)
        }

        displayed = ("party", "contract_no", "prop", "overdue", "remaining",
                     "total_due", "paid", "credit", "opening", "status", "type")
        tree = ttk.Treeview(frame, columns=cols, show="headings",
                            displaycolumns=displayed[::-1] if CURRENT_LANG == "ar" else displayed)
        for k, (text, width) in headers.items(): tree.heading(k, text=text); tree.column(k, width=width, anchor="center")
        self.enable_tree_sorting(tree)
        sync_bars = self.table_shell(frame, tree)
        tree.tag_configure("paid_full", background=blend_color("#10B981", TH["card"], 0.16))
        tree.tag_configure("overdue", background=blend_color("#EF4444", TH["card"], 0.20))
        tree.tag_configure("expense", foreground=TH["muted"])
        tree.tag_configure("cancelled", foreground=TH["muted"])

        life_bar = tk.Frame(frame, bg=TH["card"], padx=14, pady=8)
        life_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        lbl_life_scope = tk.Label(life_bar, text=t('life_scope'), bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold"))
        lbl_life_scope.pack(side=side, padx=(0, 12))
        lbl_life_due = tk.Label(life_bar, text="", bg=TH["card"], fg=TH["text"], font=("Segoe UI", get_font_size(10), "bold"))
        lbl_life_paid = tk.Label(life_bar, text="", bg=TH["card"], fg="#10B981", font=("Segoe UI", get_font_size(10), "bold"))
        lbl_life_rem = tk.Label(life_bar, text="", bg=TH["card"], fg=TH["text"], font=("Segoe UI", get_font_size(10), "bold"))
        for w in (lbl_life_due, lbl_life_paid, lbl_life_rem): w.pack(side=side, padx=12)

        lifes = lifetime_totals()

        def show_life(key=None):
            life = lifes.get(key) if key else None
            if not life:
                lbl_life_due.config(text=f"{t('life_due')}: —", fg=TH["muted"])
                lbl_life_paid.config(text=f"{t('life_paid')}: —", fg=TH["muted"])
                lbl_life_rem.config(text=f"{t('life_remaining')}: —", fg=TH["muted"])
                return
            lbl_life_due.config(text=f"{t('life_due')}: {fmt_money(life[0])}", fg=TH["text"])
            lbl_life_paid.config(text=f"{t('life_paid')}: {fmt_money(life[1])}", fg="#10B981")
            lbl_life_rem.config(text=f"{t('life_remaining')}: {fmt_money(life[2])}", fg="#EF4444" if life[2] > 0 else "#10B981")

        tree.bind("<<TreeviewSelect>>", lambda e: show_life((tree.selection() or [""])[0]))

        def load_data(*args):
            for item in tree.get_children(): tree.delete(item)
            year = year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None
            tree.heading("opening", text=t('carried_opening') if year else t('opening_balance'))
            filters = ""; params = []
            if cmb_prop.current() > 0: filters += " AND u.property_id = ?"; params.append(prop_opts[cmb_prop.current()][1])
            if cmb_type.get() != t('all'): filters += " AND c.contract_type = ?"; params.append("إيراد" if cmb_type.get() == t_option('إيراد') else "مصروف")
            if cmb_status.get() != t('all'): filters += " AND c.status = ?"; params.append("نشط" if cmb_status.get() == t_option('نشط') else ("منتهي" if cmb_status.get() == t_option('منتهي') else "ملغي"))
            if ent_search.get().strip(): filters += " AND (c.contract_no LIKE ? OR t.name LIKE ? OR c.landlord_name LIKE ?)"; params.extend([f"%{ent_search.get().strip()}%"] * 3)

            t_due = t_paid = t_over = t_rem = t_credit = D0
            fy = q1("SELECT * FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
            if not fy: year = None
            if year is not None:
                start_s, end_s, today = fy["start_date"], fy["end_date"], today_s()
                year_started = (parse_date(start_s) or date.today()) <= date.today()
                sql = """
                    SELECT c.id, c.uid, c.renewed_from, c.contract_no, c.contract_type, c.tenant_id, c.status, c.end_date, c.unit_id, c.start_date,
                           COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop,
                           COALESCE(t.opening_balance, 0) AS tenant_opening,
                           COALESCE((SELECT yo.amount FROM year_openings yo WHERE yo.contract_id=c.id AND yo.year=?), 0) AS year_opening,
                           COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date < ?), 0) AS pre_due,
                           COALESCE((SELECT SUM(pay.amount) FROM payments pay WHERE pay.contract_id=c.id AND COALESCE(pay.voided,0)=0 AND pay.pay_date < ?), 0) AS pre_paid,
                           COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date BETWEEN ? AND ?), 0) AS year_due,
                           COALESCE((SELECT SUM(i.amount) FROM installments i WHERE i.contract_id=c.id AND i.due_date BETWEEN ? AND ? AND i.due_date < ?), 0) AS year_due_past,
                           COALESCE((SELECT SUM(pay.amount) FROM payments pay WHERE pay.contract_id=c.id AND COALESCE(pay.voided,0)=0 AND pay.pay_date BETWEEN ? AND ?), 0) AS year_paid,
                           COALESCE((SELECT SUM(pay.amount) FROM payments pay WHERE pay.contract_id=c.id AND COALESCE(pay.voided,0)=0 AND pay.pay_date BETWEEN ? AND ? AND pay.pay_date <= ?), 0) AS year_paid_past
                    FROM contracts c
                    LEFT JOIN units u ON c.unit_id = u.id
                    LEFT JOIN properties p ON u.property_id = p.id
                    LEFT JOIN tenants t ON c.tenant_id = t.id
                    WHERE 1=1
                """
                qparams = [year, start_s, start_s, start_s, end_s, start_s, end_s, today, start_s, end_s, start_s, end_s, today] + params
                year_rows = q(sql + filters + " ORDER BY c.id DESC", qparams)
                carrier = {}
                for r in year_rows:
                    if r["contract_type"] == "مصروف" or not r["tenant_id"]: continue
                    cur = carrier.get(r["tenant_id"])
                    if cur is None or (cur[1] == "ملغي" and r["status"] != "ملغي"):
                        carrier[r["tenant_id"]] = (r["id"], r["status"])
                base = {}
                for r in year_rows:
                    is_expense = r["contract_type"] == "مصروف"
                    is_cancelled = r["status"] == "ملغي"
                    opening = D(r["year_opening"])
                    if opening == 0:
                        opening = D(r["pre_due"]) - D(r["pre_paid"])
                        if not is_expense and r["tenant_id"] and carrier.get(r["tenant_id"], (None,))[0] == r["id"]:
                            opening += D(r["tenant_opening"])
                    year_due = D(r["year_due"]); paid = D(r["year_paid"])
                    if is_cancelled:
                        if paid == 0: continue
                        base_due = D0; rem = D0; credit = paid; overdue = D0
                    else:
                        if opening == 0 and year_due == 0 and paid == 0: continue
                        diff = opening + year_due - paid
                        credit = max(D0, -diff); rem = max(D0, diff)
                        overdue = D0
                        if year_started and rem > Decimal("0.005"):
                            available = D(r["year_paid_past"]) + max(D0, -opening)
                            overdue = max(D0, max(D0, opening) + D(r["year_due_past"]) - available)
                        base_due = year_due
                    base[(r["uid"] or f"id:{r['id']}")] = {"row": r, "expense": is_expense, "cancelled": is_cancelled,
                        "opening": opening, "base_due": base_due, "paid": paid, "rem": rem, "credit": credit, "overdue": overdue}
                hidden, ancestors = renewal_visibility([b["row"] for b in base.values()])
                for key, b in base.items():
                    if key in hidden: continue
                    r = b["row"]
                    for anc in ancestors.get(key, []):
                        a = base[anc]
                        b["opening"] += a["rem"] - a["credit"]
                        b["overdue"] += a["overdue"]
                    if b["cancelled"]:
                        due = D0; rem = D0; credit = b["paid"]; overdue = D0
                    else:
                        due = b["opening"] + b["base_due"]
                        diff = due - b["paid"]
                        credit = max(D0, -diff); rem = max(D0, diff); overdue = b["overdue"]
                    if b["expense"]: tag = "expense"
                    elif b["cancelled"]: tag = "cancelled"
                    elif overdue > Decimal("0.005"): tag = "overdue"
                    elif rem <= Decimal("0.01"): tag = "paid_full"
                    else: tag = ""
                    tree.insert("", "end", iid=key, values=(r["contract_no"], t_type(r["contract_type"]), r["party"], r["prop"] or "—", fmt_money(b["opening"]), fmt_money(due), fmt_money(b["paid"]), fmt_money(rem), fmt_money(credit), fmt_money(overdue), t_status(r["status"])), tags=(tag,) if tag else ())
                    if not b["expense"] and not b["cancelled"]:
                        t_due += due; t_paid += b["paid"]; t_over += overdue; t_rem += rem; t_credit += credit
            else:
                sql = """
                    SELECT c.id, c.uid, c.renewed_from, c.contract_no, c.contract_type, c.tenant_id, c.end_date, c.unit_id, c.start_date,
                           COALESCE(t.name, c.landlord_name, '—') AS party, p.name AS prop,
                           COALESCE(t.opening_balance, 0) AS opening,
                           c.rent, c.apply_vat, c.vat_inclusive, COALESCE(c.vat_rate, 15) AS vat_rate, c.status,
                           COALESCE((SELECT SUM(pay.amount) FROM payments pay WHERE pay.contract_id = c.id AND COALESCE(pay.voided,0) = 0), 0) AS paid
                    FROM contracts c
                    LEFT JOIN units u ON c.unit_id = u.id
                    LEFT JOIN properties p ON u.property_id = p.id
                    LEFT JOIN tenants t ON c.tenant_id = t.id
                    WHERE 1=1
                """
                overdue_map = {}
                for i in all_installment_rows():
                    if i["status"] == "overdue":
                        overdue_map[i["contract_id"]] = overdue_map.get(i["contract_id"], D0) + i["remaining"]

                result = q(sql + filters + " ORDER BY c.id DESC", params)
                carrier = {}
                for r in result:
                    if r["contract_type"] == "مصروف" or not r["tenant_id"]: continue
                    cur = carrier.get(r["tenant_id"])
                    if cur is None or (cur[1] == "ملغي" and r["status"] != "ملغي"):
                        carrier[r["tenant_id"]] = (r["id"], r["status"])

                base = {}
                for r in result:
                    is_expense = r["contract_type"] == "مصروف"
                    is_cancelled = r["status"] == "ملغي"
                    gross = contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])[2]
                    base_due = D0 if is_cancelled else gross
                    opening = D0
                    if not is_expense and r["tenant_id"] and carrier.get(r["tenant_id"], (None,))[0] == r["id"]:
                        opening = D(r["opening"])
                    paid = D(r["paid"])
                    diff = opening + base_due - paid
                    opening_left = max(D0, opening - max(D0, paid - base_due))
                    base[(r["uid"] or f"id:{r['id']}")] = {"row": r, "expense": is_expense, "cancelled": is_cancelled,
                        "opening": opening, "base_due": base_due, "paid": paid,
                        "rem": max(D0, diff), "credit": max(D0, -diff),
                        "overdue": opening_left if is_cancelled else overdue_map.get(r["id"], D0) + opening_left}
                hidden, ancestors = renewal_visibility([b["row"] for b in base.values()])
                for key, b in base.items():
                    if key in hidden: continue
                    r = b["row"]
                    for anc in ancestors.get(key, []):
                        a = base[anc]
                        b["opening"] += a["rem"] - a["credit"]
                        b["overdue"] += a["overdue"]
                    due = b["opening"] + b["base_due"]
                    diff = due - b["paid"]
                    credit = max(D0, -diff); rem = max(D0, diff); overdue = b["overdue"]

                    if b["expense"]: tag = "expense"
                    elif b["cancelled"]: tag = "cancelled"
                    elif overdue > Decimal("0.005"): tag = "overdue"
                    elif rem <= Decimal("0.01"): tag = "paid_full"
                    else: tag = ""
                    tree.insert("", "end", iid=key, values=(r["contract_no"], t_type(r["contract_type"]), r["party"], r["prop"] or "—", fmt_money(b["opening"]), fmt_money(due), fmt_money(b["paid"]), fmt_money(rem), fmt_money(credit), fmt_money(overdue), t_status(r["status"])), tags=(tag,) if tag else ())
                    if not b["expense"] and not b["cancelled"]:
                        t_due += due; t_paid += b["paid"]; t_over += overdue; t_rem += rem; t_credit += credit

            lbl_due.config(text=f"{t('due')}: {fmt_money(t_due)}"); lbl_paid.config(text=f"{t('paid')}: {fmt_money(t_paid)}")
            lbl_rem.config(text=f"{t('remaining')}: {fmt_money(t_rem)}")
            lbl_credit.config(text=f"{t('credit')}: {fmt_money(t_credit)}")
            lbl_over.config(text=f"{t('overdue')}: {fmt_money(t_over)}")
            self.autofit_tree(tree)
            sync_bars()
            items = tree.get_children()
            if items:
                tree.selection_set(items[0]); tree.focus(items[0])
            show_life(items[0] if items else None)

        def on_year_change(event=None):
            set_active_year(year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None)
            load_data()

        cmb_year.bind("<<ComboboxSelected>>", on_year_change); cmb_prop.bind("<<ComboboxSelected>>", load_data); cmb_type.bind("<<ComboboxSelected>>", load_data); cmb_status.bind("<<ComboboxSelected>>", load_data); search_job = None

        def queue_search(event):
            nonlocal search_job
            if search_job is not None:
                ent_search.after_cancel(search_job)

            def run_search():
                nonlocal search_job
                search_job = None
                if ent_search.winfo_exists():
                    load_data()

            search_job = ent_search.after(220, run_search)

        ent_search.bind("<KeyRelease>", queue_search)
        load_data()

    # ---------- الأقساط والتأخيرات ----------
    def installments_ui(self):
        self.set_active_page("installments")
        self.clear(); self.header(f"🗓️ {t('installments')}")
        side = "right" if CURRENT_LANG == "ar" else "left"
        ff = tk.Frame(self.content, bg=TH["card"], padx=18, pady=12, highlightbackground=TH["border"], highlightthickness=1); ff.pack(fill="x", padx=30, pady=5)
        filters_row = tk.Frame(ff, bg=TH["card"]); filters_row.pack(fill="x")
        search_row = tk.Frame(ff, bg=TH["card"]); search_row.pack(fill="x", pady=(6, 0))

        stat_opts = [("all", t('all')), ("overdue", t('inst_overdue')), ("upcoming", t('inst_upcoming')), ("partial", t('inst_partial')), ("paid", t('inst_paid'))]
        stat_label = dict(stat_opts)
        tk.Label(filters_row, text=f"{t('status')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_status = ttk.Combobox(filters_row, values=[o[1] for o in stat_opts], state="readonly", width=14, font=("Segoe UI", get_font_size(10)))
        cmb_status.current(0); cmb_status.pack(side=side, padx=6)
        tk.Label(filters_row, text=f"{t('type')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_type = ttk.Combobox(filters_row, values=[t('all'), t_option('إيراد'), t_option('مصروف')], state="readonly", width=10, font=("Segoe UI", get_font_size(10)))
        cmb_type.current(0); cmb_type.pack(side=side, padx=6)
        years = fiscal_years_list()
        year_opts = [(t('all_years'), None)] + [(str(y["year"]), y["year"]) for y in years]
        active_year = get_active_year()
        year_idx = next((i for i, (_, v) in enumerate(year_opts) if v == active_year), 0)
        tk.Label(filters_row, text=f"{t('year')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        cmb_year = ttk.Combobox(filters_row, values=[o[0] for o in year_opts], state="readonly", width=12, font=("Segoe UI", get_font_size(10)))
        cmb_year.current(year_idx); cmb_year.pack(side=side, padx=6)
        tk.Label(search_row, text=f"{t('search')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        ent_search = tk.Entry(search_row, font=("Segoe UI", get_font_size(10)), bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0, width=20, justify="right" if CURRENT_LANG=="ar" else "left")
        ent_search.pack(side=side, padx=6, ipady=3, fill="x", expand=True)

        kpi_frame = tk.Frame(self.content, bg=TH["bg"]); kpi_frame.pack(fill="x", padx=30, pady=(5, 2))
        def kpi(color, col):
            lb = tk.Label(kpi_frame, text="", bg=color, fg="white", font=("Segoe UI", get_font_size(11), "bold"), padx=14, pady=8, justify="center")
            lb.grid(row=0, column=(3 - col) if CURRENT_LANG == "ar" else col, sticky="nsew", padx=5)
            lb.bind("<Configure>", lambda e, x=lb: x.configure(wraplength=max(100, e.width - 28)), add="+")
            return lb
        for c_ in range(4): kpi_frame.grid_columnconfigure(c_, weight=1)
        lbl_tot = kpi("#1E3A8A", 0); lbl_paid = kpi("#065F46", 1); lbl_over = kpi("#991B1B", 2); lbl_soon = kpi("#B45309", 3)
        lbl_aging = tk.Label(self.content, text="", bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold"), anchor="e" if CURRENT_LANG == "ar" else "w", justify="center")
        lbl_aging.pack(fill="x", padx=35, pady=(2, 6))
        lbl_aging.bind("<Configure>", lambda e, x=lbl_aging: x.configure(wraplength=max(200, e.width - 10)), add="+")

        frame = tk.Frame(self.content, bg=TH["card"], highlightbackground=TH["border"], highlightthickness=1); frame.pack(fill="both", expand=True, padx=30, pady=8)
        cols = ("contract_no", "type", "party", "prop", "seq", "due", "amount", "paid", "rem", "late", "status")
        heads = {"contract_no": (t('contract'), 90), "type": (t('type'), 70), "party": (t('party'), 150), "prop": (t('property'), 120),
                 "seq": (t('seq'), 60), "due": (t('due_date'), 95), "amount": (t('amount'), 105), "paid": (t('paid'), 105),
                 "rem": (t('remaining'), 105), "late": (t('days_late'), 75), "status": (t('status'), 95)}
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for k, (text, width) in heads.items(): tree.heading(k, text=text); tree.column(k, width=width, anchor="center")
        self.enable_tree_sorting(tree)
        sync_bars = self.table_shell(frame, tree)
        tree.tag_configure("paid", background="#064E3B"); tree.tag_configure("overdue", background="#7F1D1D"); tree.tag_configure("partial", background="#78350F")

        def load_data(*args):
            for item in tree.get_children(): tree.delete(item)
            want = stat_opts[cmb_status.current()][0] if cmb_status.current() >= 0 else "all"
            typ = cmb_type.current()
            year = year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None
            fy = q1("SELECT start_date, end_date FROM fiscal_years WHERE year=?", (year,)) if year is not None else None
            fy_start = parse_date(fy["start_date"]) if fy else None
            fy_end = parse_date(fy["end_date"]) if fy else None
            term = ent_search.get().strip().lower()
            today = date.today()
            tot = paid = over = soon = D0
            buckets = [D0, D0, D0, D0]
            for r in all_installment_rows():
                if want != "all" and r["status"] != want: continue
                if typ == 1 and r["contract_type"] == "مصروف": continue
                if typ == 2 and r["contract_type"] != "مصروف": continue
                if fy_start and fy_end and not (fy_start <= r["due_dt"] <= fy_end): continue
                if term and term not in f"{r['contract_no']} {r['party']} {r['prop'] or ''}".lower(): continue
                tot += r["amount"]; paid += r["paid"]
                if r["status"] == "overdue":
                    over += r["remaining"]
                    d_ = r["days_late"]
                    buckets[0 if d_ <= 30 else 1 if d_ <= 60 else 2 if d_ <= 90 else 3] += r["remaining"]
                elif r["status"] in ("upcoming", "partial") and 0 <= (r["due_dt"] - today).days <= 30:
                    soon += r["remaining"]
                tree.insert("", "end", values=(r["contract_no"], t_type(r["contract_type"]), r["party"], r["prop"] or "—", r["seq"], r["due_date"],
                                               fmt_money(r["amount"]), fmt_money(r["paid"]), fmt_money(r["remaining"]),
                                               r["days_late"] or "—", stat_label[r["status"]]), tags=(r["status"],) if r["status"] != "upcoming" else ())
            lbl_tot.config(text=f"{t('total')}: {fmt_money(tot)}"); lbl_paid.config(text=f"{t('paid')}: {fmt_money(paid)}")
            lbl_over.config(text=f"{t('overdue')}: {fmt_money(over)}"); lbl_soon.config(text=f"{t('upcoming_30')}: {fmt_money(soon)}")
            lbl_aging.config(text=f"{t('aging')}:   1-30: {fmt_money(buckets[0])}   |   31-60: {fmt_money(buckets[1])}   |   61-90: {fmt_money(buckets[2])}   |   +90: {fmt_money(buckets[3])}")
            self.autofit_tree(tree)
            sync_bars()
            items = tree.get_children()
            if items:
                tree.selection_set(items[0]); tree.focus(items[0])

        def on_year_change(event=None):
            set_active_year(year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None)
            load_data()

        cmb_year.bind("<<ComboboxSelected>>", on_year_change); cmb_status.bind("<<ComboboxSelected>>", load_data); cmb_type.bind("<<ComboboxSelected>>", load_data); ent_search.bind("<KeyRelease>", load_data); load_data()

    def fiscal_years_ui(self):
        self.set_active_page("fiscal_years")
        carried = {r["year"]: (r["c"], D(r["s"])) for r in q("SELECT year, COUNT(*) AS c, SUM(amount) AS s FROM year_openings GROUP BY year")}
        active = get_active_year()
        rows = []
        for y in fiscal_years_list():
            cnt, total = carried.get(y["year"], (0, D0))
            rows.append((y["year"], y["start_date"], y["end_date"], cnt, fmt_money(total), t('active') if y["year"] == active else "—"))

        def selected_year(tree):
            s = tree.selection()
            return int(tree.item(s[0])["values"][0]) if s else None

        def add():
            y0 = date.today().year
            fields = [
                {"key": "year", "label": t('year'), "type": "entry", "default": str(y0)},
                {"key": "start_date", "label": t('start_date'), "type": "date", "default": f"{y0}-01-01"},
                {"key": "end_date", "label": t('end_date'), "type": "date", "default": f"{y0}-12-31"},
            ]
            def save(d):
                try: year = int(d["year"].strip())
                except (TypeError, ValueError): raise ValueError(t("invalid_year"))
                if year < 1900 or year > 2200: raise ValueError(t("invalid_year"))
                if not parse_date(d["start_date"]) or not parse_date(d["end_date"]): raise ValueError(t("invalid_date"))
                if d["end_date"] <= d["start_date"]: raise ValueError(t("bad_year_dates"))
                if q1("SELECT 1 FROM fiscal_years WHERE start_date <= ? AND end_date >= ?", (d["end_date"], d["start_date"])):
                    raise ValueError(t("year_exists"))
                con = get_db_connection()
                try:
                    con.execute("INSERT INTO fiscal_years(year,start_date,end_date,created_at) VALUES(?,?,?,?)", (year, d["start_date"], d["end_date"], now()))
                    if get_active_year() is None: set_active_year(year, con=con)
                    audit(self.user["id"], "إنشاء سنة مالية", str(year), con=con)
                    con.commit()
                except sqlite3.IntegrityError:
                    con.rollback(); raise ValueError(t("year_exists"))
                except Exception:
                    con.rollback(); log.exception("Creating fiscal year failed"); raise
                finally:
                    con.close()
                if messagebox.askyesno(t('carry_forward'), f"{t('carry_forward')} {year}?\n\n{t('carry_confirm')}"):
                    con = get_db_connection()
                    try:
                        n = carry_balances(year, con=con)
                        audit(self.user["id"], "ترحيل أرصدة", f"{year} | {n}", con=con)
                        con.commit()
                    except Exception:
                        con.rollback(); log.exception("Carry-forward failed"); raise
                    finally:
                        con.close()
                    messagebox.showinfo(t('success'), f"{t('carry_done')} ({n})")
                self.fiscal_years_ui()
            self.open_form(t('create_year'), fields, {"year": str(y0), "start_date": f"{y0}-01-01", "end_date": f"{y0}-12-31"}, save)

        def carry(tree):
            year = selected_year(tree)
            if year is None or not messagebox.askyesno(t('carry_forward'), t('carry_confirm')): return
            con = get_db_connection()
            try:
                n = carry_balances(year, con=con)
                audit(self.user["id"], "ترحيل أرصدة", f"{year} | {n}", con=con)
                con.commit()
            except ValueError as e:
                con.rollback(); messagebox.showerror(t('error'), str(e)); return
            except Exception:
                con.rollback(); log.exception("Carry-forward failed"); raise
            finally:
                con.close()
            messagebox.showinfo(t('success'), f"{t('carry_done')} ({n})")
            self.fiscal_years_ui()

        def set_active(tree):
            year = selected_year(tree)
            if year is None: return
            set_active_year(year)
            audit(self.user["id"], "تفعيل سنة مالية", str(year))
            self.fiscal_years_ui()

        def delete(tree):
            year = selected_year(tree)
            if year is None or not messagebox.askyesno(t('confirm'), t('confirm_delete')): return
            con = get_db_connection()
            try:
                con.execute("DELETE FROM year_openings WHERE year=?", (year,))
                con.execute("DELETE FROM fiscal_years WHERE year=?", (year,))
                if get_active_year() == year: set_active_year(None, con=con)
                audit(self.user["id"], "حذف سنة مالية", str(year), con=con)
                con.commit()
            except Exception:
                con.rollback(); log.exception("Deleting fiscal year failed"); raise
            finally:
                con.close()
            self.fiscal_years_ui()

        self.make_table(f"📅 {t('fiscal_years')}",
                        [("year", t('year'), 80), ("start", t('start_date'), 110), ("end", t('end_date'), 110),
                         ("count", t('carried_contracts'), 130), ("balances", t('carried_balances'), 160), ("active", t('status'), 90)],
                        rows, add, on_delete=delete, add_label=t('create_year'),
                        extra_tree=[(f"📥 {t('carry_forward')}", carry, TH["cyan"]), (f"⭐ {t('set_active')}", set_active, "#7C3AED")])

    def properties(self):
        self.set_active_page("properties")
        self.clear(); self.header(f"🏢 {t('properties')}")
        page = self.scroll_page()
        side = "right" if CURRENT_LANG == "ar" else "left"
        far = "left" if CURRENT_LANG == "ar" else "right"
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        is_light = theme_is_light()
        card_bg = TH["card"]
        border = TH.get("card_border", "#334155")

        fields = [{"key": "name", "label": t('name'), "type": "entry"}, {"key": "type", "label": t('type'), "type": "combo", "options": [("عمارة سكنية", "عمارة سكنية"), ("مجمع سكني", "مجمع سكني"), ("فيلا", "فيلا"), ("مبنى تجاري", "مبنى تجاري")]}, {"key": "address", "label": t('address'), "type": "entry"}, {"key": "city", "label": t('city'), "type": "entry"}, {"key": "region", "label": t('region'), "type": "entry"}, {"key": "notes", "label": t('notes'), "type": "text"}]
        def add(): self.open_form(t('add'), fields, {}, lambda d: (ex("INSERT INTO properties(name,type,address,city,region,notes,created_at) VALUES(?,?,?,?,?,?,?)", (d["name"], d["type"], d["address"], d["city"], d["region"], d["notes"], now())), audit(self.user["id"], "إضافة عقار", d["name"]), self.properties()))
        def edit_prop(pid):
            r = q1("SELECT * FROM properties WHERE id=?", (pid,))
            self.open_form(t('edit'), fields, dict(r), lambda d: (ex("UPDATE properties SET name=?,type=?,address=?,city=?,region=?,notes=? WHERE id=?", (d["name"], d["type"], d["address"], d["city"], d["region"], d["notes"], r["id"])), audit(self.user["id"], "تعديل عقار", d["name"]), self.properties()))
        def delete_prop(pid):
            if q1("SELECT 1 FROM contracts c JOIN units u ON c.unit_id = u.id WHERE u.property_id = ?", (pid,)):
                messagebox.showwarning(t("error"), t("property_has_contracts")); return
            if q1("SELECT 1 FROM tickets t JOIN units u ON t.unit_id = u.id WHERE u.property_id = ?", (pid,)):
                messagebox.showwarning(t("error"), t("property_has_tickets")); return
            if messagebox.askyesno(t("confirm"), t("confirm_delete")):
                pr = q1("SELECT name FROM properties WHERE id=?", (pid,))
                con = get_db_connection()
                try:
                    con.execute("DELETE FROM units WHERE property_id=?", (pid,))
                    con.execute("DELETE FROM properties WHERE id=?", (pid,))
                    audit(self.user["id"], "حذف عقار", f"{pr['name'] if pr else ''} (#{pid})", con=con)
                    con.commit()
                except Exception:
                    con.rollback(); log.exception("Deleting property failed"); raise
                finally:
                    con.close()
                self.properties()

        bar = tk.Frame(page, bg=TH["bg"]); bar.pack(fill="x", padx=30, pady=(0, 8))
        tk.Button(bar, text=f"➕ {t('new_property')}", command=add, bg=TH["accent"], fg="white", padx=16, pady=7,
                  bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side)

        props = q("SELECT * FROM properties ORDER BY name")
        if not props:
            tk.Label(page, text=t('no_data'), bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(anchor=anchor, padx=30, pady=20)
            return

        by_prop = {}
        for u in q("SELECT * FROM units ORDER BY property_id, CAST(unit_no AS INTEGER), unit_no"):
            by_prop.setdefault(u["property_id"], []).append(u)
        active = {}
        for c in q("""SELECT c.id, c.unit_id, c.contract_no, COALESCE(t.name, c.landlord_name, '—') AS party
                      FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                      WHERE c.status IN ('نشط','مجدد') AND c.contract_type != 'مصروف'
                      ORDER BY c.start_date"""):
            if c["unit_id"] is not None: active[c["unit_id"]] = c
        balances = contract_balances(with_carried=True)

        def units_chip(n):
            if CURRENT_LANG == "ar":
                return "وحدة واحدة" if n == 1 else ("وحدتان" if n == 2 else f"{n} وحدات")
            return "1 unit" if n == 1 else f"{n} units"

        for p in props:
            units_list = by_prop.get(p["id"], [])
            rented = vacant = maint = reserved = 0
            for u in units_list:
                if u["id"] in active: rented += 1
                elif u["status"] == "تحت الصيانة": maint += 1
                elif u["status"] == "محجوزة": reserved += 1
                else: vacant += 1

            card = tk.Frame(page, bg=card_bg, highlightbackground=border, highlightthickness=1)
            card.pack(fill="x", padx=30, pady=7)
            inner = tk.Frame(card, bg=card_bg, padx=16, pady=12); inner.pack(fill="x")

            top = tk.Frame(inner, bg=card_bg); top.pack(fill="x")
            actions = tk.Frame(top, bg=card_bg); actions.pack(side=far)
            small = ("Segoe UI", get_font_size(9), "bold")
            tk.Button(actions, text=f"➕ {t('add_unit')}", command=lambda pid=p["id"]: self.unit_editor(property_id=pid, after=self.properties),
                      bg=TH["accent"], fg="white", padx=9, pady=4, bd=0, font=small, cursor="hand2").pack(side="left", padx=3)
            tk.Button(actions, text=t('edit'), command=lambda pid=p["id"]: edit_prop(pid),
                      bg=TH["btn2"], fg=TH["text"], padx=9, pady=4, bd=0, font=small, cursor="hand2").pack(side="left", padx=3)
            tk.Button(actions, text=t('delete'), command=lambda pid=p["id"]: delete_prop(pid),
                      bg=blend_color("#F87171", card_bg, 0.85 if not is_light else 0.12), fg="white" if not is_light else "#B91C1C",
                      padx=9, pady=4, bd=0, font=small, cursor="hand2").pack(side="left", padx=3)
            tk.Button(actions, text=f"💬 {t('message_tenants')}", command=lambda pid=p["id"]: self.message_building_tenants(pid),
                      bg=blend_color(TH["cyan"], card_bg, 0.15 if is_light else 0.25), fg="#0E7490" if is_light else "white",
                      padx=9, pady=4, bd=0, font=small, cursor="hand2").pack(side="left", padx=3)

            tk.Label(top, text=p["name"], bg=card_bg, fg=TH["text"],
                     font=("Segoe UI", get_font_size(14), "bold")).pack(side=side)
            chip_bg = blend_color(TH["accent_soft"], card_bg, 0.14 if is_light else 0.22)
            chip = tk.Frame(top, bg=chip_bg, padx=9, pady=3); chip.pack(side=side, padx=8)
            tk.Label(chip, text=units_chip(len(units_list)), bg=chip_bg, fg=TH["accent_soft"],
                     font=("Segoe UI", get_font_size(9), "bold")).pack()

            meta = " · ".join(x for x in (t_option(p["type"]), p["city"], p["address"]) if x)
            if meta:
                tk.Label(inner, text=meta, bg=card_bg, fg=TH["muted"],
                         font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, pady=(4, 0))
            if units_list:
                parts = [f"{t_status('مؤجرة')} {rented}", f"{t_status('شاغرة')} {vacant}"]
                if maint: parts.append(f"{t_status('تحت الصيانة')} {maint}")
                if reserved: parts.append(f"{t_status('محجوزة')} {reserved}")
                tk.Label(inner, text=" · ".join(parts), bg=card_bg, fg=TH["muted"],
                         font=("Segoe UI", get_font_size(10))).pack(anchor=anchor, pady=(3, 0))

                occupancy_bar = tk.Canvas(inner, height=7, bg=TH["input"], highlightthickness=0)
                occupancy_bar.pack(fill="x", pady=(9, 3))
                segments = ((rented, TH["accent"]), (vacant, TH["input_border"]),
                            (maint, "#C8892B"), (reserved, TH["cyan"]))

                def draw_occupancy(event, bar=occupancy_bar, counts=segments, total=len(units_list)):
                    bar.delete("all")
                    position = 0
                    for count, color in counts:
                        end = position + event.width * count / total
                        if count:
                            left, right = (event.width - end, event.width - position) if CURRENT_LANG == "ar" else (position, end)
                            bar.create_rectangle(left, 0, right, event.height, fill=color, width=0)
                        position = end

                occupancy_bar.bind("<Configure>", draw_occupancy)

                body_bg = blend_color(TH["text"], card_bg, 0.05 if not is_light else 0.03)
                body = tk.Frame(inner, bg=body_bg, padx=4, pady=4); body.pack(fill="x", pady=(3, 0))
                cols = 5
                for i in range(cols): body.grid_columnconfigure(i, weight=1, uniform="unit")
                for idx, u in enumerate(units_list):
                    row, col = divmod(idx, cols)
                    if CURRENT_LANG == "ar": col = cols - 1 - col
                    tile = self.unit_tile(body, u, active.get(u["id"]), balances, body_bg)
                    tile.grid(row=row, column=col, sticky="nsew", padx=3, pady=3)
            else:
                tk.Label(inner, text=t('empty_units'), bg=card_bg, fg=TH["muted"],
                         font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, pady=(8, 0))

    def unit_tile(self, parent, unit, contract, balances, base_bg):
        is_light = theme_is_light()
        stored = unit["status"]
        status = "مؤجرة" if contract else (stored if stored in ("تحت الصيانة", "محجوزة") else "شاغرة")
        color = {"مؤجرة": "#34D399", "شاغرة": TH["accent_soft"],
                 "تحت الصيانة": "#F59E0B", "محجوزة": "#A78BFA"}.get(status, TH["muted"])
        tile_bg = blend_color(color, base_bg, 0.10 if is_light else 0.16)
        tile = tk.Frame(parent, bg=tile_bg, padx=9, pady=8, cursor="hand2",
                        highlightbackground=blend_color(color, base_bg, 0.40 if is_light else 0.32),
                        highlightthickness=1)
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        no = (unit["unit_no"] or "").strip()
        tk.Label(tile, text=f"{t('unit')} {no}" if no else t('unit'), bg=tile_bg, fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor)

        def badge(label, value, bcolor):
            box = tk.Frame(tile, bg=blend_color(bcolor, tile_bg, 0.20), padx=7, pady=2)
            box.pack(anchor=anchor, pady=(5, 0))
            tk.Label(box, text=label, bg=box["bg"], fg=bcolor,
                     font=("Segoe UI", get_font_size(8))).pack(anchor="center")
            tk.Label(box, text=value, bg=box["bg"], fg=bcolor,
                     font=("Segoe UI", get_font_size(10), "bold")).pack(anchor="center")

        if contract:
            b = balances.get(contract["id"]) or {}
            tk.Label(tile, text=contract["party"] or "—", bg=tile_bg, fg=TH["text"], wraplength=150,
                     justify="right" if CURRENT_LANG == "ar" else "left",
                     font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor, pady=(3, 0))
            overdue, remaining = b.get("overdue", D0), b.get("remaining", D0)
            if overdue > Decimal("0.005"): badge(t('overdue'), fmt_money(overdue), "#F87171")
            elif remaining > Decimal("0.005"): badge(t('remaining'), fmt_money(remaining), "#F59E0B")
            else: badge(t('status'), t('paid_full'), "#34D399")
        else:
            tk.Label(tile, text=t_status(status), bg=tile_bg, fg=color,
                     font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor, pady=(3, 0))
            badge(t('status'), "—", TH["muted"])

        def open_unit(event=None, uid=unit["id"]):
            self.unit_editor(uid, after=self.properties)
        self._bind_click_tree(tile, open_unit)
        return tile

    def _bind_click_tree(self, widget, handler):
        widget.bind("<Button-1>", handler)
        for child in widget.winfo_children():
            self._bind_click_tree(child, handler)

    def unit_form_fields(self, props=None):
        props = props if props is not None else q("SELECT id, name FROM properties")
        prop_opts = [(f"{p['name']} (#{p['id']})", p["id"]) for p in props]
        return [{"key": "property_id", "label": t('property'), "type": "combo", "options": prop_opts}, {"key": "unit_no", "label": t('unit_no'), "type": "entry"}, {"key": "floor", "label": t('floor'), "type": "entry"}, {"key": "area", "label": t('area'), "type": "entry", "default": "0"}, {"key": "bedrooms", "label": t('bedrooms'), "type": "entry", "default": "0"}, {"key": "bathrooms", "label": t('bathrooms'), "type": "entry", "default": "0"}, {"key": "rent", "label": t('amount'), "type": "entry", "default": "0"}, {"key": "status", "label": t('status'), "type": "combo", "options": [("شاغرة", "شاغرة"), ("مؤجرة", "مؤجرة"), ("تحت الصيانة", "تحت الصيانة"), ("محجوزة", "محجوزة")]}, {"key": "notes", "label": t('notes'), "type": "text"}]

    def save_unit(self, d, uid=None, after=None):
        unit_no = d["unit_no"].strip()
        if unit_no and q1("SELECT id FROM units WHERE property_id=? AND TRIM(unit_no)=? AND id != ?", (d["property_id"], unit_no, uid or 0)):
            raise ValueError(t("dup_unit"))
        vals = (d["property_id"], unit_no, d["floor"], float(d["area"] or 0), int(d["bedrooms"] or 0), int(d["bathrooms"] or 0), pm(d["rent"]), d["status"], d["notes"])
        if uid is None:
            ex("INSERT INTO units(property_id,unit_no,floor,area,bedrooms,bathrooms,rent,status,notes) VALUES(?,?,?,?,?,?,?,?,?)", vals)
            audit(self.user["id"], "إضافة وحدة", unit_no)
        else:
            ex("UPDATE units SET property_id=?,unit_no=?,floor=?,area=?,bedrooms=?,bathrooms=?,rent=?,status=?,notes=? WHERE id=?", vals + (uid,))
            audit(self.user["id"], "تعديل وحدة", unit_no)
        (after or self.units)()

    def unit_editor(self, uid=None, property_id=None, after=None):
        props = q("SELECT id, name FROM properties")
        if not props:
            messagebox.showinfo(t("error"), t("need_property")); return
        fields = self.unit_form_fields(props)
        if uid is None:
            init = {"status": "شاغرة"}
            if property_id: init["property_id"] = property_id
            self.open_form(t('add'), fields, init, lambda d: self.save_unit(d, after=after))
        else:
            r = q1("SELECT * FROM units WHERE id=?", (uid,))
            if not r: return
            self.open_form(t('edit'), fields, dict(r), lambda d: self.save_unit(d, uid, after=after))

    def units(self):
        self.set_active_page("units")
        props = q("SELECT id, name FROM properties")
        if not props:
            messagebox.showinfo(t("error"), t("need_property")); return
        rows = q("SELECT u.id, p.name, u.unit_no, u.floor, u.area, u.bedrooms, u.bathrooms, u.rent, u.status FROM units u LEFT JOIN properties p ON u.property_id=p.id ORDER BY u.id DESC")
        prof = self.unit_form_fields(props)
        def add(): self.open_form(t('add'), prof, {"status": "شاغرة"}, lambda d: self.save_unit(d))
        def edit(tree):
            s = tree.selection()
            if not s: return
            self.unit_editor(tree.item(s[0])["values"][0])
        def delete(tree):
            s = tree.selection()
            if not s: return
            uid = tree.item(s[0])["values"][0]
            if q1("SELECT 1 FROM contracts WHERE unit_id=?", (uid,)):
                messagebox.showwarning(t("error"), t("unit_has_contracts")); return
            if q1("SELECT 1 FROM tickets WHERE unit_id=?", (uid,)):
                messagebox.showwarning(t("error"), t("unit_has_tickets")); return
            if messagebox.askyesno(t("confirm"), t("confirm_delete")):
                un = q1("SELECT unit_no FROM units WHERE id=?", (uid,))
                con = get_db_connection()
                try:
                    con.execute("DELETE FROM units WHERE id=?", (uid,))
                    audit(self.user["id"], "حذف وحدة", f"{un['unit_no'] if un else ''} (#{uid})", con=con)
                    con.commit()
                except Exception:
                    con.rollback(); log.exception("Deleting unit failed"); raise
                finally:
                    con.close()
                self.units()
        self.make_table(f"📦 {t('units')}", [("id", t('id'), 50), ("prop", t('property'), 160), ("no", t('unit_no'), 90), ("floor", t('floor'), 70), ("area", t('area'), 80), ("bed", t('bedrooms'), 60), ("bath", t('bathrooms'), 60), ("rent", t('amount'), 120), ("status", t('status'), 110)], [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], t_status(r[8])) for r in rows], add, edit, delete)

    def tenants(self):
        self.set_active_page("tenants")
        rows = q("SELECT t.id, t.name, t.id_no, t.phone, t.email, t.work, t.opening_balance, (SELECT COUNT(*) FROM contracts WHERE tenant_id=t.id), t.tenant_type, t.representative, t.rep_phone, t.rep_id_no FROM tenants t ORDER BY t.id DESC")
        fields = [{"key": "name", "label": t('name'), "type": "entry"},
                  {"key": "tenant_type", "label": t('tenant_type'), "type": "combo", "options": [("فرد", "فرد"), ("شركة", "شركة")], "default": "فرد"},
                  {"key": "id_no", "label": t('id_no'), "type": "entry"}, {"key": "phone", "label": t('phone'), "type": "entry"}, {"key": "email", "label": t('email'), "type": "entry"}, {"key": "address", "label": t('address'), "type": "entry"}, {"key": "work", "label": t('work'), "type": "entry"},
                  {"key": "representative", "label": t('representative'), "type": "entry"},
                  {"key": "rep_phone", "label": t('rep_phone'), "type": "entry"},
                  {"key": "rep_id_no", "label": t('rep_id_no'), "type": "entry"},
                  {"key": "opening_balance", "label": t('opening_balance'), "type": "entry", "default": "0"}, {"key": "notes", "label": t('notes'), "type": "text"}]
        def save_tenant(d, tid=None):
            id_no = d["id_no"] or None
            tenant_type = d.get("tenant_type") or "فرد"
            representative = d.get("representative") or ""
            rep_phone = d.get("rep_phone") or ""
            rep_id_no = d.get("rep_id_no") or ""
            try:
                if tid is None:
                    ex("INSERT INTO tenants(name,id_no,phone,email,address,work,opening_balance,notes,tenant_type,representative,rep_phone,rep_id_no,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", (d["name"], id_no, d["phone"], d["email"], d["address"], d["work"], pm(d["opening_balance"]), d["notes"], tenant_type, representative, rep_phone, rep_id_no, now()))
                    audit(self.user["id"], "إضافة مستأجر", d["name"])
                else:
                    ex("UPDATE tenants SET name=?,id_no=?,phone=?,email=?,address=?,work=?,opening_balance=?,notes=?,tenant_type=?,representative=?,rep_phone=?,rep_id_no=? WHERE id=?", (d["name"], id_no, d["phone"], d["email"], d["address"], d["work"], pm(d["opening_balance"]), d["notes"], tenant_type, representative, rep_phone, rep_id_no, tid))
                    audit(self.user["id"], "تعديل مستأجر", d["name"])
            except sqlite3.IntegrityError:
                raise ValueError(t("dup_id_no"))
            self.tenants()
        def add(): self.open_form(t('add'), fields, {"tenant_type": "فرد"}, lambda d: save_tenant(d))
        def edit(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM tenants WHERE id=?", (tree.item(s[0])["values"][0],))
            self.open_form(t('edit'), fields, dict(r), lambda d: save_tenant(d, r["id"]))
        def delete(tree):
            s = tree.selection()
            if not s: return
            tid = tree.item(s[0])["values"][0]
            if q1("SELECT id FROM contracts WHERE tenant_id=?", (tid,)):
                messagebox.showwarning(t("error"), t("tenant_has_contracts")); return
            if q1("SELECT id FROM tickets WHERE tenant_id=?", (tid,)):
                messagebox.showwarning(t("error"), t("tenant_has_tickets")); return
            if messagebox.askyesno(t("confirm"), t("confirm_delete")):
                con = get_db_connection()
                try:
                    con.execute("DELETE FROM tenants WHERE id=?", (tid,))
                    audit(self.user["id"], "حذف مستأجر", str(tid), con=con)
                    con.commit()
                except Exception:
                    con.rollback(); log.exception("Deleting tenant failed"); raise
                finally:
                    con.close()
                self.tenants()
        def statement(tree):
            s = tree.selection()
            if s: self.export_tenant_statement_pdf(tree.item(s[0])["values"][0])
        def add_opening_balance(tree):
            s = tree.selection()
            if not s: return
            tid = tree.item(s[0])["values"][0]
            r = q1("SELECT * FROM tenants WHERE id=?", (tid,))
            def save(d):
                ex("UPDATE tenants SET opening_balance=? WHERE id=?", (pm(d["opening_balance"]), tid))
                audit(self.user["id"], "تعديل رصيد سابق", r["name"]); self.tenants()
            self.open_form(f"💰 {t('opening_balance')} - {r['name']}", [{"key": "opening_balance", "label": t('opening_balance'), "type": "entry", "default": str(r["opening_balance"] or 0)}], {"opening_balance": str(r["opening_balance"] or 0)}, save)

        def trow(r):
            rep = ""
            if (r[8] or "فرد") == "شركة":
                rep = " · ".join(x for x in (r[9] or "", r[10] or "") if x) or "—"
            def val(x): return "—" if x in (None, "") else x
            return (r[0], r[1], t_option(r[8] or "فرد"), rep, val(r[2]), val(r[3]), val(r[4]), val(r[5]),
                    f"{D(r[6] or 0):,.2f}", r[7])
        self.make_table(f"👥 {t('tenants')}", [("id", t('id'), 50), ("name", t('name'), 190), ("type", t('tenant_type'), 90), ("rep", t('representative'), 190), ("id_no", t('id_no'), 130), ("phone", t('phone'), 130), ("email", t('email'), 170), ("work", t('work'), 150), ("opening", t('opening_balance'), 120), ("contracts", t('contracts'), 80)], [trow(r) for r in rows], add, edit, delete, extra_tree=[(f"📄 {t('reports_pdf')}", statement, "#7C3AED"), (f"💰 {t('opening_balance')}", add_opening_balance, "#D97706")])

    def contract_form_fields(self, current_cycle=None):
        units = q("SELECT u.id, p.name || ' - ' || u.unit_no FROM units u LEFT JOIN properties p ON u.property_id=p.id")
        tenants = q("SELECT id, name, COALESCE(tenant_type, 'فرد') AS tenant_type FROM tenants")
        cycles = [("شهري", "شهري"), ("كل 3 شهور", "كل 3 شهور"), ("كل 4 أشهر", "كل 4 أشهر"), ("نصف سنوي", "نصف سنوي"), ("سنوي", "سنوي")]
        if current_cycle == "ربع سنوي":
            cycles.insert(1, ("ربع سنوي", "ربع سنوي"))
        def tenant_label(r):
            return f"{r['name']} · {t_option('شركة')} (#{r['id']})" if r["tenant_type"] == "شركة" else f"{r['name']} (#{r['id']})"
        return [
            {"key": "contract_no", "label": t('contract'), "type": "entry"}, {"key": "contract_type", "label": t('type'), "type": "combo", "options": [("إيراد", "إيراد"), ("مصروف", "مصروف")]},
            {"key": "unit_id", "label": t('unit'), "type": "combo", "options": [(f"{r[1]} (#{r[0]})", r[0]) for r in units]},
            {"key": "tenant_id", "label": t('tenants'), "type": "combo", "options": [("لا يوجد", None)] + [(tenant_label(r), r["id"]) for r in tenants]},
            {"key": "landlord_name", "label": t('landlord_name'), "type": "entry"}, {"key": "start_date", "label": t('start_date'), "type": "date", "default": today_s()},
            {"key": "end_date", "label": t('end_date'), "type": "date", "optional": True}, {"key": "rent", "label": t('amount'), "type": "entry", "default": "0"},
            {"key": "apply_vat", "label": t('apply_vat'), "type": "combo", "options": [("نعم", "نعم"), ("لا", "لا")]},
            {"key": "vat_inclusive", "label": t('vat_type'), "type": "combo", "options": [("غير شامل", "غير شامل"), ("شامل", "شامل")]},
            {"key": "vat_rate", "label": t('vat_rate'), "type": "entry", "default": pct_text(VAT_RATE_PCT)},
            {"key": "cycle", "label": t('cycle'), "type": "combo", "options": cycles},
            {"key": "due_timing", "label": t('due_timing'), "type": "combo", "default": "بداية الفترة", "options": [("بداية الفترة", "بداية الفترة"), ("نهاية الفترة", "نهاية الفترة")]},
            {"key": "deposit", "label": t('deposit'), "type": "entry", "default": "0"}, {"key": "status", "label": t('status'), "type": "combo", "options": [("نشط", "نشط"), ("مجدد", "مجدد"), ("منتهي", "منتهي"), ("إنهاء مبكر", "إنهاء مبكر"), ("ملغي", "ملغي")]},
            {"key": "notes", "label": t('notes'), "type": "text"}
        ]

    def contract_vat_preview(self, d):
        try: rent = D(pm(d.get("rent")))
        except ValueError: rent = D0
        apply_vat = d.get("apply_vat") or "لا"
        incl = d.get("vat_inclusive") or "غير شامل"
        try: rate = D(pm(d.get("vat_rate") if d.get("vat_rate") not in (None, "") else VAT_RATE_PCT))
        except ValueError: rate = D(VAT_RATE_PCT)
        net, vat, total = contract_amounts(rent, apply_vat, incl, rate)
        return [(t('amount_before_vat'), fmt_money(net), TH["text"]),
                (t('vat'), fmt_money(vat), "#F59E0B"),
                (t('total_after_vat'), fmt_money(total), "#10B981")]

    def renew_contract_dialog(self, cid, after=None):
        r = q1("SELECT * FROM contracts WHERE id=?", (cid,))
        if not r: return
        if r["status"] == "ملغي":
            messagebox.showwarning(t("error"), t("cannot_renew_cancelled")); return
        plan = renewal_plan(r)
        if not plan:
            messagebox.showwarning(t("error"), t("renew_need_end")); return
        fields = self.contract_form_fields(r["cycle"])
        initial = dict(r)
        initial.update(plan)
        initial.update({"status": "نشط", "vat_rate": pct_text(r["vat_rate"] if r["vat_rate"] is not None else 15)})
        def do_renew(d):
            save_contract_record(d, self.user["id"], renewed_from=r["uid"])
            if after: after()
        self.open_form(f"🔄 {t('renew_contract')} · {r['contract_no']}", fields, initial, do_renew, summary_fn=self.contract_vat_preview)

    def contracts(self):
        self.set_active_page("contracts")
        expire_contracts()
        if not q1("SELECT 1 FROM units LIMIT 1"):
            messagebox.showinfo(t("error"), t("need_unit")); return
        rows = q("SELECT c.id, c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—'), u.unit_no, c.start_date, c.end_date, c.rent, c.apply_vat, c.vat_inclusive, c.vat_rate, c.status, COALESCE(t.tenant_type, 'فرد'), t.representative FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id LEFT JOIN units u ON c.unit_id=u.id ORDER BY c.id DESC")
        def cut(val, n):
            s = str(val if val not in (None, "") else "—")
            return s if len(s) <= n else s[:n - 1] + "…"
        def crow(r):
            net, vat, total = contract_amounts(r[7], r[8], r[9], r[10])
            party = r[3]
            if (r[12] or "فرد") == "شركة" and r[13]: party = f"{party} · {r[13]}"
            period = " → ".join(x for x in (r[5] or "", r[6] or "") if x) or "—"
            return (r[0], r[1], f"{vat:,.2f}", f"{total:,.2f}", t_status(r[11]), cut(party, 30), cut(r[4], 22),
                    period, t_type(r[2]))

        def save_contract(d, cid=None, renewed_from=None):
            cid = save_contract_record(d, self.user["id"], cid, renewed_from)
            self.contracts()
            return cid

        def add():
            end_default = (add_months(date.today(), 12) - timedelta(days=1)).isoformat()
            self.open_form(t('add'), self.contract_form_fields(), {"status": "نشط", "cycle": "سنوي", "start_date": today_s(), "end_date": end_default, "apply_vat": "لا", "vat_inclusive": "غير شامل", "contract_type": "إيراد", "vat_rate": pct_text(VAT_RATE_PCT)}, lambda d: save_contract(d), summary_fn=self.contract_vat_preview)
        def edit(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM contracts WHERE id=?", (tree.item(s[0])["values"][0],))
            initial = dict(r); initial["vat_rate"] = pct_text(r["vat_rate"] if r["vat_rate"] is not None else 15)
            self.open_form(t('edit'), self.contract_form_fields(r["cycle"]), initial, lambda d: save_contract(d, r["id"]), summary_fn=self.contract_vat_preview)
        def renew(tree):
            s = tree.selection()
            if s: self.renew_contract_dialog(tree.item(s[0])["values"][0], after=self.contracts)
        def delete(tree):
            s = tree.selection()
            if not s: return
            cid = tree.item(s[0])["values"][0]; r = q1("SELECT * FROM contracts WHERE id=?", (cid,))
            if q1("SELECT 1 FROM payments WHERE contract_id=?", (cid,)):
                messagebox.showwarning(t("error"), t("contract_has_payments")); return
            if not messagebox.askyesno(t("confirm"), t("confirm_delete")): return
            con = get_db_connection(); con.row_factory = sqlite3.Row
            try:
                con.execute("DELETE FROM installments WHERE contract_id=?", (cid,))
                con.execute("DELETE FROM year_openings WHERE contract_id=?", (cid,))
                con.execute("DELETE FROM contracts WHERE id=?", (cid,))
                audit(self.user["id"], "حذف عقد", f"{r['contract_no']} | {fmt_money(D(r['rent']))}", con=con)
                refresh_unit_status(r["unit_id"], con=con)
                con.commit()
            except Exception:
                con.rollback(); log.exception("Deleting contract failed"); raise
            finally:
                con.close()
            self.contracts()
        self.make_table(f"📄 {t('contracts')}", [("id", t('id'), 50), ("no", t('contract'), 100), ("vat", t('vat'), 110), ("total", t('total_after_vat'), 160), ("status", t('status'), 90), ("party", t('party'), 210), ("unit", t('unit'), 155), ("period", t('period'), 180), ("type", t('type'), 85)], [crow(r) for r in rows], add, edit, delete, extra_tree=[(f"🔄 {t('renew_contract')}", renew, "#0891B2")])

    def payments(self):
        self.set_active_page("payments")
        contracts = q("""SELECT c.id, c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—') AS party
                         FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id ORDER BY c.id DESC""")
        if not contracts:
            messagebox.showinfo(t("error"), t("need_contract")); return
        def contract_label(c):
            base = f"{c['contract_no']} ({t_type(c['contract_type'])})"
            return f"{c['party']} · {base}" if c["party"] and c["party"] != "—" else base
        sort_opts = [
            (t('sort_entry_order'), "entry"),
            (t('sort_pay_desc'), "pay_desc"),
            (t('sort_pay_asc'), "pay_asc"),
        ]
        sort_key = getattr(self, "_pay_sort", "entry")
        if sort_key not in [v for _, v in sort_opts]: sort_key = "entry"
        order_by = {"entry": "p.id DESC", "pay_desc": "p.pay_date DESC, p.id DESC", "pay_asc": "p.pay_date ASC, p.id ASC"}[sort_key]
        rows = q(f"SELECT p.id, c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—'), p.amount, p.pay_date, p.due_date, p.method, p.receipt_no, COALESCE(p.voided,0), p.void_reason FROM payments p LEFT JOIN contracts c ON p.contract_id=c.id LEFT JOIN tenants t ON c.tenant_id=t.id ORDER BY {order_by}")
        fields = [
            {"key": "contract_id", "label": t('contract'), "type": "combo", "combo_width": 46, "options": [(contract_label(c), c["id"]) for c in contracts]},
            {"key": "amount", "label": t('amount'), "type": "entry", "default": "0"}, {"key": "pay_date", "label": t('date'), "type": "date", "default": today_s()},
            {"key": "due_date", "label": t('due_date'), "type": "date"}, {"key": "method", "label": t('method'), "type": "combo", "options": [("نقدي", "نقدي"), ("تحويل بنكي", "تحويل بنكي"), ("شيك", "شيك"), ("شبكة", "شبكة")]},
            {"key": "receipt_no", "label": t('receipt_no'), "type": "entry"}, {"key": "notes", "label": t('notes'), "type": "text"}
        ]

        def save_payment(d, pid=None):
            save_payment_record(d, self.user["id"], pid)
            self.payments()

        def add(): self.open_form(t('add'), fields, {"method": "نقدي", "pay_date": today_s()}, lambda d: save_payment(d))
        def edit(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM payments WHERE id=?", (tree.item(s[0])["values"][0],))
            if r["voided"]:
                messagebox.showwarning(t("error"), t("voided_no_edit")); return
            self.open_form(t('edit'), fields, dict(r), lambda d: save_payment(d, r["id"]))
        def void(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM payments WHERE id=?", (tree.item(s[0])["values"][0],))
            if r["voided"]: return
            reason = simpledialog.askstring(t("void"), t("void_reason"), parent=self.root)
            if not reason or not reason.strip(): return
            con = get_db_connection()
            try:
                con.execute("UPDATE payments SET voided=1, void_reason=?, voided_at=?, voided_by=? WHERE id=?", (reason.strip(), now(), self.user["id"], r["id"]))
                audit(self.user["id"], "إلغاء دفعة", f"{r['receipt_no']} | {fmt_money(D(r['amount']))} | {reason.strip()}", con=con)
                con.commit()
            except Exception:
                con.rollback(); log.exception("Voiding payment failed"); raise
            finally:
                con.close()
            self.payments()

        def sort_bar(tb):
            side = "right" if CURRENT_LANG == "ar" else "left"
            sf = tk.Frame(tb, bg=TH["bg"]); sf.pack(side=side, padx=(0, 8))
            tk.Label(sf, text=f"⇅ {t('sort_by')}:", bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(9), "bold")).pack(side=side, padx=(0, 4))
            cmb = ttk.Combobox(sf, values=[o[0] for o in sort_opts], state="readonly", width=24, font=("Segoe UI", get_font_size(9)))
            cmb.current(next(i for i, (_, v) in enumerate(sort_opts) if v == sort_key)); cmb.pack(side=side)
            def changed(event=None):
                self._pay_sort = sort_opts[cmb.current()][1]
                self.payments()
            cmb.bind("<<ComboboxSelected>>", changed)

        cols = [("id", t('id'), 50), ("contract", t('contract'), 110), ("type", t('type'), 80), ("party", t('party'), 150), ("amount", t('amount'), 105), ("pay_date", t('date'), 100), ("due_date", t('due_date'), 100), ("method", t('method'), 95), ("receipt", t('receipt_no'), 90), ("status", t('status'), 130)]
        data = [(r[0], r[1], t_type(r[2]), r[3], fmt_money(r[4]), r[5], r[6], t_option(r[7]), r[8], f"{t('voided_status')}: {r[10]}" if r[9] else t('active_status')) for r in rows]
        tree = self.make_table(f"💰 {t('payments')}", cols, data, add, edit, void, delete_label=t("void"), toolbar_extra=sort_bar)
        tree.tag_configure("voided", foreground="#64748B")
        for item in tree.get_children():
            if str(tree.item(item)["values"][9]).startswith(t('voided_status')):
                tree.item(item, tags=("voided",))

    def tickets(self):
        self.set_active_page("tickets")
        rows = q("SELECT t.id, t.ticket_no, u.unit_no, tn.name, t.issue_type, t.priority, t.status, t.assigned_to, t.act_cost FROM tickets t LEFT JOIN units u ON t.unit_id=u.id LEFT JOIN tenants tn ON t.tenant_id=tn.id ORDER BY t.id DESC")
        units = q("SELECT u.id, p.name || ' - ' || u.unit_no FROM units u LEFT JOIN properties p ON u.property_id=p.id")
        tenants = q("SELECT id, name FROM tenants")
        fields = [
            {"key": "ticket_no", "label": t('ticket_no'), "type": "entry"}, {"key": "unit_id", "label": t('unit'), "type": "combo", "options": [(f"{r[1]} (#{r[0]})", r[0]) for r in units]},
            {"key": "tenant_id", "label": t('tenants'), "type": "combo", "options": [("لا يوجد", 0)] + [(f"{r['name']} (#{r['id']})", r["id"]) for r in tenants]},
            {"key": "issue_type", "label": t('type'), "type": "combo", "options": [("كهرباء", "كهرباء"), ("سباكة", "سباكة"), ("تكييف", "تكييف"), ("نجارة", "نجارة"), ("أخرى", "أخرى")]},
            {"key": "description", "label": t('description'), "type": "text"}, {"key": "priority", "label": t('priority'), "type": "combo", "options": [("عاجل", "عاجل"), ("متوسط", "متوسط"), ("عادي", "عادي")]},
            {"key": "status", "label": t('status'), "type": "combo", "options": [("مفتوحة", "مفتوحة"), ("قيد التنفيذ", "قيد التنفيذ"), ("مغلقة", "مغلقة"), ("ملغية", "ملغية")]},
            {"key": "assigned_to", "label": t('assigned_to'), "type": "entry"}, {"key": "est_cost", "label": t('est_cost'), "type": "entry", "default": "0"}, {"key": "act_cost", "label": t('act_cost'), "type": "entry", "default": "0"}
        ]
        def save_ticket(d, tid=None):
            save_ticket_record(d, self.user["id"], tid)
            self.tickets()
        def add():
            if not units:
                messagebox.showinfo(t("error"), t("need_unit")); return
            self.open_form(t('add'), fields, {"priority": "متوسط", "status": "مفتوحة"}, lambda d: save_ticket(d))
        def edit(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM tickets WHERE id=?", (tree.item(s[0])["values"][0],))
            self.open_form(t('edit'), fields, dict(r), lambda d: save_ticket(d, r["id"]))
        def delete(tree):
            s = tree.selection()
            if not (s and messagebox.askyesno(t("confirm"), t("confirm_delete"))): return
            con = get_db_connection()
            try:
                con.execute("DELETE FROM tickets WHERE id=?", (tree.item(s[0])["values"][0],))
                audit(self.user["id"], "حذف تذكرة", "", con=con)
                con.commit()
            except Exception:
                con.rollback(); log.exception("Deleting ticket failed"); raise
            finally:
                con.close()
            self.tickets()
        self.make_table(f"🔧 {t('tickets')}", [("id", t('id'), 50), ("no", t('ticket_no'), 130), ("unit", t('unit'), 100), ("tenant", t('tenants'), 160), ("type", t('type'), 100), ("prio", t('priority'), 90), ("status", t('status'), 100), ("assigned", t('assigned_to'), 150), ("cost", t('act_cost'), 100)], [(r[0], r[1], r[2], r[3], t_option(r[4]), t_option(r[5]), t_status(r[6]), r[7], r[8]) for r in rows], add, edit, delete)

    def reports(self):
        self.set_active_page("reports")
        self.clear(); self.header(f"📈 {t('reports')}")
        page = self.scroll_page()
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"

        kinds = [("summary", t('rep_summary')), ("tenant", t('rep_tenant')),
                 ("property", t('rep_property')), ("contract", t('rep_contract'))]
        kind = getattr(self, "_rep_kind", "summary")
        if kind not in [k for k, _ in kinds]: kind = "summary"
        self._rep_kind = kind
        from_s = getattr(self, "_rep_from", "") or ""
        to_s = getattr(self, "_rep_to", "") or ""
        custom = bool(from_s or to_s)

        years = fiscal_years_list()
        year_opts = [(t('all_years'), None)] + [(str(y["year"]), y["year"]) for y in years]
        active_year = get_active_year()
        year_idx = next((i for i, (_, v) in enumerate(year_opts) if v == active_year), 0)
        year = year_opts[year_idx][1]
        scope_id, subject_opts = self._report_subject(kind)

        filt = tk.Frame(page, bg=TH["card"], padx=18, pady=14,
                        highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
        filt.pack(fill="x", padx=30, pady=(0, 8))
        fsmall = ("Segoe UI", get_font_size(10), "bold")

        report_tabs = tk.Frame(filt, bg=TH["card"])
        report_tabs.pack(fill="x", pady=(0, 8))

        def choose_report(value):
            self._rep_kind = value
            self.reports()

        for value, label in kinds:
            selected = value == kind
            tk.Button(report_tabs, text=label, command=lambda key=value: choose_report(key),
                      bg=TH["accent"] if selected else TH["btn2"],
                      fg="white" if selected else TH["text"], bd=0,
                      padx=12, pady=7, font=fsmall, cursor="hand2").pack(side=side, padx=3)
        frow1 = tk.Frame(filt, bg=TH["card"])
        if kind != "summary" and subject_opts:
            frow1.pack(fill="x", pady=3)
        cmb_subject = None
        if kind != "summary" and subject_opts:
            tk.Label(frow1, text=f"{t('subject')}:", bg=TH["card"], fg=TH["muted"], font=fsmall).pack(side=side, padx=(18, 6))
            cmb_subject = ttk.Combobox(frow1, values=[o[0] for o in subject_opts], state="readonly", width=34, font=("Segoe UI", get_font_size(10)))
            cmb_subject.current(next((i for i, (_, v) in enumerate(subject_opts) if v == scope_id), 0))
            cmb_subject.pack(side=side)

        frow2 = tk.Frame(filt, bg=TH["card"]); frow2.pack(fill="x", pady=3)
        tk.Label(frow2, text=f"{t('year')}:", bg=TH["card"], fg=TH["muted"], font=fsmall).pack(side=side, padx=(0, 6))
        cmb_year = ttk.Combobox(frow2, values=[o[0] for o in year_opts], state="disabled" if custom else "readonly",
                                width=14, font=("Segoe UI", get_font_size(10)))
        cmb_year.current(year_idx); cmb_year.pack(side=side)
        tk.Label(frow2, text=f"{t('from_date')}:", bg=TH["card"], fg=TH["muted"], font=fsmall).pack(side=side, padx=(18, 6))
        var_from = tk.StringVar(value=from_s)
        ent_from = tk.Entry(frow2, textvariable=var_from, width=12, bg=TH["input"], fg=TH["text"], bd=0,
                            insertbackground=TH["text"], font=("Segoe UI", get_font_size(10)),
                            justify="right" if CURRENT_LANG == "ar" else "left")
        ent_from.pack(side=side, ipady=4)
        tk.Label(frow2, text=f"{t('to_date')}:", bg=TH["card"], fg=TH["muted"], font=fsmall).pack(side=side, padx=(18, 6))
        var_to = tk.StringVar(value=to_s)
        ent_to = tk.Entry(frow2, textvariable=var_to, width=12, bg=TH["input"], fg=TH["text"], bd=0,
                          insertbackground=TH["text"], font=("Segoe UI", get_font_size(10)),
                          justify="right" if CURRENT_LANG == "ar" else "left")
        ent_to.pack(side=side, ipady=4)

        def apply_period(event=None):
            f_txt, t_txt = var_from.get().strip(), var_to.get().strip()
            f_d, t_d = parse_date(f_txt), parse_date(t_txt)
            if (f_txt and not f_d) or (t_txt and not t_d):
                messagebox.showwarning(t("error"), t("bad_period")); return
            if f_d and t_d and f_d > t_d:
                messagebox.showwarning(t("error"), t("period_reversed")); return
            self._rep_from = f_d.isoformat() if f_d else ""
            self._rep_to = t_d.isoformat() if t_d else ""
            self.reports()

        tk.Button(frow2, text=f"✅ {t('apply')}", command=apply_period, bg=TH["accent"], fg="white",
                  padx=14, pady=5, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=(18, 4))
        if custom:
            def clear_period():
                self._rep_from = ""; self._rep_to = ""
                self.reports()
            tk.Button(frow2, text=f"✕ {t('clear_period')}", command=clear_period, bg=TH["btn2"], fg=TH["text"],
                      padx=12, pady=5, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=4)

        def subject_changed(event=None):
            if cmb_subject is not None and cmb_subject.current() >= 0:
                setattr(self, self._rep_scope_attr(kind), subject_opts[cmb_subject.current()][1])
            self.reports()

        if cmb_subject is not None:
            cmb_subject.bind("<<ComboboxSelected>>", subject_changed)
        ent_from.bind("<Return>", apply_period); ent_to.bind("<Return>", apply_period)

        period_txt = report_period_text(None if custom else year, from_s, to_s)
        prow = tk.Frame(filt, bg=TH["card"]); prow.pack(anchor=anchor, pady=(4, 0))
        tk.Label(prow, text=f"📅 {period_txt}", bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(side=side)
        if not custom:
            tk.Label(prow, text=f"· {t('period_hint')}", bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9))).pack(side=side, padx=6)

        if kind != "summary":
            if scope_id is None or not subject_opts:
                nob = tk.Frame(page, bg=TH["card"], padx=20, pady=16,
                               highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
                nob.pack(fill="x", padx=30, pady=8)
                tk.Label(nob, text=t('no_data'), bg=TH["card"], fg=TH["muted"],
                         font=("Segoe UI", get_font_size(10))).pack(anchor=anchor)
            else:
                rep = scoped_report(kind, scope_id, year, from_s or None, to_s or None)
                subject_label = next((o[0] for o in subject_opts if o[1] == scope_id), "")
                self.scoped_report_block(rep, kind, subject_label, period_txt, parent=page)

        tot = financial_totals(None if custom else year, from_s or None, to_s or None)
        rev = tot["rev_net"]; exp = tot["exp_net"]

        box = tk.Frame(page, bg=TH["card"], padx=30, pady=25, highlightbackground=TH["border"], highlightthickness=1); box.pack(fill="x", padx=30, pady=10)
        
        row = tk.Frame(box, bg=TH["card"]); row.pack(fill="x", pady=4)
        tk.Label(row, text=f"💵 {t('revenue_exvat')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold")).pack(side=side, padx=15)
        tk.Label(row, text=fmt_money(rev), bg=TH["card"], fg="#34D399", font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)
        
        row = tk.Frame(box, bg=TH["card"]); row.pack(fill="x", pady=4)
        tk.Label(row, text=f"💸 {t('expense_exvat')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold")).pack(side=side, padx=15)
        tk.Label(row, text=fmt_money(exp), bg=TH["card"], fg="#F87171", font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)
        
        row = tk.Frame(box, bg=TH["card"]); row.pack(fill="x", pady=4)
        tk.Label(row, text=f"📈 {t('net_income_exvat')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(12), "bold")).pack(side=side, padx=15)
        tk.Label(row, text=fmt_money(rev - exp), bg=TH["card"], fg=TH["accent_soft"], font=("Segoe UI", get_font_size(12), "bold")).pack(side=side)

        row = tk.Frame(box, bg=TH["card"]); row.pack(fill="x", pady=4)
        tk.Label(row, text=f"🧾 {t('vat_payable')}:", bg=TH["card"], fg=TH["text2"], font=("Segoe UI", get_font_size(11), "bold")).pack(side=side, padx=15)
        tk.Label(row, text=fmt_money(tot["vat_payable"]), bg=TH["card"], fg="#38BDF8", font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)

        vrow = tk.Frame(box, bg=TH["card"]); vrow.pack(fill="x", pady=(8, 0))
        tk.Button(vrow, text=f"🧾 {t('vat_report')}", command=self.vat_report_window, bg=TH["cyan"], fg="white", padx=16, pady=7, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)

        tk.Label(page, text=f"📄 {t('reports_pdf')}", bg=TH["bg"], font=("Segoe UI", get_font_size(14), "bold"), fg=TH["text"]).pack(anchor=anchor, padx=30, pady=(20, 5))
        pf = tk.Frame(page, bg=TH["card"], padx=18, pady=18, highlightbackground=TH["border"], highlightthickness=1); pf.pack(fill="x", padx=30, pady=5)

        r1 = tk.Frame(pf, bg=TH["card"]); r1.pack(fill="x", pady=5)
        tk.Button(r1, text=f"📄 {t('report_scoped_pdf')}", command=lambda: self.export_scoped_report_pdf(kind, scope_id, year, from_s or None, to_s or None), bg="#059669", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r1, text=f"📊 {t('export_units')}", command=self.export_units_pdf, bg="#DC2626", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r1, text=f"👤 {t('export_tenant')}", command=self.export_tenant_picker, bg="#7C3AED", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r1, text=f"📈 {t('export_financial')}", command=self.export_financial_summary_pdf, bg="#B91C1C", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r1, text=f"🧾 {t('export_vat')}", command=lambda: self.export_vat_pdf(get_active_year()), bg="#0891B2", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)

        r2 = tk.Frame(pf, bg=TH["card"]); r2.pack(fill="x", pady=5)
        tk.Button(r2, text=f"📊 {t('export_contracts')}", command=lambda: self.export_table_pdf("contracts", t('contracts'), "SELECT c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—'), u.unit_no, c.start_date, c.end_date, c.rent, c.apply_vat, c.status FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id LEFT JOIN units u ON c.unit_id=u.id", [t('contract'), t('type'), t('party'), t('unit'), t('start_date'), t('end_date'), t('amount'), t('apply_vat'), t('status')], [2.5, 2, 3.5, 1.5, 2.2, 2.2, 2.8, 2.5, 2], money_cols=(6,), translators={1: t_type, 7: t_option, 8: t_status}), bg=TH["cyan"], fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r2, text=f"💰 {t('export_payments')}", command=lambda: self.export_table_pdf("payments", t('payments'), "SELECT c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—'), p.amount, p.pay_date, p.due_date, p.method, p.receipt_no FROM payments p LEFT JOIN contracts c ON p.contract_id=c.id LEFT JOIN tenants t ON c.tenant_id=t.id WHERE COALESCE(p.voided,0)=0", [t('contract'), t('type'), t('party'), t('amount'), t('date'), t('due_date'), t('method'), t('receipt_no')], [2.5, 2, 3.5, 2.8, 2.5, 2.5, 2.2, 2.2], money_cols=(3,), translators={1: t_type, 6: t_option}), bg="#C2410C", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)
        tk.Button(r2, text=f"👥 {t('export_tenants')}", command=lambda: self.export_table_pdf("tenants", t('tenants'), "SELECT id, name, id_no, phone, email, work, opening_balance FROM tenants", [t('id'), t('name'), t('id_no'), t('phone'), t('email'), t('work'), t('opening_balance')], [1.5, 4, 3, 3, 4, 4, 3], money_cols=(6,)), bg="#059669", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=6)

        tk.Label(page, text=f"📦 {t('data_tools')}", bg=TH["bg"], font=("Segoe UI", get_font_size(14), "bold"), fg=TH["text"]).pack(anchor=anchor, padx=30, pady=(16, 5))
        drow = tk.Frame(page, bg=TH["card"], padx=18, pady=12, highlightbackground=TH["border"], highlightthickness=1)
        drow.pack(fill="x", padx=30, pady=(0, 8))
        tk.Button(drow, text=f"📊 {t('export_excel_all')}", command=self.export_workbook_xlsx, bg="#059669", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)
        if self.user["role"] == "admin":
            tk.Button(drow, text=f"📥 {t('import_data')}", command=self.import_data_window, bg="#7C3AED", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)

        def on_year_change(event=None):
            set_active_year(year_opts[cmb_year.current()][1] if cmb_year.current() >= 0 else None)
            self.reports()
        cmb_year.bind("<<ComboboxSelected>>", on_year_change)

    def _rep_scope_attr(self, kind):
        return {"tenant": "_rep_scope_tenant", "property": "_rep_scope_property",
                "contract": "_rep_scope_contract"}.get(kind, "_rep_scope")

    def _report_subject(self, kind):
        if kind == "tenant":
            opts = [(r["name"] or f"#{r['id']}", r["id"]) for r in q("SELECT id, name FROM tenants ORDER BY name")]
        elif kind == "property":
            opts = [(r["name"] or f"#{r['id']}", r["id"]) for r in q("SELECT id, name FROM properties ORDER BY name")]
        elif kind == "contract":
            opts = [(f"{r['contract_no']} · {r['party']}" if r["party"] else r["contract_no"], r["id"])
                    for r in q("""SELECT c.id, c.contract_no, COALESCE(t.name, c.landlord_name, '') AS party
                                  FROM contracts c LEFT JOIN tenants t ON c.tenant_id = t.id
                                  ORDER BY c.contract_no""")]
        else:
            return None, []
        ids = [v for _, v in opts]
        current = getattr(self, self._rep_scope_attr(kind), None)
        if current not in ids:
            current = ids[0] if ids else None
            setattr(self, self._rep_scope_attr(kind), current)
        return current, opts

    def scoped_report_block(self, rep, kind, subject, period_txt, parent=None):
        parent = parent or self.content
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        kind_label = {"tenant": t('rep_tenant'), "property": t('rep_property'),
                      "contract": t('rep_contract')}.get(kind, t('rep_summary'))
        hrow = tk.Frame(parent, bg=TH["bg"]); hrow.pack(fill="x", padx=30, pady=(14, 4))
        hfont = ("Segoe UI", get_font_size(13), "bold")
        first = True
        for part in (f"📄 {kind_label}", subject, period_txt):
            if not part: continue
            if not first:
                tk.Label(hrow, text="·", bg=TH["bg"], fg=TH["muted"], font=hfont).pack(side=side, padx=6)
            tk.Label(hrow, text=part, bg=TH["bg"], fg=TH["text"], font=hfont).pack(side=side)
            first = False

        kf = tk.Frame(parent, bg=TH["bg"]); kf.pack(fill="x", padx=26, pady=2)
        kpis = [(t('contracts_total'), fmt_money(rep["total"]), TH["accent_soft"])]
        if rep.get("standing"):
            kpis.append((t('carried_opening'), fmt_money(rep["standing"]), "#FBBF24"))
        kpis += [(t('paid'), fmt_money(rep["paid"]), "#34D399"),
                 (t('remaining'), fmt_money(rep["remaining"]), "#F59E0B"),
                 (t('overdue'), fmt_money(rep["overdue"]), "#F87171"),
                 (t('credit'), fmt_money(rep["credit"]), "#A78BFA"),
                 (t('contracts'), str(len(rep["lines"])), TH["text"])]
        for i, (label, value, color) in enumerate(kpis):
            kf.grid_columnconfigure(i, weight=1)
            card = tk.Frame(kf, bg=TH["card"], padx=10, pady=9,
                            highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            card.grid(row=0, column=i, sticky="ew", padx=4)
            tk.Label(card, text=label, bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9), "bold")).pack(anchor=anchor)
            tk.Label(card, text=value, bg=TH["card"], fg=color,
                     font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor)

        if rep.get("has_period"):
            carried_lines = [line for line in rep["lines"] if line["opening"]]
            tk.Label(parent, text=f"📥 {t('carried_balances')} ({len(carried_lines)}) · {fmt_money(rep['carried'])}",
                     bg=TH["bg"], fg=TH["text"], font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor, padx=30, pady=(12, 2))
            ccard = tk.Frame(parent, bg=TH["card"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            ccard.pack(fill="x", padx=30, pady=4)
            if not carried_lines:
                tk.Label(ccard, text="—", bg=TH["card"], fg=TH["muted"],
                         font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=12, pady=8)
            far = "left" if CURRENT_LANG == "ar" else "right"
            for idx, line in enumerate(carried_lines):
                row = tk.Frame(ccard, bg=TH["card"], padx=12, pady=7); row.pack(fill="x")
                amt = line["opening"]
                tk.Label(row, text=fmt_money(amt), bg=TH["card"], fg="#FBBF24" if amt > 0 else "#A78BFA",
                         font=("Segoe UI", get_font_size(10), "bold")).pack(side=far, padx=8)
                tk.Label(row, text=f"# {line['contract_no']} · {line['prop_name'] or '—'}",
                         bg=TH["card"], fg=TH["muted"], font=("Segoe UI", get_font_size(9))).pack(side=far, padx=8)
                tk.Label(row, text=line["party"] or "—", bg=TH["card"], fg=TH["text"],
                         font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=8)
                if idx < len(carried_lines) - 1:
                    tk.Frame(ccard, bg=TH.get("border", "#1E293B"), height=1).pack(fill="x")

        tk.Label(parent, text=f"📄 {t('contracts')} ({len(rep['lines'])})", bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor, padx=30, pady=(12, 2))
        if rep["lines"]:
            cols = [("net", t('amount_excl_vat'), 150), ("vat", t('vat'), 105),
                    ("total", t('total_after_vat'), 150), ("carried", t('carried_opening'), 110),
                    ("paid", t('paid'), 125), ("remaining", t('remaining'), 125),
                    ("inst", t('remaining_installments'), 130),
                    ("overdue", t('overdue'), 115), ("no", t('contract'), 95),
                    ("party", t('party'), 190), ("prop", t('property'), 120),
                    ("unit", t('unit'), 70), ("type", t('type'), 75)]
            frame = tk.Frame(parent, bg=TH["card"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            frame.pack(fill="x", padx=30, pady=4)
            tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings",
                                height=min(12, max(3, len(rep["lines"]))))
            for key, label, width in cols:
                tree.heading(key, text=label); tree.column(key, width=width, anchor="center")
            tree.tag_configure('oddrow', background=TH["card"]); tree.tag_configure('evenrow', background=TH["bg"])
            for idx, line in enumerate(rep["lines"]):
                tree.insert("", "end", values=(
                    fmt_money(line["net"]), fmt_money(line["vat"]), fmt_money(line["total"]),
                    fmt_money(line["carried"]), fmt_money(line["paid"]), fmt_money(line["remaining"]),
                    str(line["open_installments"]), fmt_money(line["overdue"]),
                    line["contract_no"], line["party"] or "—",
                    line["prop_name"] or "—", line["unit_no"] or "—", t_type(line["contract_type"])),
                    tags=('oddrow' if idx % 2 == 0 else 'evenrow',))
            self.table_shell(frame, tree)
            self.enable_tree_sorting(tree)
            self.autofit_tree(tree)
        else:
            tk.Label(parent, text=t('empty_contracts'), bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=30)

        tk.Label(parent, text=f"💰 {t('payments')} ({len(rep['pays'])})", bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor, padx=30, pady=(12, 2))
        if rep["pays"]:
            pcols = [("date", t('date'), 110), ("no", t('contract'), 110), ("party", t('party'), 220),
                     ("amount", t('amount'), 140), ("method", t('method'), 110), ("receipt", t('receipt_no'), 110)]
            pframe = tk.Frame(parent, bg=TH["card"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            pframe.pack(fill="x", padx=30, pady=4)
            ptree = ttk.Treeview(pframe, columns=[c[0] for c in pcols], show="headings",
                                 height=min(12, max(3, len(rep["pays"]))))
            for key, label, width in pcols:
                ptree.heading(key, text=label); ptree.column(key, width=width, anchor="center")
            ptree.tag_configure('oddrow', background=TH["card"]); ptree.tag_configure('evenrow', background=TH["bg"])
            for idx, p in enumerate(rep["pays"]):
                ptree.insert("", "end", values=(p["pay_date"] or "—", p["contract_no"] or "—",
                                                p["party"] or "—", fmt_money(D(p["amount"])),
                                                t_option(p["method"]) or "—", p["receipt_no"] or "—"),
                             tags=('oddrow' if idx % 2 == 0 else 'evenrow',))
            self.table_shell(pframe, ptree)
            self.enable_tree_sorting(ptree)
            self.autofit_tree(ptree)
        else:
            tk.Label(parent, text=t('no_payments'), bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=30)

    def export_scoped_report_pdf(self, kind, scope_id, year, start_s=None, end_s=None):
        imports = self._pdf_imports()
        if not imports: return
        (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont) = imports
        font_name = self._register_pdf_font(pdfmetrics, TTFont)
        ar = shape_ar

        kind_label = {"tenant": t('rep_tenant'), "property": t('rep_property'),
                      "contract": t('rep_contract')}.get(kind, t('rep_summary'))
        subject = ""
        if kind == "tenant":
            r = q1("SELECT name FROM tenants WHERE id=?", (scope_id,))
            subject = r["name"] if r else ""
        elif kind == "property":
            r = q1("SELECT name FROM properties WHERE id=?", (scope_id,))
            subject = r["name"] if r else ""
        elif kind == "contract":
            if not q1("SELECT 1 FROM contracts WHERE id=?", (scope_id,)):
                messagebox.showwarning(t("error"), t("no_data")); return
            subject = q1("SELECT contract_no FROM contracts WHERE id=?", (scope_id,))["contract_no"]
        rep = scoped_report(kind, scope_id, year, start_s, end_s)
        if not rep["lines"]:
            messagebox.showinfo(t("error"), t('no_data')); return

        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"report_{today_s()}.pdf", filetypes=[("PDF", "*.pdf")])
        if not path: return

        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=0.8*cm, leftMargin=0.8*cm, topMargin=1*cm, bottomMargin=2*cm)
        story = []
        S = getSampleStyleSheet()
        title_style = ParagraphStyle('T', parent=S['Title'], fontName=font_name, fontSize=18, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#1e40af'))
        section = ParagraphStyle('Sec', parent=S['Heading2'], fontName=font_name, fontSize=13, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#0d9488'), spaceBefore=14, spaceAfter=6)
        sub = ParagraphStyle('S', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1, textColor=colors.grey)
        cell = ParagraphStyle('C', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=2 if CURRENT_LANG=='ar' else 0)
        cellc = ParagraphStyle('CC', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1)
        head = ParagraphStyle('H', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.white)

        title = " · ".join(x for x in (kind_label, subject, report_period_text(None if (start_s or end_s) else year, start_s, end_s)) if x)
        story.append(Paragraph(ar(title), title_style))
        story.append(Paragraph(ar(f"{t('report_datetime')}: {now()}"), sub))
        story.append(Spacer(1, 0.4*cm))

        kpi_heads = [t('contracts_total')]
        kpi_vals = [fmt_money_pdf(rep["total"])]
        if rep.get("standing"):
            kpi_heads.append(t('carried_opening')); kpi_vals.append(fmt_money_pdf(rep["standing"]))
        kpi_heads += [t('paid'), t('remaining'), t('overdue'), t('credit'), t('contracts')]
        kpi_vals += [fmt_money_pdf(rep["paid"]), fmt_money_pdf(rep["remaining"]),
                     fmt_money_pdf(rep["overdue"]), fmt_money_pdf(rep["credit"]), str(len(rep["lines"]))]
        kpi_data = [[Paragraph(ar(h), head) for h in kpi_heads],
                    [Paragraph(ar(v), cellc) for v in kpi_vals]]
        ktbl = Table(kpi_data, colWidths=[(4.2 if len(kpi_heads) == 7 else 4.4)*cm] +
                     [(3.1 if len(kpi_heads) == 7 else 3.6)*cm] * (len(kpi_heads) - 2) +
                     [2.6*cm])
        ktbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0d9488')),
                                  ('BACKGROUND', (0,1), (-1,1), colors.HexColor('#ccfbf1')),
                                  ('GRID', (0,0), (-1,-1), 0.5, colors.grey), ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                  ('TOPPADDING', (0,0), (-1,-1), 8), ('BOTTOMPADDING', (0,0), (-1,-1), 8)]))
        story.append(ktbl)

        if rep.get("has_period"):
            carried_lines = [line for line in rep["lines"] if line["opening"]]
            story.append(Paragraph(ar(f"📥 {t('carried_balances')} ({len(carried_lines)}) · {fmt_money(rep['carried'])}"), section))
            if carried_lines:
                ydata = [[Paragraph(ar(h), head) for h in [t("contract"), t("party"), t("property"), t('carried_opening')]]]
                for line in carried_lines:
                    ydata.append([Paragraph(ar(line["contract_no"] or "—"), cellc), Paragraph(ar(line["party"] or "—"), cell),
                                  Paragraph(ar(line["prop_name"] or "—"), cell), Paragraph(ar(fmt_money_pdf(line["opening"])), cellc)])
                ytbl = Table(ydata, colWidths=[4.2*cm, 9.4*cm, 7*cm, 4.6*cm], repeatRows=1)
                ytbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#b45309')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey),
                                          ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                          ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#fffbeb')])]))
                story.append(ytbl)
            else:
                story.append(Paragraph(ar("—"), sub))

        story.append(Paragraph(ar(f"📄 {t('contracts')} ({len(rep['lines'])})"), section))
        cdata = [[Paragraph(ar(h), head) for h in [t("contract"), t("type"), t("party"), t("property"), t("unit"),
                                                   t("amount_excl_vat"), t("vat"), t("total_after_vat"),
                                                   t('carried_opening'), t("paid"), t("remaining"),
                                                   t("remaining_installments"), t("overdue")]]]
        for line in rep["lines"]:
            cdata.append([Paragraph(ar(line["contract_no"] or "—"), cellc), Paragraph(ar(t_type(line["contract_type"])), cellc),
                          Paragraph(ar(line["party"] or "—"), cell), Paragraph(ar(line["prop_name"] or "—"), cell),
                          Paragraph(ar(line["unit_no"] or "—"), cellc), Paragraph(ar(fmt_money_pdf(line["net"])), cellc),
                          Paragraph(ar(fmt_money_pdf(line["vat"])), cellc), Paragraph(ar(fmt_money_pdf(line["total"])), cellc),
                          Paragraph(ar(fmt_money_pdf(line["carried"])), cellc),
                          Paragraph(ar(fmt_money_pdf(line["paid"])), cellc), Paragraph(ar(fmt_money_pdf(line["remaining"])), cellc),
                          Paragraph(ar(str(line["open_installments"])), cellc), Paragraph(ar(fmt_money_pdf(line["overdue"])), cellc)])
        ctbl = Table(cdata, colWidths=[2.0*cm, 1.2*cm, 2.2*cm, 1.9*cm, 1.4*cm, 2.6*cm, 2.2*cm, 2.5*cm, 2.6*cm, 2.3*cm, 2.7*cm, 1.8*cm, 2.6*cm], repeatRows=1)
        ctbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey),
                                  ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                  ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')])]))
        story.append(ctbl)

        story.append(Paragraph(ar(f"💰 {t('payments')} ({len(rep['pays'])})"), section))
        if rep["pays"]:
            pdata = [[Paragraph(ar(h), head) for h in [t("date"), t("contract"), t("party"), t("amount"), t("method"), t("receipt_no")]]]
            for p in rep["pays"]:
                pdata.append([Paragraph(ar(p["pay_date"] or "—"), cellc), Paragraph(ar(p["contract_no"] or "—"), cellc),
                              Paragraph(ar(p["party"] or "—"), cell), Paragraph(ar(fmt_money_pdf(D(p["amount"]))), cellc),
                              Paragraph(ar(t_option(p["method"]) or "—"), cellc), Paragraph(ar(p["receipt_no"] or "—"), cellc)])
            ptbl = Table(pdata, colWidths=[2.6*cm, 2.8*cm, 6*cm, 3.2*cm, 2.8*cm, 2.8*cm], repeatRows=1)
            ptbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#16a34a')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey),
                                      ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                      ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f0fdf4')])]))
            story.append(ptbl)
        else:
            story.append(Paragraph(ar(t("no_payments")), sub))

        story.extend(pdf_signature_block(font_name))
        try:
            doc.build(story, onFirstPage=self.add_pdf_footer, onLaterPages=self.add_pdf_footer); open_file(path)
        except Exception as e:
            messagebox.showerror(t("error"), str(e))

    def export_workbook_xlsx(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx",
                                            initialfile=f"rento_data_{today_s()}.xlsx",
                                            filetypes=[("Excel", "*.xlsx")])
        if not path: return
        try:
            write_xlsx(path, build_export_workbook())
        except Exception as e:
            log.exception("Excel export failed")
            messagebox.showerror(t("error"), str(e)); return
        audit(self.user["id"], "تصدير Excel", os.path.basename(path))
        messagebox.showinfo(t("success"), t("file_saved") % path)

    def import_data_window(self):
        win = tk.Toplevel(self.root); win.title(f"📥 {t('import_data')}")
        win.configure(bg=TH["bg"]); win.transient(self.root); win.grab_set()
        center_window(win, 1000, 680); win.minsize(720, 520)
        side = "right" if CURRENT_LANG == "ar" else "left"
        other = "left" if side == "right" else "right"
        anchor = "e" if CURRENT_LANG == "ar" else "w"

        tk.Label(win, text=f"📥 {t('import_title')}", bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(15), "bold")).pack(anchor=anchor, padx=16, pady=(12, 2))
        tk.Label(win, text=t("import_hint"), bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9)), wraplength=940,
                 justify="right" if CURRENT_LANG == "ar" else "left").pack(anchor=anchor, padx=16)
        tk.Label(win, text=t("import_order_hint"), bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=16, pady=(0, 8))

        top = tk.Frame(win, bg=TH["bg"]); top.pack(fill="x", padx=16, pady=4)
        tk.Label(top, text=f"{t('data_type')}:", bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=(0, 6))
        table_opts = [(t(name), name) for name in IMPORT_TABLES]
        cmb = ttk.Combobox(top, values=[o[0] for o in table_opts], state="readonly", width=26,
                           font=("Segoe UI", get_font_size(10)))
        cmb.current(0); cmb.pack(side=side)

        file_row = tk.Frame(win, bg=TH["bg"]); file_row.pack(fill="x", padx=16, pady=4)
        tk.Label(file_row, text=f"{t('file')}:", bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=(0, 6))
        file_var = tk.StringVar()
        file_entry = tk.Entry(file_row, textvariable=file_var, font=("Segoe UI", get_font_size(10)),
                              bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0,
                              justify="right" if CURRENT_LANG == "ar" else "left")
        file_entry.pack(side=side, fill="x", expand=True, padx=(0, 6), ipady=5)
        btn_browse = tk.Button(file_row, text=f"📂 {t('browse')}", bg=TH["btn2"], fg=TH["text"],
                               padx=14, pady=5, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2")
        btn_browse.pack(side=other, padx=4)

        status_lbl = tk.Label(win, text="", bg=TH["bg"], fg=TH["muted"],
                              font=("Segoe UI", get_font_size(9), "bold"), anchor=anchor,
                              justify="right" if CURRENT_LANG == "ar" else "left")
        status_lbl.pack(fill="x", padx=16, pady=(2, 4))

        foot = tk.Frame(win, bg=TH["bg"]); foot.pack(side="bottom", fill="x", padx=16, pady=10)
        btn_import = tk.Button(foot, text=f"✅ {t('import_start')}", bg=TH["accent"], fg="white",
                               padx=18, pady=8, bd=0, font=("Segoe UI", get_font_size(10), "bold"),
                               cursor="hand2", state="disabled")
        btn_import.pack(side=side, padx=4)
        tk.Button(foot, text=t("cancel"), command=win.destroy, bg=TH["btn2"], fg=TH["text"],
                  padx=18, pady=8, bd=0, font=("Segoe UI", get_font_size(10), "bold"),
                  cursor="hand2").pack(side=side, padx=4)
        btn_template = tk.Button(foot, text=f"📄 {t('download_template')}", bg="#0891B2", fg="white",
                                 padx=18, pady=8, bd=0, font=("Segoe UI", get_font_size(10), "bold"),
                                 cursor="hand2")
        btn_template.pack(side=other, padx=4)

        frame = tk.Frame(win, bg=TH["card"], highlightbackground=TH["border"], highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=16, pady=6)
        tree = ttk.Treeview(frame, show="headings", height=10)
        self.table_shell(frame, tree)

        state = {"headers": [], "rows": [], "path": ""}

        def current_table():
            idx = cmb.current()
            return table_opts[idx][1] if idx >= 0 else IMPORT_TABLES[0]

        def set_status(text, color=None):
            status_lbl.config(text=text, fg=color or TH["muted"])

        def clear_preview(keep_path=False):
            state["headers"], state["rows"] = [], []
            if not keep_path: state["path"] = ""
            for item in tree.get_children(): tree.delete(item)
            tree["columns"] = ()
            btn_import.config(state="disabled")
            set_status("")

        def load_path(path):
            path = (path or "").strip().strip('"')
            if not path:
                messagebox.showwarning(t("error"), t("choose_file"), parent=win); return
            try:
                data = read_table_file(path)
            except Exception as e:
                clear_preview()
                messagebox.showerror(t("error"), t("import_bad_file") % e, parent=win); return
            data = [row for row in data if any(str(cell or "").strip() for cell in row)]
            if len(data) < 2:
                clear_preview(True); state["path"] = path
                messagebox.showwarning(t("error"), t("import_nothing"), parent=win); return
            headers = [str(cell or "").strip() for cell in data[0]]
            while headers and not headers[-1]: headers.pop()
            if not headers:
                clear_preview(True); state["path"] = path
                messagebox.showwarning(t("error"), t("import_nothing"), parent=win); return
            state.update(headers=headers, rows=[list(row[:len(headers)]) for row in data[1:]], path=path)
            for item in tree.get_children(): tree.delete(item)
            keys = [f"c{i}" for i in range(len(headers))]
            tree["columns"] = keys
            for i, key in enumerate(keys):
                tree.heading(key, text=headers[i]); tree.column(key, width=120, anchor="center")
            for row in state["rows"][:8]:
                tree.insert("", "end", values=[("" if i >= len(row) else row[i]) for i in range(len(headers))])
            self.autofit_tree(tree)
            mapping, missing, _unknown = import_header_map(current_table(), headers)
            if missing:
                set_status(t("import_missing") % ", ".join(
                    import_field_label(current_table(), key) for key in missing), "#DC2626")
                btn_import.config(state="disabled")
            else:
                shown = " · ".join(head for head in headers if head)
                set_status(f"{t('import_headers') % shown} · {t('count')}: {len(state['rows'])}", "#059669")
                btn_import.config(state="normal")

        def browse():
            path = filedialog.askopenfilename(
                parent=win, title=t("import_title"),
                filetypes=[(t("file"), "*.csv *.xlsx *.xlsm *.txt"), ("CSV", "*.csv"),
                           ("Excel", "*.xlsx *.xlsm"), ("All files", "*.*")])
            if path:
                file_var.set(path)
                load_path(path)

        def table_changed(event=None):
            clear_preview(True)
            if state["path"]: load_path(state["path"])

        def save_template():
            table = current_table()
            path = filedialog.asksaveasfilename(
                parent=win, defaultextension=".xlsx",
                initialfile=f"import_template_{table}_{today_s()}.xlsx",
                filetypes=[("Excel", "*.xlsx")])
            if not path: return
            try:
                write_xlsx(path, [(t(table), import_template_headers(table), [])])
                messagebox.showinfo(t("success"), t("file_saved") % path, parent=win)
            except Exception as e:
                messagebox.showerror(t("error"), str(e), parent=win)

        def do_import():
            table = current_table()
            if not state["headers"] or not state["rows"]:
                messagebox.showwarning(t("error"), t("choose_file"), parent=win); return
            _mapping, missing, _unknown = import_header_map(table, state["headers"])
            if missing:
                messagebox.showerror(t("error"), t("import_missing") % ", ".join(
                    import_field_label(table, key) for key in missing), parent=win); return
            if not messagebox.askyesno(t("confirm"), f"{t('import_data')} · {t(table)}\n"
                                                     f"{t('count')}: {len(state['rows'])}", parent=win):
                return
            btn_import.config(state="disabled")
            win.config(cursor="watch"); win.update_idletasks()
            try:
                result = import_dataset(table, state["headers"], state["rows"], self.user["id"])
            except Exception as e:
                win.config(cursor=""); btn_import.config(state="normal")
                messagebox.showerror(t("error"), str(e), parent=win); return
            win.config(cursor="")
            msg = t("import_result") % (result["imported"], result["skipped"], result["failed"])
            if result["errors"]:
                msg += "\n\n" + t("import_errors") + "\n" + "\n".join(result["errors"][:5])
                if len(result["errors"]) > 5:
                    msg += "\n" + t("import_errors_more") % (len(result["errors"]) - 5)
            messagebox.showinfo(t("import_done"), msg, parent=win)
            win.destroy()
            self.reports()

        btn_browse.config(command=browse)
        btn_template.config(command=save_template)
        btn_import.config(command=do_import)
        cmb.bind("<<ComboboxSelected>>", table_changed)
        file_entry.bind("<Return>", lambda e: load_path(file_var.get()))

    def vat_report_window(self):
        win = tk.Toplevel(self.root); win.title(f"🧾 {t('vat_report')}"); win.transient(self.root); win.grab_set(); center_window(win, 980, 640)
        win.configure(bg=TH["bg"])
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"

        top = tk.Frame(win, bg=TH["bg"]); top.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(top, text=f"{t('year')}:", bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=(0, 6))
        years = fiscal_years_list()
        year_opts = [(t('all_years'), None)] + [(str(y["year"]), y["year"]) for y in years]
        active = get_active_year()
        idx = next((i for i, (_, v) in enumerate(year_opts) if v == active), 0)
        cmb = ttk.Combobox(top, values=[o[0] for o in year_opts], state="readonly", width=14, font=("Segoe UI", get_font_size(10)))
        cmb.current(idx); cmb.pack(side=side)

        cards = tk.Frame(win, bg=TH["bg"]); cards.pack(fill="x", padx=16, pady=8)
        labels = {}
        for key, title, color in (("out", t('output_vat'), "#059669"), ("in", t('input_vat'), "#DC2626"), ("net", t('vat_net_due'), TH["cyan"])):
            card = tk.Frame(cards, bg=TH["card"], padx=14, pady=10, highlightbackground=TH["border"], highlightthickness=1)
            card.pack(side=side, expand=True, fill="x", padx=4)
            tk.Label(card, text=title, bg=TH["card"], fg=TH["muted"], font=("Segoe UI", get_font_size(10), "bold")).pack(anchor=anchor)
            labels[key] = tk.Label(card, text=fmt_money(D0), bg=TH["card"], fg=color, font=("Segoe UI", get_font_size(13), "bold"))
            labels[key].pack(anchor=anchor)

        frame = tk.Frame(win, bg=TH["card"], highlightbackground=TH["border"], highlightthickness=1); frame.pack(fill="both", expand=True, padx=16, pady=6)
        cols = ("contract_no", "type", "party", "rate", "net", "vat", "gross")
        col_labels = {"contract_no": t('contract'), "type": t('type'), "party": t('party'), "rate": t('vat_rate'),
                      "net": t('net_amount'), "vat": t('vat'), "gross": t('total')}
        widths = {"contract_no": 110, "type": 80, "party": 220, "rate": 80, "net": 120, "vat": 110, "gross": 130}
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=col_labels[c]); tree.column(c, width=widths[c], anchor="center")
        self.enable_tree_sorting(tree)
        self.table_shell(frame, tree)

        foot = tk.Frame(win, bg=TH["bg"]); foot.pack(fill="x", padx=16, pady=(4, 12))
        def do_pdf():
            self.export_vat_pdf(year_opts[cmb.current()][1] if cmb.current() >= 0 else None)
        tk.Button(foot, text=f"📄 {t('export_vat')}", command=do_pdf, bg="#0891B2", fg="white", padx=16, pady=8, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=4)
        tk.Button(foot, text=t('cancel'), command=win.destroy, bg=TH["btn2"], fg=TH["text"], padx=16, pady=8, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=4)

        def reload(event=None):
            year = year_opts[cmb.current()][1] if cmb.current() >= 0 else None
            rows, tot = vat_report_data(year)
            labels["out"].config(text=fmt_money(tot["out_vat"]))
            labels["in"].config(text=fmt_money(tot["in_vat"]))
            labels["net"].config(text=fmt_money(tot["net_vat"]), fg=TH["cyan"] if tot["net_vat"] >= 0 else "#DC2626")
            for i in tree.get_children(): tree.delete(i)
            for r in rows:
                tree.insert("", "end", values=(r["contract_no"], t_type(r["type"]), r["party"], f"{pct_text(r['rate'])}%",
                                               fmt_money(r["net"]), fmt_money(r["vat"]), fmt_money(r["gross"])))
            self.autofit_tree(tree)
        cmb.bind("<<ComboboxSelected>>", lambda e: reload())
        reload()

    # ---------- PDF ----------
    def add_pdf_footer(self, canvas, doc):
        from reportlab.lib.units import cm
        canvas.saveState()
        canvas.setStrokeColorRGB(0.8, 0.8, 0.8)
        canvas.line(2*cm, 1.5*cm, doc.pagesize[0] - 2*cm, 1.5*cm)
        canvas.setFillColorRGB(0.7, 0.1, 0.1)
        canvas.setFont("Helvetica-BoldOblique", 12)
        canvas.drawCentredString(doc.pagesize[0] / 2.0, 1*cm, "Designed by Adham Elzamel")
        canvas.restoreState()

    def _pdf_imports(self):
        try:
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer)
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            from reportlab.lib.units import cm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            messagebox.showerror(t("error"), "pip install reportlab arabic-reshaper python-bidi"); return None
        if not HAS_BIDI:
            messagebox.showerror(t("error"), "pip install arabic-reshaper python-bidi"); return None
        return (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont)

    def find_arabic_font(self):
        if hasattr(sys, '_MEIPASS'):
            local = os.path.join(sys._MEIPASS, "amiri.ttf")
            if os.path.exists(local): return local

        local = os.path.join(BASE_DIR, "amiri.ttf")
        if os.path.exists(local): return local

        for p in ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/tahoma.ttf", "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
            if os.path.exists(p): return p
        return None

    def _register_pdf_font(self, pdfmetrics, TTFont):
        path = self.find_arabic_font()
        if path:
            try:
                pdfmetrics.registerFont(TTFont('Ar', path)); return 'Ar'
            except Exception:
                log.exception("Could not register the Arabic PDF font: %s", path)
        return 'Helvetica'

    def export_table_pdf(self, fname, title, sql, headers, widths, money_cols=(), translators=None):
        translators = translators or {}
        imports = self._pdf_imports()
        if not imports: return
        (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont) = imports
        font_name = self._register_pdf_font(pdfmetrics, TTFont)

        rows = q(sql)
        if not rows:
            messagebox.showinfo(t("error"), t("no_data")); return

        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"{fname}_{today_s()}.pdf")
        if not path: return

        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=0.8*cm, leftMargin=0.8*cm, topMargin=1*cm, bottomMargin=2*cm)
        story = []
        S = getSampleStyleSheet()

        title_style = ParagraphStyle('T', parent=S['Title'], fontName=font_name, fontSize=18, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#1e40af'))
        sub = ParagraphStyle('S', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.grey)
        cell = ParagraphStyle('C', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=2 if CURRENT_LANG=='ar' else 0)
        cellc = ParagraphStyle('CC', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1)
        head = ParagraphStyle('H', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.white)

        story.append(Paragraph(shape_ar(title), title_style))
        story.append(Paragraph(shape_ar(f"{t('date')}: {now()}"), sub))
        story.append(Spacer(1, 0.5*cm))

        data = [[Paragraph(shape_ar(h), head) for h in headers]]
        for r in rows:
            row_data = []
            for idx, val in enumerate(r):
                if idx in money_cols and isinstance(val, (int, float)):
                    row_data.append(Paragraph(shape_ar(fmt_money_pdf(val)), cellc))
                    continue
                if idx in translators: val = translators[idx](val)
                numeric = isinstance(val, (int, float))
                txt = "—" if val is None or val == "" else str(val)
                centered = idx == 0 or idx in translators or numeric
                row_data.append(Paragraph(shape_ar(txt), cellc if centered else cell))
            data.append(row_data)

        tbl = Table(data, colWidths=[w*cm for w in widths], repeatRows=1)
        tbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')])]))
        story.append(tbl)
        story.extend(pdf_signature_block(font_name))
        try: doc.build(story, onFirstPage=self.add_pdf_footer, onLaterPages=self.add_pdf_footer); open_file(path)
        except Exception as e: messagebox.showerror(t("error"), str(e))

    def export_units_pdf(self):
        self.export_table_pdf("units", t('export_units'), "SELECT p.name, u.unit_no, u.status, COALESCE(c.rent,0), COALESCE((SELECT SUM(amount) FROM payments WHERE contract_id=c.id AND COALESCE(voided,0)=0),0) FROM units u LEFT JOIN properties p ON u.property_id=p.id LEFT JOIN contracts c ON c.unit_id=u.id AND c.status IN ('نشط','مجدد')", [t('property'), t('unit_no'), t('status'), t('due'), t('paid')], [4, 3, 3, 3, 3], money_cols=(3, 4), translators={2: t_status})

    def export_financial_summary_pdf(self):
        self.export_table_pdf("financial", t("export_financial"), "SELECT status, COUNT(*), SUM(rent) FROM contracts GROUP BY status", [t('status'), t('count'), t('amount')], [4, 4, 4], money_cols=(2,), translators={0: t_status})

    def export_vat_pdf(self, year=None):
        rows, tot = vat_report_data(year)
        if not rows:
            messagebox.showinfo(t("error"), t("no_vat_contracts")); return
        imports = self._pdf_imports()
        if not imports: return
        (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont) = imports
        font_name = self._register_pdf_font(pdfmetrics, TTFont)
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"vat_{year or 'all'}_{today_s()}.pdf")
        if not path: return
        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=0.8*cm, leftMargin=0.8*cm, topMargin=1*cm, bottomMargin=2*cm)
        story = []
        S = getSampleStyleSheet()
        title_style = ParagraphStyle('T', parent=S['Title'], fontName=font_name, fontSize=18, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#1e40af'))
        sub = ParagraphStyle('S', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.grey)
        cell = ParagraphStyle('C', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=2 if CURRENT_LANG=='ar' else 0)
        cellc = ParagraphStyle('CC', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1)
        head = ParagraphStyle('H', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.white)

        story.append(Paragraph(shape_ar(t("vat_report")), title_style))
        story.append(Paragraph(shape_ar(f"{t('vat_period')}: {year if year else t('all_years')} · {t('report_datetime')}: {now()}"), sub))
        story.append(Spacer(1, 0.5*cm))

        tdata = [[Paragraph(shape_ar(h), head) for h in [t('output_vat'), t('input_vat'), t('vat_net_due')]],
                 [Paragraph(shape_ar(fmt_money_pdf(tot["out_vat"])), cellc),
                  Paragraph(shape_ar(fmt_money_pdf(tot["in_vat"])), cellc),
                  Paragraph(shape_ar(fmt_money_pdf(tot["net_vat"])), cellc)]]
        ttbl = Table(tdata, colWidths=[6*cm, 6*cm, 6*cm])
        ttbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0891b2')), ('GRID', (0,0), (-1,-1), 0.5, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('TOPPADDING', (0,0), (-1,-1), 6), ('BOTTOMPADDING', (0,0), (-1,-1), 6)]))
        story.append(ttbl); story.append(Spacer(1, 0.6*cm))

        headers = [t('contract'), t('type'), t('party'), t('vat_rate'), t('net_amount'), t('vat'), t('total')]
        data = [[Paragraph(shape_ar(h), head) for h in headers]]
        for r in rows:
            data.append([Paragraph(shape_ar(str(r["contract_no"] or "—")), cellc),
                         Paragraph(shape_ar(t_type(r["type"])), cellc),
                         Paragraph(shape_ar(r["party"] or "—"), cell),
                         Paragraph(shape_ar(f"{pct_text(r['rate'])}%"), cellc),
                         Paragraph(shape_ar(fmt_money_pdf(r["net"])), cellc),
                         Paragraph(shape_ar(fmt_money_pdf(r["vat"])), cellc),
                         Paragraph(shape_ar(fmt_money_pdf(r["gross"])), cellc)])
        tbl = Table(data, colWidths=[3*cm, 2.6*cm, 7*cm, 2.4*cm, 3.4*cm, 3*cm, 3.4*cm], repeatRows=1)
        tbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')])]))
        story.append(tbl)
        story.extend(pdf_signature_block(font_name))
        try: doc.build(story, onFirstPage=self.add_pdf_footer, onLaterPages=self.add_pdf_footer); open_file(path)
        except Exception as e: messagebox.showerror(t("error"), str(e))

    def message_building_tenants(self, property_id):
        prop = q1("SELECT name FROM properties WHERE id=?", (property_id,))
        if not prop:
            return
        self.message_sheet(prop["name"], property_message_recipients(property_id))

    def message_sheet(self, property_name, people):
        side = "right" if CURRENT_LANG == "ar" else "left"
        far = "left" if CURRENT_LANG == "ar" else "right"
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        card_bg = TH["card"]

        win = tk.Toplevel(self.root)
        win.title(f"{t('message_tenants')} · {property_name}")
        win.transient(self.root); win.grab_set()
        center_window(win, min(660, win.winfo_screenwidth() - 80), min(760, win.winfo_screenheight() - 120))
        win.configure(bg=TH["panel"]); win.minsize(480, 460)

        foot = tk.Frame(win, bg=TH["panel"]); foot.pack(side="bottom", fill="x", padx=16, pady=(6, 12))
        foot_right = tk.Frame(foot, bg=TH["panel"]); foot_right.pack(side=side)
        tk.Label(win, text=f"🏢 {property_name}", bg=TH["panel"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(13), "bold")).pack(anchor=anchor, padx=16, pady=(12, 2))

        txt = tk.Text(win, height=6, wrap="word", font=("Segoe UI", get_font_size(10)),
                      bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0,
                      highlightthickness=1, highlightbackground=TH.get("input_border", "#2E3F5B"),
                      padx=8, pady=6)
        if CURRENT_LANG == "ar":
            txt.tag_configure("rtl", justify="right")
        def set_text(value):
            txt.delete("1.0", "end"); txt.insert("1.0", value)
            if CURRENT_LANG == "ar":
                txt.tag_add("rtl", "1.0", "end")

        chips = tk.Frame(win, bg=TH["panel"]); chips.pack(fill="x", padx=16, pady=(4, 2))
        chip_side = "right" if CURRENT_LANG == "ar" else "left"
        for label, template in ((t("tpl_renewal"), t("message_default")),
                                (t("tpl_due_rent"), t("tmpl_due_rent")),
                                (t("tpl_installment"), t("tmpl_installment")),
                                (t("tpl_thanks"), t("tmpl_thanks")),
                                (t("tpl_demand"), t("tmpl_demand"))):
            tk.Button(chips, text=label, command=lambda tp=template: set_text(tp % property_name),
                      bg=card_bg, fg=TH["accent_soft"], padx=10, pady=4, bd=0,
                      font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2").pack(side=chip_side, padx=3)

        tk.Label(win, text=t("message_text"), bg=TH["panel"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=16, pady=(6, 2))
        txt.pack(fill="x", padx=16)
        set_text(t("message_default") % property_name)

        tools = tk.Frame(win, bg=TH["panel"]); tools.pack(fill="x", padx=16, pady=(10, 4))
        count_var = tk.StringVar(value=t("recipients_count") % len(people))
        tk.Label(tools, textvariable=count_var, bg=TH["panel"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(side=far)

        wrap = tk.Frame(win, bg=TH["panel"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 6))
        canvas = tk.Canvas(wrap, bg=TH["panel"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); canvas.pack(side="left", fill="both", expand=True)
        rows_frame = tk.Frame(canvas, bg=TH["panel"])
        window_id = canvas.create_window((0, 0), window=rows_frame, anchor="nw")
        rows_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        def scroll_wheel(event):
            canvas.yview_scroll(-1 * (event.delta // 120), "units")
        canvas.bind("<MouseWheel>", scroll_wheel); rows_frame.bind("<MouseWheel>", scroll_wheel)

        def redraw():
            count_var.set(t("recipients_count") % len(people))
            for child in rows_frame.winfo_children():
                child.destroy()
            if not people:
                tk.Label(rows_frame, text=t("no_tenant_phones"), bg=TH["panel"], fg=TH["muted"],
                         font=("Segoe UI", get_font_size(10))).pack(pady=18)
            for index, person in enumerate(people):
                row = tk.Frame(rows_frame, bg=card_bg, padx=8, pady=5,
                               highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
                row.pack(fill="x", padx=6, pady=3)
                tk.Button(row, text="✕", command=lambda i=index: (people.pop(i), redraw()),
                          bg=card_bg, fg=TH["muted"], bd=0, highlightthickness=0, font=("Segoe UI", get_font_size(10)),
                          activebackground=card_bg, cursor="hand2").pack(side=far)
                names = tk.Frame(row, bg=card_bg); names.pack(side=side, fill="x", expand=True)
                tk.Label(names, text=person["name"], bg=card_bg, fg=TH["text"],
                         font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor)
                tk.Label(names, text=wa_display(person["number"]), bg=card_bg, fg=TH["muted"],
                         font=("Segoe UI", get_font_size(9))).pack(anchor=anchor)
                for widget in (row, names) + tuple(names.winfo_children()):
                    widget.bind("<MouseWheel>", scroll_wheel)
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.yview_moveto(0)

        def add_tenant():
            picked = self.ask_message_tenant({p["id"] for p in people})
            if picked:
                people.append(picked)
                redraw()

        tk.Button(tools, text=f"+ {t('add_recipient')}", command=add_tenant,
                  bg=blend_color(TH["cyan"], TH["panel"], 0.2 if not theme_is_light() else 0.12),
                  fg="white" if not theme_is_light() else "#0E7490", padx=10, pady=4, bd=0,
                  font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2").pack(side=side)

        def send():
            if not people:
                messagebox.showwarning(t("message_tenants"), t("no_recipients")); return
            text = txt.get("1.0", "end").strip()
            if not text:
                messagebox.showwarning(t("message_tenants"), t("message_required")); return
            win.destroy()
            self.send_whatsapp_queue(list(people), text)

        tk.Button(foot_right, text=t("send"), command=send, bg=TH["accent"], fg="white",
                  padx=24, pady=7, bd=0, font=("Segoe UI", get_font_size(10), "bold"),
                  cursor="hand2").pack(side=side, padx=4)
        tk.Button(foot_right, text=t("cancel"), command=win.destroy, bg=TH["btn2"], fg=TH["text"],
                  padx=18, pady=7, bd=0, font=("Segoe UI", get_font_size(10)),
                  cursor="hand2").pack(side=side, padx=4)

        redraw()
        win.wait_window()

    def ask_message_tenant(self, excluded):
        candidates = message_tenant_candidates(excluded)
        if not candidates:
            messagebox.showinfo(t("pick_tenant"), t("no_more_tenants"))
            return None
        win = tk.Toplevel(self.root); win.title(t("pick_tenant")); win.transient(self.root); win.grab_set()
        center_window(win, 460, 520)
        win.configure(bg=TH["panel"]); win.minsize(320, 260)
        res = {"index": None}
        foot = tk.Frame(win, bg=TH["panel"]); foot.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        body = tk.Frame(win, bg=TH["panel"]); body.pack(fill="both", expand=True, padx=10, pady=10)
        tree = ttk.Treeview(body, columns=("name", "number"), show="headings", height=12)
        tree.heading("name", text=t("name")); tree.heading("number", text=t("phone"))
        tree.column("name", width=250, anchor="e" if CURRENT_LANG == "ar" else "w")
        tree.column("number", width=150, anchor="center")
        tree_scroll = ttk.Scrollbar(body, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side="right", fill="y"); tree.pack(side="left", fill="both", expand=True)
        def ok(event=None):
            selected = tree.selection()
            if selected:
                res["index"] = int(selected[0]); win.destroy()
        for index, person in enumerate(candidates):
            tree.insert("", "end", iid=str(index), values=(person["name"], wa_display(person["number"])))
        tree.bind("<Double-1>", ok)
        tk.Button(foot, text=t("save"), command=ok, bg=TH["accent"], fg="white",
                  font=("Segoe UI", get_font_size(10), "bold"), pady=6).pack(fill="x")
        win.wait_window()
        return candidates[res["index"]] if res["index"] is not None else None

    def send_whatsapp_queue(self, people, text):
        encoded = urllib.parse.quote(text, safe="")
        for index, person in enumerate(people):
            url = f"https://wa.me/{person['number']}?text={encoded}"
            try:
                opened = webbrowser.open(url, new=2)
            except Exception:
                log.exception("Opening WhatsApp failed for %s", person["number"])
                opened = False
            if not opened:
                messagebox.showerror(t("message_tenants"), t("whatsapp_missing"))
                return
            if index + 1 < len(people):
                nxt = people[index + 1]["name"]
                if not messagebox.askyesno(f"{t('wa_opened_for')} {person['name']}",
                                           f"{t('next')}: {nxt}",
                                           parent=self.root):
                    return
        messagebox.showinfo(t("message_tenants"), t("wa_all_done"), parent=self.root)

    def ask_tenant_picker(self):
        tenants = q("SELECT id, name FROM tenants")
        if not tenants: return None
        win = tk.Toplevel(self.root); win.title(t("tenants")); win.transient(self.root); win.grab_set(); center_window(win, 420, 520)
        win.configure(bg=TH["panel"]); win.minsize(320, 260)
        foot = tk.Frame(win, bg=TH["panel"]); foot.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        res = {"id": None}
        def ok(event=None):
            s = tree.selection()
            if s: res["id"] = int(s[0]); win.destroy()
        tk.Button(foot, text=t("save"), command=ok, bg=TH["accent"], fg="white", font=("Segoe UI", 10, "bold"), pady=6).pack(fill="x")
        wrap = tk.Frame(win, bg=TH["panel"]); wrap.pack(fill="both", expand=True, padx=10, pady=10)
        tree = ttk.Treeview(wrap, columns=("name",), show="headings", height=12)
        tree.heading("name", text=t("name"))
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview); tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y"); tree.pack(side="left", fill="both", expand=True)
        for t_data in tenants: tree.insert("", "end", values=(t_data["name"],), iid=str(t_data["id"]))
        tree.bind("<Double-1>", ok)
        win.wait_window(); return res["id"]

    def export_tenant_picker(self):
        tid = self.ask_tenant_picker()
        if tid:
            self.export_tenant_statement_pdf(tid)

    def export_tenant_statement_pdf(self, tenant_id):
        imports = self._pdf_imports()
        if not imports: return
        (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont) = imports
        font_name = self._register_pdf_font(pdfmetrics, TTFont)
        ar = shape_ar

        tenant = q1("SELECT * FROM tenants WHERE id=?", (tenant_id,))
        if not tenant: return

        contracts = q("SELECT c.*, u.unit_no, p.name AS prop_name FROM contracts c LEFT JOIN units u ON c.unit_id = u.id LEFT JOIN properties p ON u.property_id = p.id WHERE c.tenant_id = ? ORDER BY c.start_date DESC", (tenant_id,))
        payments = q("SELECT p.*, c.contract_no FROM payments p LEFT JOIN contracts c ON p.contract_id = c.id WHERE c.tenant_id = ? AND COALESCE(p.voided,0) = 0 ORDER BY p.pay_date", (tenant_id,))

        total_due_all = D0
        for c in contracts:
            if c["status"] != "ملغي":
                total_due_all += contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])[2]

        opening_bal = D(tenant["opening_balance"])
        total_paid = sum((D(p["amount"]) for p in payments), D0)
        final_balance = (opening_bal + total_due_all) - total_paid
        credit_amt = max(D0, -final_balance)
        opening_left = max(D0, opening_bal - max(D0, total_paid - total_due_all))
        inst_rows = all_installment_rows(tenant_id)
        overdue_amt = sum((i["remaining"] for i in inst_rows if i["status"] == "overdue"), D0) + opening_left
        paid_by_contract = {}
        for p in payments:
            paid_by_contract[p["contract_id"]] = paid_by_contract.get(p["contract_id"], D0) + D(p["amount"])
        open_inst_by_contract = {}
        for i in inst_rows:
            if i["remaining"] > Decimal("0.005"):
                open_inst_by_contract[i["contract_id"]] = open_inst_by_contract.get(i["contract_id"], 0) + 1

        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"statement_{tenant_id}_{today_s()}.pdf", filetypes=[("PDF", "*.pdf")])
        if not path: return

        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=0.8*cm, leftMargin=0.8*cm, topMargin=1*cm, bottomMargin=2*cm)
        story = []
        S = getSampleStyleSheet()

        title = ParagraphStyle('T', parent=S['Title'], fontName=font_name, fontSize=18, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#1e40af'))
        section = ParagraphStyle('Sec', parent=S['Heading2'], fontName=font_name, fontSize=13, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#0d9488'), spaceBefore=14, spaceAfter=6)
        sub = ParagraphStyle('S', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1, textColor=colors.grey)
        cell = ParagraphStyle('C', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=2 if CURRENT_LANG=='ar' else 0)
        cellc = ParagraphStyle('CC', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1)
        head = ParagraphStyle('H', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.white)

        story.append(Paragraph(ar(t("tenant_statement_title")), title))
        story.append(Paragraph(ar(f"{t('report_datetime')}: {now()}"), sub))
        story.append(Spacer(1, 0.4*cm))

        info_rows = [[Paragraph(ar(h), head) for h in [t("name"), t("id_no"), t("phone"), t("email")]],
                     [Paragraph(ar(tenant["name"] or "—"), cell), Paragraph(ar(tenant["id_no"] or "—"), cellc), Paragraph(ar(tenant["phone"] or "—"), cellc), Paragraph(ar(tenant["email"] or "—"), cell)]]
        itbl = Table(info_rows, colWidths=[6*cm, 4.5*cm, 4.5*cm, 8*cm])
        itbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.5, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('TOPPADDING', (0,0), (-1,-1), 6), ('BOTTOMPADDING', (0,0), (-1,-1), 6)]))
        story.append(itbl); story.append(Spacer(1, 0.3*cm))
        ttype = tenant["tenant_type"] or "فرد"
        info_bits = [f"{t('tenant_type')}: {t_option(ttype)}"]
        if ttype == "شركة":
            for lbl, val in ((t('representative'), tenant["representative"]), (t('rep_phone'), tenant["rep_phone"]), (t('rep_id_no'), tenant["rep_id_no"])):
                if val: info_bits.append(f"{lbl}: {val}")
        story.append(Paragraph(ar(" · ".join(info_bits)), cell))
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph(ar(t("debits_section")), section))
        carrier_id = tenant_carrier_map().get(tenant_id)
        if contracts:
            cdata = [[Paragraph(ar(h), head) for h in [t("contract"), t("property"), t("unit"), t("start_date"), t("end_date"), t("amount_excl_vat"), t("vat"), t("total"), t('carried_opening'), t("paid"), t("remaining"), t("remaining_installments")]]]
            for c in contracts:
                if c["status"] == "ملغي": continue
                base, vat, total = contract_amounts(c["rent"], c["apply_vat"], c["vat_inclusive"], c["vat_rate"])
                c_paid = paid_by_contract.get(c["id"], D0)
                c_carried = opening_bal if (c["id"] == carrier_id and c["contract_type"] != "مصروف") else D0
                c_remaining = max(D0, total + c_carried - c_paid)
                c_open = open_inst_by_contract.get(c["id"], 0)
                cdata.append([
                    Paragraph(ar(c["contract_no"]), cellc), Paragraph(ar(c["prop_name"] or "—"), cell),
                    Paragraph(ar(c["unit_no"] or "—"), cellc), Paragraph(ar(c["start_date"] or "—"), cellc),
                    Paragraph(ar(c["end_date"] or "—"), cellc), Paragraph(ar(fmt_money_pdf(base)), cellc),
                    Paragraph(ar(fmt_money_pdf(vat)), cellc), Paragraph(ar(fmt_money_pdf(total)), cellc),
                    Paragraph(ar(fmt_money_pdf(c_carried)), cellc),
                    Paragraph(ar(fmt_money_pdf(c_paid)), cellc), Paragraph(ar(fmt_money_pdf(c_remaining)), cellc),
                    Paragraph(ar(str(c_open)), cellc)
                ])
            ctbl = Table(cdata, colWidths=[2.0*cm, 2.3*cm, 1.1*cm, 1.9*cm, 1.9*cm, 2.7*cm, 2.3*cm, 2.7*cm, 2.5*cm, 2.4*cm, 2.5*cm, 1.9*cm], repeatRows=1)
            ctbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (0,0), (-1,-1), 'CENTER'), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')])]))
            story.append(ctbl)
        else: story.append(Paragraph(ar(t("no_contracts")), sub))

        story.append(Paragraph(ar(t("credits_section")), section))
        if payments:
            pdata = [[Paragraph(ar(h), head) for h in [t("id"), t("date"), t("contract"), t("amount"), t("method"), t("receipt_no"), t("notes")]]]
            for i, p in enumerate(payments, 1):
                pdata.append([
                    Paragraph(ar(str(i)), cellc), Paragraph(ar(p["pay_date"] or "—"), cellc),
                    Paragraph(ar(p["contract_no"] or "—"), cellc), Paragraph(ar(fmt_money_pdf(p['amount'])), cellc),
                    Paragraph(ar(t_option(p["method"]) or "—"), cellc), Paragraph(ar(p["receipt_no"] or "—"), cellc),
                    Paragraph(ar(p["notes"] or "—"), cell)
                ])
            ptbl = Table(pdata, colWidths=[1*cm, 2.5*cm, 2.5*cm, 3*cm, 2.5*cm, 2.5*cm, 6*cm], repeatRows=1)
            ptbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#16a34a')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ALIGN', (0,0), (-1,-1), 'CENTER'), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f0fdf4')])]))
            story.append(ptbl)
        else: story.append(Paragraph(ar(t("no_payments")), sub))

        story.append(Spacer(1, 0.8*cm))
        summary_data = [
            [Paragraph(ar(h), head) for h in [t("opening_balance"), t("total_due"), t("total_paid"), t("final_balance"), t("credit"), t("overdue")]],
            [Paragraph(ar(fmt_money_pdf(opening_bal)), cellc), Paragraph(ar(fmt_money_pdf(total_due_all)), cellc),
             Paragraph(ar(fmt_money_pdf(total_paid)), cellc), Paragraph(ar(fmt_money_pdf(final_balance)), cellc),
             Paragraph(ar(fmt_money_pdf(credit_amt)), cellc), Paragraph(ar(fmt_money_pdf(overdue_amt)), cellc)]
        ]
        stbl = Table(summary_data, colWidths=[3.6*cm, 3.6*cm, 3.6*cm, 4*cm, 3.6*cm, 3.6*cm])
        stbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0d9488')), ('BACKGROUND', (0,1), (-1,1), colors.HexColor('#ccfbf1')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey), ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('TOPPADDING', (0,0), (-1,-1), 10), ('BOTTOMPADDING', (0,0), (-1,-1), 10)
        ]))
        story.append(stbl)
        story.extend(pdf_signature_block(font_name, compact=True))

        try:
            doc.build(story, onFirstPage=self.add_pdf_footer, onLaterPages=self.add_pdf_footer); open_file(path)
        except Exception as e: messagebox.showerror(t("error"), str(e))

    def users(self):
        self.set_active_page("users")
        rows = q("SELECT id, username, full_name, role, active FROM users WHERE deleted=0 ORDER BY id")
        fields = [
            {"key": "username", "label": t('username'), "type": "entry"},
            {"key": "password", "label": t('password'), "type": "password"},
            {"key": "full_name", "label": t('name'), "type": "entry"},
            {"key": "role", "label": t('role'), "type": "combo", "options": [(r, r) for r in ["admin", "manager", "accountant", "leasing", "maintenance"]]},
        ]
        edit_fields = [dict(f) for f in fields]
        edit_fields[1]["label"] = f"{t('password')} {t('password_hint')}"

        def add():
            def save(d):
                if not d["username"] or not d["password"]: raise ValueError(t("fields_required"))
                if len(d["password"]) < 8: raise ValueError(t("pw_short"))
                try:
                    ex("INSERT INTO users(username,password,full_name,role,must_change) VALUES(?,?,?,?,1)", (d["username"], hp(d["password"]), d["full_name"], d["role"]))
                except sqlite3.IntegrityError:
                    raise ValueError(t("dup_username"))
                audit(self.user["id"], "إضافة مستخدم", d["username"]); self.users()
            self.open_form(t('add'), fields, {"role": "leasing"}, save)

        def edit(tree):
            s = tree.selection()
            if not s: return
            r = q1("SELECT * FROM users WHERE id=? AND deleted=0", (tree.item(s[0])["values"][0],))
            if not r: return
            initial = dict(r); initial["password"] = ""
            def save(d):
                if not d["username"]: raise ValueError(t("username_required"))
                try:
                    if d["password"]:
                        if len(d["password"]) < 8: raise ValueError(t("pw_short"))
                        must = 0 if r["id"] == self.user["id"] else 1
                        ex("UPDATE users SET username=?,password=?,full_name=?,role=?,must_change=? WHERE id=?", (d["username"], hp(d["password"]), d["full_name"], d["role"], must, r["id"]))
                        audit(self.user["id"], "تغيير كلمة مرور", d["username"])
                    else:
                        ex("UPDATE users SET username=?,full_name=?,role=? WHERE id=?", (d["username"], d["full_name"], d["role"], r["id"]))
                except sqlite3.IntegrityError:
                    raise ValueError(t("dup_username"))
                audit(self.user["id"], "تعديل مستخدم", d["username"]); self.users()
            self.open_form(t('edit'), edit_fields, initial, save)

        def delete(tree):
            s = tree.selection()
            if not s: return
            uid = tree.item(s[0])["values"][0]
            if uid == self.user["id"]:
                messagebox.showwarning(t("error"), t("cannot_delete_self")); return
            if messagebox.askyesno(t("confirm"), t("confirm_delete")):
                con = get_db_connection()
                try:
                    con.execute("UPDATE users SET deleted=1, active=0 WHERE id=?", (uid,))
                    audit(self.user["id"], "حذف مستخدم", str(uid), con=con)
                    con.commit()
                except Exception:
                    con.rollback(); log.exception("Deleting user failed"); raise
                finally:
                    con.close()
                self.users()

        self.make_table(f"⚙️ {t('users')}", [("id", t('id'), 50), ("user", t('username'), 150), ("name", t('name'), 200), ("role", t('role'), 150), ("active", t('enabled'), 80)], [(r[0], r[1], r[2], t_role(r[3]), r[4]) for r in rows], add, edit, delete)

def _tk_exception(exc, val, tb):
    log.error("Unhandled UI error", exc_info=(exc, val, tb))

def _thread_exception(args):
    log.error("Unhandled background error", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

if __name__ == "__main__":
    threading.excepthook = _thread_exception
    auto_backup()
    init_db()
    root = tk.Tk()
    root.report_callback_exception = _tk_exception
    LoginWindow(root)
    root.mainloop()