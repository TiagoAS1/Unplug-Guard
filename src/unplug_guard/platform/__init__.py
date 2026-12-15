"""OS platform integrations for Unplug Guard (autostart, single-instance lock, tray, Win32 AUMID)."""

from unplug_guard.platform.autostart import (
    get_autostart_command,
    is_autostart_enabled,
    set_autostart,
    sync_autostart_path,
)
from unplug_guard.platform.instance_lock import DEFAULT_LOCK_PORT, SingleInstanceLock
from unplug_guard.platform.tray import TrayController, load_or_create_icon
from unplug_guard.platform.windows import AUMID, register_windows_aumid

__all__ = [
    "AUMID",
    "DEFAULT_LOCK_PORT",
    "SingleInstanceLock",
    "TrayController",
    "get_autostart_command",
    "is_autostart_enabled",
    "load_or_create_icon",
    "register_windows_aumid",
    "set_autostart",
    "sync_autostart_path",
]
