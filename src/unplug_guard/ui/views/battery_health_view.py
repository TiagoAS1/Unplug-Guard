"""Embedded Battery Health view for Unplug Guard (on-demand Windows/Linux report)."""

from __future__ import annotations

import logging
import sys
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk

from unplug_guard.core.battery_health import (
    BatteryHealthInfo,
    BatteryHealthReport,
    export_windows_battery_report_html,
    read_battery_health,
)
from unplug_guard.core.i18n import t
from unplug_guard.ui.theme import (
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_DESTRUCTIVE,
    COLOR_FG,
    COLOR_MUTED_FG,
    COLOR_PRIMARY,
    COLOR_PRIMARY_FG,
    COLOR_PRIMARY_HOVER,
    COLOR_SECONDARY,
    COLOR_SECONDARY_HOVER,
    COLOR_WARNING,
)

logger = logging.getLogger(__name__)

HEALTH_GOOD_THRESHOLD = 80.0
HEALTH_MODERATE_THRESHOLD = 60.0
EXPORT_FEEDBACK_DURATION_MS = 4000


def _health_semantic_color(health_pct: float | None) -> tuple[str, str]:
    """Map battery health percentage to the Design System semantic color tokens."""
    if health_pct is None:
        return COLOR_MUTED_FG
    if health_pct >= HEALTH_GOOD_THRESHOLD:
        return COLOR_PRIMARY
    if health_pct >= HEALTH_MODERATE_THRESHOLD:
        return COLOR_WARNING
    return COLOR_DESTRUCTIVE


def _health_status_key(health_pct: float | None) -> str:
    """Return the i18n key describing the battery health range."""
    if health_pct is None:
        return "battery_health.status_unavailable"
    if health_pct >= HEALTH_GOOD_THRESHOLD:
        return "battery_health.status_healthy"
    if health_pct >= HEALTH_MODERATE_THRESHOLD:
        return "battery_health.status_moderate"
    return "battery_health.status_worn"


def _format_capacity_pair(
    full_mwh: int | None, design_mwh: int | None
) -> str:
    """Format full-charge vs. design capacity consistently in mWh."""
    if full_mwh is None or design_mwh is None:
        return t("battery_health.not_available")
    return f"{full_mwh:,} / {design_mwh:,} mWh"


