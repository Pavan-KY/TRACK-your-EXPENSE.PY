"""ExpensePro — Professional Personal Expense Tracker Desktop Application."""

from __future__ import annotations

import ctypes
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk
from typing import Any

from charts import ChartPanel
from database import (
    CATEGORIES,
    PAYMENT_METHODS,
    ExpenseDB,
    format_inr,
    normalize_date,
    parse_amount,
)
from theme import (
    FONT_FAMILY,
    THEMES,
    HoverButton,
    apply_ttk_styles,
    dp,
    get_category_color,
    get_dpi_scale,
    make_card,
)


def _enable_high_dpi() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class ExpenseDialog(tk.Toplevel):
    """Modal dialog for adding or editing an expense entry."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: dict[str, str],
        categories: list[str],
        scale: float = 1.0,
        title: str = "Add Expense",
        initial: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(parent)
        self.theme = theme
        self.result: dict[str, Any] | None = None

        self.title(title)
        self.configure(bg=theme["surface"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        body = tk.Frame(self, bg=theme["surface"], padx=dp(22, scale), pady=dp(18, scale))
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=title,
            bg=theme["surface"],
            fg=theme["text"],
            font=(FONT_FAMILY, 14, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            body,
            text="Enter transaction details below.",
            bg=theme["surface"],
            fg=theme["text_muted"],
            font=(FONT_FAMILY, 9),
            anchor="w",
        ).pack(fill="x", pady=(2, dp(12, scale)))

        self.amount_var = tk.StringVar(
            value=f"{initial['amount']:.2f}" if initial else ""
        )
        self.category_var = tk.StringVar(
            value=initial["category"] if initial else categories[0]
        )
        self.date_var = tk.StringVar(
            value=initial["date"] if initial else datetime.now().strftime("%Y-%m-%d")
        )
        self.method_var = tk.StringVar(
            value=initial.get("payment_method", "UPI") if initial else "UPI"
        )
        self.note_var = tk.StringVar(
            value=initial.get("note", "") if initial else ""
        )

        self._field_label(body, "Amount (₹) *")
        amount_entry = self._entry(body, self.amount_var)
        amount_entry.pack(fill="x", ipady=dp(4, scale), pady=(4, dp(10, scale)))
        amount_entry.focus_set()

        row_frame = tk.Frame(body, bg=theme["surface"])
        row_frame.pack(fill="x", pady=(0, dp(10, scale)))
        row_frame.columnconfigure(0, weight=1)
        row_frame.columnconfigure(1, weight=1)

        left_col = tk.Frame(row_frame, bg=theme["surface"])
        left_col.grid(row=0, column=0, sticky="ew", padx=(0, dp(6, scale)))
        self._field_label(left_col, "Category *")
        ttk.Combobox(
            left_col,
            textvariable=self.category_var,
            values=categories,
            state="readonly",
            style="Pro.TCombobox",
        ).pack(fill="x", pady=(4, 0))

        right_col = tk.Frame(row_frame, bg=theme["surface"])
        right_col.grid(row=0, column=1, sticky="ew", padx=(dp(6, scale), 0))
        self._field_label(right_col, "Payment Method")
        ttk.Combobox(
            right_col,
            textvariable=self.method_var,
            values=PAYMENT_METHODS,
            state="readonly",
            style="Pro.TCombobox",
        ).pack(fill="x", pady=(4, 0))

        self._field_label(body, "Date (YYYY-MM-DD) *")
        self._entry(body, self.date_var).pack(fill="x", ipady=dp(4, scale), pady=(4, dp(10, scale)))

        self._field_label(body, "Description / Note")
        self._entry(body, self.note_var).pack(fill="x", ipady=dp(4, scale), pady=(4, dp(16, scale)))

        btn_row = tk.Frame(body, bg=theme["surface"])
        btn_row.pack(fill="x")

        HoverButton(
            btn_row,
            text="Cancel",
            bg_color=theme["surface_alt"],
            hover_color=theme["border"],
            fg_color=theme["text"],
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        HoverButton(
            btn_row,
            text="Save Expense",
            bg_color=theme["accent"],
            hover_color=theme["accent_hover"],
            fg_color="#FFFFFF",
            command=self._on_save,
        ).pack(side="right")

        self.bind("<Return>", lambda _e: self._on_save())
        self.bind("<Escape>", lambda _e: self.destroy())

        self.update_idletasks()
        width = max(self.winfo_reqwidth(), dp(420, scale))
        height = max(self.winfo_reqheight(), dp(400, scale))
        parent.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{max(px, 30)}+{max(py, 30)}")

    def _field_label(self, parent: tk.Misc, text: str) -> None:
        tk.Label(
            parent,
            text=text,
            bg=self.theme["surface"],
            fg=self.theme["text_secondary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x")

    def _entry(self, parent: tk.Misc, var: tk.StringVar) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=var,
            bg=self.theme["input_bg"],
            fg=self.theme["text"],
            insertbackground=self.theme["text"],
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=self.theme["input_border"],
            highlightcolor=self.theme["accent"],
            font=(FONT_FAMILY, 10),
        )

    def _on_save(self) -> None:
        try:
            amount = parse_amount(self.amount_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid Amount",
                "Please enter a valid positive number for the amount.",
                parent=self,
            )
            return

        try:
            date_str = normalize_date(self.date_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid Date",
                "Please enter a valid date (e.g. 2026-12-05 or 05-12-2026).",
                parent=self,
            )
            return

        self.result = {
            "amount": amount,
            "category": self.category_var.get().strip() or "Other",
            "date": date_str,
            "payment_method": self.method_var.get().strip() or "UPI",
            "note": self.note_var.get().strip(),
        }
        self.destroy()


class ExpenseTrackerApp:
    """Main ExpensePro desktop window."""

    VIEW_TITLES = {
        "overview": ("Financial Overview", "Monitor spending, trends, and recent transactions"),
        "transactions": ("Transactions Ledger", "Search, filter, edit, and export your expenses"),
        "analytics": ("Spending Analytics", "Visual category breakdown and monthly cashflow trends"),
        "budgets": ("Budgets & Limits", "Set monthly caps and track category progress"),
    }

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.db = ExpenseDB()
        self.scale = get_dpi_scale(self.root)
        self.chart_dpi = 96.0
        self.theme_name = "light"
        self.theme = THEMES[self.theme_name]

        # App state preserved across refreshes & theme switches
        self.current_view = "overview"
        self.search_var = tk.StringVar(value="")
        self.filter_category_var = tk.StringVar(value="All")
        self.filter_period_var = tk.StringVar(value="All Time")
        self.sort_by = "date"
        self.sort_desc = True

        # Quick add state
        self.qa_amount_var = tk.StringVar(value="")
        self.qa_category_var = tk.StringVar(value=CATEGORIES[0])
        self.qa_method_var = tk.StringVar(value=PAYMENT_METHODS[0])
        self.qa_date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.qa_note_var = tk.StringVar(value="")

        self._toast_after_id: str | None = None
        self._search_after_id: str | None = None
        self._filtered_rows: list[dict[str, Any]] = []

        # View widget references
        self.header_title_label: tk.Label | None = None
        self.header_sub_label: tk.Label | None = None
        self.search_entry: tk.Entry | None = None
        self.qa_amount_entry: tk.Entry | None = None
        self.tree: ttk.Treeview | None = None
        self.period_combo: ttk.Combobox | None = None
        self.category_combo: ttk.Combobox | None = None
        self.toast_label: tk.Label | None = None
        self.table_summary_label: tk.Label | None = None
        self.kpi_labels: dict[str, tuple[tk.Label, tk.Label]] = {}
        self.donut_panel: ChartPanel | None = None
        self.monthly_panel: ChartPanel | None = None
        self.cat_bar_panel: ChartPanel | None = None
        self.budget_container: tk.Frame | None = None
        self.budget_canvas: tk.Canvas | None = None
        self.insights_container: tk.Frame | None = None
        self.nav_buttons: dict[str, tk.Button] = {}

        self._configure_initial_window()
        self._build_shell()
        self.refresh_all()

        self.search_var.trace_add("write", self._on_search_changed)
        self.root.bind("<Control-f>", self._focus_search)

    def _s(self, px: int) -> int:
        return dp(px, self.scale)

    def _focus_search(self, _event=None) -> None:
        if self.search_entry is not None:
            self.search_entry.focus_set()

    def _configure_initial_window(self) -> None:
        self.root.title("ExpensePro — Personal Expense Tracker")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        win_w = min(int(sw * 0.88), self._s(1220))
        win_h = min(int(sh * 0.86), self._s(740))
        pos_x = max(0, (sw - win_w) // 2)
        pos_y = max(0, (sh - win_h) // 2 - self._s(12))

        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(min(sw - 60, self._s(960)), min(sh - 80, self._s(600)))
        self._apply_root_theme()

    def _apply_root_theme(self) -> None:
        self.root.configure(bg=self.theme["bg"])
        apply_ttk_styles(self.root, self.theme, scale=self.scale)

    def _build_shell(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()

        self.nav_buttons.clear()
        self._reset_view_refs()

        shell = tk.Frame(self.root, bg=self.theme["bg"])
        shell.pack(fill="both", expand=True)

        self._build_sidebar(shell)

        right_col = tk.Frame(shell, bg=self.theme["bg"])
        right_col.pack(side="left", fill="both", expand=True)

        self._build_header(right_col)

        self.content_area = tk.Frame(
            right_col,
            bg=self.theme["bg"],
            padx=self._s(16),
            pady=self._s(10),
        )
        self.content_area.pack(fill="both", expand=True)

        self._build_statusbar(right_col)
        self._render_current_view()

    def _reset_view_refs(self) -> None:
        self.kpi_labels.clear()
        self.tree = None
        self.qa_amount_entry = None
        self.table_summary_label = None
        self.donut_panel = None
        self.monthly_panel = None
        self.cat_bar_panel = None
        self.budget_container = None
        self.budget_canvas = None
        self.insights_container = None

    def _build_sidebar(self, parent: tk.Misc) -> None:
        sidebar = tk.Frame(parent, bg=self.theme["sidebar_bg"], width=self._s(198))
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(
            sidebar,
            bg=self.theme["sidebar_bg"],
            padx=self._s(14),
            pady=self._s(16),
        )
        brand.pack(fill="x")

        tk.Label(
            brand,
            text="₹",
            bg=self.theme["accent"],
            fg="#FFFFFF",
            font=(FONT_FAMILY, 14, "bold"),
            width=3,
            pady=2,
        ).pack(side="left")

        brand_txt = tk.Frame(brand, bg=self.theme["sidebar_bg"], padx=self._s(10))
        brand_txt.pack(side="left", fill="x")
        tk.Label(
            brand_txt,
            text="ExpensePro",
            bg=self.theme["sidebar_bg"],
            fg="#FFFFFF",
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand_txt,
            text="Finance Dashboard",
            bg=self.theme["sidebar_bg"],
            fg=self.theme["sidebar_text"],
            font=(FONT_FAMILY, 8),
            anchor="w",
        ).pack(fill="x")

        tk.Frame(sidebar, bg="#1E293B", height=1).pack(
            fill="x", padx=self._s(14), pady=(0, self._s(10))
        )

        nav_frame = tk.Frame(sidebar, bg=self.theme["sidebar_bg"], padx=self._s(10))
        nav_frame.pack(fill="x")

        nav_items = [
            ("overview", "  Overview"),
            ("transactions", "  Transactions"),
            ("analytics", "  Analytics"),
            ("budgets", "  Budgets & Limits"),
        ]
        for key, label in nav_items:
            btn = tk.Button(
                nav_frame,
                text=label,
                anchor="w",
                activebackground=self.theme["sidebar_hover"],
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=self._s(12),
                pady=self._s(8),
                command=lambda k=key: self._switch_view(k),
            )
            btn.bind("<Enter>", lambda _e, k=key: self._on_nav_hover(k, True))
            btn.bind("<Leave>", lambda _e, k=key: self._on_nav_hover(k, False))
            btn.pack(fill="x", pady=2)
            self.nav_buttons[key] = btn

        self._update_nav_styles()

        bottom = tk.Frame(
            sidebar,
            bg=self.theme["sidebar_bg"],
            padx=self._s(10),
            pady=self._s(14),
        )
        bottom.pack(side="bottom", fill="x")

        tk.Frame(bottom, bg="#1E293B", height=1).pack(fill="x", pady=(0, self._s(10)))

        HoverButton(
            bottom,
            text="Export CSV",
            bg_color="#1E293B",
            hover_color="#334155",
            fg_color="#E2E8F0",
            font=(FONT_FAMILY, 9, "bold"),
            pady=7,
            command=self.export_filtered_csv,
        ).pack(fill="x", pady=(0, self._s(6)))

        theme_label = "Dark Mode" if self.theme_name == "light" else "Light Mode"
        HoverButton(
            bottom,
            text=theme_label,
            bg_color="#1E293B",
            hover_color="#334155",
            fg_color="#E2E8F0",
            font=(FONT_FAMILY, 9, "bold"),
            pady=7,
            command=self._toggle_theme,
        ).pack(fill="x")

    def _on_nav_hover(self, key: str, entering: bool) -> None:
        if key == self.current_view:
            return
        btn = self.nav_buttons.get(key)
        if btn is not None:
            btn.configure(
                bg=self.theme["sidebar_hover"] if entering else self.theme["sidebar_bg"]
            )

    def _update_nav_styles(self) -> None:
        for key, btn in self.nav_buttons.items():
            is_active = key == self.current_view
            btn.configure(
                bg=self.theme["sidebar_active"] if is_active else self.theme["sidebar_bg"],
                fg="#FFFFFF" if is_active else self.theme["sidebar_text"],
                font=(FONT_FAMILY, 10, "bold" if is_active else "normal"),
            )

    def _build_header(self, parent: tk.Misc) -> None:
        header_wrap = tk.Frame(parent, bg=self.theme["surface"])
        header_wrap.pack(fill="x")

        header = tk.Frame(
            header_wrap,
            bg=self.theme["surface"],
            padx=self._s(16),
            pady=self._s(10),
        )
        header.pack(fill="x")

        title_txt, sub_txt = self.VIEW_TITLES.get(self.current_view, ("ExpensePro", ""))

        left = tk.Frame(header, bg=self.theme["surface"])
        left.pack(side="left", fill="y")

        self.header_title_label = tk.Label(
            left,
            text=title_txt,
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 15, "bold"),
            anchor="w",
        )
        self.header_title_label.pack(anchor="w")
        self.header_sub_label = tk.Label(
            left,
            text=sub_txt,
            bg=self.theme["surface"],
            fg=self.theme["text_muted"],
            font=(FONT_FAMILY, 8),
            anchor="w",
        )
        self.header_sub_label.pack(anchor="w")

        controls = tk.Frame(header, bg=self.theme["surface"])
        controls.pack(side="right")

        self.period_combo = ttk.Combobox(
            controls,
            textvariable=self.filter_period_var,
            state="readonly",
            width=12,
            style="Pro.TCombobox",
        )
        self.period_combo.pack(side="left", padx=(0, self._s(6)))
        self.period_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_data_views())

        self.category_combo = ttk.Combobox(
            controls,
            textvariable=self.filter_category_var,
            state="readonly",
            width=12,
            style="Pro.TCombobox",
        )
        self.category_combo.pack(side="left", padx=(0, self._s(6)))
        self.category_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_data_views())

        search_box = tk.Frame(controls, bg=self.theme["input_border"], padx=1, pady=1)
        search_box.pack(side="left", padx=(0, self._s(6)))
        search_inner = tk.Frame(search_box, bg=self.theme["input_bg"], padx=6, pady=3)
        search_inner.pack()
        tk.Label(
            search_inner,
            text="Search:",
            bg=self.theme["input_bg"],
            fg=self.theme["text_muted"],
            font=(FONT_FAMILY, 8, "bold"),
        ).pack(side="left", padx=(0, 4))
        self.search_entry = tk.Entry(
            search_inner,
            textvariable=self.search_var,
            bg=self.theme["input_bg"],
            fg=self.theme["text"],
            insertbackground=self.theme["text"],
            relief="flat",
            width=18,
            font=(FONT_FAMILY, 9),
        )
        self.search_entry.pack(side="left")
        self.search_entry.bind("<Return>", lambda _e: self.refresh_data_views())

        tk.Button(
            search_inner,
            text="✕",
            bg=self.theme["input_bg"],
            fg=self.theme["text_muted"],
            activebackground=self.theme["surface_alt"],
            activeforeground=self.theme["text"],
            relief="flat",
            bd=0,
            cursor="hand2",
            font=(FONT_FAMILY, 8, "bold"),
            padx=3,
            command=self._reset_filters,
        ).pack(side="left")

        HoverButton(
            controls,
            text="+ Add Expense",
            bg_color=self.theme["accent"],
            hover_color=self.theme["accent_hover"],
            fg_color="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"),
            padx=12,
            pady=6,
            command=self.open_add_dialog,
        ).pack(side="left")

        tk.Frame(header_wrap, bg=self.theme["border"], height=1).pack(fill="x")

    def _build_statusbar(self, parent: tk.Misc) -> None:
        tk.Frame(parent, bg=self.theme["border"], height=1).pack(fill="x")
        bar = tk.Frame(
            parent,
            bg=self.theme["surface"],
            padx=self._s(16),
            pady=self._s(5),
        )
        bar.pack(fill="x")

        self.toast_label = tk.Label(
            bar,
            text="Ready",
            bg=self.theme["surface"],
            fg=self.theme["text_muted"],
            font=(FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self.toast_label.pack(side="left")

        tk.Label(
            bar,
            text="Tip: Double-click row to edit  •  Delete key to remove  •  Ctrl+F to search",
            bg=self.theme["surface"],
            fg=self.theme["text_muted"],
            font=(FONT_FAMILY, 8),
            anchor="e",
        ).pack(side="right")

    def _reset_filters(self) -> None:
        changed = (
            self.search_var.get() != ""
            or self.filter_category_var.get() != "All"
            or self.filter_period_var.get() != "All Time"
        )
        self.search_var.set("")
        self.filter_category_var.set("All")
        self.filter_period_var.set("All Time")
        if changed:
            self.refresh_data_views()

    def _on_search_changed(self, *_args) -> None:
        if self._search_after_id is not None:
            try:
                self.root.after_cancel(self._search_after_id)
            except Exception:
                pass
        self._search_after_id = self.root.after(120, self._run_debounced_search)

    def _run_debounced_search(self) -> None:
        self._search_after_id = None
        self.refresh_data_views()

    def _switch_view(self, view_key: str) -> None:
        if view_key == self.current_view:
            return
        self.current_view = view_key
        self._update_nav_styles()

        title_txt, sub_txt = self.VIEW_TITLES.get(view_key, ("ExpensePro", ""))
        if self.header_title_label is not None:
            self.header_title_label.configure(text=title_txt)
        if self.header_sub_label is not None:
            self.header_sub_label.configure(text=sub_txt)

        self._render_current_view()
        self.refresh_data_views()

    def _toggle_theme(self) -> None:
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.theme = THEMES[self.theme_name]
        self._apply_root_theme()
        self._build_shell()
        self.refresh_all()

    def _render_current_view(self) -> None:
        self._reset_view_refs()
        for child in self.content_area.winfo_children():
            child.destroy()

        if self.current_view == "overview":
            self._build_overview_view()
        elif self.current_view == "transactions":
            self._build_transactions_view()
        elif self.current_view == "analytics":
            self._build_analytics_view()
        elif self.current_view == "budgets":
            self._build_budgets_view()

    # ------------------------------------------------------------------
    # Views
    # ------------------------------------------------------------------

    def _build_kpi_row(self, parent: tk.Misc) -> None:
        row = tk.Frame(parent, bg=self.theme["bg"])
        row.pack(fill="x", pady=(0, self._s(10)))
        for i in range(4):
            row.columnconfigure(i, weight=1, uniform="kpi")

        specs = [
            ("total", "TOTAL SPEND", self.theme["accent"]),
            ("month", "THIS MONTH", self.theme["info"]),
            ("avg", "AVG TRANSACTION", self.theme["success"]),
            ("top", "TOP CATEGORY", self.theme["warning"]),
        ]

        for idx, (key, title, stripe_color) in enumerate(specs):
            pad = (0, self._s(10)) if idx < 3 else (0, 0)
            outer, body = make_card(row, self.theme, padx=self._s(14), pady=self._s(9))
            outer.grid(row=0, column=idx, sticky="nsew", padx=pad)

            top_bar = tk.Frame(body, bg=self.theme["surface"])
            top_bar.pack(fill="x")
            tk.Frame(
                top_bar,
                bg=stripe_color,
                width=self._s(4),
                height=self._s(12),
            ).pack(side="left", padx=(0, self._s(6)))
            tk.Label(
                top_bar,
                text=title,
                bg=self.theme["surface"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 8, "bold"),
            ).pack(side="left")

            val_lbl = tk.Label(
                body,
                text="₹0.00",
                bg=self.theme["surface"],
                fg=self.theme["text"],
                font=(FONT_FAMILY, 15, "bold"),
                anchor="w",
            )
            val_lbl.pack(fill="x", pady=(4, 1))

            sub_lbl = tk.Label(
                body,
                text="—",
                bg=self.theme["surface"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 8),
                anchor="w",
            )
            sub_lbl.pack(fill="x")
            self.kpi_labels[key] = (val_lbl, sub_lbl)

    def _build_quick_add_card(self, parent: tk.Misc) -> None:
        outer, body = make_card(parent, self.theme, padx=self._s(14), pady=self._s(9))
        outer.pack(fill="x", pady=(0, self._s(10)))

        grid = tk.Frame(body, bg=self.theme["surface"])
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=2)
        grid.columnconfigure(1, weight=2)
        grid.columnconfigure(2, weight=2)
        grid.columnconfigure(3, weight=2)
        grid.columnconfigure(4, weight=3)
        grid.columnconfigure(5, weight=0)

        fields = [
            (0, "Amount (₹)", self.qa_amount_var, "entry", None),
            (1, "Category", self.qa_category_var, "combo", self.db.get_all_categories()),
            (2, "Method", self.qa_method_var, "combo", PAYMENT_METHODS),
            (3, "Date (YYYY-MM-DD)", self.qa_date_var, "entry", None),
            (4, "Note (optional)", self.qa_note_var, "entry", None),
        ]

        for col, label, var, kind, values in fields:
            cell = tk.Frame(grid, bg=self.theme["surface"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, self._s(8)))
            tk.Label(
                cell,
                text=label,
                bg=self.theme["surface"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 8, "bold"),
                anchor="w",
            ).pack(fill="x", pady=(0, 2))

            if kind == "combo":
                ttk.Combobox(
                    cell,
                    textvariable=var,
                    values=values,
                    state="readonly",
                    style="Pro.TCombobox",
                ).pack(fill="x")
            else:
                ent = tk.Entry(
                    cell,
                    textvariable=var,
                    bg=self.theme["input_bg"],
                    fg=self.theme["text"],
                    insertbackground=self.theme["text"],
                    relief="solid",
                    bd=1,
                    highlightthickness=1,
                    highlightbackground=self.theme["input_border"],
                    highlightcolor=self.theme["accent"],
                    font=(FONT_FAMILY, 9),
                )
                ent.pack(fill="x", ipady=self._s(3))
                ent.bind("<Return>", lambda _e: self._submit_quick_add())
                if col == 0:
                    self.qa_amount_entry = ent

        btn_cell = tk.Frame(grid, bg=self.theme["surface"])
        btn_cell.grid(row=0, column=5, sticky="s")
        HoverButton(
            btn_cell,
            text="Save Expense",
            bg_color=self.theme["success"],
            hover_color=self.theme["success_hover"],
            fg_color="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"),
            padx=14,
            pady=5,
            command=self._submit_quick_add,
        ).pack()

    def _build_table_card(self, parent: tk.Misc, title: str = "Transactions") -> tk.Frame:
        outer, body = make_card(parent, self.theme, padx=self._s(12), pady=self._s(10))

        top = tk.Frame(body, bg=self.theme["surface"])
        top.pack(fill="x", pady=(0, self._s(6)))

        tk.Label(
            top,
            text=title,
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side="left")

        self.table_summary_label = tk.Label(
            top,
            text="",
            bg=self.theme["surface"],
            fg=self.theme["text_muted"],
            font=(FONT_FAMILY, 8),
        )
        self.table_summary_label.pack(side="left", padx=(8, 0))

        HoverButton(
            top,
            text="Remove",
            bg_color=self.theme["danger"],
            hover_color=self.theme["danger_hover"],
            fg_color="#FFFFFF",
            font=(FONT_FAMILY, 8, "bold"),
            padx=11,
            pady=4,
            command=self.delete_selected_expenses,
        ).pack(side="right")

        HoverButton(
            top,
            text="Edit",
            bg_color=self.theme["surface_alt"],
            hover_color=self.theme["border"],
            fg_color=self.theme["text"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=11,
            pady=4,
            command=self.edit_selected_expense,
        ).pack(side="right", padx=(0, 6))

        tree_wrap = tk.Frame(body, bg=self.theme["surface"])
        tree_wrap.pack(fill="both", expand=True)

        columns = ("id", "date", "category", "payment_method", "note", "amount")
        tree = ttk.Treeview(
            tree_wrap,
            columns=columns,
            show="headings",
            style="Pro.Treeview",
            selectmode="extended",
        )

        col_specs = [
            ("id", "ID", self._s(38), "center", False),
            ("date", "Date", self._s(92), "center", False),
            ("category", "Category", self._s(96), "w", False),
            ("payment_method", "Method", self._s(90), "w", False),
            ("note", "Note", self._s(110), "w", True),
            ("amount", "Amount", self._s(106), "e", False),
        ]
        for col_id, label, width, anchor, stretch in col_specs:
            tree.heading(
                col_id,
                text=label,
                command=lambda c=col_id: self._sort_by_column(c),
            )
            tree.column(col_id, width=width, minwidth=self._s(34), anchor=anchor, stretch=stretch)

        vsb = ttk.Scrollbar(
            tree_wrap,
            orient="vertical",
            command=tree.yview,
            style="Pro.Vertical.TScrollbar",
        )
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        def _on_double_click(event: tk.Event) -> None:
            if tree.identify_region(event.x, event.y) == "cell":
                self.edit_selected_expense()

        tree.bind("<Double-1>", _on_double_click)
        tree.bind("<Delete>", lambda _e: self.delete_selected_expenses())
        tree.bind("<BackSpace>", lambda _e: self.delete_selected_expenses())

        menu = tk.Menu(tree, tearoff=0, bg=self.theme["surface"], fg=self.theme["text"])
        menu.add_command(label="Edit Expense", command=self.edit_selected_expense)
        menu.add_command(label="Remove Selected", command=self.delete_selected_expenses)

        def _popup(event: tk.Event) -> None:
            row_id = tree.identify_row(event.y)
            if row_id:
                if row_id not in tree.selection():
                    tree.selection_set(row_id)
                menu.tk_popup(event.x_root, event.y_root)

        tree.bind("<Button-3>", _popup)

        self.tree = tree
        return outer

    def _build_overview_view(self) -> None:
        self._build_kpi_row(self.content_area)
        self._build_quick_add_card(self.content_area)

        split = tk.Frame(self.content_area, bg=self.theme["bg"])
        split.pack(fill="both", expand=True)
        split.columnconfigure(0, weight=58, uniform="ov_split")
        split.columnconfigure(1, weight=42, uniform="ov_split")
        split.rowconfigure(0, weight=1)

        table_card = self._build_table_card(split, title="Recent Transactions")
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, self._s(10)))

        charts_col = tk.Frame(split, bg=self.theme["bg"])
        charts_col.grid(row=0, column=1, sticky="nsew")
        charts_col.rowconfigure(0, weight=1, uniform="ov_chart")
        charts_col.rowconfigure(1, weight=1, uniform="ov_chart")
        charts_col.columnconfigure(0, weight=1)

        donut_outer, donut_body = make_card(charts_col, self.theme, padx=self._s(10), pady=self._s(8))
        donut_outer.grid(row=0, column=0, sticky="nsew", pady=(0, self._s(8)))
        tk.Label(
            donut_body,
            text="Spending by Category",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.donut_panel = ChartPanel(
            donut_body, self.theme, dpi=self.chart_dpi, min_height=self._s(150)
        )
        self.donut_panel.pack(fill="both", expand=True)

        bar_outer, bar_body = make_card(charts_col, self.theme, padx=self._s(10), pady=self._s(8))
        bar_outer.grid(row=1, column=0, sticky="nsew")
        tk.Label(
            bar_body,
            text="Monthly Spend Trend",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.monthly_panel = ChartPanel(
            bar_body, self.theme, dpi=self.chart_dpi, min_height=self._s(150)
        )
        self.monthly_panel.pack(fill="both", expand=True)

    def _build_transactions_view(self) -> None:
        self._build_quick_add_card(self.content_area)
        table_card = self._build_table_card(self.content_area, title="All Transactions")
        table_card.pack(fill="both", expand=True)

    def _build_analytics_view(self) -> None:
        self._build_kpi_row(self.content_area)

        grid = tk.Frame(self.content_area, bg=self.theme["bg"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="an_col")
        grid.columnconfigure(1, weight=1, uniform="an_col")
        grid.rowconfigure(0, weight=1)
        grid.rowconfigure(1, weight=1)

        c1_outer, c1_body = make_card(grid, self.theme, padx=self._s(12), pady=self._s(8))
        c1_outer.grid(row=0, column=0, sticky="nsew", padx=(0, self._s(8)), pady=(0, self._s(8)))
        tk.Label(
            c1_body,
            text="Category Share (Donut)",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.donut_panel = ChartPanel(
            c1_body, self.theme, dpi=self.chart_dpi, min_height=self._s(140)
        )
        self.donut_panel.pack(fill="both", expand=True)

        c2_outer, c2_body = make_card(grid, self.theme, padx=self._s(12), pady=self._s(8))
        c2_outer.grid(row=0, column=1, sticky="nsew", pady=(0, self._s(8)))
        tk.Label(
            c2_body,
            text="Monthly Trend",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.monthly_panel = ChartPanel(
            c2_body, self.theme, dpi=self.chart_dpi, min_height=self._s(140)
        )
        self.monthly_panel.pack(fill="both", expand=True)

        c3_outer, c3_body = make_card(grid, self.theme, padx=self._s(12), pady=self._s(8))
        c3_outer.grid(row=1, column=0, sticky="nsew", padx=(0, self._s(8)))
        tk.Label(
            c3_body,
            text="Category Spend Comparison",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.cat_bar_panel = ChartPanel(
            c3_body, self.theme, dpi=self.chart_dpi, min_height=self._s(140)
        )
        self.cat_bar_panel.pack(fill="both", expand=True)

        c4_outer, c4_body = make_card(grid, self.theme, padx=self._s(12), pady=self._s(8))
        c4_outer.grid(row=1, column=1, sticky="nsew")
        tk.Label(
            c4_body,
            text="Spending Insights",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, self._s(4)))
        self.insights_container = tk.Frame(c4_body, bg=self.theme["surface"])
        self.insights_container.pack(fill="both", expand=True)

    def _build_budgets_view(self) -> None:
        edit_outer, edit_body = make_card(self.content_area, self.theme, padx=self._s(14), pady=self._s(10))
        edit_outer.pack(fill="x", pady=(0, self._s(10)))

        tk.Label(
            edit_body,
            text="Set Monthly Budget Limit",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, self._s(6)))

        form = tk.Frame(edit_body, bg=self.theme["surface"])
        form.pack(fill="x")

        self.budget_cat_var = tk.StringVar(value="Overall")
        self.budget_limit_var = tk.StringVar(
            value=f"{self.db.get_budget('Overall'):.0f}"
        )

        tk.Label(
            form,
            text="Scope / Category:",
            bg=self.theme["surface"],
            fg=self.theme["text_secondary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left", padx=(0, 8))

        budget_choices = ["Overall"] + self.db.get_all_categories()
        b_combo = ttk.Combobox(
            form,
            textvariable=self.budget_cat_var,
            values=budget_choices,
            state="readonly",
            width=16,
            style="Pro.TCombobox",
        )
        b_combo.pack(side="left", padx=(0, 14))

        def _on_bcat_change(_e=None) -> None:
            cat = self.budget_cat_var.get()
            self.budget_limit_var.set(f"{self.db.get_budget(cat):.0f}")

        b_combo.bind("<<ComboboxSelected>>", _on_bcat_change)

        tk.Label(
            form,
            text="Monthly Limit (₹):",
            bg=self.theme["surface"],
            fg=self.theme["text_secondary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side="left", padx=(0, 8))

        limit_entry = tk.Entry(
            form,
            textvariable=self.budget_limit_var,
            bg=self.theme["input_bg"],
            fg=self.theme["text"],
            insertbackground=self.theme["text"],
            relief="solid",
            bd=1,
            width=16,
            font=(FONT_FAMILY, 10),
        )
        limit_entry.pack(side="left", ipady=self._s(3), padx=(0, 12))
        limit_entry.bind("<Return>", lambda _e: self._save_budget_limit())

        HoverButton(
            form,
            text="Save Budget",
            bg_color=self.theme["accent"],
            hover_color=self.theme["accent_hover"],
            fg_color="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"),
            padx=14,
            pady=5,
            command=self._save_budget_limit,
        ).pack(side="left")

        prog_outer, prog_body = make_card(self.content_area, self.theme, padx=self._s(14), pady=self._s(10))
        prog_outer.pack(fill="both", expand=True)

        cur_month = datetime.now().strftime("%B %Y")
        tk.Label(
            prog_body,
            text=f"Monthly Budget Progress — {cur_month}",
            bg=self.theme["surface"],
            fg=self.theme["text"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, self._s(8)))

        scroll_wrap = tk.Frame(prog_body, bg=self.theme["surface"])
        scroll_wrap.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            scroll_wrap,
            bg=self.theme["surface"],
            highlightthickness=0,
            bd=0,
        )
        vsb = ttk.Scrollbar(
            scroll_wrap,
            orient="vertical",
            command=canvas.yview,
            style="Pro.Vertical.TScrollbar",
        )
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        inner = tk.Frame(canvas, bg=self.theme["surface"])
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        inner.bind(
            "<Configure>",
            lambda _e: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda e: canvas.itemconfigure(win_id, width=e.width),
        )

        def _on_wheel(event: tk.Event) -> None:
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        self.budget_canvas = canvas
        self.budget_container = inner

    # ------------------------------------------------------------------
    # Data Refresh & Rendering
    # ------------------------------------------------------------------

    def refresh_all(self) -> None:
        self._refresh_filter_dropdowns()
        self.refresh_data_views()

    def _refresh_filter_dropdowns(self) -> None:
        if self.period_combo is not None:
            months = self.db.get_distinct_months()
            periods = ["All Time", "This Month", "Last 30 Days", "This Year"] + months
            self.period_combo.configure(values=periods)
            if self.filter_period_var.get() not in periods:
                self.filter_period_var.set("All Time")

        if self.category_combo is not None:
            cats = ["All"] + self.db.get_all_categories()
            self.category_combo.configure(values=cats)
            if self.filter_category_var.get() not in cats:
                self.filter_category_var.set("All")

    def refresh_data_views(self) -> None:
        rows = self.db.fetch_expenses(
            search=self.search_var.get(),
            category=self.filter_category_var.get(),
            period=self.filter_period_var.get(),
            sort_by=self.sort_by,
            sort_desc=self.sort_desc,
        )
        self._filtered_rows = rows
        stats = self.db.get_summary_stats(rows)

        self._update_kpis(stats)
        self._update_tree(rows, stats["total"])
        self._update_charts(stats)
        self._update_insights(stats)
        self._update_budgets_grid()

    def _update_kpis(self, stats: dict[str, Any]) -> None:
        if not self.kpi_labels:
            return

        if "total" in self.kpi_labels:
            val, sub = self.kpi_labels["total"]
            val.configure(text=format_inr(stats["total"]))
            cnt = stats["count"]
            sub.configure(text=f"{cnt} transaction{'s' if cnt != 1 else ''} in view")

        if "month" in self.kpi_labels:
            val, sub = self.kpi_labels["month"]
            this_m = stats["this_month_total"]
            budget = stats["overall_budget"]
            pct = (this_m / budget * 100.0) if budget > 0 else 0.0
            val.configure(text=format_inr(this_m))
            sub.configure(
                text=f"{pct:.0f}% of {format_inr(budget)} budget",
                fg=self.theme["danger"] if pct > 100 else self.theme["text_muted"],
            )

        if "avg" in self.kpi_labels:
            val, sub = self.kpi_labels["avg"]
            val.configure(text=format_inr(stats["avg"]))
            sub.configure(text=f"Highest: {format_inr(stats['highest'])}")

        if "top" in self.kpi_labels:
            val, sub = self.kpi_labels["top"]
            val.configure(text=stats["top_category"])
            if stats["top_category"] != "—":
                sub.configure(
                    text=f"{format_inr(stats['top_category_amount'])} ({stats['top_category_pct']:.1f}%)"
                )
            else:
                sub.configure(text="No category data")

    def _update_tree(self, rows: list[dict[str, Any]], total: float) -> None:
        if self.tree is None:
            return

        for item in self.tree.get_children():
            self.tree.delete(item)

        self.tree.tag_configure(
            "even",
            background=self.theme["row_even"],
            foreground=self.theme["text"],
        )
        self.tree.tag_configure(
            "odd",
            background=self.theme["row_odd"],
            foreground=self.theme["text"],
        )

        base_labels = {
            "id": "ID",
            "date": "Date",
            "category": "Category",
            "payment_method": "Method",
            "note": "Note",
            "amount": "Amount",
        }
        for col, base in base_labels.items():
            arrow = ""
            if col == self.sort_by:
                arrow = " ▼" if self.sort_desc else " ▲"
            self.tree.heading(col, text=f"{base}{arrow}")

        for idx, r in enumerate(rows):
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert(
                "",
                tk.END,
                values=(
                    r["id"],
                    r["date"],
                    r["category"],
                    r["payment_method"],
                    r["note"] or "—",
                    format_inr(r["amount"]),
                ),
                tags=(tag,),
            )

        if self.table_summary_label is not None:
            self.table_summary_label.configure(
                text=f"({len(rows)} entries • {format_inr(total)})"
            )

    def _update_charts(self, stats: dict[str, Any]) -> None:
        if self.donut_panel is not None:
            self.donut_panel.set_theme(self.theme)
            self.donut_panel.render_donut(stats["category_totals"])

        if self.monthly_panel is not None:
            self.monthly_panel.set_theme(self.theme)
            self.monthly_panel.render_monthly_bar(self.db.get_monthly_trend(limit=8))

        if self.cat_bar_panel is not None:
            self.cat_bar_panel.set_theme(self.theme)
            self.cat_bar_panel.render_category_bars(stats["category_totals"])

    def _update_insights(self, stats: dict[str, Any]) -> None:
        if self.insights_container is None:
            return
        for child in self.insights_container.winfo_children():
            child.destroy()

        this_m = stats["this_month_total"]
        last_m = stats["last_month_total"]
        if last_m > 0:
            diff_pct = ((this_m - last_m) / last_m) * 100.0
            trend_msg = (
                f"{'Up' if diff_pct >= 0 else 'Down'} {abs(diff_pct):.1f}% vs last month "
                f"({format_inr(last_m)})"
            )
        else:
            trend_msg = f"This month: {format_inr(this_m)}"

        method_totals: dict[str, float] = {}
        for r in self._filtered_rows:
            m = r["payment_method"]
            method_totals[m] = method_totals.get(m, 0.0) + float(r["amount"])
        top_method = max(method_totals, key=lambda k: method_totals[k]) if method_totals else "—"

        lines = [
            ("Top Category", f"{stats['top_category']} — {format_inr(stats['top_category_amount'])} ({stats['top_category_pct']:.1f}%)"),
            ("Monthly Pace", trend_msg),
            ("Largest Expense", format_inr(stats["highest"])),
            ("Primary Method", f"{top_method} ({format_inr(method_totals.get(top_method, 0.0))})"),
            ("Overall Budget Limit", format_inr(stats["overall_budget"])),
        ]

        for label, val in lines:
            row = tk.Frame(
                self.insights_container,
                bg=self.theme["surface_alt"],
                padx=self._s(10),
                pady=self._s(4),
            )
            row.pack(fill="x", pady=2)
            tk.Label(
                row,
                text=label,
                bg=self.theme["surface_alt"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 8, "bold"),
                anchor="w",
            ).pack(side="left")
            tk.Label(
                row,
                text=val,
                bg=self.theme["surface_alt"],
                fg=self.theme["text"],
                font=(FONT_FAMILY, 9, "bold"),
                anchor="e",
            ).pack(side="right")

    def _update_budgets_grid(self) -> None:
        if self.budget_container is None:
            return
        for child in self.budget_container.winfo_children():
            child.destroy()

        budgets = self.db.get_budgets()
        month_spend = self.db.get_month_category_spend()
        total_month = sum(month_spend.values())

        items: list[tuple[str, float, float]] = [
            ("Overall", total_month, budgets.get("Overall", 50000.0))
        ]
        for cat in self.db.get_all_categories():
            limit = budgets.get(cat, 5000.0)
            spent = month_spend.get(cat, 0.0)
            items.append((cat, spent, limit))

        self.budget_container.columnconfigure(0, weight=1, uniform="bcol")
        self.budget_container.columnconfigure(1, weight=1, uniform="bcol")

        for idx, (cat, spent, limit) in enumerate(items):
            r = idx // 2
            c = idx % 2
            pad = (0, self._s(10)) if c == 0 else (0, 0)

            card = tk.Frame(
                self.budget_container,
                bg=self.theme["surface_alt"],
                padx=self._s(12),
                pady=self._s(9),
            )
            card.grid(row=r, column=c, sticky="ew", padx=pad, pady=self._s(4))

            top = tk.Frame(card, bg=self.theme["surface_alt"])
            top.pack(fill="x")

            dot_color = self.theme["accent"] if cat == "Overall" else get_category_color(cat)
            tk.Frame(
                top,
                bg=dot_color,
                width=self._s(9),
                height=self._s(9),
            ).pack(side="left", padx=(0, self._s(7)))
            tk.Label(
                top,
                text=cat,
                bg=self.theme["surface_alt"],
                fg=self.theme["text"],
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(side="left")

            pct = (spent / limit * 100.0) if limit > 0 else 0.0
            if pct > 100:
                status_txt, status_col = "Over Budget", self.theme["danger"]
            elif pct >= 80:
                status_txt, status_col = "Near Limit", self.theme["warning"]
            else:
                status_txt, status_col = "On Track", self.theme["success"]

            tk.Label(
                top,
                text=f"{status_txt} ({pct:.0f}%)",
                bg=self.theme["surface_alt"],
                fg=status_col,
                font=(FONT_FAMILY, 8, "bold"),
            ).pack(side="right")

            bar = tk.Canvas(
                card,
                height=self._s(7),
                bg=self.theme["border"],
                highlightthickness=0,
                bd=0,
            )
            bar.pack(fill="x", pady=(self._s(6), self._s(5)))

            def _draw_bar(
                event: tk.Event,
                canvas=bar,
                ratio=min(pct / 100.0, 1.0),
                color=status_col,
            ) -> None:
                canvas.delete("all")
                fill_w = max(0, int(event.width * ratio))
                if fill_w > 0:
                    canvas.create_rectangle(0, 0, fill_w, event.height, fill=color, outline="")

            bar.bind("<Configure>", _draw_bar)

            tk.Label(
                card,
                text=f"{format_inr(spent)} spent of {format_inr(limit)} limit",
                bg=self.theme["surface_alt"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 8),
                anchor="w",
            ).pack(fill="x")

        if self.budget_canvas is not None:
            self.budget_canvas.update_idletasks()
            self.budget_canvas.configure(scrollregion=self.budget_canvas.bbox("all"))

    # ------------------------------------------------------------------
    # Actions & CRUD
    # ------------------------------------------------------------------

    def _show_toast(self, message: str, is_error: bool = False) -> None:
        if self.toast_label is None:
            return
        if self._toast_after_id is not None:
            try:
                self.root.after_cancel(self._toast_after_id)
            except Exception:
                pass
        self.toast_label.configure(
            text=message,
            fg=self.theme["danger"] if is_error else self.theme["success"],
        )
        self._toast_after_id = self.root.after(
            4000,
            lambda: (
                self.toast_label.configure(text="Ready", fg=self.theme["text_muted"])
                if self.toast_label
                else None
            ),
        )

    def _sort_by_column(self, col_id: str) -> None:
        if self.sort_by == col_id:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_by = col_id
            self.sort_desc = col_id in ("date", "amount", "id")
        self.refresh_data_views()

    def _ensure_new_entry_visible(self, category: str) -> None:
        """Reset conflicting active filters so newly saved entries appear immediately."""
        if self.search_var.get().strip():
            self.search_var.set("")
        if self.filter_category_var.get() not in ("All", category):
            self.filter_category_var.set("All")
        if self.filter_period_var.get() != "All Time":
            self.filter_period_var.set("All Time")

    def _submit_quick_add(self) -> None:
        try:
            amount = parse_amount(self.qa_amount_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid Amount",
                "Please enter a valid positive amount.",
                parent=self.root,
            )
            return

        try:
            date_str = normalize_date(self.qa_date_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid Date",
                "Please enter a valid date (e.g. 2026-12-05 or 05-12-2026).",
                parent=self.root,
            )
            return

        category = self.qa_category_var.get().strip() or "Other"
        method = self.qa_method_var.get().strip() or "UPI"
        note = self.qa_note_var.get().strip()

        self.db.add_expense(amount, category, date_str, method, note)
        self.qa_amount_var.set("")
        self.qa_note_var.set("")
        self.qa_date_var.set(date_str)
        self._ensure_new_entry_visible(category)
        if self.qa_amount_entry is not None:
            self.qa_amount_entry.focus_set()
        self.refresh_all()
        self._show_toast(f"Saved {format_inr(amount)} ({category})")

    def open_add_dialog(self) -> None:
        dlg = ExpenseDialog(
            self.root,
            self.theme,
            self.db.get_all_categories(),
            scale=self.scale,
            title="Add New Expense",
        )
        self.root.wait_window(dlg)
        if dlg.result:
            r = dlg.result
            self.db.add_expense(
                r["amount"],
                r["category"],
                r["date"],
                r["payment_method"],
                r["note"],
            )
            self._ensure_new_entry_visible(r["category"])
            self.refresh_all()
            self._show_toast(f"Saved {format_inr(r['amount'])} ({r['category']})")

    def edit_selected_expense(self) -> None:
        if self.tree is None:
            return
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Please click a row in the table first to edit it.",
                parent=self.root,
            )
            return

        expense_id = int(self.tree.item(selected[0], "values")[0])
        record = self.db.get_expense_by_id(expense_id)
        if not record:
            return

        dlg = ExpenseDialog(
            self.root,
            self.theme,
            self.db.get_all_categories(),
            scale=self.scale,
            title=f"Edit Expense #{expense_id}",
            initial=record,
        )
        self.root.wait_window(dlg)
        if dlg.result:
            r = dlg.result
            self.db.update_expense(
                expense_id,
                r["amount"],
                r["category"],
                r["date"],
                r["payment_method"],
                r["note"],
            )
            self.refresh_all()
            self._show_toast(f"Updated expense #{expense_id}")

    def delete_selected_expenses(self) -> None:
        if self.tree is None:
            return
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning(
                "No Selection",
                "Please select one or more rows in the table to remove.",
                parent=self.root,
            )
            return

        count = len(selected)
        confirm = messagebox.askyesno(
            "Confirm Remove",
            f"Remove {count} selected expense{'s' if count > 1 else ''}? This cannot be undone.",
            parent=self.root,
        )
        if not confirm:
            return

        ids = [int(self.tree.item(item, "values")[0]) for item in selected]
        self.db.delete_expenses(ids)
        self.refresh_all()
        self._show_toast(f"Removed {count} {'entries' if count > 1 else 'entry'}")

    def _save_budget_limit(self) -> None:
        cat = self.budget_cat_var.get()
        try:
            limit = parse_amount(self.budget_limit_var.get())
        except ValueError:
            messagebox.showerror(
                "Invalid Budget",
                "Please enter a positive budget limit.",
                parent=self.root,
            )
            return

        self.db.set_budget(cat, limit)
        self.budget_limit_var.set(f"{limit:.0f}")
        self.refresh_data_views()
        self._show_toast(f"Saved {cat} budget: {format_inr(limit)}")

    def export_filtered_csv(self) -> None:
        if not self._filtered_rows:
            messagebox.showinfo(
                "No Data",
                "There are no transactions matching your current filter to export.",
                parent=self.root,
            )
            return

        default_name = f"expenses_{datetime.now().strftime('%Y%m%d')}.csv"
        filepath = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Expenses to CSV",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filepath:
            return

        self.db.export_csv(self._filtered_rows, filepath)
        self._show_toast(f"Exported {len(self._filtered_rows)} rows to CSV")

    def on_close(self) -> None:
        self.db.close()
        self.root.destroy()


def main() -> None:
    _enable_high_dpi()
    root = tk.Tk()
    app = ExpenseTrackerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
