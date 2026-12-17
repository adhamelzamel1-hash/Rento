"""Local HTTP server for the Rento Android app.

The WebView talks to this server over 127.0.0.1. The same server runs on the
desktop for browser testing (python mobile/server.py).
"""
import argparse
import json
import mimetypes
import os
import posixpath
import re
import secrets
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if REPO not in sys.path:
    sys.path.insert(0, REPO)

import rento_core as core  # noqa: E402
import service as svc  # noqa: E402
import export as exporter  # noqa: E402

SESSIONS = {}
SESSIONS_LOCK = threading.Lock()
SESSION_COOKIE_MAX_AGE = 30 * 24 * 3600


def _sessions_map():
    try:
        m = json.loads(core.setting_get("mobile_sessions", "{}"))
        return m if isinstance(m, dict) else {}
    except ValueError:
        return {}


def _sessions_store(m):
    core.setting_set("mobile_sessions", json.dumps(m))


def _session_create(user_id):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with SESSIONS_LOCK:
        m = {k: v for k, v in _sessions_map().items()
             if isinstance(v, dict) and int(v.get("exp", 0)) > now}
        m[token] = {"uid": user_id, "exp": now + SESSION_COOKIE_MAX_AGE}
        _sessions_store(m)
        SESSIONS[token] = user_id
    return token


def _session_drop(token):
    with SESSIONS_LOCK:
        SESSIONS.pop(token, None)
        m = _sessions_map()
        if m.pop(token, None) is not None:
            _sessions_store(m)

EXPORT_ROOT = os.path.join(HERE, "exports")
WEB_ROOT = os.path.join(HERE, "web")
STATIC_FILES = {"", "index.html", "app.js", "style.css", "manifest.json", "icon.svg",
                "branding/rento-logo-transparent.png", "branding/rento-icon.png",
                "fonts/IBMPlexSansArabic-Regular.ttf", "fonts/IBMPlexSansArabic-Medium.ttf",
                "fonts/IBMPlexSansArabic-SemiBold.ttf", "fonts/IBMPlexSansArabic-Bold.ttf",
                "fonts/OFL.txt"}


class ApiError(svc.ApiError):
    pass


def _user_from_cookie(handler):
    raw = handler.headers.get("Cookie")
    if not raw:
        return None
    cookie = SimpleCookie()
    try:
        cookie.load(raw)
    except Exception:
        return None
    morsel = cookie.get("rento_session")
    if not morsel:
        return None
    token = morsel.value
    with SESSIONS_LOCK:
        user_id = SESSIONS.get(token)
        if not user_id:
            entry = _sessions_map().get(token)
            if isinstance(entry, dict) and int(entry.get("exp", 0)) > int(time.time()):
                user_id = int(entry.get("uid", 0))
                SESSIONS[token] = user_id
    if not user_id:
        return None
    u = core.q1("SELECT * FROM users WHERE id=? AND COALESCE(deleted,0)=0 AND COALESCE(active,1)=1", (user_id,))
    if not u:
        return None
    return {"id": u["id"], "username": u["username"], "name": u["full_name"],
            "role": u["role"], "must_change": bool(u["must_change"])}


