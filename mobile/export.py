"""PDF and Excel exports for the Rento mobile app.

Reuses rento_core for shaping, amounts and workbook data. PDFs are written to
a temp dir; the HTTP layer serves the file and Android hands it to the share
sheet.
"""
import os
from xml.sax.saxutils import escape as _xml_escape
from datetime import datetime, date

import rento_core as core


_FONT = None
_FONT_NAME = None
_FONT_BOLD = None


def _find_font():
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "assets", "fonts", "Amiri-Regular.ttf"),
        os.path.join(os.path.dirname(here), "assets", "fonts", "Amiri-Regular.ttf"),
        os.path.join(os.environ.get("RENTO_FONT_DIR", ""), "Amiri-Regular.ttf") if os.environ.get("RENTO_FONT_DIR") else "",
        "/system/fonts/NotoNaskhArabic-Regular.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


def _font():
    global _FONT, _FONT_NAME, _FONT_BOLD
    if _FONT is not None:
        return _FONT_NAME
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    path = _find_font()
    if path:
        try:
            pdfmetrics.registerFont(TTFont("RentoArabic", path))
            _FONT, _FONT_NAME, _FONT_BOLD = "RentoArabic", "RentoArabic", "RentoArabic"
            return _FONT_NAME
        except Exception:
            pass
    _FONT, _FONT_NAME, _FONT_BOLD = "Helvetica", "Helvetica", "Helvetica-Bold"
    return _FONT_NAME


def _p(text, size=9, bold=False, color="#111827", align="right"):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph
    font = _FONT_BOLD if bold else _font()
    style = ParagraphStyle(name="cell", fontName=font, fontSize=size, leading=size + 3,
                           textColor=color, alignment={"right": 2, "left": 0, "center": 1}[align])
    # Escape user text: ReportLab Paragraph parses XML markup, so a name
    # or note containing <, > or & must not break/inject into the PDF.
    return Paragraph(_xml_escape(core.shape_ar(text) if isinstance(text, str) else str(text)), style)


def _money(value):
    return core.fmt_money_pdf(value).replace("&nbsp;", " ")


def _doc(path, landscape=False, margin=14):
    from reportlab.lib.pagesizes import A4, landscape as ls
    from reportlab.platypus import SimpleDocTemplate
    pagesize = ls(A4) if landscape else A4
    return SimpleDocTemplate(path, pagesize=pagesize, leftMargin=margin, rightMargin=margin,
                             topMargin=margin, bottomMargin=margin)


def _header(story, title, subtitle=""):
    from reportlab.platypus import Spacer
    from reportlab.lib.units import mm
    story.append(_p(title, 15, bold=True, color="#0F172A", align="center"))
    if subtitle:
        story.append(_p(subtitle, 9, color="#475569", align="center"))
    story.append(_p(f"{core.t('date')}: {datetime.now():%Y-%m-%d %H:%M}", 8,
                    color="#64748B", align="center"))
    story.append(Spacer(1, 4 * mm))


def _table(headers, rows, widths, money_cols=(), bold_rows=False):
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors
    rtl = core.CURRENT_LANG == "ar"
    head = [h for h in headers]
    body = []
    for r in rows:
        body.append([_money(v) if (i in money_cols) else _p("" if v is None else str(v), 8)
                     for i, v in enumerate(r)])
    head_cells = [_p(h, 8.5, bold=True, color="#FFFFFF", align="center") for h in head]
    if rtl:
        head_cells.reverse()
        body = [list(reversed(row)) for row in body]
        widths = list(reversed(widths))
    data = [head_cells] + body
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def _page_width(landscape):
    from reportlab.lib.pagesizes import A4, landscape as ls
    w = ls(A4)[0] if landscape else A4[0]
    return w - 28


def _slug(name):
    return "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name)


def _out_path(outdir, stem):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(outdir, f"rento-{_slug(stem)}-{stamp}.pdf")


