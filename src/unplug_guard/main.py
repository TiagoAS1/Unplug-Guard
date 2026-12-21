"""Composition Root and lifecycle orchestration for Unplug Guard."""

from __future__ import annotations

import logging
import os
import sys
import threading

from unplug_guard import __app_name__, __version__
from unplug_guard.core.battery_monitor import BatteryMonitor, BatteryStatus
from unplug_guard.core.config import AppConfig, load_config, save_config
from unplug_guard.core.hardware_check import HardwareReport, run_hardware_check
from unplug_guard.core.i18n import set_language, t
from unplug_guard.platform.autostart import (
    is_autostart_enabled,
    set_autostart,
    sync_autostart_path,
)
from unplug_guard.platform.instance_lock import SingleInstanceLock, resolve_lock_port
from unplug_guard.platform.tray import TrayController
from unplug_guard.platform.windows import register_windows_aumid
from unplug_guard.ui.main_window import MainWindow

logger = logging.getLogger(__name__)


class UnplugGuardApp:
    """Coordinates single-instance lifecycle, core services, platform tray, and UI shell."""

    def __init__(self) -> None:
        self._state_lock = threading.Lock()
        self._config: AppConfig = load_config()
        self._hardware_report: HardwareReport = run_hardware_check()
        self._shutting_down = False

        self._monitor = BatteryMonitor(
            config=self._config,
            on_status_update=self._handle_battery_status,
            notify_callback=self._send_notification,
        )

        self._window = MainWindow(
            config=self._config,
            hardware_report=self._hardware_report,
            on_save_config=self._handle_save_config,
            on_test_notification=self._monitor.send_test_notification,
            on_request_hardware_check=self._handle_hardware_check_request,
            on_quit=self.shutdown,
            get_autostart_enabled=is_autostart_enabled,
            on_toggle_autostart=set_autostart,
        )

        self._tray = TrayController(
            on_open_settings=self._window.schedule_show_settings,
            on_toggle_pause=self._handle_toggle_pause,
            on_hardware_check=self._window.schedule_show_hardware_check,
            on_battery_health=self._window.schedule_show_battery_health,
            on_about=self._window.schedule_show_about,
            on_quit=self.shutdown,
            get_status_text=self._get_status_text,
            is_paused=self._is_paused,
        )

    def _send_notification(self, title: str, message: str) -> bool:
        return self._tray.notify(title, message)

    def _is_paused(self) -> bool:
        with self._state_lock:
            return self._config.paused

    def _get_status_text(self) -> str:
        status = self._monitor.last_status
        return status.summary_text(paused=self._is_paused())

    def _handle_battery_status(self, status: BatteryStatus) -> None:
        with self._state_lock:
            cfg = self._config
        self._window.schedule_status_update(status)
        self._tray.update(
            status=status,
            paused=cfg.paused,
            charge_limit=cfg.charge_limit,
        )

    def _handle_save_config(self, new_config: AppConfig) -> None:
        normalized = new_config.normalized()
        set_language(normalized.language)
        with self._state_lock:
            self._config = normalized
        save_config(normalized)
        self._monitor.update_config(normalized)
        self._tray.update(
            status=self._monitor.last_status,
            paused=normalized.paused,
            charge_limit=normalized.charge_limit,
        )

    def _handle_toggle_pause(self) -> None:
        with self._state_lock:
            updated = AppConfig.from_dict(self._config.to_dict())
            updated.paused = not updated.paused
            self._config = updated
        save_config(updated)
        self._monitor.update_config(updated)
        self._window.schedule_sync_config(updated)
        self._window.schedule_status_update(self._monitor.last_status)
        self._tray.update(
            status=self._monitor.last_status,
            paused=updated.paused,
            charge_limit=updated.charge_limit,
        )

    def _handle_hardware_check_request(self) -> HardwareReport:
        self._hardware_report = run_hardware_check()
        return self._hardware_report

    def run(self) -> None:
        """Start tray (detached), battery thread (daemon), and Tk mainloop (main thread)."""
        self._tray.start()
        self._monitor.start()
        try:
            self._window.mainloop()
        except KeyboardInterrupt:
            self.shutdown()

    def shutdown(self) -> None:
        """Stop background threads, tray icon, and Tk mainloop cleanly."""
        with self._state_lock:
            if self._shutting_down:
                return
            self._shutting_down = True

        logger.info("Shutting down %s...", __app_name__)
        self._monitor.stop()
        self._tray.stop()
        self._window.schedule_quit()


def _configure_logging() -> None:
    level_name = os.environ.get("UNPLUG_GUARD_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main() -> int:
    """CLI / GUI entrypoint for unplug-guard."""
    _configure_logging()

    lock_port = resolve_lock_port()
    instance_lock = SingleInstanceLock(port=lock_port)
    if not instance_lock.acquire():
        load_config()
        logger.warning(
            t("app.already_running", app_name=__app_name__, port=lock_port)
        )
        return 0

    logger.info("Starting %s v%s", __app_name__, __version__)
    register_windows_aumid()
    sync_autostart_path()
    try:
        app = UnplugGuardApp()
        app.run()
    finally:
        instance_lock.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
