"""Thin CustomTkinter window shell managing lifecycle, icon, and view routing."""

from __future__ import annotations

import logging
import os
import sys
import tkinter as tk
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageTk

from unplug_guard import __app_name__, __version__
from unplug_guard.core.battery_monitor import BatteryStatus
from unplug_guard.core.config import AppConfig
from unplug_guard.core.hardware_check import HardwareReport
from unplug_guard.core.i18n import t
from unplug_guard.ui.theme import COLOR_BG, get_icon_path, initialize_theme
from unplug_guard.ui.views import (
    AboutView,
    BatteryHealthView,
    DashboardView,
    HardwareView,
)

logger = logging.getLogger(__name__)


class MainWindow(ctk.CTk):
    """Thin application window shell running strictly on the main thread."""

    def __init__(
        self,
        config: AppConfig,
        hardware_report: HardwareReport,
        on_save_config: Callable[[AppConfig], None],
        on_test_notification: Callable[[], bool],
        on_request_hardware_check: Callable[[], HardwareReport],
        on_quit: Callable[[], None],
        get_autostart_enabled: Callable[[], bool] | None = None,
        on_toggle_autostart: Callable[[bool], bool] | None = None,
    ) -> None:
        initialize_theme(appearance_mode=config.appearance_mode)
        super().__init__()

        self._config = config.normalized()
        self._hardware_report = hardware_report
        self._last_battery_status: BatteryStatus | None = None
        self._on_save_config = on_save_config
        self._on_test_notification = on_test_notification
        self._on_request_hardware_check = on_request_hardware_check
        self._on_quit = on_quit
        self._get_autostart_enabled = get_autostart_enabled or (lambda: False)
        self._on_toggle_autostart = on_toggle_autostart or (lambda _enabled: False)

        self.title(f"{__app_name__} v{__version__}")
        self.geometry("500x750")
        self.minsize(460, 690)
        self.resizable(False, False)

        # Apply official app icon (and re-apply after CTk's 200ms default icon timer)
        self._window_icon_photo: ImageTk.PhotoImage | None = None
        self._apply_window_icon()
        self.after(250, self._apply_window_icon)

        # Hide window on close button instead of destroying the Tk instance
        self.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.bind("<Escape>", self._handle_escape_key)

        # Start hidden in the system tray
        self.withdraw()

        self._container = ctk.CTkFrame(self, fg_color=COLOR_BG, border_width=0)
        self._container.pack(fill="both", expand=True, padx=20, pady=20)

        self.dashboard_view: DashboardView | None = None
        self.hardware_view: HardwareView | None = None
        self.battery_health_view: BatteryHealthView | None = None
        self.about_view: AboutView | None = None
        self._active_view: str = "dashboard"

        self._build_all_views()

        if not self._config.onboarding_completed:
            self.show_hardware_check(reveal=True)
        else:
            self.show_dashboard(reveal=False)

    # ------------------------------------------------------------------
    # Window chrome, visibility & keyboard shortcuts
    # ------------------------------------------------------------------

    def _apply_window_icon(self) -> None:
        """Apply the official Unplug Guard icon to the native window chrome."""
        try:
            if sys.platform.startswith("win"):
                ico_path = get_icon_path("ico")
                if os.path.isfile(ico_path):
                    self.iconbitmap(ico_path)
            else:
                png_path = get_icon_path("png")
                if os.path.isfile(png_path):
                    with Image.open(png_path) as img:
                        resized = img.convert("RGBA").resize(
                            (64, 64), Image.Resampling.LANCZOS
                        )
                    self._window_icon_photo = ImageTk.PhotoImage(resized)
                    self.iconphoto(True, self._window_icon_photo)
        except Exception as exc:
            logger.debug("Could not apply window icon: %s", exc)

    def _handle_escape_key(self, _event: object = None) -> None:
        """Return to the main dashboard when Escape is pressed in secondary views."""
        if self._active_view in ("about", "battery_health"):
            self.show_dashboard(reveal=False)

    def hide_window(self) -> None:
        """Hide window while keeping the app alive in the system tray."""
        self.withdraw()

    def reveal_window(self) -> None:
        """Bring the window to the foreground."""
        self.deiconify()
        self.lift()
        self.focus_force()

    # ------------------------------------------------------------------
    # View construction & live language rebuild
    # ------------------------------------------------------------------

    def _build_all_views(self) -> None:
        if self.dashboard_view is not None:
            self.dashboard_view.cancel_pending_timers()
            self.dashboard_view.destroy()
            self.dashboard_view = None
        if self.hardware_view is not None:
            self.hardware_view.destroy()
            self.hardware_view = None
        if self.battery_health_view is not None:
            self.battery_health_view.cancel_pending_timers()
            self.battery_health_view.destroy()
            self.battery_health_view = None
        if self.about_view is not None:
            self.about_view.destroy()
            self.about_view = None

        self.dashboard_view = DashboardView(
            master=self._container,
            config=self._config,
            hardware_report=self._hardware_report,
            on_save_config=self._handle_dashboard_save,
            on_test_notification=self._on_test_notification,
            on_open_hardware=self._refresh_and_show_hardware_check,
            on_open_about=self.show_about,
            on_open_battery_health=self.show_battery_health,
            get_autostart_enabled=self._get_autostart_enabled,
            on_toggle_autostart=self._on_toggle_autostart,
        )
        self.hardware_view = HardwareView(
            master=self._container,
            hardware_report=self._hardware_report,
            on_continue=self._handle_accept_hardware_onboarding,
            on_quit=self._on_quit,
        )
        self.battery_health_view = BatteryHealthView(
            master=self._container,
            on_back=self.show_dashboard,
        )
        self.about_view = AboutView(
            master=self._container,
            on_back=self.show_dashboard,
        )

        if self._last_battery_status is not None:
            self.dashboard_view.update_battery_status(self._last_battery_status)

    def refresh_language_ui(self) -> None:
        """Rebuild all views in the newly selected language without restarting."""
        previous_view = self._active_view
        self._build_all_views()
        if previous_view == "hardware":
            self.show_hardware_check(reveal=False)
        elif previous_view == "battery_health":
            self.show_battery_health(reveal=False)
        elif previous_view == "about":
            self.show_about(reveal=False)
        else:
            self.show_dashboard(reveal=False)

    # ------------------------------------------------------------------
    # View routing
    # ------------------------------------------------------------------

    def _hide_all_views(self) -> None:
        for view in (
            self.dashboard_view,
            self.hardware_view,
            self.battery_health_view,
            self.about_view,
        ):
            if view is not None:
                view.pack_forget()

    def show_dashboard(self, reveal: bool = False) -> None:
        """Show the main Dashboard/Settings view."""
        self._active_view = "dashboard"
        self._hide_all_views()
        if self.dashboard_view is not None:
            self.dashboard_view.pack(fill="both", expand=True)
        if reveal:
            self.reveal_window()

    def show_hardware_check(self, reveal: bool = True) -> None:
        """Show the Hardware Diagnostics / Onboarding view."""
        self._active_view = "hardware"
        self._hide_all_views()
        if self.hardware_view is not None:
            self.hardware_view.pack(fill="both", expand=True)
        if reveal:
            self.reveal_window()

    def show_battery_health(self, reveal: bool = False) -> None:
        """Show the embedded Battery Health view and trigger on-demand loading."""
        self._active_view = "battery_health"
        self._hide_all_views()
        if self.battery_health_view is not None:
            self.battery_health_view.pack(fill="both", expand=True)
            self.battery_health_view.ensure_loaded()
        if reveal:
            self.reveal_window()

    def open_battery_health(self) -> None:
        """Reveal the window positioned directly on the Battery Health view."""
        self.show_battery_health(reveal=True)

    def show_about(self, reveal: bool = False) -> None:
        """Show the embedded About view."""
        self._active_view = "about"
        self._hide_all_views()
        if self.about_view is not None:
            self.about_view.pack(fill="both", expand=True)
        if reveal:
            self.reveal_window()

    def open_about(self) -> None:
        """Reveal the window positioned directly on the About view."""
        self.show_about(reveal=True)

    # ------------------------------------------------------------------
    # Internal view callbacks
    # ------------------------------------------------------------------

    def _handle_dashboard_save(
        self, new_config: AppConfig, language_changed: bool
    ) -> None:
        self._config = new_config.normalized()
        self._on_save_config(self._config)
        if language_changed:
            self.refresh_language_ui()
            if self.dashboard_view is not None:
                self.dashboard_view.show_feedback(
                    t("window.feedback_saved"), is_error=False
                )

    def _handle_accept_hardware_onboarding(self) -> None:
        self._config.onboarding_completed = True
        self._on_save_config(self._config.normalized())
        self.show_dashboard(reveal=True)

    def _refresh_and_show_hardware_check(self) -> None:
        self._hardware_report = self._on_request_hardware_check()
        if self.hardware_view is not None:
            self.hardware_view.populate_report(self._hardware_report)
        self.show_hardware_check(reveal=True)

    # ------------------------------------------------------------------
    # Thread-safe scheduling helpers (callable from background/tray threads)
    # ------------------------------------------------------------------

    def schedule_status_update(self, status: BatteryStatus) -> None:
        """Thread-safe update of live battery UI widgets."""
        try:
            self.after(0, lambda s=status: self._apply_battery_status(s))
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped status update scheduling: %s", exc)

    def schedule_show_settings(self) -> None:
        """Thread-safe request to open the main Dashboard view."""
        try:
            self.after(0, lambda: self.show_dashboard(reveal=True))
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped show settings scheduling: %s", exc)

    def schedule_show_hardware_check(self) -> None:
        """Thread-safe request to run diagnostics and show the Hardware view."""
        try:
            self.after(0, self._refresh_and_show_hardware_check)
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped hardware check scheduling: %s", exc)

    def schedule_show_battery_health(self) -> None:
        """Thread-safe request to open the window directly on the Battery Health view."""
        try:
            self.after(0, self.open_battery_health)
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped battery health scheduling: %s", exc)

    def schedule_show_about(self) -> None:
        """Thread-safe request to open the window directly on the About view."""
        try:
            self.after(0, self.open_about)
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped about view scheduling: %s", exc)

    def schedule_sync_config(self, config: AppConfig) -> None:
        """Thread-safe synchronization of config state (e.g., pause toggled from tray)."""
        try:
            self.after(0, lambda c=config: self._apply_sync_config(c))
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped config sync scheduling: %s", exc)

    def schedule_quit(self) -> None:
        """Thread-safe shutdown of the Tk mainloop."""
        try:
            self.after(0, self._destroy_safely)
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Skipped quit scheduling: %s", exc)

    def _apply_battery_status(self, status: BatteryStatus) -> None:
        self._last_battery_status = status
        if self.dashboard_view is not None:
            self.dashboard_view.update_battery_status(status)

    def _apply_sync_config(self, config: AppConfig) -> None:
        self._config = config.normalized()
        if self.dashboard_view is not None:
            self.dashboard_view.sync_config(self._config)

    def _destroy_safely(self) -> None:
        if self.dashboard_view is not None:
            self.dashboard_view.cancel_pending_timers()
        if self.battery_health_view is not None:
            self.battery_health_view.cancel_pending_timers()
        try:
            self.quit()
            self.destroy()
        except (tk.TclError, RuntimeError) as exc:
            logger.debug("Tk shutdown cleanup notice: %s", exc)
