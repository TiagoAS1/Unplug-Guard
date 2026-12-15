"""Windows-specific platform helpers (AppUserModelID registration for toast icons)."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from unplug_guard import (
    __app_name__,
    get_icon_path,
    get_notification_icon_path,
)

logger = logging.getLogger(__name__)

AUMID = "UnplugGuard.App"


def register_windows_aumid() -> None:
    """Register a user-level Windows AppUserModelID so notifications display the app icon."""
    if sys.platform != "win32":
        return

    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(AUMID)
    except Exception as exc:
        logger.debug("Failed to set Windows AppUserModelID: %s", exc)

    try:
        import winreg  # type: ignore[import-not-found]

        notification_png_path = Path(get_notification_icon_path())
        png_path = Path(get_icon_path("png"))
        ico_path = Path(get_icon_path("ico"))
        if notification_png_path.is_file():
            icon_path = notification_png_path
        elif png_path.is_file():
            icon_path = png_path
        else:
            icon_path = ico_path

        reg_path = rf"Software\Classes\AppUserModelId\{AUMID}"
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            reg_path,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, __app_name__)
            if icon_path.is_file():
                winreg.SetValueEx(
                    key, "IconUri", 0, winreg.REG_SZ, str(icon_path.resolve())
                )
            winreg.SetValueEx(key, "IconBackgroundColor", 0, winreg.REG_SZ, "0")
    except Exception as exc:
        logger.debug("Failed to register Windows AUMID in HKCU: %s", exc)
