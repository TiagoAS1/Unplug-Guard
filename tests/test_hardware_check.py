"""Unit tests for unplug_guard.core.hardware_check (Windows BIOS & Linux sysfs)."""

from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from unplug_guard.core import hardware_check
from unplug_guard.core.hardware_check import (
    HardwareReport,
    _check_linux,
    _check_windows,
    run_hardware_check,
)


class TestHardwareCheckLinux(unittest.TestCase):
    """Tests for Linux kernel charge-limit interface diagnostics."""

    def test_linux_with_charge_threshold_reports_native_support(self) -> None:
        # Arrange
        threshold = ["/sys/class/power_supply/BAT0/charge_control_end_threshold"]

        # Act
        with (
            patch.object(hardware_check.platform, "machine", return_value="x86_64"),
            patch.object(hardware_check, "_read_linux_dmi", return_value="LENOVO"),
            patch.object(hardware_check, "_safe_glob", side_effect=[threshold, []]),
        ):
            report = _check_linux()

        # Assert
        self.assertEqual(report.support_status, "linux_supported")
        self.assertTrue(report.has_native_support)
        self.assertFalse(report.recommend_unplug_guard)
        self.assertEqual(report.detected_paths, threshold)

    def test_linux_without_interfaces_recommends_unplug_guard(self) -> None:
        # Arrange & Act
        with (
            patch.object(hardware_check.platform, "machine", return_value="x86_64"),
            patch.object(hardware_check, "_read_linux_dmi", return_value="Generic"),
            patch.object(hardware_check, "_safe_glob", side_effect=[[], []]),
        ):
            report = _check_linux()

        # Assert
        self.assertEqual(report.support_status, "linux_unsupported")
        self.assertFalse(report.has_native_support)
        self.assertTrue(report.recommend_unplug_guard)
        self.assertEqual(report.detected_paths, [])


class TestHardwareCheckWindows(unittest.TestCase):
    """Tests for Windows BIOS/OEM diagnostics and Snapdragon ARM64 rule."""

    def test_windows_lenovo_arm64_reports_missing_conservation_mode(self) -> None:
        # Arrange & Act
        with (
            patch.object(hardware_check.platform, "machine", return_value="ARM64"),
            patch.object(
                hardware_check,
                "_read_windows_bios_info",
                return_value=("LENOVO", "83ED", "Yoga Slim 7x 14Q8X9"),
            ),
        ):
            report = _check_windows()

        # Assert
        self.assertEqual(report.support_status, "lenovo_arm")
        self.assertFalse(report.has_native_support)
        self.assertTrue(report.recommend_unplug_guard)
        self.assertEqual(report.native_app_name, "Lenovo Vantage")

    def test_windows_oem_brand_maps_to_official_utility(self) -> None:
        # Arrange & Act
        with (
            patch.object(hardware_check.platform, "machine", return_value="AMD64"),
            patch.object(
                hardware_check,
                "_read_windows_bios_info",
                return_value=("ASUSTeK COMPUTER INC.", "ZenBook 14", "ZenBook"),
            ),
        ):
            report = _check_windows()

        # Assert
        self.assertEqual(report.support_status, "oem_supported")
        self.assertTrue(report.has_native_support)
        self.assertFalse(report.recommend_unplug_guard)
        self.assertEqual(report.native_app_name, "MyASUS")

    def test_windows_unknown_manufacturer_recommends_unplug_guard(self) -> None:
        # Arrange & Act
        with (
            patch.object(hardware_check.platform, "machine", return_value="AMD64"),
            patch.object(
                hardware_check,
                "_read_windows_bios_info",
                return_value=("CustomBrand", "Model X", "Series"),
            ),
        ):
            report = _check_windows()

        # Assert
        self.assertEqual(report.support_status, "windows_unknown")
        self.assertFalse(report.has_native_support)
        self.assertTrue(report.recommend_unplug_guard)
        self.assertIsNone(report.native_app_name)


class TestHardwareReportHelpers(unittest.TestCase):
    """Tests for HardwareReport dispatch, serialization, and fallback labels."""

    def test_run_hardware_check_handles_other_os(self) -> None:
        # Arrange & Act
        with (
            patch.object(sys, "platform", "darwin"),
            patch.object(hardware_check.platform, "system", return_value="Darwin"),
            patch.object(hardware_check.platform, "machine", return_value="arm64"),
        ):
            report = run_hardware_check()

        # Assert
        self.assertEqual(report.support_status, "other_os")
        self.assertTrue(report.recommend_unplug_guard)

    def test_render_params_uses_localized_unknown_when_architecture_empty(self) -> None:
        # Arrange
        report = HardwareReport(
            os_name="Windows",
            architecture="",
            manufacturer="",
            product_name="",
            family="",
            support_status="windows_unknown",
            message_key="hardware.windows_unknown",
        )

        # Act
        params = report._render_params()
        data = report.to_dict()

        # Assert
        self.assertTrue(params["arch"])
        self.assertNotEqual(params["arch"], "unknown")
        self.assertEqual(data["support_status"], "windows_unknown")


if __name__ == "__main__":
    unittest.main()