def table_pdf(outdir, name="contracts"):
    _font()
    title = {"contracts": core.t("contracts"), "payments": core.t("payments"),
             "tenants": core.t("tenants"), "units": core.t("units")}.get(name, name)
    if name == "contracts":
        headers = [core.t('contract'), core.t('type'), core.t('party'), core.t('unit'),
                   core.t('start_date'), core.t('end_date'), core.t('amount'),
                   core.t('apply_vat'), core.t('status')]
        rows = [r for r in core.q("""SELECT c.contract_no, c.contract_type,
                COALESCE(t.name, c.landlord_name, '—'), u.unit_no, c.start_date, c.end_date, c.rent,
                c.apply_vat, c.status FROM contracts c
                LEFT JOIN tenants t ON c.tenant_id=t.id LEFT JOIN units u ON c.unit_id=u.id
                ORDER BY c.id DESC""")]
        rows = [[r[0], core.t_type(r[1]), r[2], r[3] or "", r[4], r[5] or "", r[6],
                 core.t_option(r[7]), core.t_status(r[8])] for r in rows]
        money_cols = (6,)
        weights = [2.4, 1.8, 3.2, 1.4, 2.1, 2.1, 2.4, 2.0, 1.9]
    elif name == "payments":
        headers = [core.t('contract'), core.t('type'), core.t('party'), core.t('amount'),
                   core.t('date'), core.t('due_date'), core.t('method'), core.t('receipt_no')]
        rows = [[r[0], core.t_type(r[1]), r[2], r[3], r[4], r[5] or "", core.t_option(r[6]), r[7] or ""]
                for r in core.q("""SELECT c.contract_no, c.contract_type,
                COALESCE(t.name, c.landlord_name, '—'), p.amount, p.pay_date, p.due_date,
                p.method, p.receipt_no FROM payments p
                LEFT JOIN contracts c ON p.contract_id=c.id LEFT JOIN tenants t ON c.tenant_id=t.id
                WHERE COALESCE(p.voided,0)=0 ORDER BY p.pay_date DESC""")]
        money_cols = (3,)
        weights = [2.4, 1.8, 3.2, 2.6, 2.2, 2.2, 2.0, 2.0]
    elif name == "tenants":
        headers = [core.t('id'), core.t('name'), core.t('id_no'), core.t('phone'),
                   core.t('email'), core.t('work'), core.t('opening_balance')]
        rows = [list(r) for r in core.q("SELECT id, name, id_no, phone, email, work, opening_balance FROM tenants ORDER BY name")]
        money_cols = (6,)
        weights = [1.2, 3.6, 2.6, 2.6, 3.6, 3.6, 2.6]
    else:
        headers = [core.t('property'), core.t('unit_no'), core.t('floor'), core.t('area'),
                   core.t('bedrooms'), core.t('bathrooms'), core.t('amount'), core.t('status')]
        rows = [[r[0], r[1], r[2] or "", r[3], r[4], r[5], r[6], core.t_status(r[7])]
                for r in core.q("""SELECT p.name, u.unit_no, u.floor, u.area, u.bedrooms,
                u.bathrooms, u.rent, u.status FROM units u
                LEFT JOIN properties p ON u.property_id=p.id ORDER BY p.name, u.unit_no""")]
        money_cols = (6,)
        weights = [3.2, 1.6, 1.4, 1.6, 1.6, 1.8, 2.4, 2.0]
    if not rows:
        raise ValueError(core.t("no_data"))
    width = _page_width(True)
    total = sum(weights)
    widths = [width * w / total for w in weights]
    path = _out_path(outdir, name)
    doc = _doc(path, landscape=True)
    story = []
    _header(story, f"Rento — {title}")
    story.append(_table(headers, rows, widths, money_cols))
    doc.build(story)
    return path, f"{title}.pdf"


