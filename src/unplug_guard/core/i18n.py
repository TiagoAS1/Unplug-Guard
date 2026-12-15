"""Lightweight plug-and-play internationalization (i18n) manager for Unplug Guard."""

from __future__ import annotations

import json
import locale
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_LANGUAGE = "en-US"
AUTO_LANGUAGE = "auto"

_lock = threading.RLock()
_locales_cache: dict[str, dict[str, Any]] = {}
_current_language: str = DEFAULT_LANGUAGE
_initialized: bool = False


def get_locales_dir() -> Path:
    """Return the directory containing locale JSON files (supports dev and PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        for candidate in (
            meipass_dir / "unplug_guard" / "locales",
            meipass_dir / "locales",
        ):
            if candidate.is_dir():
                return candidate
    return Path(__file__).resolve().parents[1] / "locales"


def _load_locale_file(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        meta = data.get("_meta")
        if not isinstance(meta, dict):
            return None
        code = meta.get("code")
        name = meta.get("name")
        if not isinstance(code, str) or not code.strip():
            return None
        if not isinstance(name, str) or not name.strip():
            return None
        return data
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Skipping invalid locale file %s: %s", path, exc)
        return None


def _discover_locales() -> dict[str, dict[str, Any]]:
    """Scan locales/*.json and return a mapping of language code -> parsed payload."""
    locales_dir = get_locales_dir()
    discovered: dict[str, dict[str, Any]] = {}
    if not locales_dir.is_dir():
        return discovered

    for json_file in sorted(locales_dir.glob("*.json")):
        data = _load_locale_file(json_file)
        if data is not None:
            code = data["_meta"]["code"].strip()
            discovered[code] = data
    return discovered


def _ensure_loaded() -> None:
    global _locales_cache, _initialized
    with _lock:
        if not _locales_cache:
            _locales_cache = _discover_locales()
        if not _initialized:
            _initialized = True
            set_language(AUTO_LANGUAGE)


def reload_locales() -> None:
    """Force re-scanning the locales directory (useful for tests or hot-reloads)."""
    global _locales_cache
    with _lock:
        _locales_cache = _discover_locales()


def get_available_languages(include_auto: bool = True) -> dict[str, str]:
    """Return an ordered dict of available language codes to display names."""
    _ensure_loaded()
    with _lock:
        discovered = _discover_locales()
        if discovered:
            _locales_cache = discovered

        result: dict[str, str] = {}
        if include_auto:
            auto_label = _resolve_key("window.language_auto") or "System / Auto"
            result[AUTO_LANGUAGE] = auto_label

        for code in sorted(_locales_cache.keys()):
            result[code] = _locales_cache[code]["_meta"]["name"]
        return result


def _normalize_locale_tag(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.upper() in ("C", "POSIX"):
        return None
    # Strip encoding (.UTF-8) and modifier (@euro)
    cleaned = cleaned.split(".")[0].split("@")[0].strip()
    if not cleaned:
        return None
    return cleaned.replace("_", "-")


def _get_os_locale_candidates() -> list[str]:
    candidates: list[str] = []

    # 1. Explicit POSIX environment variables (Linux/macOS/CI overrides)
    for env_var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = os.environ.get(env_var)
        if val:
            for part in val.split(":"):
                norm = _normalize_locale_tag(part)
                if norm:
                    candidates.append(norm)

    # 2. Windows UI Language via Win32 API (more reliable than locale.getlocale on Windows)
    if sys.platform.startswith("win"):
        try:
            import ctypes

            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            win_tag = locale.windows_locale.get(lang_id)
            norm = _normalize_locale_tag(win_tag)
            if norm:
                candidates.append(norm)
        except Exception:
            pass

    # 3. Python standard locale.getlocale()
    try:
        loc_code, _ = locale.getlocale()
        norm = _normalize_locale_tag(loc_code)
        if norm:
            candidates.append(norm)
    except Exception:
        pass

    return candidates


def _match_locale(tag: str, available_codes: list[str]) -> str | None:
    lower_map = {code.lower(): code for code in available_codes}
    tag_lower = tag.lower()

    # Exact match (e.g., pt-BR)
    if tag_lower in lower_map:
        return lower_map[tag_lower]

    # Prefix match (e.g., pt -> pt-BR, es -> es-ES, en -> en-US)
    prefix = tag_lower.split("-")[0]
    for code in sorted(available_codes):
        if code.lower().split("-")[0] == prefix:
            return code

    return None


def detect_system_language() -> str:
    """Detect the OS language and match it against available locales (fallback: en-US)."""
    global _locales_cache
    with _lock:
        if not _locales_cache:
            _locales_cache = _discover_locales()
        available_codes = list(_locales_cache.keys())

    for candidate in _get_os_locale_candidates():
        matched = _match_locale(candidate, available_codes)
        if matched is not None:
            return matched

    return DEFAULT_LANGUAGE


def set_language(language_code: str | None) -> str:
    """Set the active language ('auto' or a locale code) and return the resolved code."""
    global _current_language, _initialized, _locales_cache
    with _lock:
        if not _locales_cache:
            _locales_cache = _discover_locales()
        _initialized = True
        available_codes = list(_locales_cache.keys())

        if not language_code or language_code.strip().lower() == AUTO_LANGUAGE:
            resolved = detect_system_language()
        else:
            norm = _normalize_locale_tag(language_code) or DEFAULT_LANGUAGE
            resolved = _match_locale(norm, available_codes) or DEFAULT_LANGUAGE

        _current_language = resolved
        return _current_language


def get_current_language() -> str:
    """Return the currently active resolved language code (e.g., 'pt-BR')."""
    _ensure_loaded()
    with _lock:
        return _current_language


def _lookup_nested(data: dict[str, Any], key: str) -> str | None:
    node: Any = data
    for part in key.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node if isinstance(node, str) else None


def _resolve_key(key: str) -> str | None:
    active_dict = _locales_cache.get(_current_language, {})
    value = _lookup_nested(active_dict, key)
    if value is not None:
        return value

    if _current_language != DEFAULT_LANGUAGE:
        fallback_dict = _locales_cache.get(DEFAULT_LANGUAGE, {})
        value = _lookup_nested(fallback_dict, key)
        if value is not None:
            return value

    return None


def t(key: str, **kwargs: Any) -> str:
    """Translate a dotted key with fallback to en-US and safe variable interpolation."""
    _ensure_loaded()
    with _lock:
        template = _resolve_key(key)

    if template is None:
        return key

    if not kwargs:
        return template

    try:
        return template.format(**kwargs)
    except (KeyError, ValueError, IndexError) as exc:
        logger.debug("Formatting failed for i18n key '%s': %s", key, exc)
        return template
