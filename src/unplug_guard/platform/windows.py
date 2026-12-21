"""Windows-specific platform helpers (MSIX detection, build channel, and Win32 AUMID)."""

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

ERROR_INSUFFICIENT_BUFFER = 122
APPMODEL_ERROR_NO_PACKAGE = 15700

VALID_BUILD_CHANNELS: tuple[str, ...] = ("store", "github", "local")
BUILD_CHANNEL: str | None = None

MICROSOFT_STORE_PRODUCT_ID: str = "9NF79Z4NVZV4"
MICROSOFT_STORE_UPDATES_URL = "ms-windows-store://downloadsandupdates"


def is_msix_package() -> bool:
    """Return True only when running as a frozen Windows MSIX/Store package."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False

    try:
        import ctypes

        length = ctypes.c_uint32(0)
        result = ctypes.windll.kernel32.GetCurrentPackageFullName(
            ctypes.byref(length), None
        )
    except (AttributeError, OSError) as exc:
        logger.debug("Could not query MSIX package identity: %s", exc)
        return False

    if result == ERROR_INSUFFICIENT_BUFFER:
        return True
    if result == APPMODEL_ERROR_NO_PACKAGE:
        return False

    logger.debug("Unexpected GetCurrentPackageFullName return code: %s", result)
    return False


def get_build_channel() -> str:
    """Resolve the active distribution channel ('store', 'github', or 'local')."""
    if not getattr(sys, "frozen", False):
        return "local"

    if isinstance(BUILD_CHANNEL, str):
        override = BUILD_CHANNEL.strip().lower()
        if override in VALID_BUILD_CHANNELS:
            return override

    return "store" if is_msix_package() else "github"


def get_microsoft_store_url(product_id: str | None = None) -> str:
    """Return the Microsoft Store URI for the app PDP or the Store updates page."""
    raw_id = MICROSOFT_STORE_PRODUCT_ID if product_id is None else product_id
    cleaned = raw_id.strip() if isinstance(raw_id, str) else ""
    if cleaned:
        return f"ms-windows-store://pdp/?ProductId={cleaned}"
    return MICROSOFT_STORE_UPDATES_URL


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