def financial_summary_pdf(outdir, year=None, from_s=None, to_s=None):
    _font()
    from reportlab.platypus import Spacer
    totals = core.financial_totals(None if (from_s or to_s) else year, from_s or None, to_s or None)
    period = core.report_period_text(None if (from_s or to_s) else year, from_s, to_s)
    rows = [
        [core.t('revenue_exvat'), _money(totals["rev_net"])],
        [core.t('expense_exvat'), _money(totals["exp_net"])],
        [core.t('net_income_exvat'), _money(totals["rev_net"] - totals["exp_net"])],
        [core.t('vat_payable'), _money(totals["vat_payable"])],
        [core.t('net_collected'), _money(totals["cash_in"] - totals["cash_out"])],
        [core.t('discounts_total'), _money(totals["discounts"])],
    ]
    path = _out_path(outdir, "financial-summary")
    story = []
    _header(story, f"Rento — {core.t('export_financial')}", period)
    story.append(_table([core.t('metric'), core.t('amount')], rows, [95, 75]))
    doc = _doc(path)
    doc.build(story)
    return path, "financial-summary.pdf"


def tenant_statement_pdf(outdir, tenant_id, year=None, from_s=None, to_s=None):
    _font()
    rep = core.scoped_report("tenant", tenant_id, year, from_s or None, to_s or None)
    tenant = core.q1("SELECT name FROM tenants WHERE id=?", (tenant_id,))
    period = core.report_period_text(None if (from_s or to_s) else year, from_s, to_s)
    story = []
    _header(story, f"Rento — {core.t('tenant_statement')}",
            f"{tenant['name'] if tenant else tenant_id} · {period}")
    kpi_rows = [
        [core.t('remaining'), _money(rep["remaining"])],
        [core.t('paid'), _money(rep["paid"])],
        [core.t('overdue'), _money(rep["overdue"])],
        [core.t('credit'), _money(rep["credit"])],
        [core.t('contracts_total'), _money(rep["total"])],
    ]
    if rep["discount"] > core.D("0.005"):
        kpi_rows.insert(2, [core.t('discounts_total'), _money(rep["discount"])])
    from reportlab.platypus import Spacer
    story.append(_table([core.t('metric'), core.t('amount')], kpi_rows, [95, 75]))
    story.append(Spacer(1, 8))
    show_disc = rep["discount"] > core.D("0.005")
    lines = [[ln.get("contract_no") or "", ln.get("party") or "", ln.get("unit") or "",
              core.t_status(ln.get("status") or ""), ln.get("total"), ln.get("paid")]
             + ([ln.get("discount")] if show_disc else [])
             + [ln.get("remaining"), ln.get("overdue")] for ln in rep["lines"]]
    if lines:
        width = _page_width(True)
        weights = [2.4, 3.4, 1.4, 1.8, 2.4, 2.4] + ([2.2] if show_disc else []) + [2.4, 2.2]
        widths = [width * w / sum(weights) for w in weights]
        heads = [core.t('contract'), core.t('party'), core.t('unit'), core.t('status'),
                 core.t('due'), core.t('paid')] + ([core.t('discount')] if show_disc else []) + \
                [core.t('remaining'), core.t('overdue')]
        mcols = tuple(i for i in range(4, len(heads)))
        story.append(_table(heads, lines, widths, money_cols=mcols))
    if rep["discounts"]:
        story.append(Spacer(1, 8))
        drorows = [[d["discount_date"] or "", d["contract_no"] or "", d["party"] or "",
                    d["amount"], d["reason"] or ""] for d in rep["discounts"]]
        width = _page_width(True)
        weights = [2.4, 2.6, 4.0, 2.6, 5.0]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('discount_date'), core.t('contract'), core.t('party'),
                             core.t('amount'), core.t('reason')], drorows, widths, money_cols=(3,)))
    path = _out_path(outdir, "tenant-statement")
    doc = _doc(path, landscape=True)
    doc.build(story)
    return path, "tenant-statement.pdf"


