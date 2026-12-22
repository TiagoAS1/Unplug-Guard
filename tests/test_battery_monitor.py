"""Unit tests for unplug_guard.core.battery_monitor (hysteresis and sensor reading)."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from unplug_guard.core.battery_monitor import BatteryMonitor, BatteryStatus
from unplug_guard.core.config import AppConfig


class TestBatteryMonitorHysteresis(unittest.TestCase):
    """Tests for charge-limit and low-battery notification hysteresis."""

    def test_notifies_once_when_plugged_and_at_or_above_limit(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        cfg = AppConfig(charge_limit=80, paused=False)
        monitor = BatteryMonitor(config=cfg, notify_callback=notify_cb)

        # Act
        with patch.object(
            BatteryMonitor,
            "read_battery",
            side_effect=[
                BatteryStatus(present=True, percent=80, power_plugged=True),
                BatteryStatus(present=True, percent=85, power_plugged=True),
                BatteryStatus(present=True, percent=92, power_plugged=True),
            ],
        ):
            monitor.check_now()
            monitor.check_now()
            monitor.check_now()

        # Assert
        self.assertEqual(notify_cb.call_count, 1)
        self.assertTrue(monitor.already_notified)

    def test_rearms_when_percent_drops_below_limit_while_plugged(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        cfg = AppConfig(charge_limit=80, paused=False)
        monitor = BatteryMonitor(config=cfg, notify_callback=notify_cb)

        # Act
        with patch.object(
            BatteryMonitor,
            "read_battery",
            side_effect=[
                BatteryStatus(present=True, percent=82, power_plugged=True),
                BatteryStatus(present=True, percent=79, power_plugged=True),
                BatteryStatus(present=True, percent=80, power_plugged=True),
            ],
        ):
            monitor.check_now()
            self.assertTrue(monitor.already_notified)
            monitor.check_now()
            self.assertFalse(monitor.already_notified)
            monitor.check_now()

        # Assert
        self.assertEqual(notify_cb.call_count, 2)
        self.assertTrue(monitor.already_notified)

    def test_unplug_and_replug_transition_resets_stale_state(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        cfg = AppConfig(charge_limit=80, paused=False)
        monitor = BatteryMonitor(config=cfg, notify_callback=notify_cb)

        # Act: notify at 85% plugged, unplug at 85%, stay unplugged, replug at 84%
        with patch.object(
            BatteryMonitor,
            "read_battery",
            side_effect=[
                BatteryStatus(present=True, percent=85, power_plugged=True),
                BatteryStatus(present=True, percent=85, power_plugged=False),
                BatteryStatus(present=True, percent=84, power_plugged=False),
                BatteryStatus(present=True, percent=84, power_plugged=True),
            ],
        ):
            monitor.check_now()
            self.assertTrue(monitor.already_notified)
            monitor.check_now()
            self.assertFalse(monitor.already_notified)
            monitor.check_now()
            self.assertFalse(monitor.already_notified)
            monitor.check_now()

        # Assert
        self.assertEqual(notify_cb.call_count, 2)
        self.assertTrue(monitor.already_notified)

    def test_low_battery_hysteresis_and_replug_reset(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        cfg = AppConfig(
            charge_limit=80,
            notify_low_battery=True,
            low_limit=20,
            paused=False,
        )
        monitor = BatteryMonitor(config=cfg, notify_callback=notify_cb)

        # Act
        with patch.object(
            BatteryMonitor,
            "read_battery",
            side_effect=[
                BatteryStatus(present=True, percent=20, power_plugged=False),
                BatteryStatus(present=True, percent=18, power_plugged=False),
                BatteryStatus(present=True, percent=18, power_plugged=True),
                BatteryStatus(present=True, percent=19, power_plugged=False),
            ],
        ):
            monitor.check_now()
            monitor.check_now()
            self.assertTrue(monitor.already_notified_low)
            monitor.check_now()
            self.assertFalse(monitor.already_notified_low)
            monitor.check_now()

        # Assert
        self.assertEqual(notify_cb.call_count, 2)
        self.assertTrue(monitor.already_notified_low)

    def test_paused_monitoring_suppresses_notifications(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        status_cb = MagicMock()
        cfg = AppConfig(charge_limit=80, paused=True)
        monitor = BatteryMonitor(
            config=cfg, on_status_update=status_cb, notify_callback=notify_cb
        )

        # Act
        with patch.object(
            BatteryMonitor,
            "read_battery",
            return_value=BatteryStatus(present=True, percent=95, power_plugged=True),
        ):
            monitor.check_now()

        # Assert
        notify_cb.assert_not_called()
        status_cb.assert_called_once()
        self.assertFalse(monitor.already_notified)

    def test_update_config_resets_hysteresis_when_limits_change(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        monitor = BatteryMonitor(
            config=AppConfig(charge_limit=80, low_limit=20, notify_low_battery=True),
            notify_callback=notify_cb,
        )
        monitor.already_notified = True
        monitor.already_notified_low = True

        # Act
        monitor.update_config(
            AppConfig(charge_limit=85, low_limit=15, notify_low_battery=True)
        )

        # Assert
        self.assertFalse(monitor.already_notified)
        self.assertFalse(monitor.already_notified_low)
        self.assertEqual(monitor.config.charge_limit, 85)
        self.assertEqual(monitor.config.low_limit, 15)


class TestBatteryMonitorRegressionAndSensor(unittest.TestCase):
    """Regression tests for None percent handling and psutil sensor sanitization."""

    def test_evaluate_notifications_returns_cleanly_when_percent_is_none(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        cfg = AppConfig(charge_limit=80, notify_low_battery=True, low_limit=20)
        monitor = BatteryMonitor(config=cfg, notify_callback=notify_cb)
        status = BatteryStatus(present=True, percent=None, power_plugged=True)

        # Act
        monitor._evaluate_notifications(status, cfg)

        # Assert
        notify_cb.assert_not_called()
        self.assertFalse(monitor.already_notified)
        self.assertFalse(monitor.already_notified_low)

    def test_check_now_with_missing_battery_emits_status_without_notifying(self) -> None:
        # Arrange
        notify_cb = MagicMock(return_value=True)
        status_cb = MagicMock()
        monitor = BatteryMonitor(
            config=AppConfig(charge_limit=80),
            on_status_update=status_cb,
            notify_callback=notify_cb,
        )
        empty_status = BatteryStatus(present=False, percent=None, power_plugged=None)

        # Act
        with patch.object(BatteryMonitor, "read_battery", return_value=empty_status):
            result = monitor.check_now()

        # Assert
        self.assertEqual(result, empty_status)
        self.assertEqual(monitor.last_status, empty_status)
        notify_cb.assert_not_called()
        status_cb.assert_called_once_with(empty_status)

    def test_read_battery_clamps_percent_and_handles_invalid_values(self) -> None:
        # Arrange & Act: >100% clamped to 100
        fake_high = SimpleNamespace(percent=104.6, power_plugged=True, secsleft=3600)
        with patch("psutil.sensors_battery", return_value=fake_high):
            status_high = BatteryMonitor.read_battery()

        # Arrange & Act: NaN returns not present
        fake_nan = SimpleNamespace(percent=float("nan"), power_plugged=False, secsleft=0)
        with patch("psutil.sensors_battery", return_value=fake_nan):
            status_nan = BatteryMonitor.read_battery()

        # Arrange & Act: sensor exception returns not present
        with patch("psutil.sensors_battery", side_effect=RuntimeError("sensor error")):
            status_err = BatteryMonitor.read_battery()

        # Assert
        self.assertTrue(status_high.present)
        self.assertEqual(status_high.percent, 100)
        self.assertTrue(status_high.power_plugged)
        self.assertEqual(status_high.secsleft, 3600)

        self.assertFalse(status_nan.present)
        self.assertIsNone(status_nan.percent)

        self.assertFalse(status_err.present)
        self.assertIsNone(status_err.percent)


if __name__ == "__main__":
    unittest.main()