class BatteryHealthView(ctk.CTkFrame):
    """Embedded Battery Health screen loaded strictly on demand."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_back: Callable[[], None],
        on_fetch_health: Callable[[], BatteryHealthReport] = read_battery_health,
        on_export_html: Callable[[str], tuple[bool, str | None]] = export_windows_battery_report_html,
    ) -> None:
        super().__init__(master, fg_color="transparent", border_width=0)
        self._on_back = on_back
        self._on_fetch_health = on_fetch_health
        self._on_export_html = on_export_html

        self._loading = False
        self._exporting = False
        self._has_loaded_once = False
        self._last_report: BatteryHealthReport | None = None
        self._last_updated_str: str | None = None
        self._feedback_after_id: str | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        # Top navigation row (matches AboutView)
        top_bar = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        top_bar.pack(fill="x", pady=(0, 10))

        ctk.CTkButton(
            top_bar,
            text=f"←  {t('about.back')}",
            width=96,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self._on_back,
        ).pack(side="left")

        ctk.CTkLabel(
            top_bar,
            text=t("battery_health.title"),
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLOR_MUTED_FG,
        ).pack(side="right")

        # Subtitle + Refresh action row
        action_row = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        action_row.pack(fill="x", pady=(0, 10))

        self._updated_label = ctk.CTkLabel(
            action_row,
            text=t("battery_health.subtitle"),
            font=ctk.CTkFont(size=11),
            text_color=COLOR_MUTED_FG,
            anchor="w",
            wraplength=290,
            justify="left",
        )
        self._updated_label.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._btn_refresh = ctk.CTkButton(
            action_row,
            text=t("battery_health.btn_refresh"),
            width=110,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self.refresh,
        )
        self._btn_refresh.pack(side="right")

        # Scrollable content area for single/multi-battery cards
        self._content_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            border_width=0,
        )
        self._content_frame.pack(fill="both", expand=True, pady=(0, 8))

        # Optional Windows-only HTML export footer
        if sys.platform == "win32":
            footer = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
            footer.pack(fill="x", side="bottom")

            self._export_feedback_label = ctk.CTkLabel(
                footer,
                text="",
                font=ctk.CTkFont(size=11),
                text_color=COLOR_PRIMARY,
                height=18,
            )
            self._export_feedback_label.pack(fill="x", pady=(0, 4))

            self._btn_export_html = ctk.CTkButton(
                footer,
                text=t("battery_health.btn_export_html"),
                height=34,
                font=ctk.CTkFont(size=12),
                fg_color=COLOR_SECONDARY,
                hover_color=COLOR_SECONDARY_HOVER,
                text_color=COLOR_FG,
                border_width=1,
                border_color=COLOR_BORDER,
                command=self._handle_export_html,
            )
            self._btn_export_html.pack(fill="x")
        else:
            self._export_feedback_label = None
            self._btn_export_html = None

    # ------------------------------------------------------------------
    # Public on-demand loading API
    # ------------------------------------------------------------------

    def ensure_loaded(self) -> None:
        """Trigger an initial on-demand read only when the view is first opened."""
        if not self._has_loaded_once and not self._loading:
            self.refresh()

    def refresh(self) -> None:
        """Start an asynchronous battery health read on a background daemon thread."""
        if self._loading:
            return
        self._loading = True
        self._has_loaded_once = True
        self._btn_refresh.configure(state="disabled")
        self._render_loading_state()

        thread = threading.Thread(
            target=self._run_health_query,
            name="UnplugGuard-BatteryHealth",
            daemon=True,
        )
        thread.start()

    def cancel_pending_timers(self) -> None:
        """Cancel any pending feedback timer before destroying this view."""
        if self._feedback_after_id is not None:
            try:
                self.after_cancel(self._feedback_after_id)
            except (tk.TclError, RuntimeError) as exc:
                logger.debug("Could not cancel battery health feedback timer: %s", exc)
            self._feedback_after_id = None

    # ------------------------------------------------------------------
    # Background worker & main-thread rendering
    # ------------------------------------------------------------------

    def _run_health_query(self) -> None:
        report = self._on_fetch_health()
        timestamp = datetime.now().strftime("%H:%M:%S")
        try:
            self.after(0, lambda r=report, ts=timestamp: self._apply_report(r, ts))
        except (tk.TclError, RuntimeError):
            pass

    def _apply_report(self, report: BatteryHealthReport, timestamp: str) -> None:
        if not self.winfo_exists():
            return
        self._loading = False
        self._last_report = report
        self._last_updated_str = timestamp
        self._btn_refresh.configure(state="normal")
        self._updated_label.configure(
            text=t("battery_health.last_updated", time=timestamp)
        )

        if report.has_error:
            self._render_error_state()
        elif report.is_empty:
            self._render_empty_state()
        else:
            self._render_batteries(report.batteries)

    def _clear_content(self) -> None:
        for child in self._content_frame.winfo_children():
            child.destroy()

    def _render_loading_state(self) -> None:
        self._clear_content()
        card = ctk.CTkFrame(
            self._content_frame,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        card.pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(
            card,
            text=t("battery_health.loading_title"),
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLOR_FG,
        ).pack(padx=16, pady=(20, 6))

        ctk.CTkLabel(
            card,
            text=t("battery_health.loading_desc"),
            font=ctk.CTkFont(size=12),
            text_color=COLOR_MUTED_FG,
            wraplength=380,
            justify="center",
        ).pack(padx=16, pady=(0, 20))

    def _render_empty_state(self) -> None:
        self._clear_content()
        card = ctk.CTkFrame(
            self._content_frame,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        card.pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(
            card,
            text=t("battery_health.empty_title"),
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_FG,
        ).pack(padx=16, pady=(20, 6))

        ctk.CTkLabel(
            card,
            text=t("battery_health.empty_desc"),
            font=ctk.CTkFont(size=12),
            text_color=COLOR_MUTED_FG,
            wraplength=380,
            justify="center",
        ).pack(padx=16, pady=(0, 20))

    def _render_error_state(self) -> None:
        self._clear_content()
        card = ctk.CTkFrame(
            self._content_frame,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        card.pack(fill="x", pady=(12, 0))

        ctk.CTkLabel(
            card,
            text=t("battery_health.error_title"),
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_DESTRUCTIVE,
        ).pack(padx=16, pady=(20, 6))

        ctk.CTkLabel(
            card,
            text=t("battery_health.error_desc"),
            font=ctk.CTkFont(size=12),
            text_color=COLOR_MUTED_FG,
            wraplength=380,
            justify="center",
        ).pack(padx=16, pady=(0, 14))

        ctk.CTkButton(
            card,
            text=t("battery_health.btn_retry"),
            height=36,
            width=140,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            text_color=COLOR_PRIMARY_FG,
            command=self.refresh,
        ).pack(pady=(0, 18))

    def _render_batteries(self, batteries: tuple[BatteryHealthInfo, ...]) -> None:
        self._clear_content()
        multi = len(batteries) > 1

        for idx, battery in enumerate(batteries, start=1):
            if multi:
                ctk.CTkLabel(
                    self._content_frame,
                    text=t("battery_health.battery_header", index=idx, battery_id=battery.battery_id),
                    font=ctk.CTkFont(size=11, weight="bold"),
                    text_color=COLOR_PRIMARY,
                    anchor="w",
                ).pack(fill="x", pady=(10 if idx > 1 else 2, 4))

            self._render_single_battery(battery)

    def _render_single_battery(self, battery: BatteryHealthInfo) -> None:
        health_pct = battery.health_percent
        wear_pct = battery.wear_percent
        accent_color = _health_semantic_color(health_pct)

        # Primary Health Highlight Card
        hero_card = ctk.CTkFrame(
            self._content_frame,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        hero_card.pack(fill="x", pady=(0, 10))

        hero_top = ctk.CTkFrame(hero_card, fg_color="transparent", border_width=0)
        hero_top.pack(fill="x", padx=16, pady=(14, 6))

        pct_text = (
            f"{health_pct:.1f}%"
            if health_pct is not None
            else t("battery_health.not_available")
        )
        ctk.CTkLabel(
            hero_top,
            text=pct_text,
            font=ctk.CTkFont(size=32, weight="bold"),
            text_color=accent_color,
        ).pack(side="left")

        ctk.CTkLabel(
            hero_top,
            text=t(_health_status_key(health_pct)),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=accent_color,
        ).pack(side="right", anchor="e")

        progress = ctk.CTkProgressBar(
            hero_card,
            height=10,
            progress_color=accent_color,
        )
        progress.set(
            min(1.0, max(0.0, health_pct / 100.0)) if health_pct is not None else 0.0
        )
        progress.pack(fill="x", padx=16, pady=(0, 8))

        wear_summary = (
            t("battery_health.wear_summary", wear=f"{wear_pct:.1f}")
            if wear_pct is not None
            else t("battery_health.status_unavailable")
        )
        ctk.CTkLabel(
            hero_card,
            text=wear_summary,
            font=ctk.CTkFont(size=11),
            text_color=COLOR_MUTED_FG,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 12))

        # Metric cards grid (2 rows x 2 columns)
        capacity_text = _format_capacity_pair(
            battery.full_charge_capacity_mwh,
            battery.design_capacity_mwh,
        )
        wear_text = (
            f"{wear_pct:.1f}%"
            if wear_pct is not None
            else t("battery_health.not_available")
        )
        cycles_text = (
            str(battery.cycle_count)
            if battery.cycle_count is not None
            else t("battery_health.not_reported")
        )

        mfr_parts = [p for p in (battery.manufacturer, battery.chemistry) if p]
        mfr_text = (
            " · ".join(mfr_parts)
            if mfr_parts
            else t("battery_health.not_reported")
        )

        row1 = ctk.CTkFrame(self._content_frame, fg_color="transparent", border_width=0)
        row1.pack(fill="x", pady=(0, 8))
        row1.grid_columnconfigure(0, weight=1, uniform="metrics")
        row1.grid_columnconfigure(1, weight=1, uniform="metrics")

        self._create_metric_card(
            row1,
            title=t("battery_health.metric_capacity"),
            value=capacity_text,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        self._create_metric_card(
            row1,
            title=t("battery_health.metric_wear"),
            value=wear_text,
        ).grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        row2 = ctk.CTkFrame(self._content_frame, fg_color="transparent", border_width=0)
        row2.pack(fill="x", pady=(0, 6))
        row2.grid_columnconfigure(0, weight=1, uniform="metrics")
        row2.grid_columnconfigure(1, weight=1, uniform="metrics")

        self._create_metric_card(
            row2,
            title=t("battery_health.metric_cycles"),
            value=cycles_text,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        self._create_metric_card(
            row2,
            title=t("battery_health.metric_hardware"),
            value=mfr_text,
        ).grid(row=0, column=1, sticky="nsew", padx=(4, 0))

    def _create_metric_card(
        self,
        parent: ctk.CTkBaseClass,
        title: str,
        value: str,
    ) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=11),
            text_color=COLOR_MUTED_FG,
            anchor="w",
            wraplength=175,
            justify="left",
        ).pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            card,
            text=value,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_FG,
            anchor="w",
            wraplength=175,
            justify="left",
        ).pack(fill="x", padx=12, pady=(0, 12))
        return card

    # ------------------------------------------------------------------
    # Optional Windows HTML report export
    # ------------------------------------------------------------------

    def _handle_export_html(self) -> None:
        if self._exporting or self._btn_export_html is None:
            return
        save_path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            title=t("battery_health.btn_export_html"),
            defaultextension=".html",
            initialfile="battery-report.html",
            filetypes=[(t("battery_health.export_filetype_html"), "*.html")],
        )
        if not save_path:
            return

        self._exporting = True
        self._btn_export_html.configure(state="disabled")
        self._show_export_feedback(t("battery_health.exporting"), is_error=False)

        thread = threading.Thread(
            target=self._run_export_html,
            args=(save_path,),
            name="UnplugGuard-BatteryExport",
            daemon=True,
        )
        thread.start()

    def _run_export_html(self, save_path: str) -> None:
        ok, err = self._on_export_html(save_path)
        if not ok and err:
            logger.warning("Battery HTML report export failed: %s", err)
        try:
            self.after(0, lambda success=ok: self._apply_export_result(success))
        except (tk.TclError, RuntimeError):
            pass

    def _apply_export_result(self, success: bool) -> None:
        if not self.winfo_exists():
            return
        self._exporting = False
        if self._btn_export_html is not None:
            self._btn_export_html.configure(state="normal")
        if success:
            self._show_export_feedback(t("battery_health.export_success"), is_error=False)
        else:
            self._show_export_feedback(t("battery_health.export_failed"), is_error=True)

    def _show_export_feedback(self, message: str, is_error: bool = False) -> None:
        if self._export_feedback_label is None:
            return
        self.cancel_pending_timers()
        self._export_feedback_label.configure(
            text=message,
            text_color=COLOR_DESTRUCTIVE if is_error else COLOR_PRIMARY,
        )
        self._feedback_after_id = self.after(
            EXPORT_FEEDBACK_DURATION_MS,
            lambda: self._export_feedback_label.configure(text="")
            if self._export_feedback_label is not None and self.winfo_exists()
            else None,
        )
