"""Modern FinTech theme tokens, DPI scaling helpers, and ttk styling."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

THEMES = {
    "light": {
        "name": "light",
        "bg": "#F3F5F9",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#E2E8F0",
        "sidebar_bg": "#0F172A",
        "sidebar_hover": "#1E293B",
        "sidebar_active": "#4F46E5",
        "sidebar_text": "#CBD5E1",
        "sidebar_text_active": "#FFFFFF",
        "text": "#0F172A",
        "text_secondary": "#475569",
        "text_muted": "#64748B",
        "accent": "#4F46E5",
        "accent_hover": "#4338CA",
        "accent_soft": "#EEF2FF",
        "success": "#10B981",
        "success_hover": "#059669",
        "success_soft": "#ECFDF5",
        "warning": "#F59E0B",
        "warning_soft": "#FFFBEB",
        "danger": "#EF4444",
        "danger_hover": "#DC2626",
        "danger_soft": "#FEF2F2",
        "info": "#0EA5E9",
        "row_even": "#FFFFFF",
        "row_odd": "#F8FAFC",
        "row_selected": "#E0E7FF",
        "row_selected_fg": "#1E1B4B",
        "input_bg": "#FFFFFF",
        "input_border": "#CBD5E1",
        "chart_bg": "#FFFFFF",
        "chart_grid": "#E2E8F0",
    },
    "dark": {
        "name": "dark",
        "bg": "#0B1120",
        "surface": "#111827",
        "surface_alt": "#1E293B",
        "border": "#1F2937",
        "sidebar_bg": "#070B14",
        "sidebar_hover": "#1E293B",
        "sidebar_active": "#6366F1",
        "sidebar_text": "#94A3B8",
        "sidebar_text_active": "#FFFFFF",
        "text": "#F8FAFC",
        "text_secondary": "#CBD5E1",
        "text_muted": "#94A3B8",
        "accent": "#6366F1",
        "accent_hover": "#4F46E5",
        "accent_soft": "#1E1B4B",
        "success": "#10B981",
        "success_hover": "#059669",
        "success_soft": "#064E3B",
        "warning": "#F59E0B",
        "warning_soft": "#451A03",
        "danger": "#EF4444",
        "danger_hover": "#DC2626",
        "danger_soft": "#450A0A",
        "info": "#38BDF8",
        "row_even": "#111827",
        "row_odd": "#162032",
        "row_selected": "#312E81",
        "row_selected_fg": "#FFFFFF",
        "input_bg": "#1E293B",
        "input_border": "#334155",
        "chart_bg": "#111827",
        "chart_grid": "#1F2937",
    },
}

CATEGORY_COLORS = {
    "Food": "#F97316",
    "Travel": "#0EA5E9",
    "Shopping": "#8B5CF6",
    "Bills": "#EF4444",
    "Education": "#10B981",
    "Health": "#EC4899",
    "Entertainment": "#F59E0B",
    "Other": "#64748B",
}

FONT_FAMILY = "Segoe UI"


def get_dpi_scale(root: tk.Misc) -> float:
    """Return Windows DPI scaling factor relative to 96 DPI (e.g., 1.0, 1.25, 1.5)."""
    try:
        dpi = root.winfo_fpixels("1i")
        return max(1.0, dpi / 96.0)
    except Exception:
        return 1.0


def dp(value: int, scale: float) -> int:
    """Scale a logical pixel dimension by the active DPI factor."""
    return max(1, int(round(value * scale)))


def get_category_color(category: str) -> str:
    return CATEGORY_COLORS.get(category, "#6366F1")


def apply_ttk_styles(root: tk.Misc, theme: dict[str, str], scale: float = 1.0) -> None:
    """Configure crisp ttk widget styles matching the active palette and DPI scale."""
    style = ttk.Style(root)
    style.theme_use("clam")

    # Treeview
    style.configure(
        "Pro.Treeview",
        background=theme["surface"],
        foreground=theme["text"],
        fieldbackground=theme["surface"],
        borderwidth=0,
        relief="flat",
        rowheight=dp(32, scale),
        font=(FONT_FAMILY, 10),
    )
    style.map(
        "Pro.Treeview",
        background=[("selected", theme["row_selected"])],
        foreground=[("selected", theme["row_selected_fg"])],
    )

    style.configure(
        "Pro.Treeview.Heading",
        background=theme["surface_alt"],
        foreground=theme["text_muted"],
        borderwidth=0,
        relief="flat",
        padding=(dp(8, scale), dp(7, scale)),
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map(
        "Pro.Treeview.Heading",
        background=[("active", theme["border"])],
        foreground=[("active", theme["text"])],
    )

    # Combobox
    style.configure(
        "Pro.TCombobox",
        fieldbackground=theme["input_bg"],
        background=theme["input_bg"],
        foreground=theme["text"],
        bordercolor=theme["input_border"],
        darkcolor=theme["input_border"],
        lightcolor=theme["input_border"],
        arrowcolor=theme["text_muted"],
        padding=(dp(6, scale), dp(4, scale)),
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "Pro.TCombobox",
        fieldbackground=[("readonly", theme["input_bg"])],
        foreground=[("readonly", theme["text"])],
        selectbackground=[("readonly", theme["input_bg"])],
        selectforeground=[("readonly", theme["text"])],
    )

    # Scrollbar
    style.configure(
        "Pro.Vertical.TScrollbar",
        background=theme["border"],
        troughcolor=theme["surface"],
        borderwidth=0,
        arrowsize=dp(12, scale),
    )


class HoverButton(tk.Button):
    """Flat modern button with smooth hover highlight."""

    def __init__(
        self,
        master: tk.Misc,
        bg_color: str,
        hover_color: str,
        fg_color: str = "#FFFFFF",
        **kwargs,
    ) -> None:
        self._bg_color = bg_color
        self._hover_color = hover_color
        defaults = {
            "bg": bg_color,
            "fg": fg_color,
            "activebackground": hover_color,
            "activeforeground": fg_color,
            "relief": "flat",
            "bd": 0,
            "cursor": "hand2",
            "font": (FONT_FAMILY, 10, "bold"),
            "padx": 12,
            "pady": 6,
        }
        defaults.update(kwargs)
        super().__init__(master, **defaults)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event=None) -> None:
        if str(self["state"]) != "disabled":
            self.configure(bg=self._hover_color)

    def _on_leave(self, _event=None) -> None:
        self.configure(bg=self._bg_color)

    def update_colors(self, bg_color: str, hover_color: str, fg_color: str = "#FFFFFF") -> None:
        self._bg_color = bg_color
        self._hover_color = hover_color
        self.configure(
            bg=bg_color,
            fg=fg_color,
            activebackground=hover_color,
            activeforeground=fg_color,
        )


def make_card(
    parent: tk.Misc,
    theme: dict[str, str],
    padx: int = 14,
    pady: int = 12,
) -> tuple[tk.Frame, tk.Frame]:
    """Create a bordered card container returning (outer_border_frame, inner_body_frame)."""
    outer = tk.Frame(
        parent,
        bg=theme["border"],
        bd=0,
        highlightthickness=0,
    )
    inner = tk.Frame(
        outer,
        bg=theme["surface"],
        padx=padx,
        pady=pady,
    )
    inner.pack(fill="both", expand=True, padx=1, pady=1)
    return outer, inner
