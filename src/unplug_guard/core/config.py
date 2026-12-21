"""Configuration persistence and validation for Unplug Guard."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from unplug_guard.core.i18n import AUTO_LANGUAGE, set_language

logger = logging.getLogger(__name__)

VALID_APPEARANCE_MODES = ("System", "Light", "Dark")

MIN_CHARGE_LIMIT = 50
MAX_CHARGE_LIMIT = 100
DEFAULT_CHARGE_LIMIT = 80

MIN_CHECK_INTERVAL_SECONDS = 5
MAX_CHECK_INTERVAL_SECONDS = 3600
DEFAULT_CHECK_INTERVAL_SECONDS = 60

MIN_LOW_LIMIT = 5
MAX_LOW_LIMIT = 50
DEFAULT_LOW_LIMIT = 20


@dataclass
class AppConfig:
    """User-configurable settings persisted as JSON."""

    charge_limit: int = DEFAULT_CHARGE_LIMIT
    check_interval_seconds: int = DEFAULT_CHECK_INTERVAL_SECONDS
    paused: bool = False
    notify_low_battery: bool = False
    low_limit: int = DEFAULT_LOW_LIMIT
    onboarding_completed: bool = False
    appearance_mode: str = "System"
    language: str = AUTO_LANGUAGE

    def normalized(self) -> "AppConfig":
        """Return a sanitized copy with values clamped to safe ranges."""
        charge_limit = _clamp_int(
            self.charge_limit,
            MIN_CHARGE_LIMIT,
            MAX_CHARGE_LIMIT,
            default=DEFAULT_CHARGE_LIMIT,
        )
        check_interval = _clamp_int(
            self.check_interval_seconds,
            MIN_CHECK_INTERVAL_SECONDS,
            MAX_CHECK_INTERVAL_SECONDS,
            default=DEFAULT_CHECK_INTERVAL_SECONDS,
        )
        low_limit = _clamp_int(
            self.low_limit,
            MIN_LOW_LIMIT,
            MAX_LOW_LIMIT,
            default=DEFAULT_LOW_LIMIT,
        )
        appearance = (
            self.appearance_mode
            if self.appearance_mode in VALID_APPEARANCE_MODES
            else "System"
        )
        language = (
            self.language.strip()
            if isinstance(self.language, str) and self.language.strip()
            else AUTO_LANGUAGE
        )
        return AppConfig(
            charge_limit=charge_limit,
            check_interval_seconds=check_interval,
            paused=bool(self.paused),
            notify_low_battery=bool(self.notify_low_battery),
            low_limit=low_limit,
            onboarding_completed=bool(self.onboarding_completed),
            appearance_mode=appearance,
            language=language,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.normalized())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        defaults = cls()
        return cls(
            charge_limit=data.get("charge_limit", defaults.charge_limit),
            check_interval_seconds=data.get(
                "check_interval_seconds", defaults.check_interval_seconds
            ),
            paused=data.get("paused", defaults.paused),
            notify_low_battery=data.get(
                "notify_low_battery", defaults.notify_low_battery
            ),
            low_limit=data.get("low_limit", defaults.low_limit),
            onboarding_completed=data.get(
                "onboarding_completed", defaults.onboarding_completed
            ),
            appearance_mode=data.get("appearance_mode", defaults.appearance_mode),
            language=data.get("language", defaults.language),
        ).normalized()


def _clamp_int(value: Any, min_val: int, max_val: int, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, parsed))


def get_config_dir() -> Path:
    """Return the platform-standard user configuration directory."""
    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "UnplugGuard"
        return Path.home() / "AppData" / "Roaming" / "UnplugGuard"

    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    if xdg_config:
        return Path(xdg_config) / "unplug-guard"
    return Path.home() / ".config" / "unplug-guard"


def get_config_path() -> Path:
    """Return the full path to the JSON configuration file."""
    return get_config_dir() / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    """Load configuration from disk and initialize i18n with the configured language."""
    config_path = path or get_config_path()
    cfg = AppConfig()

    if config_path.exists():
        try:
            raw = config_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                cfg = AppConfig.from_dict(data)
            else:
                logger.warning(
                    "Invalid config format at %s; using defaults.", config_path
                )
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load config from %s: %s", config_path, exc)

    set_language(cfg.language)
    return cfg


def save_config(config: AppConfig, path: Path | None = None) -> Path:
    """Persist configuration to disk as formatted JSON."""
    config_path = path or get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(config.to_dict(), indent=2, ensure_ascii=False) + "\n"

    tmp_path = config_path.with_suffix(".json.tmp")
    tmp_path.write_text(payload, encoding="utf-8")
    tmp_path.replace(config_path)
    return config_path
