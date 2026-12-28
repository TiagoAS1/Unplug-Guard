"""Main Dashboard & Settings view for Unplug Guard."""

from __future__ import annotations

import logging
import tkinter as tk
from typing import Callable

import customtkinter as ctk

from unplug_guard import __app_name__, __version__
from unplug_guard.core.battery_monitor import BatteryStatus
from unplug_guard.core.config import (
    DEFAULT_CHECK_INTERVAL_SECONDS,
    MAX_CHARGE_LIMIT,
    MAX_LOW_LIMIT,
    MIN_CHARGE_LIMIT,
    MIN_LOW_LIMIT,
    AppConfig,
)
from unplug_guard.core.hardware_check import HardwareReport
from unplug_guard.core.i18n import (
    AUTO_LANGUAGE,
    get_available_languages,
    set_language,
    t,
)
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
)

INTERVAL_KEYS: list[tuple[str, int]] = [
    ("window.interval_15s", 15),
    ("window.interval_30s", 30),
    ("window.interval_60s", 60),
    ("window.interval_120s", 120),
    ("window.interval_300s", 300),
]

APPEARANCE_KEYS: list[tuple[str, str]] = [
    ("window.appearance_system", "System"),
    ("window.appearance_light", "Light"),
    ("window.appearance_dark", "Dark"),
]

FEEDBACK_DURATION_MS = 3500


logger = logging.getLogger(__name__)


