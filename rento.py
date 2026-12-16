"""Rento Desktop - UI layer (Tkinter).

Kept for the Windows desktop app. All accounting logic, database access and
export helpers live in rento_core.py, which also runs inside the Android app.
"""
import tkinter as tk
import tkinter.font as tkfont
import tempfile
from tkinter import ttk, messagebox, filedialog, simpledialog

try:
    from tkcalendar import DateEntry
    HAS_CALENDAR = True
except ImportError:
    HAS_CALENDAR = False

import rento_core
from rento_core import *
from rento_core import _parse_sort_key

UI_OK = "#15803D"
UI_WARN = "#B45309"
UI_DANGER = "#B91C1C"
DESKTOP_VERSION = "4.1.4"


def sync_runtime_settings():
    global CURRENT_LANG, CURRENT_CURRENCY, CURRENT_FONT_SIZE, CURRENT_THEME, TH, VAT_RATE_PCT
    CURRENT_LANG = rento_core.CURRENT_LANG
    CURRENT_CURRENCY = rento_core.CURRENT_CURRENCY
    CURRENT_FONT_SIZE = rento_core.CURRENT_FONT_SIZE
    CURRENT_THEME = rento_core.CURRENT_THEME
    TH = rento_core.TH
    VAT_RATE_PCT = rento_core.VAT_RATE_PCT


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

        navy = TH.get("navy", "#0F1E3D"); gold = TH.get("gold", "#C9A227")
        gold_soft = TH.get("gold_soft", "#E6C766")
        brand = tk.Frame(root, bg=navy, width=int(width * 0.42))
        brand.pack(side=edge, fill="y")
        brand.pack_propagate(False)
        title = tk.Frame(brand, bg=navy)
        title.pack(expand=True, fill="x", padx=28)
        tk.Label(title, text="RENTO", bg=navy, fg="#FFFFFF",
                 font=("Segoe UI", 36, "bold")).pack(anchor=anchor)
        tk.Label(title, text="إدارة العقارات والإيجارات" if arabic else "Property & rent management",
                 bg=navy, fg=gold_soft, font=("Segoe UI", 12)).pack(anchor=anchor, pady=(4, 18))
        tk.Frame(title, bg=gold, width=42, height=3).pack(anchor=anchor)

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
        tk.Button(form, text=t("login"), command=self.login, bg=navy, fg="white",
                  activebackground=TH.get("navy_soft", "#1B2F5B"), activeforeground="white", bd=0,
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
        # Login hands us a sqlite3.Row; normalize so .get() works everywhere.
        self.user = dict(user) if user is not None else {}
        root.title(f"RENTO 4 - {self.user['full_name']}")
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
        navy = TH.get("navy", "#0F1E3D"); navy_soft = TH.get("navy_soft", "#1B2F5B")
        gold = TH.get("gold", "#C9A227"); gold_soft = TH.get("gold_soft", "#E6C766")
        top = tk.Frame(root, bg=navy, padx=24, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="RENTO", fg="#FFFFFF", bg=navy,
                 font=("Segoe UI", 18, "bold")).pack(side=edge)
        tk.Frame(top, bg=gold, width=4, height=22).pack(side=edge, padx=(0, 10))
        account = tk.Menubutton(top, text=f"{user['full_name']}  ▾", bg=navy_soft, fg="white",
                                activebackground=blend_color(navy_soft, "#FFFFFF", 0.14), activeforeground="white",
                                bd=0, padx=12, pady=6, font=("Segoe UI", 10))
        account.pack(side=opposite)
        account_menu = tk.Menu(account, tearoff=0)
        account_menu.add_command(label=t("logout"), command=self.logout)
        account_menu.add_command(label=t("exit_app"), command=self.exit_app)
        account.configure(menu=account_menu)
        self.btn_fullscreen = tk.Button(top, command=self.toggle_fullscreen, bd=0,
                                        bg=navy_soft, fg="#FFFFFF", activebackground=gold, activeforeground=navy,
                                        padx=10, pady=5, font=("Segoe UI", 9))
        self.btn_fullscreen.pack(side=opposite, padx=8)
        self._update_fullscreen_btn()
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self._leave_fullscreen)
        self.clock_date_lbl = tk.Label(top, bg=navy, fg=gold_soft, font=("Segoe UI", 9))
        self.clock_date_lbl.pack(side=opposite, padx=8)

        primary_pages = [
            ("dashboard", t("dashboard"), self.dashboard),
            ("properties", t("properties"), self.properties),
            ("tenants", t("tenants"), self.tenants),
            ("contracts", t("contracts"), self.contracts),
            ("payments", t("payments"), self.payments),
            ("reports", t("reports"), self.reports),
        ]
        more_pages = [
            ("units", t("units"), self.units),
            ("live_balances", t("live_balances"), self.live_balances),
            ("installments", t("installments"), self.installments_ui),
            ("fiscal_years", t("fiscal_years"), self.fiscal_years_ui),
            ("tickets", t("tickets"), self.tickets),
            ("settings", t("settings"), self.settings),
            ("cloud", t("cloud_sync"), self.cloud_sync_ui),
            ("audit_logs", t("audit_logs"), self.audit_logs_ui),
            ("users", t("users"), self.users),
        ]
        allowed = ROLE_PAGES.get(user["role"], ["dashboard"])
        if "cloud" in allowed:
            self.cloud_status_btn = tk.Button(top, command=self.cloud_sync_ui, bd=0,
                                              padx=8, pady=4, font=("Segoe UI", 9))
            self.cloud_status_btn.pack(side=opposite, padx=4)
        self._tick_clock()

        bar = tk.Frame(root, bg=TH["panel"], padx=20)
        bar.pack(fill="x")
        self.content = tk.Frame(root, bg=TH["bg"])
        self.content.pack(fill="both", expand=True)
        self.menu_buttons = {}
        self.nav_pages = {}
        self.primary_buttons = {}
        self.more_titles = {}
        self.more_label = t("more_menu")
        self.current_page = "dashboard"
        nav_font = ("Segoe UI", get_font_size(10), "bold")
        for key, title, command in primary_pages:
            if key not in allowed:
                continue
            btn = tk.Button(bar, text=title, command=command, bg=TH["panel"], fg=TH["text"],
                            activebackground=TH["btn2"], activeforeground=TH["text"], bd=0,
                            padx=14, pady=10, font=nav_font, cursor="hand2")
            btn.pack(side=edge)
            self.primary_buttons[key] = btn
            self.menu_buttons[key] = btn
            self.nav_pages[key] = "primary"
        more_allowed = [(key, title, command) for key, title, command in more_pages if key in allowed]
        self.more_btn = None
        if more_allowed:
            self.more_btn = tk.Menubutton(bar, text=f"{self.more_label}  ▾", bg=TH["panel"], fg=TH["text"],
                                          activebackground=TH["btn2"], activeforeground=TH["text"], bd=0,
                                          padx=14, pady=10, font=nav_font, cursor="hand2", indicatoron=0)
            more_menu = tk.Menu(self.more_btn, tearoff=0, bg=TH["card"], fg=TH["text"],
                                activebackground=TH["accent"], activeforeground="white",
                                font=("Segoe UI", get_font_size(10)), bd=0)
            for key, title, command in more_allowed:
                more_menu.add_command(label=title, command=command)
                self.menu_buttons[key] = None
                self.nav_pages[key] = "more"
                self.more_titles[key] = title
            self.more_btn.configure(menu=more_menu)
            self.more_btn.pack(side=edge)

        self.dashboard()

        self._exiting = False
        self._auto_sync_job = None
        self._auto_sync_last = time.monotonic()
        root._rpms_auto_sync_app = self
        root.protocol("WM_DELETE_WINDOW", self.exit_app)
        self._schedule_auto_sync()

    def set_active_page(self, key):
        self.current_page = key
        navy = TH.get("navy", "#0F1E3D"); gold = TH.get("gold", "#C9A227")
        for page, button in self.primary_buttons.items():
            active = page == key
            button.configure(bg=gold if active else TH["panel"],
                             fg=navy if active else TH["text"])
        if self.more_btn is not None:
            title = self.more_titles.get(key)
            if title:
                self.more_btn.configure(text=f"{self.more_label}: {title}  ▾", bg=gold, fg=navy)
            else:
                self.more_btn.configure(text=f"{self.more_label}  ▾", bg=TH["panel"], fg=TH["text"])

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
            navy = TH.get("navy", "#0F1E3D"); navy_soft = TH.get("navy_soft", "#1B2F5B")
            gold = TH.get("gold", "#C9A227")
            if self.fullscreen:
                self.btn_fullscreen.config(text=t("windowed"), bg=gold, fg=navy)
            else:
                self.btn_fullscreen.config(text=t("fullscreen"), bg=navy_soft, fg="#FFFFFF")
        except tk.TclError:
            pass

    def _fs_hover(self, event=None):
        try:
            navy = TH.get("navy", "#0F1E3D")
            navy_soft = TH.get("navy_soft", "#1B2F5B"); gold = TH.get("gold", "#C9A227")
            self.btn_fullscreen.config(bg=gold if self.fullscreen else blend_color(navy_soft, "#FFFFFF", 0.14),
                                       fg=navy if self.fullscreen else "#FFFFFF")
        except tk.TclError:
            pass

    def _fs_leave(self, event=None):
        try:
            self._update_fullscreen_btn()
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

    def kpi_strip(self, parent, cards):
        """Compact single-row metric strip; returns the value labels in the same order."""
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        anchor = "e" if arabic else "w"
        strip = tk.Frame(parent, bg=TH["bg"])
        strip.kpi_strip = True
        strip.pack(fill="x", padx=30, pady=(0, 8))
        border = TH.get("card_border", TH["border"])
        n = len(cards)
        labels = []
        for i, (label, value, color) in enumerate(cards):
            col = (n - 1 - i) if arabic else i
            strip.grid_columnconfigure(col, weight=1, uniform="kpi")
            card = tk.Frame(strip, bg=TH["card"], padx=10, pady=5,
                            highlightbackground=border, highlightthickness=1)
            card.grid(row=0, column=col, sticky="nsew", padx=3)
            tk.Frame(card, bg=color, width=4).pack(side=side, fill="y", padx=(0, 8))
            texts = tk.Frame(card, bg=TH["card"])
            texts.pack(side=side, fill="x", expand=True)
            tk.Label(texts, text=label, bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(8))).pack(anchor=anchor)
            val = tk.Label(texts, text=value, bg=TH["card"], fg=TH["text"],
                           font=("Segoe UI", get_font_size(11), "bold"))
            val.pack(anchor=anchor)
            labels.append(val)
        return labels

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

    def make_table(self, title, columns, rows, on_add=None, on_edit=None, on_delete=None, extra_tree=None, delete_label=None, add_label=None, toolbar_extra=None, kpis=None):
        self.clear()
        self.header(title)
        if kpis:
            self.kpi_strip(self.content, kpis)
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
    def open_collected(self, year):
        cp = collection_payments(year)
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        win = tk.Toplevel(self.root)
        win.title(f"{t('rent_collected')} · {cp['period']}")
        win.configure(bg=TH["bg"]); win.transient(self.root)
        center_window(win, min(980, win.winfo_screenwidth() - 100), min(620, win.winfo_screenheight() - 140))
        win.minsize(560, 380)
        top = tk.Frame(win, bg=TH["bg"], padx=16, pady=12); top.pack(fill="x")
        tk.Label(top, text=t("rent_collected"), bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(15), "bold")).pack(side=side)
        tk.Label(top, text=f"  📅 {cp['period']}", bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10))).pack(side=side)
        tk.Label(top, text=f"{fmt_money(cp['total'])} · {len(cp['rows'])}", bg=TH["bg"],
                 fg=TH.get("navy", "#0F1E3D"), font=("Segoe UI", get_font_size(12), "bold")).pack(side=opposite)
        if not cp["rows"]:
            tk.Label(win, text=t("no_payments_period"), bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(pady=24)
        wrap = tk.Frame(win, bg=TH["card"], highlightbackground=TH["card_border"], highlightthickness=1)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        cols = ("pay_date", "contract", "party", "unit", "amount", "method", "receipt")
        heads = {"pay_date": t("date"), "contract": t("contract"), "party": t("party"), "unit": t("unit"),
                 "amount": t("amount"), "method": t("method"), "receipt": t("receipt_no")}
        widths = {"pay_date": 95, "contract": 100, "party": 170, "unit": 160, "amount": 105, "method": 100, "receipt": 95}
        tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse",
                            displaycolumns=cols[::-1] if arabic else cols)
        for c in cols:
            tree.heading(c, text=heads[c])
            tree.column(c, width=widths[c], anchor="e" if c == "amount" else "center")
        tree.tag_configure("oddrow", background=TH["card"])
        tree.tag_configure("evenrow", background=blend_color(TH["accent"], TH["card"], 0.035))
        for i, r in enumerate(cp["rows"]):
            tree.insert("", "end", tags=("evenrow" if i % 2 else "oddrow",),
                        values=(r["pay_date"], r["contract_no"], r["party"], r["unit"] or "—",
                                fmt_money(r["amount"]), r["method_label"], r["receipt_no"] or "—"))
        self.enable_tree_sorting(tree)
        self.table_shell(wrap, tree)
        tk.Label(win, text=("لا تشمل الدفعات الملغاة وعقود المصروفات" if arabic
                            else "Excludes voided payments and expense contracts"),
                 bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(9))).pack(pady=(0, 8))
        win.bind("<Escape>", lambda e: win.destroy())
        self._collected_win = win
        return win

    def remind_whatsapp(self, row, wa_text=None):
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        far = "left" if arabic else "right"
        anchor = "e" if arabic else "w"
        number = (row.get("wa") or "").strip()
        if not wa_usable(number):
            messagebox.showinfo(t("wa_reminder_title"), t("no_wa_number"), parent=self.root)
            return None
        text = wa_text or row.get("wa_text") or reminder_message(row)
        win = tk.Toplevel(self.root)
        win.title(f"{t('wa_reminder_title')} · {row.get('party') or ''}")
        win.configure(bg=TH["panel"]); win.transient(self.root); win.grab_set()
        center_window(win, min(640, win.winfo_screenwidth() - 100), min(540, win.winfo_screenheight() - 140))
        win.minsize(420, 380)
        head = tk.Frame(win, bg=TH["panel"], padx=18, pady=12); head.pack(fill="x")
        tk.Label(head, text=row.get("party") or "—", bg=TH["panel"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(14), "bold")).pack(anchor=anchor)
        meta = " · ".join(x for x in (row.get("contract_no"), row.get("unit") or "—") if x)
        tk.Label(head, text=meta, bg=TH["panel"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10))).pack(anchor=anchor)
        info = tk.Frame(win, bg=TH["panel"], padx=18); info.pack(fill="x")
        tk.Label(info, text=f"{t('remaining')}: {fmt_money(D(row.get('remaining') or 0))}   ·   "
                            f"{t('due_date')}: {row.get('due_date') or '—'}",
                 bg=TH["panel"], fg=TH["text"], font=("Segoe UI", get_font_size(10), "bold")).pack(anchor=anchor)
        tk.Label(info, text=f"{t('phone')}: {wa_display(number)}", bg=TH["panel"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10))).pack(anchor=anchor, pady=(2, 0))
        tk.Label(win, text=t("wa_reminder_hint"), bg=TH["panel"], fg=TH["muted"], wraplength=560,
                 justify=("right" if arabic else "left"), font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=18, pady=(8, 4))
        txt = tk.Text(win, height=8, wrap="word", font=("Segoe UI", get_font_size(10)),
                      bg=TH["input"], fg=TH["text"], insertbackground=TH["text"], bd=0,
                      highlightthickness=1, highlightbackground=TH.get("input_border", "#2E3F5B"),
                      padx=8, pady=6)
        if arabic:
            txt.tag_configure("rtl", justify="right")
        txt.insert("1.0", text)
        if arabic:
            txt.tag_add("rtl", "1.0", "end")
        txt.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        foot = tk.Frame(win, bg=TH["panel"]); foot.pack(fill="x", padx=18, pady=(0, 14))
        def open_wa():
            body = txt.get("1.0", "end").strip()
            if not body:
                messagebox.showwarning(t("wa_reminder_title"), t("message_required"), parent=win); return
            url = whatsapp_url(number, body)
            try:
                opened = webbrowser.open(url, new=2)
            except Exception:
                log.exception("Opening WhatsApp failed for %s", number)
                opened = False
            if not opened:
                messagebox.showerror(t("wa_reminder_title"), t("whatsapp_missing"), parent=win); return
            win.destroy()
        tk.Button(foot, text=t("open_whatsapp"), command=open_wa, bg=TH.get("navy", "#0F1E3D"), fg="white",
                  activebackground=TH.get("navy_soft", "#1B2F5B"), activeforeground="white", bd=0,
                  padx=20, pady=7, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side)
        tk.Button(foot, text=t("cancel"), command=win.destroy, bg=TH["btn2"], fg=TH["text"], bd=0,
                  padx=18, pady=7, font=("Segoe UI", get_font_size(10)), cursor="hand2").pack(side=far, padx=6)
        win.bind("<Escape>", lambda e: win.destroy())
        self._reminder_win = win
        return win

    def _payment_form_fields(self):
        return [field for field in self.payment_fields([])[1:] if field["key"] not in ("contract_id", "due_date")]

    def collect_dashboard_payment(self, row, after=None):
        balance = D(row["remaining"])
        fields = self._payment_form_fields()
        due_text = row.get("due_date") or "—"

        def preview(data):
            try: amount = D(collection_payment_amount(data["amount"]))
            except Exception: amount = D0
            valid = D0 < amount <= balance
            return [
                (t("due_date"), due_text, TH["text"]),
                (t("remaining"), fmt_money(balance), TH["text"]),
                (t("remaining_after"), fmt_money(balance - amount) if valid else "—",
                 TH.get("navy", TH["accent"]) if valid else UI_DANGER),
            ]

        def save(data):
            data.update(contract_id=row["contract_id"], due_date=row["due_date"] or "")
            save_payment_record(data, self.user["id"], installment_seq=row["seq"],
                                expected_remaining=balance)
            self.root.after_idle(after or self.dashboard)

        title = t("record_payment")
        self.open_form(f"{title} · {row['party']} · {row['contract_no']}", fields,
                       {"amount": str(balance), "method": "نقدي", "pay_date": today_s()},
                       save, summary_fn=preview)

    def collect_opening_payment(self, acc, after=None):
        balance = D(acc["opening_overdue"])
        contract_id = acc.get("carrier_contract_id")
        fields = self._payment_form_fields()

        def preview(data):
            try: amount = D(collection_payment_amount(data["amount"]))
            except Exception: amount = D0
            valid = D0 < amount <= balance
            return [
                (t("opening_balance_due"), fmt_money(balance), TH["text"]),
                (t("remaining_after"), fmt_money(balance - amount) if valid else "—",
                 TH.get("navy", TH["accent"]) if valid else UI_DANGER),
            ]

        def save(data):
            data.update(contract_id=contract_id, due_date="")
            save_payment_record(data, self.user["id"])
            self.root.after_idle(after or self.dashboard)

        title = t("record_payment")
        self.open_form(f"{title} · {acc['name']}", fields,
                       {"amount": str(balance), "method": "نقدي", "pay_date": today_s()},
                       save, summary_fn=preview)

    def tenant_account(self, tenant_id, year=None):
        self.set_active_page("tenants")
        self.clear()
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        anc = "e" if arabic else "w"
        navy = TH.get("navy", "#0F1E3D"); navy_soft = TH.get("navy_soft", "#1B2F5B")
        gold = TH.get("gold", "#C9A227"); gold_soft = TH.get("gold_soft", "#E6C766")
        years = fiscal_years_list()
        year_opts = [(t("all_years"), None)] + [(str(r["year"]), r["year"]) for r in years]
        valid_years = {value for _, value in year_opts}
        if year is None:
            if getattr(self, "_acct_tenant", None) == tenant_id and hasattr(self, "_acct_year"):
                year = self._acct_year
            else:
                year = get_active_year()
        if year not in valid_years:
            year = None
        self._acct_tenant = tenant_id
        self._acct_year = year
        acc = rento_core.tenant_account(tenant_id, year)
        bal = acc["balance"]
        page = self.scroll_page()

        head = tk.Frame(page, bg=TH["bg"]); head.pack(fill="x", pady=(0, 10))
        tk.Button(head, text=f"→ {t('back')}", command=self.tenants, bg=TH["btn2"], fg=TH["text"],
                  bd=0, padx=12, pady=6, font=("Segoe UI", get_font_size(10), "bold"),
                  cursor="hand2").pack(side=side)
        title_box = tk.Frame(head, bg=TH["bg"]); title_box.pack(side=side, padx=10)
        tk.Label(title_box, text=acc["name"], bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(18), "bold")).pack(anchor=anc)
        tk.Label(title_box, text=f"{t('tenant_account')} · {t('phone')}: {acc['phone'] or '—'}",
                 bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(10))).pack(anchor=anc)
        year_box = tk.Frame(head, bg=TH["bg"]); year_box.pack(side=opposite)
        tk.Label(year_box, text=f"{t('year')}:", bg=TH["bg"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(10), "bold")).pack(side=side, padx=(0, 6))
        idx = next((i for i, (_, value) in enumerate(year_opts) if value == year), 0)
        cmb_year = ttk.Combobox(year_box, values=[label for label, _ in year_opts], state="readonly",
                                width=12, font=("Segoe UI", get_font_size(10)))
        cmb_year.current(idx); cmb_year.pack(side=side)

        card = tk.Frame(page, bg=navy, padx=18, pady=14); card.pack(fill="x", pady=(0, 10))
        tk.Label(card, text=f"{t('account_current_balance')} · {acc['period']}", bg=navy, fg=gold_soft,
                 font=("Segoe UI", get_font_size(10), "bold")).pack(anchor=anc)
        tk.Label(card, text=fmt_money(bal["remaining"]), bg=navy, fg="#FFFFFF",
                 font=("Segoe UI", get_font_size(23), "bold")).pack(anchor=anc, pady=(2, 8))
        stats = tk.Frame(card, bg=navy); stats.pack(fill="x")
        stat_items = [(t("total"), fmt_money(bal["total"])), (t("paid"), fmt_money(bal["paid"])),
                      (t("overdue"), fmt_money(bal["overdue"]))]
        if bal["credit"] > D("0.005"):
            stat_items.append((t("credit"), fmt_money(bal["credit"])))
        if acc["has_opening"]:
            stat_items.append((t("opening_balance_label"), fmt_money(acc["opening_balance"])))
        for i, (label, value) in enumerate(stat_items):
            col = i if arabic else len(stat_items) - 1 - i
            box = tk.Frame(stats, bg=navy); box.grid(row=0, column=col, sticky="nsew", padx=(0, 18))
            tk.Label(box, text=label, bg=navy, fg=gold_soft, font=("Segoe UI", get_font_size(9))).pack(anchor="e" if arabic else "w")
            tk.Label(box, text=value, bg=navy, fg="#FFFFFF", font=("Segoe UI", get_font_size(11), "bold")).pack(anchor="e" if arabic else "w")

        first_collect = next((i for i in acc["installments"] if i["can_collect"] and not i["expense"]), None)
        can_pay = "payments" in self.menu_buttons
        actions = tk.Frame(page, bg=TH["bg"]); actions.pack(fill="x", pady=(0, 8))

        def record():
            if not can_pay:
                return
            if first_collect is not None:
                row = {**first_collect, "party": acc["name"], "kind": "installment"}
                self.collect_dashboard_payment(row, after=lambda: self.tenant_account(tenant_id, year))
            elif acc["opening_overdue"] > D("0.005") and acc.get("carrier_contract_id"):
                self.collect_opening_payment(acc, after=lambda: self.tenant_account(tenant_id, year))
            else:
                messagebox.showinfo(t("tenant_account"), t("no_collectable"), parent=self.root)

        def remind():
            if not acc["wa"]:
                messagebox.showinfo(t("wa_reminder_title"), t("no_wa_number"), parent=self.root); return
            overdue_inst = next((i for i in acc["installments"] if i["overdue"] and not i["expense"] and i["wa_text"]), None)
            if overdue_inst:
                self.remind_whatsapp({**overdue_inst, "party": acc["name"], "kind": "installment", "wa": acc["wa"]},
                                     wa_text=overdue_inst["wa_text"])
            elif acc["opening_wa_text"]:
                carrier = next((c for c in acc["contracts"] if c["id"] == acc.get("carrier_contract_id")), {})
                self.remind_whatsapp({"kind": "opening", "party": acc["name"], "wa": acc["wa"],
                                      "remaining": acc["opening_overdue"], "due_date": "",
                                      "contract_no": carrier.get("contract_no", ""), "unit": carrier.get("unit", "")},
                                     wa_text=acc["opening_wa_text"])
            else:
                open_inst = next((i for i in acc["installments"] if i["remaining"] > D("0.005") and not i["expense"]), None)
                if open_inst:
                    self.remind_whatsapp({**open_inst, "party": acc["name"], "kind": "installment", "wa": acc["wa"]})
                else:
                    messagebox.showinfo(t("wa_reminder_title"), t("no_dues"), parent=self.root)

        tk.Button(actions, text=f"💵 {t('record_payment')}", command=record,
                  bg=navy, fg="white", activebackground=navy_soft, activeforeground="white",
                  disabledforeground=TH["muted"], state="normal" if can_pay else "disabled",
                  bd=0, padx=16, pady=7, font=("Segoe UI", get_font_size(10), "bold"),
                  cursor="hand2").pack(side=side, padx=(0, 6))
        tk.Button(actions, text=("📄 " + ("تصدير كشف الحساب" if arabic else "Export statement")),
                  command=lambda: self.export_tenant_statement_pdf(tenant_id),
                  bg=TH["btn2"], fg=TH["text"], bd=0, padx=16, pady=7,
                  font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)
        tk.Button(actions, text=f"💬 {t('remind_whatsapp')}", command=remind,
                  bg=TH["btn2"], fg=TH["text"], bd=0, padx=16, pady=7,
                  font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)
        hint_txt = ""
        if acc["opening_overdue"] > D("0.005") and first_collect is None:
            hint_txt = t("opening_balance_due")
        elif first_collect is not None:
            hint_txt = "يُسدد أقدم قسط مفتوح أولاً" if arabic else "Collect the oldest unpaid installment first"
        if hint_txt:
            tk.Label(page, text=hint_txt, bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9))).pack(anchor=anc, pady=(0, 8))

        # Contracts
        contracts_card = tk.Frame(page, bg=TH["card"], highlightbackground=TH["card_border"], highlightthickness=1)
        contracts_card.pack(fill="x", pady=(0, 10))
        ch = tk.Frame(contracts_card, bg=TH["card"]); ch.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(ch, text=f"{t('contracts')} ({len(acc['contracts'])})", bg=TH["card"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)
        if acc["contracts"]:
            ccols = ("contract", "type", "unit", "period", "total", "paid", "remaining", "overdue", "status")
            cheads = {"contract": t("contract"), "type": t("type"), "unit": t("unit"), "period": t("period"),
                      "total": t("total_after_vat"), "paid": t("paid"), "remaining": t("remaining"),
                      "overdue": t("overdue"), "status": t("status")}
            cw = {"contract": 95, "type": 85, "unit": 140, "period": 165, "total": 95, "paid": 90,
                  "remaining": 95, "overdue": 90, "status": 85}
            cwrap = tk.Frame(contracts_card, bg=TH["card"]); cwrap.pack(fill="x", padx=12, pady=(0, 10))
            ctree = ttk.Treeview(cwrap, columns=ccols, show="headings", selectmode="browse",
                                 height=min(8, max(2, len(acc["contracts"]))),
                                 displaycolumns=ccols[::-1] if arabic else ccols)
            for c in ccols:
                ctree.heading(c, text=cheads[c], anchor="e" if arabic and c == "unit" else "center")
                ctree.column(c, width=cw[c], anchor="center")
            ctree.tag_configure("oddrow", background=TH["card"])
            ctree.tag_configure("evenrow", background=blend_color(TH["accent"], TH["card"], 0.035))
            ctree.tag_configure("due", foreground=UI_DANGER)
            for i, c in enumerate(acc["contracts"]):
                tags = ["evenrow" if i % 2 else "oddrow"]
                if c["overdue"] > D("0.005"):
                    tags.append("due")
                ctree.insert("", "end", tags=tuple(tags), values=(
                    c["contract_no"], c["type_label"], c["unit"] or "—",
                    f"{c['start_date'] or '—'} → {c['end_date'] or '—'}", fmt_money(c["total"]),
                    fmt_money(c["paid"]), fmt_money(c["remaining"]), fmt_money(c["overdue"]), c["status_label"]))
            self.enable_tree_sorting(ctree)
            self.table_shell(cwrap, ctree)

        # Timeline: installments + payments chronologically
        tl_card = tk.Frame(page, bg=TH["card"], highlightbackground=TH["card_border"], highlightthickness=1)
        tl_card.pack(fill="x", pady=(0, 10))
        th = tk.Frame(tl_card, bg=TH["card"]); th.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(th, text=t("timeline"), bg=TH["card"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(11), "bold")).pack(side=side)
        entries = []
        if acc["has_opening"]:
            carrier = next((c for c in acc["contracts"] if c["id"] == acc.get("carrier_contract_id")), {})
            entries.append({"sort": ("0000-00-00", 0, "", 0), "date": "—", "kind": t("opening_balance_label"),
                            "contract": carrier.get("contract_no", "—"),
                            "detail": "رصيد مستحق قبل بداية العقود" if arabic else "Balance due from before the contracts",
                            "amount": fmt_money(acc["opening_balance"]),
                            "status": t("overdue") if acc["opening_overdue"] > D("0.005") else t("paid"),
                            "state": "overdue" if acc["opening_overdue"] > D("0.005") else "paid"})
        for inst in acc["installments"]:
            paid = D(inst["paid"])
            if inst["status"] == "paid":
                label, state = t("inst_paid"), "paid"
            elif inst["overdue"] and paid > D("0.005"):
                label, state = f"{t('inst_overdue')} · {t('inst_partial')}", "overdue"
            elif inst["overdue"]:
                label, state = t("inst_overdue"), "overdue"
            elif paid > D("0.005"):
                label, state = t("inst_partial"), "partial"
            else:
                label, state = t("inst_upcoming"), "upcoming"
            if inst["expense"]:
                label = f"{label} · {t('expense_contract_label')}"
            detail = f"{t('invoice_installment')} #{inst['seq']}"
            if paid > D("0.005"):
                detail += f" · {t('paid')} {fmt_money(paid)}"
            detail += f" · {t('remaining')} {fmt_money(inst['remaining'])}"
            entries.append({"sort": (inst["due_date"] or "9999-12-31", 0, inst["contract_no"], inst["seq"] or 0),
                            "date": inst["due_date"] or "—", "kind": t("invoice_installment"),
                            "contract": inst["contract_no"], "detail": detail,
                            "amount": fmt_money(inst["amount"]), "status": label, "state": state})
        for p in acc["payments"]:
            state = "voided" if p["voided"] else "payment"
            status = t("active_status")
            detail = f"{t('payment_receipt')} {p['receipt_no'] or '—'} · {p['method_label']}"
            if p["voided"]:
                status = t("voided_status")
                detail = f"{t('voided_status')}: {p['void_reason'] or '—'} · {detail}"
            entries.append({"sort": (p["pay_date"] or "9999-12-31", 1, p["contract_no"], p["id"]),
                            "date": p["pay_date"] or "—", "kind": t("payment_receipt"),
                            "contract": p["contract_no"], "detail": detail,
                            "amount": fmt_money(p["amount"]), "status": status, "state": state})
        entries.sort(key=lambda item: item["sort"])
        if not entries:
            tk.Label(tl_card, text=t("no_data"), bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(anchor=anc, padx=12, pady=(0, 12))
        else:
            tcols = ("date", "kind", "contract", "detail", "amount", "status")
            theads = {"date": t("date"), "kind": t("type"), "contract": t("contract"), "detail": t("details"),
                      "amount": t("amount"), "status": t("status")}
            tw = {"date": 95, "kind": 95, "contract": 95, "detail": 330, "amount": 100, "status": 150}
            twrap = tk.Frame(tl_card, bg=TH["card"]); twrap.pack(fill="x", padx=12, pady=(0, 10))
            ttree = ttk.Treeview(twrap, columns=tcols, show="headings", selectmode="browse",
                                 height=min(16, max(4, len(entries))),
                                 displaycolumns=tcols[::-1] if arabic else tcols)
            for c in tcols:
                ttree.heading(c, text=theads[c])
                ttree.column(c, width=tw[c], anchor="e" if c == "amount" else ("w" if c == "detail" else "center"))
            ttree.tag_configure("oddrow", background=TH["card"])
            ttree.tag_configure("evenrow", background=blend_color(TH["accent"], TH["card"], 0.035))
            ttree.tag_configure("overdue", foreground=UI_DANGER)
            ttree.tag_configure("partial", foreground=UI_WARN)
            ttree.tag_configure("paid", foreground=UI_OK)
            ttree.tag_configure("upcoming", foreground=TH["muted"])
            ttree.tag_configure("voided", foreground=TH["muted"])
            for i, e in enumerate(entries):
                ttree.insert("", "end", tags=(e["state"], "evenrow" if i % 2 else "oddrow"),
                             values=(e["date"], e["kind"], e["contract"], e["detail"], e["amount"], e["status"]))
            self.enable_tree_sorting(ttree)
            self.table_shell(twrap, ttree)

        def year_changed(event=None):
            if cmb_year.current() >= 0:
                self._acct_year = year_opts[cmb_year.current()][1]
                self.tenant_account(tenant_id, self._acct_year)
        cmb_year.bind("<<ComboboxSelected>>", year_changed)

    def dashboard_collections(self, year, side, parent=None):
        arabic = CURRENT_LANG == "ar"
        opposite = "left" if arabic else "right"
        anc = "e" if arabic else "w"
        navy = TH.get("navy", "#0F1E3D"); navy_soft = TH.get("navy_soft", "#1B2F5B")
        gold = TH.get("gold", "#C9A227")
        ov = collection_overview(year)
        rows = ov["rows"]
        today_iso = ov["today"]
        filter_key = getattr(self, "_dash_filter", "all")
        if filter_key not in ("all", "overdue", "upcoming"):
            filter_key = "all"

        panel = tk.Frame(parent or self.content, bg=TH["card"], highlightbackground=TH["card_border"],
                         highlightthickness=1)
        panel.pack(fill="x", padx=30, pady=(0, 10))
        header = tk.Frame(panel, bg=TH["card"])
        header.pack(fill="x", padx=12, pady=(8, 4))
        head_lbl = tk.Label(header, text=f"{t('needs_followup')} ({len(rows)})", bg=TH["card"], fg=TH["text"],
                            font=("Segoe UI", get_font_size(11), "bold"))
        head_lbl.pack(side=side, padx=5)
        note_lbl = tk.Label(header, bg=TH["card"], fg=TH["muted"], font=("Segoe UI", get_font_size(9)))
        note_lbl.pack(side=opposite, padx=6)

        sub = tk.Frame(panel, bg=TH["card"]); sub.pack(fill="x", padx=12, pady=(0, 4))
        chip_defs = (
            ("all", f"{t('view_all')} · {len(rows)}"),
            ("overdue", f"{t('overdue_installments')} · {fmt_money(ov['overdue_total'])}"),
            ("upcoming", f"{t('due_within_7')} · {fmt_money(ov['upcoming_total'])}"),
        )
        chips = {}
        frow = tk.Frame(panel, bg=TH["card"]); frow.pack(fill="x", padx=12, pady=(0, 4))
        prop_rows = q("SELECT id, name FROM properties ORDER BY name")
        prop_opts = [(t("all_properties"), None)] + [(r["name"] or f"#{r['id']}", r["id"]) for r in prop_rows]
        tk.Label(frow, text=f"{t('filter_property')}:", bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9), "bold")).pack(side=side, padx=(0, 6))
        var_prop = tk.StringVar(value=prop_opts[0][0])
        cmb_prop = ttk.Combobox(frow, textvariable=var_prop, values=[o[0] for o in prop_opts],
                                state="readonly", width=18, font=("Segoe UI", get_font_size(9)))
        cmb_prop.current(0)
        cmb_prop.pack(side=side)
        tk.Label(frow, text=f"{t('search_followup')}:", bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9), "bold")).pack(side=side, padx=(14, 6))
        var_search = tk.StringVar(value="")
        ent_search = tk.Entry(frow, textvariable=var_search, width=28, bg=TH["input"], fg=TH["text"],
                              insertbackground=TH["text"], bd=0, font=("Segoe UI", get_font_size(9)),
                              justify="right" if arabic else "left")
        ent_search.pack(side=side, ipady=4)

        body = tk.Frame(panel, bg=TH["card"]); body.pack(fill="x", padx=12, pady=(0, 8))
        tree_wrap = tk.Frame(body, bg=TH["card"]); tree_wrap.pack(side=side, fill="x", expand=True)
        columns = ("party", "unit", "contract", "due", "status", "remaining", "installment")
        heads = {"party": t("party"), "unit": t("unit"), "contract": t("contract"),
                 "due": t("due_date"), "status": t("status"), "remaining": t("remaining"),
                 "installment": t("installment_label")}
        widths = {"party": 160, "unit": 150, "contract": 90, "due": 95, "status": 125,
                  "remaining": 105, "installment": 85}
        tree = ttk.Treeview(tree_wrap, columns=columns, show="headings", height=6, selectmode="browse",
                            displaycolumns=columns[::-1] if arabic else columns)
        for c in columns:
            tree.heading(c, text=heads[c], anchor="e" if arabic and c in ("party", "unit") else "center")
            tree.column(c, width=widths[c], anchor="e" if arabic and c in ("party", "unit") else "center")
        tree.tag_configure("oddrow", background=TH["card"])
        tree.tag_configure("evenrow", background=blend_color(TH["accent"], TH["card"], 0.035))
        tree.tag_configure("due", foreground=UI_DANGER)
        tree.tag_configure("open", foreground=UI_WARN)
        tree.tag_configure("today", foreground=UI_WARN)
        self.enable_tree_sorting(tree)
        self.table_shell(tree_wrap, tree)
        selected_rows = {}
        current = {"row": None}

        def status_label(row):
            if row["kind"] == "opening":
                return t("opening_balance_due")
            if row["overdue"]:
                return t("overdue")
            if row["due_date"] and row["due_date"] <= today_iso:
                return t("due_today")
            return t("due_within_7")

        def status_color(row):
            if row["overdue"] or row["kind"] == "opening":
                return UI_DANGER if row["overdue"] else UI_WARN
            if row["due_date"] and row["due_date"] <= today_iso:
                return UI_WARN
            return navy

        def make_details(parent, side_col):
            box = tk.Frame(parent, bg=TH["card"], padx=10, pady=8)
            name = tk.Label(box, text="—", bg=TH["card"], fg=TH["text"], anchor=anc, justify=("right" if arabic else "left"),
                            font=("Segoe UI", get_font_size(11), "bold"))
            name.pack(fill="x")
            meta = tk.Label(box, text="", bg=TH["card"], fg=TH["muted"], anchor=anc, justify=("right" if arabic else "left"),
                            font=("Segoe UI", get_font_size(9)))
            meta.pack(fill="x", pady=(2, 6))
            status = tk.Label(box, text="", bg=TH["card"], fg=TH["text"], anchor=anc,
                              font=("Segoe UI", get_font_size(10), "bold"))
            status.pack(fill="x")
            due = tk.Label(box, text="", bg=TH["card"], fg=TH["text"], anchor=anc,
                           font=("Segoe UI", get_font_size(10)))
            due.pack(fill="x")
            amt = tk.Label(box, text="", bg=TH["card"], fg=TH["text"], anchor=anc,
                           font=("Segoe UI", get_font_size(15), "bold"))
            amt.pack(fill="x", pady=(2, 4))
            note = tk.Label(box, text="", bg=TH["card"], fg=UI_WARN, anchor=anc, justify=("right" if arabic else "left"),
                            wraplength=250, font=("Segoe UI", get_font_size(9)))
            note.pack(fill="x", pady=(0, 6))
            fu_lbl = tk.Label(box, text="", bg=TH["card"], fg=TH["muted"], anchor=anc,
                              justify=("right" if arabic else "left"), wraplength=250,
                              font=("Segoe UI", get_font_size(9)))
            fu_lbl.pack(fill="x", pady=(0, 6))
            btns = tk.Frame(box, bg=TH["card"]); btns.pack(fill="x")
            pay_btn = tk.Button(btns, text=t("record_payment"), command=lambda: collect_selected(),
                                bg=navy, fg="white", activebackground=navy_soft, activeforeground="white",
                                disabledforeground=TH["muted"], bd=0, padx=10, pady=5,
                                font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2")
            pay_btn.pack(side=side_col, padx=(0, 4))
            wa_btn = tk.Button(btns, text=t("remind_whatsapp"), command=lambda: wa_selected(),
                               bg=TH["btn2"], fg=TH["text"], bd=0, padx=10, pady=5,
                               font=("Segoe UI", get_font_size(9)), cursor="hand2")
            wa_btn.pack(side=side_col, padx=4)
            fu_btn = tk.Button(btns, text=t("followup_log"), command=lambda: followup_selected(),
                               bg=TH["btn2"], fg=TH["text"], bd=0, padx=10, pady=5,
                               font=("Segoe UI", get_font_size(9)), cursor="hand2")
            fu_btn.pack(side=side_col, padx=4)
            acct_btn = tk.Button(box, text=t("tenant_account"), command=lambda: account_selected(),
                                 bg=TH["btn2"], fg=TH["text"], bd=0, padx=10, pady=5,
                                 font=("Segoe UI", get_font_size(9)), cursor="hand2")
            acct_btn.pack(fill="x", pady=(6, 0))
            return {"box": box, "name": name, "meta": meta, "status": status, "due": due,
                    "amt": amt, "note": note, "fu_lbl": fu_lbl, "pay": pay_btn, "wa": wa_btn,
                    "fu": fu_btn, "acct": acct_btn}

        side_wrap = tk.Frame(body, bg=TH["card"], width=265)
        side_wrap.pack_propagate(False)
        side_details = make_details(side_wrap, "left" if arabic else "right")
        side_details["box"].pack(fill="both", expand=True)
        inline_wrap = tk.Frame(panel, bg=TH["card"])
        inline_details = make_details(inline_wrap, "left" if arabic else "right")
        inline_details["box"].pack(fill="x")
        views = (side_details, inline_details)

        def apply_layout(event=None):
            try: width = panel.winfo_width()
            except tk.TclError: return
            narrow = width < 1020
            if getattr(apply_layout, "state", None) == narrow: return
            apply_layout.state = narrow
            if narrow:
                side_wrap.pack_forget()
                if not inline_wrap.winfo_ismapped():
                    inline_wrap.pack(fill="x", padx=12, pady=(0, 8))
            else:
                inline_wrap.pack_forget()
                side_wrap.pack(side=opposite, fill="y", padx=(10, 0))
        panel.bind("<Configure>", apply_layout)

        def selected_row():
            selection = tree.selection()
            return selected_rows.get(selection[0]) if selection else None

        def collect_selected():
            row = selected_row()
            if row and row["can_collect"] and "payments" in self.menu_buttons:
                self.collect_dashboard_payment(row)

        def wa_selected():
            row = selected_row()
            if row:
                self.remind_whatsapp(row)

        def account_selected():
            row = selected_row()
            if row and row.get("tenant_id"):
                self.tenant_account(row["tenant_id"])

        def followup_selected():
            row = selected_row()
            if row and row.get("contract_id"):
                self.followup_dialog(row)

        def paint_details(view, row):
            if not row:
                view["name"].configure(text="—")
                for key in ("meta", "status", "due", "amt", "note", "fu_lbl"):
                    view[key].configure(text="")
                view["pay"].configure(state="disabled")
                view["wa"].configure(state="disabled")
                view["fu"].configure(state="disabled")
                view["acct"].configure(state="disabled")
                return
            view["name"].configure(text=row["party"])
            view["meta"].configure(text=f"{row['contract_no']} · {row['unit'] or '—'}")
            view["status"].configure(text=status_label(row), fg=status_color(row))
            view["due"].configure(text=f"{t('due_date')}: {row['due_date'] or '—'}")
            amount_txt = fmt_money(row["remaining"])
            if row["paid"] > D("0.005"):
                amount_txt += f"   ({t('paid')}: {fmt_money(row['paid'])})"
            view["amt"].configure(text=amount_txt)
            notes = []
            if row["kind"] != "opening" and row.get("installment_count") and row.get("seq"):
                notes.append(f"{t('installment_of') % (row['seq'], row['installment_count'])}")
            if row["kind"] != "opening" and D(row.get("contract_remaining") or 0) > D(row["remaining"]) + D("0.005"):
                notes.append(f"{t('contract_remaining_total')}: {fmt_money(row['contract_remaining'])}")
            if row["kind"] == "opening":
                notes.insert(0, t("opening_balance_due"))
            elif not row["can_collect"]:
                notes.append(t("collect_oldest_first"))
            view["note"].configure(text=" · ".join(notes))
            fu = row.get("followup") or {}
            fu_lines = []
            if fu.get("promise_date"):
                fu_lines.append(f"{t('followup_promise')}: {fu['promise_date']}")
            if fu.get("note"):
                fu_lines.append(f"{t('followup_note')}: {fu['note']}")
            if fu.get("reminder_count"):
                fu_lines.append(f"{t('reminder_count')}: {fu['reminder_count']}")
            if fu.get("last_contacted_at"):
                fu_lines.append(f"{t('last_contact')}: {str(fu['last_contacted_at'])[:10]}")
            view["fu_lbl"].configure(text="\n".join(fu_lines))
            view["fu"].configure(state="normal" if row.get("contract_id") else "disabled")
            can_pay = bool(row["can_collect"]) and "payments" in self.menu_buttons
            view["pay"].configure(state="normal" if can_pay else "disabled")
            view["wa"].configure(state="normal" if (row["overdue"] and row.get("wa")) else "disabled")
            view["acct"].configure(state="normal" if row.get("tenant_id") else "disabled")

        def update_details(event=None):
            current["row"] = selected_row()
            for view in views:
                paint_details(view, current["row"])

        tree.bind("<<TreeviewSelect>>", update_details)

        def show_filter(kind):
            if kind not in ("all", "overdue", "upcoming"):
                kind = "all"
            self._dash_filter = kind
            filter_key = kind
            for key, btn in chips.items():
                btn.configure(bg=navy if key == kind else TH["btn2"],
                              fg="white" if key == kind else TH["text"])
            tree.delete(*tree.get_children())
            selected_rows.clear()
            shown = 0
            pidx = cmb_prop.current()
            prop_id = prop_opts[pidx][1] if pidx >= 0 else None
            term = var_search.get().strip().lower()
            for row in rows:
                if kind == "overdue" and not row["overdue"]:
                    continue
                if kind == "upcoming" and row["overdue"]:
                    continue
                if prop_id is not None and row.get("property_id") != prop_id:
                    continue
                if term:
                    hay = " ".join(str(row.get(k) or "") for k in
                                   ("party", "contract_no", "unit", "phone", "contract_id")).lower()
                    if term not in hay:
                        continue
                tags = ["evenrow" if shown % 2 else "oddrow"]
                if row["overdue"]:
                    tags.append("due")
                elif row["kind"] == "opening":
                    tags.append("open")
                elif row["due_date"] and row["due_date"] <= today_iso:
                    tags.append("today")
                inst_txt = ("—" if row["kind"] == "opening" or not row.get("installment_count")
                            else f"{row['seq']} / {row['installment_count']}")
                item = tree.insert("", "end", tags=tuple(tags), values=(
                    row["party"], row["unit"] or "—", row["contract_no"], row["due_date"] or "—",
                    status_label(row), fmt_money(row["remaining"]), inst_txt))
                selected_rows[item] = row
                shown += 1
            tree.configure(height=min(8, max(3, shown)))
            head_lbl.configure(text=f"{t('needs_followup')} ({shown})")
            if shown == 0:
                note_lbl.configure(text=t("no_data"))
            elif kind in ("overdue", "all") and ov["has_opening"]:
                note_lbl.configure(text=f"{t('opening_balance_included')}: {fmt_money(ov['opening_total'])}")
            elif kind == "upcoming":
                note_lbl.configure(text=f"{t('due_within_7')}: {fmt_money(ov['upcoming_total'])}")
            else:
                note_lbl.configure(text="")
            update_details()

        for key, label in chip_defs:
            btn = tk.Button(sub, text=label, command=lambda k=key: show_filter(k), bd=0,
                            padx=10, pady=4, font=("Segoe UI", get_font_size(9), "bold"), cursor="hand2")
            btn.pack(side=side, padx=(0, 4))
            chips[key] = btn
        cmb_prop.bind("<<ComboboxSelected>>", lambda e: show_filter(getattr(self, "_dash_filter", "all")))
        var_search.trace_add("write", lambda *a: show_filter(getattr(self, "_dash_filter", "all")))
        show_filter(filter_key)
        panel.after_idle(apply_layout)
        self._show_followup = show_filter
        self._dash_tree = tree
        self._dash_rows = selected_rows
        self._dash_refresh = update_details


    def followup_dialog(self, row):
        win = tk.Toplevel(self.root)
        win.title(f"📝 {t('followup_log')} — {row['party']}")
        win.configure(bg=TH["bg"]); win.transient(self.root); win.grab_set()
        center_window(win, 470, 440)
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        fu = row.get("followup") or {}
        tk.Label(win, text=row["party"], bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(13), "bold")).pack(anchor=anchor, padx=18, pady=(14, 2))
        tk.Label(win, text=f"{row.get('contract_no') or ''} · {row.get('unit') or '—'} · {t('remaining')}: {fmt_money(row['remaining'])}",
                 bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, padx=18)
        frm = tk.Frame(win, bg=TH["card"], padx=16, pady=14,
                       highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
        frm.pack(fill="both", expand=True, padx=18, pady=12)
        tk.Label(frm, text=t("promise_date"), bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9), "bold")).pack(anchor=anchor)
        var_date = tk.StringVar(value=fu.get("promise_date") or "")
        ent_date = tk.Entry(frm, textvariable=var_date, bg=TH["input"], fg=TH["text"], bd=0,
                            insertbackground=TH["text"], font=("Segoe UI", get_font_size(10)),
                            justify="right" if CURRENT_LANG == "ar" else "left")
        ent_date.pack(fill="x", pady=(4, 10), ipady=5)
        tk.Label(frm, text=t("followup_note"), bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9), "bold")).pack(anchor=anchor)
        txt = tk.Text(frm, height=5, bg=TH["input"], fg=TH["text"], bd=0, insertbackground=TH["text"],
                      font=("Segoe UI", get_font_size(10)), wrap="word")
        txt.pack(fill="x", pady=(4, 10))
        txt.insert("1.0", fu.get("note") or "")
        var_contacted = tk.BooleanVar(value=False)
        tk.Checkbutton(frm, text=t("mark_contacted"), variable=var_contacted, bg=TH["card"], fg=TH["text"],
                       selectcolor=TH["input"], activebackground=TH["card"], activeforeground=TH["text"],
                       font=("Segoe UI", get_font_size(10))).pack(anchor=anchor)
        meta_txt = f"{t('last_contact')}: {str(fu.get('last_contacted_at') or '—')[:10]} · {t('reminder_count')}: {fu.get('reminder_count', 0)}"
        tk.Label(frm, text=meta_txt, bg=TH["card"], fg=TH["muted"],
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor, pady=(8, 0))
        btns = tk.Frame(win, bg=TH["bg"]); btns.pack(fill="x", padx=18, pady=(0, 14))

        def save_fu():
            try:
                saved = save_followup(row["contract_id"], txt.get("1.0", "end").strip(),
                                      var_date.get().strip(), bool(var_contacted.get()), self.user["id"])
            except ValueError as e:
                messagebox.showerror(t("error"), str(e), parent=win); return
            row["followup"] = saved
            win.destroy()
            if getattr(self, "_dash_refresh", None):
                self._dash_refresh()

        tk.Button(btns, text=t("save"), command=save_fu, bg=TH["accent"], fg="white", padx=18, pady=7, bd=0,
                  font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=4)
        tk.Button(btns, text=t("cancel"), command=win.destroy, bg=TH["btn2"], fg=TH["text"], padx=18, pady=7, bd=0,
                  font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=4)
        ent_date.focus_set()

    def dashboard(self):
        self.set_active_page("dashboard")
        expire_contracts()
        self.clear()
        self.header("نظرة عامة على العقارات" if CURRENT_LANG == "ar" else "Portfolio overview")
        arabic = CURRENT_LANG == "ar"
        side = "right" if arabic else "left"
        opposite = "left" if arabic else "right"
        anc = "e" if arabic else "w"
        holder = self.scroll_page()

        toolbar = tk.Frame(holder, bg=TH["bg"])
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

        navy = TH.get("navy", "#0F1E3D"); navy_soft = TH.get("navy_soft", "#1B2F5B")
        gold = TH.get("gold", "#C9A227"); gold_soft = TH.get("gold_soft", "#E6C766")
        totals = financial_totals(year)
        ov_head = collection_overview(year)
        cards = tk.Frame(holder, bg=TH["bg"])
        cards.pack(fill="x", padx=26, pady=(0, 12))
        self._show_followup = None
        collected_click = (lambda: self.open_collected(year)) if "payments" in self.menu_buttons else None
        overdue_click = lambda: self._show_followup and self._show_followup("overdue")
        upcoming_click = lambda: self._show_followup and self._show_followup("upcoming")
        overdue_sub = f"{ov_head['overdue_count']} " + ("قسط" if arabic else "items")
        if ov_head["has_opening"]:
            overdue_sub += f" · {t('opening_balance_included')}"
        metrics = (
            {"label": t("rent_collected"), "value": totals["cash_in"],
             "sub": ("عرض الدفعات" if arabic else "View payments"), "color": gold,
             "on_click": collected_click, "primary": True},
            {"label": t("overdue_installments"), "value": ov_head["overdue_total"],
             "sub": overdue_sub, "color": UI_DANGER, "on_click": overdue_click},
            {"label": t("due_within_7"), "value": ov_head["upcoming_total"],
             "sub": f"{ov_head['upcoming_count']} " + ("قسط" if arabic else "items"),
             "color": gold, "on_click": upcoming_click},
            {"label": "مدفوعات المصروفات" if arabic else "Expenses paid", "value": totals["cash_out"],
             "sub": "", "color": TH["accent"]},
            {"label": t("net_collected"), "value": totals["cash_in"] - totals["cash_out"],
             "sub": "", "color": UI_OK},
        )
        for index, item in enumerate(metrics):
            column = len(metrics) - index - 1 if arabic else index
            cards.grid_columnconfigure(column, weight=1, uniform="metrics")
            primary = bool(item.get("primary"))
            bg = navy if primary else TH["card"]
            fg_main = "#FFFFFF" if primary else TH["text"]
            fg_sub = gold_soft if primary else TH["muted"]
            border = navy if primary else TH["card_border"]
            card = tk.Frame(cards, bg=bg, padx=14, pady=11, highlightbackground=border,
                            highlightthickness=1, cursor="hand2" if item.get("on_click") else "")
            card.grid(row=0, column=column, sticky="nsew", padx=4)
            strip = tk.Frame(card, bg=gold if primary else item["color"], width=24, height=3)
            strip.pack(anchor=anc, pady=(0, 8))
            lbl = tk.Label(card, text=item["label"], bg=bg, fg=fg_sub,
                           font=("Segoe UI", get_font_size(10), "bold" if primary else "normal"))
            lbl.pack(anchor=anc)
            val = tk.Label(card, text=fmt_money(item["value"]), bg=bg, fg=fg_main,
                           font=("Segoe UI", get_font_size(17), "bold"))
            val.pack(anchor=anc, pady=(4, 0))
            sub_lbl = tk.Label(card, text=item.get("sub", ""), bg=bg, fg=fg_sub,
                               font=("Segoe UI", get_font_size(9)), anchor=anc, justify=("right" if arabic else "left"), wraplength=210)
            sub_lbl.pack(anchor=anc, pady=(2, 0))
            if item.get("on_click"):
                handler = item["on_click"]
                for widget in (card, strip, lbl, val, sub_lbl):
                    widget.bind("<Button-1>", lambda event, fn=handler: fn())

        self.dashboard_collections(year, side, holder)

        work_area = tk.Frame(holder, bg=TH["bg"])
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
    def restore_from_backup(self):
        folder = backups_dir()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            pass
        path = filedialog.askopenfilename(title=t("backup_restore"), initialdir=folder,
                                          filetypes=[("Database", "*.db"), ("All files", "*.*")])
        if not path:
            return
        if not messagebox.askyesno(t("confirm"), t("restore_confirm"), parent=self.root):
            return
        try:
            result = restore_backup(path, self.user["id"])
        except ValueError as e:
            messagebox.showerror(t("error"), str(e), parent=self.root); return
        except Exception as e:
            log.exception("Restore failed")
            messagebox.showerror(t("error"), str(e), parent=self.root); return
        sync_runtime_settings()
        messagebox.showinfo(t("success"), f"{t('restore_done')}\n{t('backup')}: {result.get('safety', '—')}", parent=self.root)
        self.settings()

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

        backup_row = tk.Frame(f, bg=TH["card"]); backup_row.pack(fill="x", pady=10)
        bside = "right" if CURRENT_LANG == "ar" else "left"
        tk.Button(backup_row, text=f"💾 {t('backup')}", command=manual_backup, bg="#D97706", fg="white",
                  font=("Segoe UI", get_font_size(11), "bold"), pady=9, bd=0, cursor="hand2").pack(
                      side=bside, fill="x", expand=True, padx=(0, 6))
        if self.user.get("role") == "admin":
            tk.Button(backup_row, text=f"♻️ {t('backup_restore')}", command=self.restore_from_backup, bg="#7C3AED", fg="white",
                      font=("Segoe UI", get_font_size(11), "bold"), pady=9, bd=0, cursor="hand2").pack(
                          side=bside, fill="x", expand=True, padx=(6, 0))
        tk.Label(f, text=t("auto_backup_note"), bg=TH["card"], fg=TH["muted"], anchor=anchor_dir,
                 font=("Segoe UI", get_font_size(9))).pack(fill="x", pady=(0, 6))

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
            apply_runtime_settings(new_lang, new_curr, new_font, new_theme, new_vat)
            sync_runtime_settings()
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

        # تحديث التطبيق من GitHub
        upd_side = "right" if CURRENT_LANG == "ar" else "left"
        tk.Frame(f, bg=TH["border"], height=1).pack(fill="x", pady=(24, 16))
        upd_head = tk.Frame(f, bg=TH["card"]); upd_head.pack(fill="x")
        tk.Label(upd_head, text=f"🔄 {t('app_update')}", bg=TH["card"], fg=TH["text2"],
                 font=("Segoe UI", get_font_size(11), "bold"), anchor=anchor_dir).pack(side=upd_side)
        tk.Label(upd_head, text=f"v{DESKTOP_VERSION}", bg=TH["input"], fg=TH["muted"], padx=8, pady=2,
                 font=("Segoe UI", get_font_size(9), "bold")).pack(side="left" if upd_side == "right" else "right")
        tk.Label(f, text=t("update_hint"), bg=TH["card"], fg=TH["muted"], wraplength=860,
                 justify="right" if CURRENT_LANG == "ar" else "left",
                 font=("Segoe UI", get_font_size(9))).pack(anchor=anchor_dir, pady=(4, 8))
        upd_status = tk.StringVar(value="")
        tk.Label(f, textvariable=upd_status, bg=TH["card"], fg=TH["text2"], wraplength=860,
                 justify="right" if CURRENT_LANG == "ar" else "left",
                 font=("Segoe UI", get_font_size(10), "bold")).pack(anchor=anchor_dir, pady=(0, 8))
        upd_btns = tk.Frame(f, bg=TH["card"]); upd_btns.pack(fill="x")
        upd_check_btn = tk.Button(upd_btns, text=f"⬇️ {t('update_check_btn')}", bg=TH["btn2"], fg=TH["text"],
                                  font=("Segoe UI", get_font_size(10), "bold"), pady=8, padx=14, bd=0, cursor="hand2")
        upd_check_btn.pack(side=upd_side, padx=6)
        upd_install_btn = tk.Button(upd_btns, text=f"🚀 {t('update_install_btn')}", bg=UI_OK, fg="white",
                                    font=("Segoe UI", get_font_size(10), "bold"), pady=8, padx=14, bd=0, cursor="hand2")
        upd_state = {"info": None, "busy": False, "progress_text": ""}

        def upd_alive():
            try: return bool(upd_check_btn.winfo_exists())
            except tk.TclError: return False

        def set_update_buttons(check=True, install=False):
            upd_check_btn.config(state="normal" if check and not upd_state["busy"] else "disabled")
            if install and upd_state["info"]:
                if not upd_install_btn.winfo_ismapped():
                    upd_install_btn.pack(side=upd_side, padx=6)
            else:
                upd_install_btn.pack_forget()

        def start_update_install():
            info = upd_state["info"]
            if not info or upd_state["busy"]:
                return
            raw_url = str(info.get("url") or "")
            if not raw_url.startswith("https://"):
                upd_status.set(t("update_failed") % t("update_bad_file"))
                return
            safe_name = os.path.basename(str(info.get("name") or "Rento-update.exe").replace("\\", "/"))
            if not safe_name.lower().endswith(".exe"):
                safe_name += ".exe"
            dest = os.path.join(tempfile.gettempdir(), "RentoUpdate", safe_name)
            upd_state["busy"] = True
            upd_state["progress_text"] = ""
            upd_status.set(t("update_downloading") % "")
            set_update_buttons(check=False, install=False)

            def on_progress(got, total):
                if total:
                    upd_state["progress_text"] = t("update_downloading") % f"{int(got * 100 / total)}%"
                else:
                    upd_state["progress_text"] = t("update_downloading") % f"{got / 1048576:.1f} MB"

            def tick():
                if not upd_state["busy"] or not upd_alive():
                    return
                if upd_state["progress_text"]:
                    upd_status.set(upd_state["progress_text"])
                try: self.root.after(200, tick)
                except tk.TclError: pass
            self.root.after(200, tick)

            def work():
                return download_update_file(raw_url, dest, expected_size=info.get("size"),
                                            expected_digest=info.get("digest"), progress=on_progress)

            def ok(path):
                upd_state["busy"] = False
                set_update_buttons(check=True, install=True)
                try:
                    with open(path, "rb") as fh:
                        if fh.read(2) != b"MZ":
                            raise ValueError(t("update_bad_file"))
                except Exception as exc:
                    upd_status.set(t("update_failed") % exc)
                    set_update_buttons(check=True, install=True)
                    messagebox.showerror(t("app_update"), t("update_failed") % exc, parent=self.root)
                    return
                self._launch_update(path, lambda msg: upd_status.set(msg))

            def err(exc):
                upd_state["busy"] = False
                upd_status.set(t("update_failed") % exc)
                set_update_buttons(check=True, install=True)
                messagebox.showerror(t("app_update"), t("update_failed") % exc, parent=self.root)
            self._cloud_worker(work, ok, err)

        def check_update():
            if upd_state["busy"]:
                return
            upd_state["busy"] = True
            upd_state["info"] = None
            upd_state["progress_text"] = ""
            upd_status.set(t("update_checking"))
            set_update_buttons(check=False, install=False)

            def ok(r):
                upd_state["busy"] = False
                if r.get("available"):
                    upd_state["info"] = r
                    upd_status.set(t("update_available") % r.get("latest"))
                    set_update_buttons(check=True, install=True)
                else:
                    upd_status.set(t("update_current") % DESKTOP_VERSION if r.get("latest") else t("update_hint"))
                    set_update_buttons(check=True, install=False)

            def err(exc):
                upd_state["busy"] = False
                upd_status.set(t("update_failed") % exc)
                set_update_buttons(check=True, install=False)
                messagebox.showerror(t("app_update"), t("update_failed") % exc, parent=self.root)
            self._cloud_worker(
                lambda: github_update_info(DESKTOP_VERSION, ".exe", user_agent="Rento-Desktop"), ok, err)

        upd_check_btn.config(command=check_update)
        upd_install_btn.config(command=start_update_install)

    def _launch_update(self, downloaded_path, set_status=None):
        if not getattr(sys, "frozen", False):
            if set_status: set_status(t("update_saved_manual") % downloaded_path)
            messagebox.showinfo(t("app_update"), t("update_saved_manual") % downloaded_path, parent=self.root)
            try: open_file(os.path.dirname(downloaded_path))
            except Exception: pass
            return
        current = os.path.abspath(sys.executable)
        try:
            probe = os.path.join(os.path.dirname(current), f".rento_update_probe_{os.getpid()}")
            with open(probe, "wb") as fh:
                fh.write(b"x")
            os.remove(probe)
        except OSError:
            if set_status: set_status(t("update_no_permission") % downloaded_path)
            messagebox.showwarning(t("app_update"), t("update_no_permission") % downloaded_path, parent=self.root)
            try: open_file(os.path.dirname(downloaded_path))
            except Exception: pass
            return
        script = os.path.join(tempfile.gettempdir(), "RentoUpdate", "rento_apply_update.cmd")
        try:
            os.makedirs(os.path.dirname(script), exist_ok=True)
            with open(script, "w", encoding="mbcs", newline="") as fh:
                fh.write(update_swap_script(current, downloaded_path))
        except Exception as exc:
            if set_status: set_status(t("update_failed") % exc)
            messagebox.showerror(t("app_update"), t("update_failed") % exc, parent=self.root)
            return
        if set_status: set_status(t("update_ready"))
        messagebox.showinfo(t("app_update"), t("update_ready"), parent=self.root)
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(["cmd", "/c", script], cwd=os.path.dirname(current),
                             creationflags=flags, close_fds=True, env=update_child_env())
        except Exception as exc:
            if set_status: set_status(t("update_failed") % exc)
            messagebox.showerror(t("app_update"), t("update_failed") % exc, parent=self.root)
            return
        try: self.root.after(300, self._close_app)
        except tk.TclError: pass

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
            if res.get("conflicts"):
                msg += "\n" + t("cloud_conflicts_saved") % res["conflicts"]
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

        lbl_due, lbl_paid, lbl_rem, lbl_credit, lbl_over = self.kpi_strip(self.content, [
            (t('due'), "—", "#3B82F6"),
            (t('paid'), "—", "#10B981"),
            (t('remaining'), "—", "#EF4444"),
            (t('credit'), "—", "#06B6D4"),
            (t('overdue'), "—", "#F59E0B"),
        ])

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

            lbl_due.config(text=fmt_money(t_due)); lbl_paid.config(text=fmt_money(t_paid))
            lbl_rem.config(text=fmt_money(t_rem))
            lbl_credit.config(text=fmt_money(t_credit))
            lbl_over.config(text=fmt_money(t_over))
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

        lbl_tot, lbl_paid, lbl_over, lbl_soon = self.kpi_strip(self.content, [
            (t('total'), "—", "#3B82F6"),
            (t('paid'), "—", "#10B981"),
            (t('overdue'), "—", "#EF4444"),
            (t('upcoming_30'), "—", "#F59E0B"),
        ])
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
            lbl_tot.config(text=fmt_money(tot)); lbl_paid.config(text=fmt_money(paid))
            lbl_over.config(text=fmt_money(over)); lbl_soon.config(text=fmt_money(soon))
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

        kpis = [
            (t('fiscal_years'), f"{len(rows):,}", "#3B82F6"),
            (t('carried_contracts'), f"{sum(int(r[3] or 0) for r in rows):,}", "#10B981"),
            (t('active'), str(active) if active else "—", "#F59E0B"),
        ]
        self.make_table(f"📅 {t('fiscal_years')}",
                        [("year", t('year'), 80), ("start", t('start_date'), 110), ("end", t('end_date'), 110),
                         ("count", t('carried_contracts'), 130), ("balances", t('carried_balances'), 160), ("active", t('status'), 90)],
                        rows, add, on_delete=delete, add_label=t('create_year'),
                        extra_tree=[(f"📥 {t('carry_forward')}", carry, TH["cyan"]), (f"⭐ {t('set_active')}", set_active, "#7C3AED")], kpis=kpis)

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
        rented = sum(1 for r in rows if r[8] in ("مؤجرة", "rented", "occupied"))
        vacant = sum(1 for r in rows if r[8] in ("شاغرة", "vacant"))
        rent_sum = sum((D(r[7] or 0) for r in rows), D0)
        kpis = [
            (t('kpi_units_total'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_rented'), f"{rented:,}", "#10B981"),
            (t('kpi_vacant'), f"{vacant:,}", "#F59E0B"),
            (t('kpi_total_rent'), fmt_money(rent_sum), "#8B5CF6"),
        ]
        self.make_table(f"📦 {t('units')}", [("id", t('id'), 50), ("prop", t('property'), 160), ("no", t('unit_no'), 90), ("floor", t('floor'), 70), ("area", t('area'), 80), ("bed", t('bedrooms'), 60), ("bath", t('bathrooms'), 60), ("rent", t('amount'), 120), ("status", t('status'), 110)], [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], t_status(r[8])) for r in rows], add, edit, delete, kpis=kpis)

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
        def open_account(tree):
            s = tree.selection()
            if s: self.tenant_account(int(tree.item(s[0])["values"][0]))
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
        linked = sum(int(r[7] or 0) for r in rows)
        opening_sum = sum((D(r[6] or 0) for r in rows), D0)
        kpis = [
            (t('kpi_tenants_total'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_linked_contracts'), f"{linked:,}", "#10B981"),
            (t('kpi_opening_total'), fmt_money(opening_sum), "#F59E0B"),
        ]
        self.make_table(f"👥 {t('tenants')}", [("id", t('id'), 50), ("name", t('name'), 190), ("type", t('tenant_type'), 90), ("rep", t('representative'), 190), ("id_no", t('id_no'), 130), ("phone", t('phone'), 130), ("email", t('email'), 170), ("work", t('work'), 150), ("opening", t('opening_balance'), 120), ("contracts", t('contracts'), 80)], [trow(r) for r in rows], add, edit, delete, extra_tree=[(f"👤 {t('tenant_account')}", open_account, TH.get("navy", "#0F1E3D")), (f"📄 {t('reports_pdf')}", statement, "#7C3AED"), (f"💰 {t('opening_balance')}", add_opening_balance, "#D97706")], kpis=kpis)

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
        def renew_many(tree):
            s = tree.selection()
            if not s: return
            valid, blocked = [], []
            for item in s:
                r = q1("SELECT * FROM contracts WHERE id=?", (tree.item(item)["values"][0],))
                if not r: continue
                if r["status"] == "ملغي":
                    blocked.append((r["contract_no"], t("cannot_renew_cancelled"))); continue
                plan = renewal_plan(r)
                if not plan:
                    blocked.append((r["contract_no"], t("renew_need_end"))); continue
                valid.append((r, plan))
            if not valid:
                messagebox.showwarning(t("error"), t("renew_many_none"), parent=self.root); return
            if not messagebox.askyesno(t("renew_many"), t("renew_many_confirm") % len(valid), parent=self.root):
                return
            done = 0
            for r, plan in valid:
                payload = {k: r[k] for k in (
                    "contract_type", "unit_id", "tenant_id", "landlord_name", "rent", "apply_vat",
                    "vat_inclusive", "vat_rate", "cycle", "due_timing", "deposit", "notes")}
                payload.update(plan); payload["status"] = "نشط"
                try:
                    save_contract_record(payload, self.user["id"], None, renewed_from=r["uid"])
                    done += 1
                except ValueError as exc:
                    blocked.append((r["contract_no"], str(exc)))
            msg = t("renew_many_done") % done if done else ""
            if blocked:
                detail = "\n".join(f"• {no}: {why}" for no, why in blocked[:8])
                msg = (msg + "\n\n" if msg else "") + t("renew_many_failed") % (len(blocked), detail)
            (messagebox.showinfo if done else messagebox.showwarning)(t("renew_many"), msg, parent=self.root)
            self.contracts()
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
        active_cnt = sum(1 for r in rows if r[11] in ("نشط", "مجدد"))
        expense_cnt = sum(1 for r in rows if r[2] == "مصروف")
        value_sum = sum((contract_amounts(r[7], r[8], r[9], r[10])[2] for r in rows
                         if r[2] != "مصروف" and r[11] != "ملغي"), D0)
        kpis = [
            (t('kpi_contracts_total'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_contracts_active'), f"{active_cnt:,}", "#10B981"),
            (t('kpi_contracts_expense'), f"{expense_cnt:,}", "#F59E0B"),
            (t('kpi_contracts_value'), fmt_money(value_sum), "#8B5CF6"),
        ]
        self.make_table(f"📄 {t('contracts')}", [("id", t('id'), 50), ("no", t('contract'), 100), ("vat", t('vat'), 110), ("total", t('total_after_vat'), 160), ("status", t('status'), 90), ("party", t('party'), 210), ("unit", t('unit'), 155), ("period", t('period'), 180), ("type", t('type'), 85)], [crow(r) for r in rows], add, edit, delete, extra_tree=[(f"🔄 {t('renew_contract')}", renew, "#0891B2"), (f"⇄ {t('renew_many')}", renew_many, "#0E7490")], kpis=kpis)

    def payment_fields(self, contracts):
        def contract_label(c):
            base = f"{c['contract_no']} ({t_type(c['contract_type'])})"
            return f"{c['party']} · {base}" if c["party"] and c["party"] != "—" else base
        return [
            {"key": "contract_id", "label": t('contract'), "type": "combo", "combo_width": 46, "options": [(contract_label(c), c["id"]) for c in contracts]},
            {"key": "amount", "label": t('amount'), "type": "entry", "default": "0"}, {"key": "pay_date", "label": t('date'), "type": "date", "default": today_s()},
            {"key": "due_date", "label": t('due_date'), "type": "date"}, {"key": "method", "label": t('method'), "type": "combo", "options": [("نقدي", "نقدي"), ("تحويل بنكي", "تحويل بنكي"), ("شيك", "شيك"), ("شبكة", "شبكة")]},
            {"key": "receipt_no", "label": t('receipt_no'), "type": "entry"}, {"key": "notes", "label": t('notes'), "type": "text"}
        ]

    def payments(self):
        self.set_active_page("payments")
        contracts = q("""SELECT c.id, c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—') AS party
                         FROM contracts c LEFT JOIN tenants t ON c.tenant_id=t.id ORDER BY c.id DESC""")
        if not contracts:
            messagebox.showinfo(t("error"), t("need_contract")); return
        sort_opts = [
            (t('sort_entry_order'), "entry"),
            (t('sort_pay_desc'), "pay_desc"),
            (t('sort_pay_asc'), "pay_asc"),
        ]
        sort_key = getattr(self, "_pay_sort", "entry")
        if sort_key not in [v for _, v in sort_opts]: sort_key = "entry"
        order_by = {"entry": "p.id DESC", "pay_desc": "p.pay_date DESC, p.id DESC", "pay_asc": "p.pay_date ASC, p.id ASC"}[sort_key]
        rows = q(f"SELECT p.id, c.contract_no, c.contract_type, COALESCE(t.name, c.landlord_name, '—'), p.amount, p.pay_date, p.due_date, p.method, p.receipt_no, COALESCE(p.voided,0), p.void_reason FROM payments p LEFT JOIN contracts c ON p.contract_id=c.id LEFT JOIN tenants t ON c.tenant_id=t.id ORDER BY {order_by}")
        fields = self.payment_fields(contracts)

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
        paid_sum = sum((D(r[4] or 0) for r in rows if not r[9]), D0)
        void_cnt = sum(1 for r in rows if r[9])
        kpis = [
            (t('kpi_payments_count'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_collected_total'), fmt_money(paid_sum), "#10B981"),
            (t('kpi_voided_count'), f"{void_cnt:,}", "#F59E0B"),
        ]
        tree = self.make_table(f"💰 {t('payments')}", cols, data, add, edit, void, delete_label=t("void"), toolbar_extra=sort_bar, kpis=kpis)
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
        open_cnt = sum(1 for r in rows if r[6] in ("مفتوحة", "قيد التنفيذ"))
        closed_cnt = sum(1 for r in rows if r[6] == "مغلقة")
        cost_sum = sum((D(r[8] or 0) for r in rows), D0)
        kpis = [
            (t('kpi_tickets_total'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_tickets_open'), f"{open_cnt:,}", "#F59E0B"),
            (t('kpi_tickets_closed'), f"{closed_cnt:,}", "#10B981"),
            (t('act_cost'), fmt_money(cost_sum), "#8B5CF6"),
        ]
        self.make_table(f"🔧 {t('tickets')}", [("id", t('id'), 50), ("no", t('ticket_no'), 130), ("unit", t('unit'), 100), ("tenant", t('tenants'), 160), ("type", t('type'), 100), ("prio", t('priority'), 90), ("status", t('status'), 100), ("assigned", t('assigned_to'), 150), ("cost", t('act_cost'), 100)], [(r[0], r[1], r[2], r[3], t_option(r[4]), t_option(r[5]), t_status(r[6]), r[7], r[8]) for r in rows], add, edit, delete, kpis=kpis)

    def reports(self):
        self.set_active_page("reports")
        self.clear(); self.header(f"📈 {t('reports')}")
        page = self.scroll_page()
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"

        kinds = [("summary", t('rep_summary')), ("tenant", t('rep_tenant')),
                 ("property", t('rep_property')), ("contract", t('rep_contract')),
                 ("aging", t('aging_report'))]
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

        if kind not in ("summary", "aging"):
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
        elif kind == "aging":
            self.aging_report_block(year, parent=page)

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
        if kind == "aging":
            tk.Button(r1, text=f"⏳ {t('export_aging')}", command=lambda: self.export_aging_pdf(year), bg="#B45309", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)
            tk.Button(r1, text=f"📊 {t('aging_report')} Excel", command=lambda: self.export_aging_xlsx(year), bg="#059669", fg="white", padx=18, pady=9, bd=0, font=("Segoe UI", get_font_size(10), "bold"), cursor="hand2").pack(side=side, padx=6)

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

    def aging_report_block(self, year, parent=None):
        parent = parent or self.content
        side = "right" if CURRENT_LANG == "ar" else "left"
        anchor = "e" if CURRENT_LANG == "ar" else "w"
        data = aging_report(year)
        hrow = tk.Frame(parent, bg=TH["bg"]); hrow.pack(fill="x", padx=30, pady=(14, 4))
        tk.Label(hrow, text=f"⏳ {t('aging_report')}", bg=TH["bg"], fg=TH["text"],
                 font=("Segoe UI", get_font_size(13), "bold")).pack(side=side)
        tk.Label(hrow, text=f"{t('as_of')}: {data['as_of']} · {t('year')}: {year if year else t('all_years')}",
                 bg=TH["bg"], fg=TH["muted"], font=("Segoe UI", get_font_size(9))).pack(side=side, padx=10)
        kf = tk.Frame(parent, bg=TH["bg"]); kf.pack(fill="x", padx=26, pady=2)
        cards = [(b["label"], b["amount"], str(b["count"])) for b in data["buckets"]]
        cards.append((t("overdue_total"), data["total"], str(data["count"])))
        for i, (label, amount, cnt) in enumerate(cards):
            kf.grid_columnconfigure(i, weight=1)
            card = tk.Frame(kf, bg=TH["card"], padx=10, pady=9,
                            highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
            card.grid(row=0, column=i, sticky="ew", padx=4)
            tk.Label(card, text=f"{label} · {cnt}", bg=TH["card"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(9), "bold")).pack(anchor=anchor)
            tk.Label(card, text=fmt_money(amount), bg=TH["card"], fg="#F59E0B",
                     font=("Segoe UI", get_font_size(11), "bold")).pack(anchor=anchor)
        if not data["rows"]:
            tk.Label(parent, text=t("no_data"), bg=TH["bg"], fg=TH["muted"],
                     font=("Segoe UI", get_font_size(10))).pack(anchor=anchor, padx=30, pady=10)
            return
        frame = tk.Frame(parent, bg=TH["card"], highlightbackground=TH.get("card_border", "#334155"), highlightthickness=1)
        frame.pack(fill="x", padx=30, pady=6)
        cols = [("party", t("party"), 180), ("contract", t("contract"), 90), ("unit", t("unit"), 150),
                ("due", t("due_date"), 95), ("late", t("days_late"), 70), ("bucket", t("bucket"), 110),
                ("remaining", t("remaining"), 110), ("promise", t("promise_date"), 100),
                ("note", t("followup_note"), 180)]
        tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings",
                            height=min(12, max(3, len(data["rows"]))))
        for key, label, width in cols:
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="e" if key in ("party", "note") and CURRENT_LANG == "ar" else "center")
        tree.tag_configure("oddrow", background=TH["card"]); tree.tag_configure("evenrow", background=TH["bg"])
        for idx, r in enumerate(data["rows"]):
            fu_data = r.get("followup") or {}
            tree.insert("", "end", values=(
                r["party"], r["contract_no"] or "—", r["unit"] or "—", r["due_date"] or "—",
                r["days_late"], r["bucket_label"], fmt_money(r["remaining"]),
                fu_data.get("promise_date") or "—", fu_data.get("note") or "—"),
                tags=("oddrow" if idx % 2 == 0 else "evenrow",))
        self.table_shell(frame, tree)
        self.enable_tree_sorting(tree)
        self.autofit_tree(tree)

    def export_aging_pdf(self, year=None):
        imports = self._pdf_imports()
        if not imports: return
        (A4, landscape, SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, getSampleStyleSheet, ParagraphStyle, colors, cm, pdfmetrics, TTFont) = imports
        font_name = self._register_pdf_font(pdfmetrics, TTFont)
        data = aging_report(year)
        if not data["rows"]:
            messagebox.showinfo(t("error"), t("no_data")); return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"aging_{year or 'all'}_{today_s()}.pdf")
        if not path: return
        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=0.8*cm, leftMargin=0.8*cm, topMargin=1*cm, bottomMargin=2*cm)
        story = []
        S = getSampleStyleSheet()
        title_style = ParagraphStyle('T', parent=S['Title'], fontName=font_name, fontSize=18, alignment=2 if CURRENT_LANG=='ar' else 0, textColor=colors.HexColor('#1e40af'))
        sub = ParagraphStyle('S', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.grey)
        cell = ParagraphStyle('C', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=2 if CURRENT_LANG=='ar' else 0)
        cellc = ParagraphStyle('CC', parent=S['Normal'], fontName=font_name, fontSize=9, alignment=1)
        head = ParagraphStyle('H', parent=S['Normal'], fontName=font_name, fontSize=10, alignment=1, textColor=colors.white)
        story.append(Paragraph(shape_ar(f"{t('aging_report')} — {year if year else t('all_years')}"), title_style))
        story.append(Paragraph(shape_ar(f"{t('as_of')}: {data['as_of']} · {t('date')}: {now()}"), sub))
        story.append(Spacer(1, 0.5*cm))
        sdata = [[Paragraph(shape_ar(h), head) for h in (t('bucket'), t('count'), t('amount'))]]
        for b in data["buckets"]:
            sdata.append([Paragraph(shape_ar(b["label"]), cellc), Paragraph(shape_ar(str(b["count"])), cellc),
                          Paragraph(shape_ar(fmt_money_pdf(b["amount"])), cellc)])
        sdata.append([Paragraph(shape_ar(t("overdue_total")), head), Paragraph(shape_ar(str(data["count"])), head),
                      Paragraph(shape_ar(fmt_money_pdf(data["total"])), head)])
        stbl = Table(sdata, colWidths=[7*cm, 4*cm, 6*cm])
        stbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')),
                                  ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#b45309')),
                                  ('GRID', (0,0), (-1,-1), 0.4, colors.grey), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]))
        story.append(stbl); story.append(Spacer(1, 0.6*cm))
        headers = [t('party'), t('contract'), t('unit'), t('due_date'), t('days_late'), t('bucket'), t('remaining'), t('promise_date'), t('followup_note')]
        rows_pdf = [[Paragraph(shape_ar(h), head) for h in headers]]
        for r in data["rows"]:
            fu_data = r.get("followup") or {}
            rows_pdf.append([Paragraph(shape_ar(r["party"] or "—"), cell),
                             Paragraph(shape_ar(r["contract_no"] or "—"), cellc),
                             Paragraph(shape_ar(r["unit"] or "—"), cellc),
                             Paragraph(shape_ar(r["due_date"] or "—"), cellc),
                             Paragraph(shape_ar(str(r["days_late"])), cellc),
                             Paragraph(shape_ar(r["bucket_label"]), cellc),
                             Paragraph(shape_ar(fmt_money_pdf(r["remaining"])), cellc),
                             Paragraph(shape_ar(fu_data.get("promise_date") or "—"), cellc),
                             Paragraph(shape_ar(fu_data.get("note") or "—"), cell)])
        tbl = Table(rows_pdf, colWidths=[3.4*cm, 2.2*cm, 2.6*cm, 2.2*cm, 1.4*cm, 2.0*cm, 2.6*cm, 2.2*cm, 4.0*cm], repeatRows=1)
        tbl.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1e40af')), ('GRID', (0,0), (-1,-1), 0.4, colors.grey),
                                  ('VALIGN', (0,0), (-1,-1), 'MIDDLE'), ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9fafb')])]))
        story.append(tbl)
        story.extend(pdf_signature_block(font_name))
        try: doc.build(story, onFirstPage=self.add_pdf_footer, onLaterPages=self.add_pdf_footer); open_file(path)
        except Exception as e: messagebox.showerror(t("error"), str(e))

    def export_aging_xlsx(self, year=None):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile=f"aging_{year or 'all'}_{today_s()}.xlsx", filetypes=[("Excel", "*.xlsx")])
        if not path: return
        data = aging_report(year)
        summary = [[b["label"], b["count"], float(b["amount"])] for b in data["buckets"]]
        summary.append([t("overdue_total"), data["count"], float(data["total"])])
        detail = [[r["party"], r["contract_no"] or "", r["unit"] or "", r["due_date"] or "", r["days_late"],
                   r["bucket_label"], float(r["remaining"]), (r.get("followup") or {}).get("promise_date") or "",
                   (r.get("followup") or {}).get("note") or ""] for r in data["rows"]]
        try:
            write_xlsx(path, [(t("aging_report")[:31], [t("bucket"), t("count"), t("amount")], summary),
                              (t("aging_report")[:26] + " 2",
                               [t("party"), t("contract"), t("unit"), t("due_date"), t("days_late"), t("bucket"),
                                t("remaining"), t("promise_date"), t("followup_note")], detail)])
        except Exception as e:
            log.exception("Aging Excel export failed")
            messagebox.showerror(t("error"), str(e)); return
        audit(self.user["id"], "تصدير أعمار الديون Excel", os.path.basename(path))
        messagebox.showinfo(t("success"), t("file_saved") % path)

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

        kpis = [
            (t('kpi_users_total'), f"{len(rows):,}", "#3B82F6"),
            (t('kpi_users_active'), f"{sum(1 for r in rows if r[4]):,}", "#10B981"),
        ]
        self.make_table(f"⚙️ {t('users')}", [("id", t('id'), 50), ("user", t('username'), 150), ("name", t('name'), 200), ("role", t('role'), 150), ("active", t('enabled'), 80)], [(r[0], r[1], r[2], t_role(r[3]), r[4]) for r in rows], add, edit, delete, kpis=kpis)

def _tk_exception(exc, val, tb):
    log.error("Unhandled UI error", exc_info=(exc, val, tb))

def _thread_exception(args):
    log.error("Unhandled background error", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

if __name__ == "__main__":
    threading.excepthook = _thread_exception
    auto_backup()
    init_db()
    sync_runtime_settings()
    root = tk.Tk()
    root.report_callback_exception = _tk_exception
    LoginWindow(root)
    root.mainloop()