def property_statement_pdf(outdir, property_id, year=None, from_s=None, to_s=None):
    _font()
    rep = core.scoped_report("property", property_id, year, from_s or None, to_s or None)
    prop = core.q1("SELECT name FROM properties WHERE id=?", (property_id,))
    period = core.report_period_text(None if (from_s or to_s) else year, from_s, to_s)
    story = []
    _header(story, f"Rento — {core.t('rep_property')}",
            f"{prop['name'] if prop else property_id} · {period}")
    kpi_rows = [
        [core.t('remaining'), _money(rep["remaining"])],
        [core.t('paid'), _money(rep["paid"])],
        [core.t('overdue'), _money(rep["overdue"])],
        [core.t('credit'), _money(rep["credit"])],
        [core.t('contracts_total'), _money(rep["total"])],
    ]
    if rep["discount"] > core.D("0.005"):
        kpi_rows.insert(2, [core.t('discounts_total'), _money(rep["discount"])])
    from reportlab.platypus import Spacer
    story.append(_table([core.t('metric'), core.t('amount')], kpi_rows, [95, 75]))
    story.append(Spacer(1, 8))
    show_disc = rep["discount"] > core.D("0.005")
    lines = [[ln.get("contract_no") or "", ln.get("party") or "", ln.get("unit") or "",
              core.t_status(ln.get("status") or ""), ln.get("total"), ln.get("paid")]
             + ([ln.get("discount")] if show_disc else [])
             + [ln.get("remaining"), ln.get("overdue")] for ln in rep["lines"]]
    if lines:
        width = _page_width(True)
        weights = [2.4, 3.4, 1.4, 1.8, 2.4, 2.4] + ([2.2] if show_disc else []) + [2.4, 2.2]
        widths = [width * w / sum(weights) for w in weights]
        heads = [core.t('contract'), core.t('party'), core.t('unit'), core.t('status'),
                 core.t('due'), core.t('paid')] + ([core.t('discount')] if show_disc else []) + \
                [core.t('remaining'), core.t('overdue')]
        mcols = tuple(i for i in range(4, len(heads)))
        story.append(_table(heads, lines, widths, money_cols=mcols))
    if rep["discounts"]:
        story.append(Spacer(1, 8))
        drorows = [[d["discount_date"] or "", d["contract_no"] or "", d["party"] or "",
                    d["amount"], d["reason"] or ""] for d in rep["discounts"]]
        width = _page_width(True)
        weights = [2.4, 2.6, 4.0, 2.6, 5.0]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('discount_date'), core.t('contract'), core.t('party'),
                             core.t('amount'), core.t('reason')], drorows, widths, money_cols=(3,)))
    path = _out_path(outdir, "property-statement")
    doc = _doc(path, landscape=True)
    doc.build(story)
    return path, "property-statement.pdf"


