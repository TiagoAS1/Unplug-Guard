"""Background battery monitoring thread with hysteresis and notification callbacks."""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from typing import Callable

import psutil

from unplug_guard import __app_name__
from unplug_guard.core.config import AppConfig
from unplug_guard.core.i18n import t

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BatteryStatus:
    """Snapshot of the current battery state."""

    present: bool
    percent: int | None
    power_plugged: bool | None
    secsleft: int | None = None

    def summary_text(self, paused: bool = False) -> str:
        if not self.present or self.percent is None:
            return t("tray.status_no_battery")
        state = (
            t("tray.status_charging")
            if self.power_plugged
            else t("tray.status_on_battery")
        )
        if paused:
            return t("tray.status_summary_paused", percent=self.percent, state=state)
        return t("tray.status_summary", percent=self.percent, state=state)


class BatteryMonitor:
    """Daemon-threaded battery monitor with notification hysteresis."""

    def __init__(
        self,
        config: AppConfig,
        on_status_update: Callable[[BatteryStatus], None] | None = None,
        notify_callback: Callable[[str, str], bool | None] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._config = config.normalized()
        self._on_status_update = on_status_update
        self._notify_callback = notify_callback

        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._thread: threading.Thread | None = None

        self.already_notified: bool = False
        self.already_notified_low: bool = False
        self._last_status: BatteryStatus = BatteryStatus(
            present=False, percent=None, power_plugged=None
        )

    @property
    def last_status(self) -> BatteryStatus:
        with self._lock:
            return self._last_status

    @property
    def config(self) -> AppConfig:
        with self._lock:
            return self._config

    def update_config(self, new_config: AppConfig) -> None:
        """Apply updated settings and wake the monitoring loop immediately."""
        with self._lock:
            old_limit = self._config.charge_limit
            old_low_limit = self._config.low_limit
            self._config = new_config.normalized()
            if self._config.charge_limit != old_limit:
                self.already_notified = False
            if self._config.low_limit != old_low_limit:
                self.already_notified_low = False
        self._wake_event.set()

    def start(self) -> None:
        """Start the daemon monitoring thread if not already running."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._wake_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="UnplugGuard-BatteryMonitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """Signal the background monitoring thread to exit."""
        self._stop_event.set()
        self._wake_event.set()

    def check_now(self) -> BatteryStatus:
        """Perform a single battery check, update hysteresis, and emit callbacks."""
        status = self.read_battery()
        with self._lock:
            self._last_status = status
            cfg = self._config

        if not status.present or status.percent is None:
            logger.debug("No battery detected (desktop/VM environment).")
            self._emit_status(status)
            return status

        if not cfg.paused:
            self._evaluate_notifications(status, cfg)

        self._emit_status(status)
        return status

    def _dispatch_notification(self, title: str, message: str) -> bool:
        if self._notify_callback is None:
            logger.warning("Notification dropped (no notify_callback configured): %s", title)
            return False
        try:
            result = self._notify_callback(title, message)
            return True if result is None else bool(result)
        except Exception as exc:
            logger.warning("Failed to dispatch notification: %s", exc)
            return False

    def _evaluate_notifications(self, status: BatteryStatus, cfg: AppConfig) -> None:
        if status.percent is None:
            return

        # High charge limit hysteresis:
        # Notify once when plugged in and percent >= charge_limit.
        # Reset only when unplugged OR percent drops below charge_limit.
        if status.power_plugged and status.percent >= cfg.charge_limit:
            if not self.already_notified:
                self.already_notified = True
                self._dispatch_notification(
                    t("notifications.charge_limit_title", app_name=__app_name__),
                    t(
                        "notifications.charge_limit_body",
                        percent=status.percent,
                        limit=cfg.charge_limit,
                    ),
                )
        elif (not status.power_plugged) or (status.percent < cfg.charge_limit):
            self.already_notified = False

        # Optional low battery alert hysteresis:
        # Notify once when unplugged and percent <= low_limit.
        # Reset when plugged in OR percent rises above low_limit.
        if cfg.notify_low_battery:
            if (not status.power_plugged) and status.percent <= cfg.low_limit:
                if not self.already_notified_low:
                    self.already_notified_low = True
                    self._dispatch_notification(
                        t("notifications.low_battery_title", app_name=__app_name__),
                        t(
                            "notifications.low_battery_body",
                            percent=status.percent,
                            limit=cfg.low_limit,
                        ),
                    )
            elif status.power_plugged or status.percent > cfg.low_limit:
                self.already_notified_low = False
        else:
            self.already_notified_low = False

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.check_now()
            except Exception as exc:  # pragma: no cover - defensive loop guard
                logger.exception("Unexpected error during battery check: %s", exc)

            interval = self.config.check_interval_seconds
            self._wake_event.wait(timeout=interval)
            self._wake_event.clear()

    def _emit_status(self, status: BatteryStatus) -> None:
        if self._on_status_update is not None:
            try:
                self._on_status_update(status)
            except Exception as exc:
                logger.debug("Status callback error: %s", exc)

    @staticmethod
    def read_battery() -> BatteryStatus:
        """Read current battery metrics via psutil without raising on missing hardware."""
        try:
            battery = psutil.sensors_battery()
        except Exception as exc:
            logger.warning("Failed to read battery sensor: %s", exc)
            return BatteryStatus(present=False, percent=None, power_plugged=None)

        if battery is None or battery.percent is None:
            return BatteryStatus(present=False, percent=None, power_plugged=None)

        try:
            raw_percent = float(battery.percent)
        except (TypeError, ValueError):
            return BatteryStatus(present=False, percent=None, power_plugged=None)

        if not math.isfinite(raw_percent):
            return BatteryStatus(present=False, percent=None, power_plugged=None)

        clamped_percent = max(0, min(100, int(round(raw_percent))))
        return BatteryStatus(
            present=True,
            percent=clamped_percent,
            power_plugged=bool(battery.power_plugged),
            secsleft=battery.secsleft if isinstance(battery.secsleft, int) else None,
        )

    def send_test_notification(self) -> bool:
        """Send an immediate test notification through the configured callback."""
        return self._dispatch_notification(
            t("notifications.test_title", app_name=__app_name__),
            t("notifications.test_body", limit=self.config.charge_limit),
        )
