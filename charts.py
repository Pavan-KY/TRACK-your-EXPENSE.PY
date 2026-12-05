"""Responsive, cached embedded Matplotlib charts styled for ExpensePro."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from database import format_inr
from theme import FONT_FAMILY, get_category_color

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAS_MATPLOTLIB = True
except ImportError:
    FigureCanvasTkAgg = None  # type: ignore[assignment]
    Figure = None  # type: ignore[assignment]
    HAS_MATPLOTLIB = False


def _short_inr(val: float) -> str:
    if val >= 10000000:
        return f"₹{val / 10000000:.1f}Cr"
    if val >= 100000:
        return f"₹{val / 100000:.1f}L"
    if val >= 1000:
        return f"₹{val / 1000:.1f}k"
    return f"₹{val:.0f}"


class ChartPanel(tk.Frame):
    """Reusable Tkinter frame that caches and responsively resizes Matplotlib charts."""

    def __init__(
        self,
        master: tk.Misc,
        theme: dict[str, str],
        dpi: float = 96.0,
        min_height: int = 160,
        **kwargs,
    ) -> None:
        super().__init__(master, bg=theme["surface"], height=min_height, **kwargs)
        self.pack_propagate(False)
        self.theme = theme
        self._base_dpi = dpi
        self._canvas: Any = None
        self._figure: Any = None
        self._empty_label: tk.Label | None = None
        self._last_signature: Any = None
        self._resize_after_id: str | None = None
        self._current_size: tuple[int, int] = (460, max(180, min_height))

        self.bind("<Configure>", self._on_configure)

    def set_theme(self, theme: dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        if self._empty_label is not None:
            self._empty_label.configure(bg=theme["surface"], fg=theme["text_muted"])

    def _actual_widget_size(self) -> tuple[int, int]:
        w = self.winfo_width()
        h = self.winfo_height()
        if w >= 60 and h >= 60:
            self._current_size = (w, h)
        return self._current_size

    def _on_configure(self, event: tk.Event) -> None:
        w, h = int(event.width), int(event.height)
        if w < 60 or h < 60:
            return
        if abs(w - self._current_size[0]) < 4 and abs(h - self._current_size[1]) < 4:
            return
        self._current_size = (w, h)
        if self._figure is None or self._canvas is None:
            return
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.after(50, self._apply_resize)

    def _apply_resize(self) -> None:
        self._resize_after_id = None
        if self._figure is None or self._canvas is None:
            return
        w, h = self._current_size
        if w < 60 or h < 60:
            return
        # Always divide by self._figure.dpi so Figure pixels match Tk PhotoImage 1:1
        fig_dpi = float(self._figure.dpi) or self._base_dpi
        self._figure.set_size_inches(w / fig_dpi, h / fig_dpi, forward=False)
        self._canvas.draw_idle()

    def _ensure_canvas(self) -> tuple[Any, Any]:
        if self._empty_label is not None:
            self._empty_label.destroy()
            self._empty_label = None

        w, h = self._actual_widget_size()

        if self._figure is None or self._canvas is None:
            fig = Figure(
                figsize=(max(2.0, w / self._base_dpi), max(1.5, h / self._base_dpi)),
                dpi=self._base_dpi,
                facecolor=self.theme["chart_bg"],
            )
            canvas = FigureCanvasTkAgg(fig, master=self)
            widget = canvas.get_tk_widget()
            widget.configure(bg=self.theme["chart_bg"], highlightthickness=0, width=10, height=10)
            widget.pack(fill="both", expand=True)
            self._figure = fig
            self._canvas = canvas
        else:
            self._figure.set_facecolor(self.theme["chart_bg"])
            self._canvas.get_tk_widget().configure(bg=self.theme["chart_bg"])

        fig_dpi = float(self._figure.dpi) or self._base_dpi
        self._figure.set_size_inches(w / fig_dpi, h / fig_dpi, forward=False)
        self._figure.clear()
        return self._figure, self._canvas

    def _show_empty(self, message: str) -> None:
        self._last_signature = ("empty", self.theme["name"], message)
        if self._canvas is not None:
            self._canvas.get_tk_widget().destroy()
            self._canvas = None
            self._figure = None
        if self._empty_label is None:
            self._empty_label = tk.Label(
                self,
                text=message,
                bg=self.theme["surface"],
                fg=self.theme["text_muted"],
                font=(FONT_FAMILY, 9),
                justify="center",
            )
            self._empty_label.pack(expand=True, fill="both")
        else:
            self._empty_label.configure(
                text=message,
                bg=self.theme["surface"],
                fg=self.theme["text_muted"],
            )

    def render_donut(self, category_totals: dict[str, float]) -> None:
        if not HAS_MATPLOTLIB:
            self._show_empty("Install matplotlib to view charts:\npip install matplotlib")
            return

        items = tuple(
            sorted(
                ((k, round(float(v), 2)) for k, v in category_totals.items() if v > 0),
                key=lambda x: x[1],
                reverse=True,
            )
        )
        if not items:
            self._show_empty("No expenses in this period yet.\nAdd an expense to see the breakdown.")
            return

        w, _h = self._actual_widget_size()
        sig = ("donut", self.theme["name"], items, w >= 360)
        if sig == self._last_signature:
            return
        self._last_signature = sig

        labels = [k for k, _ in items]
        values = [v for _, v in items]
        colors = [get_category_color(k) for k in labels]
        total = sum(values)

        fig, canvas = self._ensure_canvas()
        ax = fig.add_subplot(111)
        ax.set_facecolor(self.theme["chart_bg"])

        wedges, _ = ax.pie(
            values,
            colors=colors,
            startangle=140,
            radius=0.92,
            wedgeprops={"width": 0.34, "edgecolor": self.theme["chart_bg"], "linewidth": 2.0},
        )
        ax.set_aspect("equal")

        ax.text(
            0,
            0.07,
            _short_inr(total),
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color=self.theme["text"],
        )
        ax.text(
            0,
            -0.16,
            "Total",
            ha="center",
            va="center",
            fontsize=7.5,
            color=self.theme["text_muted"],
        )

        legend_labels = [
            f"{lbl} ({val / total * 100:.0f}%)"
            for lbl, val in zip(labels[:6], values[:6])
        ]
        leg = ax.legend(
            wedges[:6],
            legend_labels,
            loc="center left",
            bbox_to_anchor=(0.94, 0.5),
            frameon=False,
            fontsize=7.5,
            handlelength=0.9,
            handleheight=0.9,
            labelspacing=0.4,
        )
        for txt in leg.get_texts():
            txt.set_color(self.theme["text_secondary"])

        fig.subplots_adjust(left=0.02, right=0.56, top=0.94, bottom=0.06)
        canvas.draw_idle()

    def render_monthly_bar(self, monthly_data: list[tuple[str, float]]) -> None:
        if not HAS_MATPLOTLIB:
            self._show_empty("Install matplotlib to view charts.")
            return

        cleaned = tuple((m, round(float(v), 2)) for m, v in monthly_data)
        if not cleaned:
            self._show_empty("No monthly trend data available yet.")
            return

        sig = ("monthly_bar", self.theme["name"], cleaned)
        if sig == self._last_signature:
            return
        self._last_signature = sig

        months = [m for m, _ in cleaned]
        totals = [v for _, v in cleaned]

        fig, canvas = self._ensure_canvas()
        ax = fig.add_subplot(111)
        ax.set_facecolor(self.theme["chart_bg"])

        bar_colors = [
            self.theme["accent"] if idx == len(months) - 1 else self.theme["info"]
            for idx in range(len(months))
        ]
        bar_w = 0.34 if len(months) == 1 else 0.48
        bars = ax.bar(months, totals, width=bar_w, color=bar_colors, zorder=3)
        if len(months) == 1:
            ax.set_xlim(-0.7, 0.7)

        ax.grid(axis="y", linestyle="--", linewidth=0.7, color=self.theme["chart_grid"], zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color(self.theme["border"])

        ax.tick_params(axis="x", colors=self.theme["text_muted"], labelsize=7.5, length=0)
        ax.tick_params(axis="y", colors=self.theme["text_muted"], labelsize=7.5, length=0)
        ax.yaxis.set_major_formatter(lambda x, _pos: _short_inr(x))

        max_val = max(totals) if totals else 0
        if max_val > 0:
            ax.set_ylim(0, max_val * 1.26)

        for bar, val in zip(bars, totals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + (max_val * 0.03 if max_val else 1),
                _short_inr(val),
                ha="center",
                va="bottom",
                fontsize=7.5,
                fontweight="bold",
                color=self.theme["text_secondary"],
            )

        fig.subplots_adjust(left=0.17, right=0.96, top=0.88, bottom=0.18)
        canvas.draw_idle()

    def render_category_bars(self, category_totals: dict[str, float]) -> None:
        if not HAS_MATPLOTLIB:
            self._show_empty("Install matplotlib to view charts.")
            return

        items = tuple(
            sorted(
                ((k, round(float(v), 2)) for k, v in category_totals.items() if v > 0),
                key=lambda x: x[1],
            )
        )
        if not items:
            self._show_empty("No category spending data in this period.")
            return

        sig = ("cat_bars", self.theme["name"], items)
        if sig == self._last_signature:
            return
        self._last_signature = sig

        labels = [k for k, _ in items]
        values = [v for _, v in items]
        colors = [get_category_color(k) for k in labels]

        fig, canvas = self._ensure_canvas()
        ax = fig.add_subplot(111)
        ax.set_facecolor(self.theme["chart_bg"])

        bars = ax.barh(labels, values, height=0.48, color=colors, zorder=3)
        ax.grid(axis="x", linestyle="--", linewidth=0.7, color=self.theme["chart_grid"], zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["bottom"].set_visible(False)
        ax.spines["left"].set_color(self.theme["border"])

        ax.tick_params(axis="x", colors=self.theme["text_muted"], labelsize=7.5, length=0)
        ax.tick_params(axis="y", colors=self.theme["text"], labelsize=8, length=0)
        ax.xaxis.set_major_formatter(lambda x, _pos: _short_inr(x))

        max_val = max(values) if values else 0
        if max_val > 0:
            ax.set_xlim(0, max_val * 1.38)

        for bar, val in zip(bars, values):
            ax.text(
                bar.get_width() + (max_val * 0.02 if max_val else 1),
                bar.get_y() + bar.get_height() / 2,
                format_inr(val),
                va="center",
                ha="left",
                fontsize=7.5,
                fontweight="bold",
                color=self.theme["text_secondary"],
            )

        fig.subplots_adjust(left=0.22, right=0.95, top=0.93, bottom=0.15)
        canvas.draw_idle()