def contract_statement_pdf(outdir, contract_id):
    _font()
    r = core.q1("""SELECT c.*, COALESCE(t.name, c.landlord_name, '—') AS party, u.unit_no
                   FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id
                   LEFT JOIN units u ON c.unit_id=u.id WHERE c.id=?""", (contract_id,))
    if not r:
        raise ValueError(core.t("no_data"))
    net, vat, total = core.contract_amounts(r["rent"], r["apply_vat"], r["vat_inclusive"], r["vat_rate"])
    pays = core.q("SELECT * FROM payments WHERE contract_id=? ORDER BY pay_date", (contract_id,))
    paid = sum((core.D(p["amount"]) for p in pays if not p["voided"]), core.D0)
    discs = core.q("SELECT * FROM discounts WHERE contract_id=? ORDER BY discount_date, id", (contract_id,))
    disc_total = sum((core.D(d["amount"]) for d in discs if not d["voided"]), core.D0)
    story = []
    _header(story, f"Rento — {core.t('contract')} {r['contract_no']}",
            f"{r['party']} · {r['unit_no'] or ''}")
    info = [
        [core.t('start_date'), r["start_date"] or "", core.t('end_date'), r["end_date"] or ""],
        [core.t('amount'), _money(r["rent"]), core.t('cycle'), core.t_option(r["cycle"])],
        [core.t('total_after_vat'), _money(total), core.t('vat'), _money(vat)],
        [core.t('paid'), _money(paid), core.t('remaining'), _money(max(core.D0, total - paid - disc_total))],
        [core.t('discounts_total'), _money(disc_total), core.t('status'), core.t_status(r["status"])],
    ]
    story.append(_table(["", "", "", ""], info, [80, 80, 80, 80]))
    from reportlab.platypus import Spacer
    story.append(Spacer(1, 8))
    rows = [[p["pay_date"], core.t_option(p["method"]), p["receipt_no"] or "", p["amount"],
             core.t('voided_status') if p["voided"] else core.t('active_status')] for p in pays]
    if rows:
        width = _page_width(True)
        weights = [2.4, 2.2, 2.4, 2.6, 2.4]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('date'), core.t('method'), core.t('receipt_no'),
                             core.t('amount'), core.t('status')], rows, widths, money_cols=(3,)))
    if discs:
        story.append(Spacer(1, 8))
        drows = [[d["discount_date"], d["amount"], d["reason"] or "",
                  core.t('voided_status') if d["voided"] else core.t('active_status')] for d in discs]
        width = _page_width(True)
        weights = [2.4, 2.4, 5.0, 2.2]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('discount_date'), core.t('amount'), core.t('reason'),
                             core.t('status')], drows, widths, money_cols=(1,)))
    path = _out_path(outdir, f"contract-{r['contract_no']}")
    doc = _doc(path, landscape=True)
    doc.build(story)
    return path, f"contract-{r['contract_no']}.pdf"


def aging_pdf(outdir, year=None):
    _font()
    from reportlab.platypus import Spacer
    data = core.aging_report(year)
    scope = str(year) if year else core.t("all_years")
    story = []
    _header(story, f"Rento — {core.t('aging_report')}",
            f"{core.t('as_of')}: {data['as_of']} · {scope}")
    summary = [[b["label"], b["count"], b["amount"]] for b in data["buckets"]]
    summary.append([core.t('overdue_total'), data["count"], data["total"]])
    story.append(_table([core.t('bucket'), core.t('count'), core.t('amount')],
                        summary, [140, 60, 110], money_cols=(2,)))
    story.append(Spacer(1, 8))
    rows = [[r.get("party") or "—", r.get("contract_no") or "", r.get("unit") or "—",
             r.get("due_date") or "", r.get("days_late") or 0, r.get("bucket_label") or "",
             r.get("remaining"), (r.get("followup") or {}).get("promise_date") or ""]
            for r in data["rows"]]
    if rows:
        width = _page_width(True)
        weights = [3.2, 2.0, 1.6, 2.0, 1.2, 2.2, 2.4, 2.0]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('party'), core.t('contract'), core.t('unit'),
                             core.t('due_date'), core.t('days_late'), core.t('bucket'),
                             core.t('remaining'), core.t('promise_date')],
                            rows, widths, money_cols=(6,)))
    path = _out_path(outdir, "aging")
    doc = _doc(path, landscape=True)
    doc.build(story)
    return path, "aging-report.pdf"