class DashboardView(ctk.CTkFrame):
    """Primary battery status and settings screen."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        config: AppConfig,
        hardware_report: HardwareReport,
        on_save_config: Callable[[AppConfig, bool], None],
        on_test_notification: Callable[[], bool],
        on_open_hardware: Callable[[], None],
        on_open_about: Callable[[], None],
        on_open_battery_health: Callable[[], None] | None = None,
        get_autostart_enabled: Callable[[], bool] | None = None,
        on_toggle_autostart: Callable[[bool], bool] | None = None,
    ) -> None:
        super().__init__(master, fg_color="transparent", border_width=0)
        self._config = config.normalized()
        self._hardware_report = hardware_report
        self._on_save_config = on_save_config
        self._on_test_notification = on_test_notification
        self._on_open_hardware = on_open_hardware
        self._on_open_about = on_open_about
        self._on_open_battery_health = on_open_battery_health or (lambda: None)
        self._get_autostart_enabled = get_autostart_enabled or (lambda: False)
        self._on_toggle_autostart = on_toggle_autostart or (lambda _enabled: False)
        self._feedback_after_id: str | None = None

        self._lang_code_to_label: dict[str, str] = {}
        self._lang_label_to_code: dict[str, str] = {}
        self._interval_label_to_secs: dict[str, int] = {}
        self._interval_secs_to_label: dict[int, str] = {}
        self._appearance_label_to_mode: dict[str, str] = {}
        self._appearance_mode_to_label: dict[str, str] = {}

        self._refresh_option_maps()
        self._build_ui()

    def _refresh_option_maps(self) -> None:
        languages = get_available_languages(include_auto=True)
        self._lang_code_to_label = dict(languages)
        self._lang_label_to_code = {label: code for code, label in languages.items()}

        self._interval_label_to_secs = {}
        self._interval_secs_to_label = {}
        for key, secs in INTERVAL_KEYS:
            label = t(key)
            self._interval_label_to_secs[label] = secs
            self._interval_secs_to_label[secs] = label

        self._appearance_label_to_mode = {}
        self._appearance_mode_to_label = {}
        for key, mode in APPEARANCE_KEYS:
            label = t(key)
            self._appearance_label_to_mode[label] = mode
            self._appearance_mode_to_label[mode] = label

    def _build_ui(self) -> None:
        # Header row
        header = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        header.pack(fill="x", pady=(0, 12))

        title_col = ctk.CTkFrame(header, fg_color="transparent", border_width=0)
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text=t("window.eyebrow_protection"),
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=COLOR_PRIMARY,
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text=__app_name__,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=COLOR_FG,
        ).pack(anchor="w")

        current_appearance_label = self._appearance_mode_to_label.get(
            self._config.appearance_mode,
            self._appearance_mode_to_label["System"],
        )
        self._appearance_var = ctk.StringVar(value=current_appearance_label)
        appearance_menu = ctk.CTkOptionMenu(
            header,
            width=118,
            height=30,
            values=list(self._appearance_label_to_mode.keys()),
            variable=self._appearance_var,
            command=self._handle_appearance_change,
            font=ctk.CTkFont(size=12),
        )
        appearance_menu.pack(side="right", anchor="s", pady=(8, 0))

        # Live Battery Status Card
        status_card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        status_card.pack(fill="x", pady=(0, 14))

        status_top = ctk.CTkFrame(status_card, fg_color="transparent", border_width=0)
        status_top.pack(fill="x", padx=16, pady=(14, 6))

        self._battery_pct_label = ctk.CTkLabel(
            status_top,
            text="--%",
            font=ctk.CTkFont(size=32, weight="bold"),
            text_color=COLOR_FG,
        )
        self._battery_pct_label.pack(side="left")

        self._battery_state_label = ctk.CTkLabel(
            status_top,
            text=t("window.reading_sensor"),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLOR_MUTED_FG,
        )
        self._battery_state_label.pack(side="right", anchor="e")

        self._battery_progress = ctk.CTkProgressBar(status_card, height=10)
        self._battery_progress.set(0)
        self._battery_progress.pack(fill="x", padx=16, pady=(0, 8))

        status_bottom = ctk.CTkFrame(status_card, fg_color="transparent", border_width=0)
        status_bottom.pack(fill="x", padx=16, pady=(0, 12))

        self._device_model_label = ctk.CTkLabel(
            status_bottom,
            text=t("window.device_label", device=self._hardware_report.device_label),
            font=ctk.CTkFont(size=11),
            text_color=COLOR_MUTED_FG,
            anchor="w",
        )
        self._device_model_label.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            status_bottom,
            text=t("window.btn_battery_health"),
            height=26,
            width=124,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self._on_open_battery_health,
        ).pack(side="right", padx=(8, 0))

        # Charge Limit & Monitoring Settings Card
        cfg_card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        cfg_card.pack(fill="x", pady=(0, 14))

        limit_header = ctk.CTkFrame(cfg_card, fg_color="transparent", border_width=0)
        limit_header.pack(fill="x", padx=16, pady=(14, 4))

        ctk.CTkLabel(
            limit_header,
            text=t("window.charge_limit_label"),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_FG,
        ).pack(side="left")

        self._charge_limit_value_label = ctk.CTkLabel(
            limit_header,
            text=f"{self._config.charge_limit}%",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLOR_PRIMARY,
        )
        self._charge_limit_value_label.pack(side="right")

        self._charge_limit_slider = ctk.CTkSlider(
            cfg_card,
            from_=MIN_CHARGE_LIMIT,
            to=MAX_CHARGE_LIMIT,
            number_of_steps=MAX_CHARGE_LIMIT - MIN_CHARGE_LIMIT,
            command=self._handle_limit_slider_change,
        )
        self._charge_limit_slider.set(self._config.charge_limit)
        self._charge_limit_slider.pack(fill="x", padx=16, pady=(4, 14))

        # Check interval selector
        interval_row = ctk.CTkFrame(cfg_card, fg_color="transparent", border_width=0)
        interval_row.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(
            interval_row,
            text=t("window.check_interval_label"),
            font=ctk.CTkFont(size=13),
            text_color=COLOR_FG,
        ).pack(side="left")

        self._interval_var = ctk.StringVar(
            value=self._interval_secs_to_label.get(
                self._config.check_interval_seconds,
                self._interval_secs_to_label[DEFAULT_CHECK_INTERVAL_SECONDS],
            )
        )
        self._interval_menu = ctk.CTkOptionMenu(
            interval_row,
            width=190,
            values=list(self._interval_label_to_secs.keys()),
            variable=self._interval_var,
            font=ctk.CTkFont(size=12),
        )
        self._interval_menu.pack(side="right")

        # Language selector
        lang_row = ctk.CTkFrame(cfg_card, fg_color="transparent", border_width=0)
        lang_row.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(
            lang_row,
            text=t("window.language_label"),
            font=ctk.CTkFont(size=13),
            text_color=COLOR_FG,
        ).pack(side="left")

        selected_lang_label = self._lang_code_to_label.get(
            self._config.language,
            self._lang_code_to_label.get(AUTO_LANGUAGE, t("window.language_auto")),
        )
        self._language_var = ctk.StringVar(value=selected_lang_label)
        self._language_menu = ctk.CTkOptionMenu(
            lang_row,
            width=190,
            values=list(self._lang_code_to_label.values()),
            variable=self._language_var,
            font=ctk.CTkFont(size=12),
        )
        self._language_menu.pack(side="right")

        # Start with system switch
        self._autostart_var = ctk.BooleanVar(value=bool(self._get_autostart_enabled()))
        self._autostart_switch = ctk.CTkSwitch(
            cfg_card,
            text=t("dashboard.autostart_label"),
            variable=self._autostart_var,
            font=ctk.CTkFont(size=13),
            command=self._handle_autostart_toggle,
        )
        self._autostart_switch.pack(anchor="w", padx=16, pady=(0, 12))

        # Pause switch
        self._paused_var = ctk.BooleanVar(value=self._config.paused)
        self._paused_switch = ctk.CTkSwitch(
            cfg_card,
            text=t("window.pause_switch"),
            variable=self._paused_var,
            font=ctk.CTkFont(size=13),
        )
        self._paused_switch.pack(anchor="w", padx=16, pady=(0, 12))

        # Low battery alert toggle + slider
        low_row = ctk.CTkFrame(cfg_card, fg_color="transparent", border_width=0)
        low_row.pack(fill="x", padx=16, pady=(0, 4))

        self._low_notify_var = ctk.BooleanVar(value=self._config.notify_low_battery)
        self._low_notify_switch = ctk.CTkSwitch(
            low_row,
            text=t("window.low_battery_switch"),
            variable=self._low_notify_var,
            font=ctk.CTkFont(size=13),
            command=self._update_low_slider_state,
        )
        self._low_notify_switch.pack(side="left")

        self._low_limit_label = ctk.CTkLabel(
            low_row,
            text=f"{self._config.low_limit}%",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_MUTED_FG,
        )
        self._low_limit_label.pack(side="right")

        self._low_limit_slider = ctk.CTkSlider(
            cfg_card,
            from_=MIN_LOW_LIMIT,
            to=MAX_LOW_LIMIT,
            number_of_steps=MAX_LOW_LIMIT - MIN_LOW_LIMIT,
            command=self._handle_low_slider_change,
        )
        self._low_limit_slider.set(self._config.low_limit)
        self._low_limit_slider.pack(fill="x", padx=16, pady=(2, 14))
        self._update_low_slider_state()

        # Inline status feedback label
        self._feedback_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=COLOR_PRIMARY,
            height=20,
        )
        self._feedback_label.pack(fill="x", pady=(0, 8))

        # Action buttons row
        actions_row = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        actions_row.pack(fill="x", pady=(0, 10))

        btn_test = ctk.CTkButton(
            actions_row,
            text=t("window.btn_test_notification"),
            height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self._handle_test_notification,
        )
        btn_test.pack(side="left", fill="x", expand=True, padx=(0, 8))

        btn_save = ctk.CTkButton(
            actions_row,
            text=t("window.btn_save"),
            height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            text_color=COLOR_PRIMARY_FG,
            command=self._handle_save,
        )
        btn_save.pack(side="right", fill="x", expand=True, padx=(8, 0))

        # Footer shortcuts (Hardware check + About)
        footer_row = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        footer_row.pack(fill="x")

        ctk.CTkButton(
            footer_row,
            text=t("window.btn_check_hardware"),
            height=32,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color=COLOR_SECONDARY,
            text_color=COLOR_MUTED_FG,
            command=self._on_open_hardware,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            footer_row,
            text=t("window.btn_about", version=__version__),
            height=32,
            width=120,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            hover_color=COLOR_SECONDARY,
            text_color=COLOR_MUTED_FG,
            command=self._on_open_about,
        ).pack(side="right", padx=(6, 0))

    # ------------------------------------------------------------------
    # Control callbacks
    # ------------------------------------------------------------------

    def _handle_limit_slider_change(self, value: float) -> None:
        self._charge_limit_value_label.configure(text=f"{int(round(value))}%")

    def _handle_low_slider_change(self, value: float) -> None:
        self._low_limit_label.configure(text=f"{int(round(value))}%")

    def _update_low_slider_state(self) -> None:
        enabled = bool(self._low_notify_var.get())
        self._low_limit_slider.configure(state="normal" if enabled else "disabled")
        self._low_limit_label.configure(
            text_color=COLOR_PRIMARY if enabled else COLOR_MUTED_FG
        )

    def _handle_appearance_change(self, label: str) -> None:
        mode = self._appearance_label_to_mode.get(label, "System")
        ctk.set_appearance_mode(mode)

    def _handle_autostart_toggle(self) -> None:
        desired_state = bool(self._autostart_var.get())
        ok = self._on_toggle_autostart(desired_state)
        if not ok:
            self._autostart_var.set(not desired_state)
            logger.warning(
                "Could not set autostart to %s; reverted switch state.", desired_state
            )

    def _handle_test_notification(self) -> None:
        ok = self._on_test_notification()
        if ok:
            self.show_feedback(t("window.feedback_test_sent"), is_error=False)
        else:
            self.show_feedback(t("window.feedback_test_failed"), is_error=True)

    def _handle_save(self) -> None:
        selected_lang_code = self._lang_label_to_code.get(
            self._language_var.get(), AUTO_LANGUAGE
        )
        selected_appearance = self._appearance_label_to_mode.get(
            self._appearance_var.get(), "System"
        )
        selected_interval = self._interval_label_to_secs.get(
            self._interval_var.get(), DEFAULT_CHECK_INTERVAL_SECONDS
        )

        language_changed = selected_lang_code != self._config.language

        new_cfg = AppConfig(
            charge_limit=int(round(self._charge_limit_slider.get())),
            check_interval_seconds=selected_interval,
            paused=bool(self._paused_var.get()),
            notify_low_battery=bool(self._low_notify_var.get()),
            low_limit=int(round(self._low_limit_slider.get())),
            onboarding_completed=True,
            appearance_mode=selected_appearance,
            language=selected_lang_code,
        ).normalized()

        self._config = new_cfg
        set_language(new_cfg.language)
        self._on_save_config(new_cfg, language_changed)
        if not language_changed:
            self.show_feedback(t("window.feedback_saved"), is_error=False)

    # ------------------------------------------------------------------
    # Public state synchronization helpers
    # ------------------------------------------------------------------

    def cancel_pending_timers(self) -> None:
        """Cancel any pending feedback timer before destroying this view."""
        if self._feedback_after_id is not None:
            try:
                self.after_cancel(self._feedback_after_id)
            except (tk.TclError, RuntimeError) as exc:
                logger.debug("Could not cancel dashboard feedback timer: %s", exc)
            self._feedback_after_id = None

    def sync_config(self, config: AppConfig) -> None:
        """Synchronize all controls from an updated AppConfig instance."""
        self._config = config.normalized()
        self._charge_limit_slider.set(self._config.charge_limit)
        self._charge_limit_value_label.configure(text=f"{self._config.charge_limit}%")
        self._interval_var.set(
            self._interval_secs_to_label.get(
                self._config.check_interval_seconds,
                self._interval_secs_to_label[DEFAULT_CHECK_INTERVAL_SECONDS],
            )
        )
        self._language_var.set(
            self._lang_code_to_label.get(
                self._config.language,
                self._lang_code_to_label.get(AUTO_LANGUAGE, t("window.language_auto")),
            )
        )
        self._paused_var.set(self._config.paused)
        self._low_notify_var.set(self._config.notify_low_battery)
        self._low_limit_slider.set(self._config.low_limit)
        self._low_limit_label.configure(text=f"{self._config.low_limit}%")
        self._appearance_var.set(
            self._appearance_mode_to_label.get(
                self._config.appearance_mode,
                self._appearance_mode_to_label["System"],
            )
        )
        self._update_low_slider_state()

    def update_battery_status(self, status: BatteryStatus) -> None:
        """Update the live battery percentage, progress bar, and status indicator."""
        if not status.present or status.percent is None:
            self._battery_pct_label.configure(text=t("window.not_available"))
            self._battery_state_label.configure(
                text=t("window.no_battery_detected"),
                text_color=COLOR_MUTED_FG,
            )
            self._battery_progress.set(0)
            return

        self._battery_pct_label.configure(text=f"{status.percent}%")
        self._battery_progress.set(max(0.0, min(1.0, status.percent / 100.0)))

        if self._config.paused:
            state_text = t("window.state_paused")
            color = COLOR_MUTED_FG
        elif status.power_plugged:
            if status.percent >= self._config.charge_limit:
                state_text = t(
                    "window.state_limit_reached", limit=self._config.charge_limit
                )
                color = COLOR_DESTRUCTIVE
            else:
                state_text = t("window.state_charging")
                color = COLOR_PRIMARY
        else:
            state_text = t("window.state_on_battery")
            color = COLOR_MUTED_FG

        self._battery_state_label.configure(text=state_text, text_color=color)

    def show_feedback(self, message: str, is_error: bool = False) -> None:
        """Display a temporary inline feedback message."""
        self.cancel_pending_timers()
        self._feedback_label.configure(
            text=message,
            text_color=COLOR_DESTRUCTIVE if is_error else COLOR_PRIMARY,
        )
        self._feedback_after_id = self.after(
            FEEDBACK_DURATION_MS, lambda: self._feedback_label.configure(text="")
        )
