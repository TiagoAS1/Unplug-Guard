"""Unit tests for unplug_guard.platform.autostart (MSIX guard, schtasks, Linux XDG)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from unplug_guard.platform import autostart


class TestAutostartMsixGuard(unittest.TestCase):
    """Tests ensuring MSIX builds never touch HKCU Run or legacy schtasks/Startup."""

    def test_is_autostart_enabled_returns_false_in_msix_without_reading_registry(self) -> None:
        # Arrange & Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(autostart, "is_msix_package", return_value=True),
            patch.object(autostart, "_read_windows_autostart_value") as mock_read,
        ):
            enabled = autostart.is_autostart_enabled()

        # Assert
        self.assertFalse(enabled)
        mock_read.assert_not_called()

    def test_set_autostart_skips_registry_and_legacy_cleanup_in_msix(self) -> None:
        # Arrange & Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(autostart, "is_msix_package", return_value=True),
            patch.object(autostart, "_cleanup_legacy_windows_autostart") as mock_cleanup,
        ):
            result_enable = autostart.set_autostart(True)
            result_disable = autostart.set_autostart(False)

        # Assert
        self.assertFalse(result_enable)
        self.assertFalse(result_disable)
        mock_cleanup.assert_not_called()

    def test_sync_autostart_path_is_noop_in_msix(self) -> None:
        # Arrange & Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(autostart, "is_msix_package", return_value=True),
            patch.object(autostart, "is_autostart_enabled") as mock_enabled,
        ):
            autostart.sync_autostart_path()

        # Assert
        mock_enabled.assert_not_called()


class TestAutostartLegacyCleanup(unittest.TestCase):
    """Tests for mocked Windows schtasks.exe cleanup."""

    def test_cleanup_invokes_system32_schtasks_with_timeout_10(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            fake_appdata = Path(tmp) / "AppData" / "Roaming"
            startup_dir = fake_appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
            startup_dir.mkdir(parents=True)
            legacy_lnk = startup_dir / "UnplugGuard.lnk"
            legacy_lnk.write_text("", encoding="utf-8")

            # Act
            with (
                patch.dict(
                    os.environ,
                    {"SystemRoot": r"C:\Windows", "APPDATA": str(fake_appdata)},
                    clear=False,
                ),
                patch.object(autostart.subprocess, "run") as mock_run,
            ):
                autostart._cleanup_legacy_windows_autostart()

            # Assert
            mock_run.assert_called_once()
            args, kwargs = mock_run.call_args
            expected_schtasks = str(Path(r"C:\Windows") / "System32" / "schtasks.exe")
            self.assertEqual(
                args[0],
                [expected_schtasks, "/Delete", "/TN", "UnplugGuard", "/F"],
            )
            self.assertEqual(kwargs.get("timeout"), 10)
            self.assertFalse(kwargs.get("check"))
            self.assertFalse(legacy_lnk.exists())

    def test_cleanup_handles_schtasks_timeout_without_raising(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            # Act
            with (
                patch.dict(
                    os.environ,
                    {"SystemRoot": r"C:\Windows", "APPDATA": tmp},
                    clear=False,
                ),
                patch.object(
                    autostart.subprocess,
                    "run",
                    side_effect=subprocess.TimeoutExpired(cmd="schtasks.exe", timeout=10),
                ),
            ):
                autostart._cleanup_legacy_windows_autostart()

            # Assert: reached without exception
            self.assertTrue(True)


class TestAutostartLinuxXdg(unittest.TestCase):
    """Tests for Linux XDG .desktop autostart entry management."""

    def test_linux_autostart_enable_detect_and_disable(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.object(sys, "platform", "linux"),
                patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False),
                patch.object(autostart, "get_autostart_command", return_value='"/usr/bin/unplug-guard"'),
                patch.object(autostart, "get_icon_path", return_value="/usr/share/icons/unplug-guard.png"),
            ):
                desktop_path = autostart.get_linux_autostart_path()

                # Act & Assert: initially disabled
                self.assertFalse(autostart.is_autostart_enabled())

                # Enable
                self.assertTrue(autostart.set_autostart(True))
                self.assertTrue(desktop_path.is_file())
                content = desktop_path.read_text(encoding="utf-8")
                self.assertIn('Exec="/usr/bin/unplug-guard"', content)
                self.assertTrue(autostart.is_autostart_enabled())

                # Disable
                self.assertTrue(autostart.set_autostart(False))
                self.assertFalse(desktop_path.exists())
                self.assertFalse(autostart.is_autostart_enabled())

    def test_linux_autostart_respects_hidden_true(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            desktop_path = Path(tmp) / "unplug-guard.desktop"
            desktop_path.write_text("[Desktop Entry]\nHidden=true\n", encoding="utf-8")

            # Act
            enabled = autostart._is_linux_autostart_enabled(desktop_path)

            # Assert
            self.assertFalse(enabled)


if __name__ == "__main__":
    unittest.main()
