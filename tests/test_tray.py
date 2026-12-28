"""Unit tests for unplug_guard.platform.tray (notify-send fallback and safe imports)."""

from __future__ import annotations

import importlib
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

# Avoid triggering pystray's X11 backend import on headless Linux runners.
_fake_pystray = MagicMock()
if "unplug_guard.platform.tray" in sys.modules:
    tray_module = sys.modules["unplug_guard.platform.tray"]
else:
    with patch.dict(sys.modules, {"pystray": _fake_pystray}):
        tray_module = importlib.import_module("unplug_guard.platform.tray")

TrayController = tray_module.TrayController


def _make_controller(has_notification: bool = False) -> TrayController:
    """Build a TrayController instance without creating a real OS tray handle."""
    controller = object.__new__(TrayController)
    fake_icon = MagicMock()
    fake_icon.HAS_NOTIFICATION = has_notification
    controller._icon = fake_icon
    return controller


class TestTrayLazyImport(unittest.TestCase):
    """Tests ensuring platform package does not eagerly pull in pystray/X11."""

    def test_platform_windows_import_does_not_load_tray_when_cleared(self) -> None:
        # Arrange
        saved_tray = sys.modules.pop("unplug_guard.platform.tray", None)
        saved_pystray = sys.modules.pop("pystray", None)
        try:
            # Act
            import unplug_guard.platform.windows  # noqa: F401

            # Assert
            self.assertNotIn("unplug_guard.platform.tray", sys.modules)
            self.assertNotIn("pystray", sys.modules)
        finally:
            if saved_tray is not None:
                sys.modules["unplug_guard.platform.tray"] = saved_tray
            if saved_pystray is not None:
                sys.modules["pystray"] = saved_pystray


class TestTrayNotifications(unittest.TestCase):
    """Tests for native pystray notifications and Linux notify-send fallback."""

    def test_notify_uses_pystray_when_supported(self) -> None:
        # Arrange
        controller = _make_controller(has_notification=True)

        # Act
        sent = controller.notify("Test Title", "Test Body")

        # Assert
        self.assertTrue(sent)
        controller.icon.notify.assert_called_once_with("Test Body", "Test Title")

    def test_notify_send_fallback_uses_timeout_5(self) -> None:
        # Arrange
        controller = _make_controller(has_notification=False)
        fake_proc = SimpleNamespace(returncode=0)

        # Act
        with (
            patch.object(tray_module.shutil, "which", return_value="/usr/bin/notify-send"),
            patch.object(tray_module, "get_icon_path", return_value="/nonexistent/app.png"),
            patch.object(tray_module.os.path, "isfile", return_value=False),
            patch.object(tray_module.subprocess, "run", return_value=fake_proc) as mock_run,
        ):
            sent = controller.notify("Limit Reached", "Unplug charger")

        # Assert
        self.assertTrue(sent)
        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args
        self.assertEqual(args[0][0], "/usr/bin/notify-send")
        self.assertEqual(kwargs.get("timeout"), 5)
        self.assertFalse(kwargs.get("check"))

    def test_notify_send_fallback_handles_timeout_gracefully(self) -> None:
        # Arrange
        controller = _make_controller(has_notification=False)

        # Act
        with (
            patch.object(tray_module.shutil, "which", return_value="/usr/bin/notify-send"),
            patch.object(tray_module.os.path, "isfile", return_value=False),
            patch.object(
                tray_module.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(cmd="notify-send", timeout=5),
            ),
        ):
            sent = controller.notify("Limit Reached", "Unplug charger")

        # Assert
        self.assertFalse(sent)

    def test_notify_returns_false_when_no_backend_available(self) -> None:
        # Arrange
        controller = _make_controller(has_notification=False)

        # Act
        with patch.object(tray_module.shutil, "which", return_value=None):
            sent = controller.notify("Title", "Message")

        # Assert
        self.assertFalse(sent)


if __name__ == "__main__":
    unittest.main()