def aging_xlsx(outdir, year=None):
    data = core.aging_report(year)
    scope = str(year) if year else core.t("all_years")
    summary = [[b["label"], b["count"], float(b["amount"])] for b in data["buckets"]]
    summary.append([core.t("overdue_total"), data["count"], float(data["total"])])
    detail = [[r.get("party") or "", r.get("contract_no") or "", r.get("unit") or "",
               r.get("due_date") or "", r.get("days_late") or 0, r.get("bucket_label") or "",
               float(r.get("remaining") or 0),
               (r.get("followup") or {}).get("promise_date") or "",
               (r.get("followup") or {}).get("note") or ""]
              for r in data["rows"]]
    sheets = [
        (core.t("aging_report")[:31],
         [core.t("bucket"), core.t("count"), core.t("amount")], summary),
        (core.t("aging_report")[:26] + " 2",
         [core.t("party"), core.t("contract"), core.t("unit"), core.t("due_date"),
          core.t("days_late"), core.t("bucket"), core.t("remaining"),
          core.t("promise_date"), core.t("followup_note")], detail),
    ]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(outdir, f"rento-aging-{stamp}.xlsx")
    core.write_xlsx(path, sheets)
    return path, f"aging-report-{scope}.xlsx"


def workbook_xlsx(outdir):
    sheets = core.build_export_workbook()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(outdir, f"rento-workbook-{stamp}.xlsx")
    core.write_xlsx(path, sheets)
    return path, "rento-workbook.xlsx"


def owner_statement_pdf(outdir, owner_id, period):
    """Owner statement: collected lines, commission, deductions, net payable.

    If a payout was recorded for the period, its frozen deduction lines and
    net are shown; otherwise the live statement totals are shown.
    """
    import json as _json
    _font()
    from reportlab.platypus import Spacer
    stmt = core.owner_statement(owner_id, period)
    owner = stmt["owner"]
    payout = stmt["existing_payouts"][0] if stmt["existing_payouts"] else None
    if payout:
        gross, commission = payout["gross"], payout["commission"]
        deductions, net = payout["deductions"], payout["net"]
        try:
            ded_lines = _json.loads(payout["deduction_lines"] or "[]")
        except ValueError:
            ded_lines = []
    else:
        gross, commission = stmt["gross"], stmt["commission"]
        deductions, net, ded_lines = core.D0, stmt["net"], []
    story = []
    _header(story, f"Rento — {core.t('owner_statement')}",
            f"{owner['name']} · {stmt['period']} · {stmt['from']} — {stmt['to']}")
    kpi_rows = [
        [core.t('gross_collected'), _money(gross)],
        [f"{core.t('commission')} ({core.pct_text(stmt['commission_pct'])}%)", _money(commission)],
    ]
    for line in ded_lines:
        kpi_rows.append([f"{core.t('deduction')}: {line.get('label', '')}",
                         _money(line.get('amount', 0))])
    if deductions and not ded_lines:
        kpi_rows.append([core.t('deductions'), _money(deductions)])
    kpi_rows.append([core.t('net_payable'), _money(net)])
    if payout:
        kpi_rows.append([core.t('status'), core.t_option(payout["status"])])
        kpi_rows.append([core.t('payout_method'), core.t_option(payout["method"])])
        if payout["reference"]:
            kpi_rows.append([core.t('reference'), payout["reference"]])
    story.append(_table([core.t('metric'), core.t('amount')], kpi_rows, [95, 75]))
    story.append(Spacer(1, 8))
    lines = [[p["pay_date"], p["property"] or "", p["unit_no"] or "", p["party"] or "",
              p["contract_no"] or "", p["receipt_no"] or "", core.t_option(p["method"]),
              p["amount"]] for p in stmt["payments"]]
    if lines:
        width = _page_width(True)
        weights = [2.2, 3.0, 1.4, 3.0, 2.2, 2.0, 2.0, 2.6]
        widths = [width * w / sum(weights) for w in weights]
        story.append(_table([core.t('date'), core.t('property'), core.t('unit'),
                             core.t('party'), core.t('contract'), core.t('receipt_no'),
                             core.t('method'), core.t('amount')],
                            lines, widths, money_cols=(7,)))
    path = _out_path(outdir, "owner-statement")
    doc = _doc(path, landscape=True)
    doc.build(story)
    return path, "owner-statement.pdf"