class Handler(BaseHTTPRequestHandler):
    server_version = "RentoMobile/3.1"

    # ------------------------------------------------------------ plumbing

    def log_message(self, fmt, *args):
        core.log.info("%s - %s", self.address_string(), fmt % args)

    def _json(self, data, status=200, cookie=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status, message):
        self._json({"error": message}, status)

    def _body(self, max_bytes=2_000_000):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > max_bytes:
            raise ApiError("Payload too large", 413)
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ApiError("Invalid JSON", 400)
        if not isinstance(data, dict):
            raise ApiError("Invalid JSON", 400)
        return data

    def _user(self, required=True):
        user = _user_from_cookie(self)
        if required and not user:
            raise ApiError(core.t("cloud_session_expired"), 401)
        return user

    def _require_admin(self, user):
        if not user or user.get("role") != "admin":
            raise ApiError("Admin only", 403)

    def _require_page(self, user, page):
        allowed = core.ROLE_PAGES.get(user.get("role"), ["dashboard"]) if user else []
        if page not in allowed:
            raise ApiError("Forbidden", 403)

    def _guard_change(self, user):
        if user and user["must_change"]:
            raise ApiError(core.t("must_change_msg") if core.t("must_change_msg") != "must_change_msg"
                           else "Change the initial password first", 403)

    # ------------------------------------------------------------ dispatch

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        parsed = urllib.parse.urlparse(self.path)
        path = posixpath.normpath(parsed.path)
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path.startswith("/api/") or path == "/files":
                self._api(method, path, query)
            elif method == "GET":
                self._static(path)
            else:
                self._error(405, "Method not allowed")
        except svc.ApiError as exc:
            self._error(exc.status, str(exc))
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception:
            core.log.exception("Unhandled API error %s %s", method, path)
            self._error(500, "Internal error")

    # ------------------------------------------------------------ API

    def _api(self, method, path, query):
        # ---- public
        if path == "/api/login" and method == "POST":
            data = self._body()
            if data.get("username"):
                user = svc.login(data.get("username"), data.get("password"))
            else:
                user = svc.login_password(data.get("password"))
            if not user:
                raise ApiError(core.t("cloud_bad_login"), 401)
            token = _session_create(user["id"])
            cookie = (f"rento_session={token}; Path=/; HttpOnly; SameSite=Lax; "
                      f"Max-Age={SESSION_COOKIE_MAX_AGE}")
            self._json({"user": user, "boot": svc.bootstrap()}, cookie=cookie)
            return
        if path == "/api/login_device" and method == "POST":
            data = self._body()
            user = svc.device_key_user(data.get("key"))
            if not user:
                raise ApiError(core.t("cloud_bad_login"), 401)
            token = _session_create(user["id"])
            cookie = (f"rento_session={token}; Path=/; HttpOnly; SameSite=Lax; "
                      f"Max-Age={SESSION_COOKIE_MAX_AGE}")
            self._json({"user": user, "boot": svc.bootstrap()}, cookie=cookie)
            return
        if path == "/api/boot" and method == "GET":
            # Full boot (forms with names, tax/fiscal settings) only with a
            # valid session; anonymous callers get the minimal login boot.
            self._json(svc.bootstrap(public=self._user(required=False) is None))
            return
        if path == "/api/logout" and method == "POST":
            raw = self.headers.get("Cookie") or ""
            m = re.search(r"rento_session=([^;]+)", raw)
            if m:
                _session_drop(m.group(1))
            self._json({"ok": True},
                       cookie="rento_session=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
            return

        if path == "/api/preferences" and method == "POST":
            # Public only so the login screen can switch language/theme.
            # Tax rate and expiry window are admin-only settings.
            data = self._body()
            user = self._user(required=False)
            vat_changed = (data.get("vat_rate") not in (None, "")
                           and str(data.get("vat_rate")).strip() != core.pct_text(core.VAT_RATE_PCT))
            expiry_changed = (data.get("expiry_days") is not None
                              and str(data.get("expiry_days")) != core.setting_get("expiry_days", "30"))
            if vat_changed or expiry_changed:
                self._require_admin(user)
            else:
                # Unchanged sensitive fields (settings form resubmits them)
                # are dropped so non-admins can still save lang/theme.
                data["vat_rate"] = None
                data["expiry_days"] = None
            boot = svc.set_preferences(data.get("lang"), data.get("theme"),
                                       data.get("vat_rate"), data.get("expiry_days"),
                                       public=user is None)
            self._json({"boot": boot})
            return

        user = self._user()

        # ---- session-dependent
        if path == "/api/me" and method == "GET":
            self._json({"user": user})
            return
        if path == "/api/update_check" and method == "GET":
            self._json(svc.update_check())
            return
        if path == "/api/device_key" and method == "POST":
            self._json({"key": svc.device_key_create(user["id"])})
            return
        if path == "/api/device_key/revoke" and method == "POST":
            svc.device_key_revoke(self._body().get("key"))
            self._json({"ok": True})
            return
        if path == "/api/password" and method == "POST":
            data = self._body()
            svc.change_password(user["id"], data.get("old"), data.get("new"))
            self._json({"ok": True})
            return
        self._guard_change(user)

        if path == "/api/dashboard" and method == "GET":
            self._require_page(user, "dashboard")
            raw = query.get("year", [None])[0]
            year = "ALL" if raw == "all" else _int(raw)
            self._json(svc.dashboard(year))
            return
        if path == "/api/collection/payments" and method == "GET":
            self._require_page(user, "payments")
            raw = query.get("year", [None])[0]
            year = "ALL" if raw == "all" else _int(raw)
            self._json(svc.collection_payments(year))
            return
        if path == "/api/balances" and method == "GET":
            self._require_page(user, "live_balances")
            self._json(svc.balances())
            return
        if path == "/api/fiscal-years" and method == "GET":
            self._require_page(user, "fiscal_years")
            self._json({"years": svc.fiscal_years(), "active": core.get_active_year()})
            return
        if path == "/api/active-year" and method == "POST":
            data = self._body()
            if _int(data.get("year")) != core.get_active_year():
                self._require_admin(user)
            self._json({"active": svc.set_active_year(_int(data.get("year")))})
            return
        if path == "/api/reports" and method == "GET":
            self._require_page(user, "reports")
            raw_year = query.get("year", [None])[0]
            self._json(svc.reports(
                query.get("kind", ["summary"])[0],
                _int(query.get("scope", [None])[0]),
                "ALL" if raw_year == "all" else _int(raw_year),
                query.get("from", [""])[0] or None,
                query.get("to", [""])[0] or None))
            return

        if path == "/api/aging" and method == "GET":
            self._require_page(user, "reports")
            raw_year = query.get("year", [None])[0]
            self._json(svc.aging("ALL" if raw_year == "all" else _int(raw_year)))
            return
        if path == "/api/followup" and method == "POST":
            self._require_page(user, "dashboard")
            data = self._body()
            cid = _int(data.get("contract_id"))
            if not cid:
                raise ApiError(core.t("no_data"))
            self._json({"ok": True, "followup": svc.save_followup(cid, data, user["id"])})
            return

        # ---- maintenance tickets
        if path == "/api/tickets" and method == "GET":
            self._require_page(user, "tickets")
            self._json({"tickets": svc.tickets()})
            return
        if path == "/api/tickets" and method == "POST":
            self._require_page(user, "tickets")
            svc.save_ticket(self._body(), user["id"])
            self._json({"ok": True})
            return
        if (m := re.fullmatch(r"/api/tickets/(\d+)", path)):
            self._require_page(user, "tickets")
            if method == "PUT":
                svc.save_ticket(self._body(), user["id"], int(m.group(1)))
            elif method == "DELETE":
                svc.delete_ticket(int(m.group(1)), user["id"])
            else:
                self._error(405, "Method not allowed")
                return
            self._json({"ok": True})
            return

        # ---- import
        if path == "/api/import/preview" and method == "POST":
            self._require_admin(user)
            data = self._body(max_bytes=12_000_000)
            self._json(svc.import_preview(data.get("table"), data.get("filename"), data.get("content_base64")))
            return
        if path == "/api/import/apply" and method == "POST":
            self._require_admin(user)
            data = self._body(max_bytes=12_000_000)
            self._json(svc.import_apply(data.get("table"), data.get("filename"),
                                        data.get("content_base64"), user["id"]))
            return

        # ---- backups
        if path == "/api/backups" and method == "GET":
            self._require_admin(user)
            self._json(svc.backups())
            return
        if path == "/api/backups" and method == "POST":
            self._require_admin(user)
            self._json(svc.create_backup(user["id"]))
            return
        if path == "/api/backups/restore" and method == "POST":
            self._require_admin(user)
            data = self._body()
            result = svc.restore_backup(data.get("name"), user["id"])
            # The restore replaced settings (where sessions live): issue a fresh session.
            cookie = None
            try:
                token = _session_create(user["id"])
                cookie = (f"rento_session={token}; Path=/; HttpOnly; SameSite=Lax; "
                          f"Max-Age={SESSION_COOKIE_MAX_AGE}")
            except Exception:
                pass
            self._json({"ok": True, **result}, cookie=cookie)
            return

        # ---- cloud
        if path == "/api/cloud" and method == "GET":
            self._require_admin(user)
            self._json(svc.cloud_status())
        elif path == "/api/cloud/connect" and method == "POST":
            self._require_admin(user)
            data = self._body()
            self._json(svc.cloud_connect(data.get("url"), data.get("key"),
                                         data.get("email"), data.get("password"),
                                         remember=bool(data.get("remember", True)),
                                         keep=bool(data.get("keep", True))))
        elif path == "/api/cloud/sync" and method == "POST":
            self._require_admin(user)
            self._json(svc.cloud_sync())

        # ---- CRUD
        elif path == "/api/properties" and method == "GET":
            self._require_page(user, "properties")
            self._json(svc.properties())
        elif path == "/api/properties" and method == "POST":
            self._require_page(user, "properties")
            svc.save_property(self._body(), user["id"])
            self._json({"ok": True})
        elif (m := re.fullmatch(r"/api/properties/(\d+)", path)):
            self._require_page(user, "properties")
            self._crud_property(method, int(m.group(1)), user)
        elif path == "/api/units" and method == "GET":
            self._require_page(user, "units")
            self._json(svc.units())
        elif path == "/api/units" and method == "POST":
            self._require_page(user, "units")
            svc.save_unit(self._body(), user["id"])
            self._json({"ok": True})
        elif (m := re.fullmatch(r"/api/units/(\d+)", path)):
            self._require_page(user, "units")
            self._crud_unit(method, int(m.group(1)), user)
        elif path == "/api/tenants" and method == "GET":
            self._require_page(user, "tenants")
            self._json(svc.tenants())
        elif path == "/api/tenants" and method == "POST":
            self._require_page(user, "tenants")
            svc.save_tenant(self._body(), user["id"])
            self._json({"ok": True})
        elif (m := re.fullmatch(r"/api/tenants/(\d+)", path)):
            self._require_page(user, "tenants")
            if method == "GET":
                raw = query.get("year", [None])[0]
                year = "ALL" if raw == "all" else _int(raw)
                self._json(svc.tenant_account(int(m.group(1)), year))
            else:
                self._crud_tenant(method, int(m.group(1)), user)
        elif (m := re.fullmatch(r"/api/tenants/(\d+)/opening", path)) and method == "POST":
            self._require_page(user, "tenants")
            data = self._body()
            svc.set_opening_balance(int(m.group(1)), data.get("amount"), user["id"])
            self._json({"ok": True})
        elif path == "/api/contracts" and method == "GET":
            self._require_page(user, "contracts")
            self._json(svc.contracts())
        elif path == "/api/contracts" and method == "POST":
            self._require_page(user, "contracts")
            cid = svc.save_contract(self._body(), user["id"])
            self._json({"ok": True, "id": cid})
        elif (m := re.fullmatch(r"/api/contracts/(\d+)", path)):
            self._require_page(user, "contracts")
            self._crud_contract(method, int(m.group(1)), user)
        elif (m := re.fullmatch(r"/api/contracts/(\d+)/renew", path)) and method == "POST":
            self._require_page(user, "contracts")
            cid = svc.renew_contract(int(m.group(1)), user["id"])
            self._json({"ok": True, "id": cid})
        elif path == "/api/payments" and method == "GET":
            self._require_page(user, "payments")
            self._json(svc.payments())
        elif path == "/api/payments" and method == "POST":
            self._require_page(user, "payments")
            svc.save_payment(self._body(), user["id"])
            self._json({"ok": True})
        elif (m := re.fullmatch(r"/api/payments/(\d+)", path)):
            self._require_page(user, "payments")
            self._crud_payment(method, int(m.group(1)), user)
        elif (m := re.fullmatch(r"/api/payments/(\d+)/void", path)) and method == "POST":
            self._require_page(user, "payments")
            data = self._body()
            svc.void_payment(int(m.group(1)), data.get("reason"), user["id"])
            self._json({"ok": True})
        elif path == "/api/discounts" and method == "POST":
            self._require_page(user, "payments")
            did = svc.save_discount(self._body(), user["id"])
            self._json({"ok": True, "id": did["id"]})
        elif (m := re.fullmatch(r"/api/discounts/(\d+)/void", path)) and method == "POST":
            self._require_page(user, "payments")
            data = self._body()
            svc.void_discount(int(m.group(1)), data.get("reason"), user["id"])
            self._json({"ok": True})

        # ---- owners & payouts
        elif path == "/api/owners" and method == "GET":
            self._require_page(user, "owners")
            self._json(svc.owners())
        elif path == "/api/owners" and method == "POST":
            self._require_page(user, "owners")
            self._json({"ok": True, "id": svc.save_owner(self._body(), user["id"])})
        elif (m := re.fullmatch(r"/api/owners/(\d+)", path)):
            self._require_page(user, "owners")
            self._crud_owner(method, int(m.group(1)), user)
        elif (m := re.fullmatch(r"/api/owners/(\d+)/statement", path)) and method == "GET":
            self._require_page(user, "owners")
            self._json(svc.owner_statement(int(m.group(1)),
                                           query.get("period", [""])[0]))
        elif (m := re.fullmatch(r"/api/owners/(\d+)/payouts", path)) and method == "GET":
            self._require_page(user, "owners")
            self._json(svc.owner_payouts(int(m.group(1))))
        elif (m := re.fullmatch(r"/api/owners/(\d+)/payouts", path)) and method == "POST":
            self._require_page(user, "owners")
            self._json(svc.record_payout(int(m.group(1)), self._body(), user["id"]))
        elif path == "/api/payouts" and method == "GET":
            self._require_page(user, "owners")
            self._json(svc.owner_payouts())
        elif (m := re.fullmatch(r"/api/payouts/(\d+)/status", path)) and method == "POST":
            self._require_page(user, "owners")
            svc.set_payout_status(int(m.group(1)), self._body().get("status"), user["id"])
            self._json({"ok": True})
        elif (m := re.fullmatch(r"/api/payouts/(\d+)", path)) and method == "DELETE":
            self._require_page(user, "owners")
            svc.delete_payout(int(m.group(1)), user["id"])
            self._json({"ok": True})

        # ---- downloads
        elif path == "/api/export/xlsx" and method == "GET":
            if query.get("kind", [""])[0] == "aging":
                self._require_page(user, "reports")
                year = _int(query.get("year", [None])[0])
                self._send_export(exporter.aging_xlsx(EXPORT_ROOT, year), "xlsx")
            else:
                self._require_admin(user)  # full workbook export
                self._send_export(exporter.workbook_xlsx(EXPORT_ROOT), "xlsx")
        elif path == "/api/export/pdf" and method == "GET":
            kind = query.get("kind", ["contracts"])[0]
            year = _int(query.get("year", [None])[0])
            from_s = query.get("from", [""])[0] or None
            to_s = query.get("to", [""])[0] or None
            ident = _int(query.get("id", [None])[0])
            if kind in ("contracts", "payments", "tenants", "units"):
                self._require_admin(user)  # full table export
                result = exporter.table_pdf(EXPORT_ROOT, kind)
            elif kind == "financial":
                self._require_page(user, "reports")
                result = exporter.financial_summary_pdf(EXPORT_ROOT, year, from_s, to_s)
            elif kind == "tenant-statement" and ident:
                self._require_page(user, "reports")
                result = exporter.tenant_statement_pdf(EXPORT_ROOT, ident, year, from_s, to_s)
            elif kind == "property-statement" and ident:
                self._require_page(user, "reports")
                result = exporter.property_statement_pdf(EXPORT_ROOT, ident, year, from_s, to_s)
            elif kind == "owner-statement" and ident:
                self._require_page(user, "owners")
                result = exporter.owner_statement_pdf(
                    EXPORT_ROOT, ident, query.get("period", [""])[0])
            elif kind == "contract-statement" and ident:
                self._require_page(user, "reports")
                result = exporter.contract_statement_pdf(EXPORT_ROOT, ident)
            elif kind == "aging":
                self._require_page(user, "reports")
                result = exporter.aging_pdf(EXPORT_ROOT, year)
            else:
                raise ApiError("Unknown export")
            self._send_export(result, "pdf")

        # ---- served files (Android share flow)
        elif path == "/files" and method == "GET":
            self._send_export_file(query.get("name", [""])[0])

        else:
            self._error(404, "Not found")

    # ---- small CRUD helpers

    def _crud_property(self, method, pid, user):
        if method == "PUT":
            svc.save_property(self._body(), user["id"], pid)
        elif method == "DELETE":
            svc.delete_property(pid, user["id"])
        else:
            self._error(405, "Method not allowed")
            return
        self._json({"ok": True})

    def _crud_owner(self, method, oid, user):
        if method == "PUT":
            svc.save_owner(self._body(), user["id"], oid)
        elif method == "DELETE":
            svc.delete_owner(oid, user["id"])
        else:
            self._error(405, "Method not allowed")
            return
        self._json({"ok": True})

    def _crud_unit(self, method, uid, user):
        if method == "PUT":
            svc.save_unit(self._body(), user["id"], uid)
        elif method == "DELETE":
            svc.delete_unit(uid, user["id"])
        else:
            self._error(405, "Method not allowed")
            return
        self._json({"ok": True})

    def _crud_tenant(self, method, tid, user):
        if method == "PUT":
            svc.save_tenant(self._body(), user["id"], tid)
        elif method == "DELETE":
            svc.delete_tenant(tid, user["id"])
        else:
            self._error(405, "Method not allowed")
            return
        self._json({"ok": True})

    def _crud_contract(self, method, cid, user):
        if method == "GET":
            self._json(svc.contract_detail(cid))
        elif method == "PUT":
            svc.save_contract(self._body(), user["id"], cid)
            self._json({"ok": True})
        elif method == "DELETE":
            svc.delete_contract(cid, user["id"])
            self._json({"ok": True})
        else:
            self._error(405, "Method not allowed")

    def _crud_payment(self, method, pid, user):
        if method == "PUT":
            svc.save_payment(self._body(), user["id"], pid)
            self._json({"ok": True})
        elif method == "DELETE":
            raise ApiError(core.t("voided_no_edit"))
        else:
            self._error(405, "Method not allowed")

    # ---- files

    def _send_export(self, result, kind):
        path, filename = result
        with open(path, "rb") as f:
            data = f.read()
        ctype = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if kind == "xlsx"
                 else "application/pdf")
        ascii_name = re.sub(r"[^A-Za-z0-9._-]", "-", filename) or f"rento.{kind}"
        quoted = urllib.parse.quote(filename)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition",
                         f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quoted}")
        self.end_headers()
        self.wfile.write(data)

    def _send_export_file(self, name):
        safe = os.path.basename(name)
        path = os.path.join(EXPORT_ROOT, safe)
        if not safe or not os.path.isfile(path):
            self._error(404, "Not found")
            return
        with open(path, "rb") as f:
            data = f.read()
        ctype = mimetypes.guess_type(safe)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---- static UI

    def _static(self, path):
        name = path.lstrip("/") or "index.html"
        if name not in STATIC_FILES:
            self._error(404, "Not found")
            return
        full = os.path.join(WEB_ROOT, name)
        if not os.path.isfile(full):
            self._error(404, "Not found")
            return
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if name.endswith(".ttf"):
            ctype = "font/ttf"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)


def _int(value):
    if value in (None, "", "null"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def make_server(db_path, host="127.0.0.1", port=8765):
    svc.setup(db_path)
    try:
        core.auto_backup()
    except Exception:
        core.log.exception("Startup backup failed")
    os.makedirs(EXPORT_ROOT, exist_ok=True)
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    return httpd


def main():
    parser = argparse.ArgumentParser(description="Rento mobile dev server")
    parser.add_argument("--db", default=os.path.join(REPO, "rpms.db"))
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    httpd = make_server(args.db, args.host, args.port)
    url = f"http://{args.host}:{args.port}/"
    core.log.info("Rento mobile server on %s (db=%s)", url, os.path.abspath(args.db))
    print(f"Rento mobile server: {url}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
