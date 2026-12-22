"""Core domain and application logic for Unplug Guard (zero UI or platform dependencies)."""

from unplug_guard.core.battery_health import (
    BatteryHealthInfo,
    BatteryHealthReport,
    export_windows_battery_report_html,
    parse_battery_report_xml,
    read_battery_health,
)
from unplug_guard.core.battery_monitor import BatteryMonitor, BatteryStatus
from unplug_guard.core.config import AppConfig, get_config_dir, get_config_path, load_config, save_config
from unplug_guard.core.hardware_check import HardwareReport, run_hardware_check
from unplug_guard.core.i18n import (
    AUTO_LANGUAGE,
    DEFAULT_LANGUAGE,
    get_available_languages,
    get_current_language,
    get_locales_dir,
    set_language,
    t,
)
from unplug_guard.core.updater import (
    UpdateCheckResult,
    check_for_updates,
    is_newer_version,
    parse_version,
)

__all__ = [
    "AUTO_LANGUAGE",
    "AppConfig",
    "BatteryHealthInfo",
    "BatteryHealthReport",
    "BatteryMonitor",
    "BatteryStatus",
    "DEFAULT_LANGUAGE",
    "HardwareReport",
    "UpdateCheckResult",
    "check_for_updates",
    "export_windows_battery_report_html",
    "get_available_languages",
    "get_config_dir",
    "get_config_path",
    "get_current_language",
    "get_locales_dir",
    "is_newer_version",
    "load_config",
    "parse_battery_report_xml",
    "parse_version",
    "read_battery_health",
    "run_hardware_check",
    "save_config",
    "set_language",
    "t",
]
