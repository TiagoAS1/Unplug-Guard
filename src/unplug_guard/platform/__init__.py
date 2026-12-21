"""OS platform integrations for Unplug Guard (autostart, single-instance lock, tray, Win32 AUMID)."""

from unplug_guard.platform.autostart import (
    get_autostart_command,
    is_autostart_enabled,
    set_autostart,
    sync_autostart_path,
)
from unplug_guard.platform.instance_lock import DEFAULT_LOCK_PORT, SingleInstanceLock
from unplug_guard.platform.tray import TrayController, load_or_create_icon
from unplug_guard.platform.windows import (
    AUMID,
    BUILD_CHANNEL,
    get_build_channel,
    get_microsoft_store_url,
    is_msix_package,
    register_windows_aumid,
)

__all__ = [
    "AUMID",
    "BUILD_CHANNEL",
    "DEFAULT_LOCK_PORT",
    "SingleInstanceLock",
    "TrayController",
    "get_autostart_command",
    "get_build_channel",
    "get_microsoft_store_url",
    "is_autostart_enabled",
    "is_msix_package",
    "load_or_create_icon",
    "register_windows_aumid",
    "set_autostart",
    "sync_autostart_path",
]
