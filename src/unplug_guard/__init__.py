"""Unplug Guard - Lightweight battery charge-limit notifier for Windows and Linux."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Literal

__app_name__ = "Unplug Guard"
__version__ = "0.1.0"

GITHUB_OWNER = "TiagoAS1"
GITHUB_REPO = "unplug-guard"
GITHUB_REPO_URL = f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}"
GITHUB_RELEASES_URL = f"{GITHUB_REPO_URL}/releases"
GITHUB_CONTRIBUTING_URL = f"{GITHUB_REPO_URL}/blob/main/CONTRIBUTING.md"
BUY_ME_A_COFFEE_URL = "https://buymeacoffee.com/tiagoas1"


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller frozen bundle."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_base_dir() -> Path:
    """Return the root directory for bundled resources (PyInstaller) or the repo root."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    # Repository root when running from src/unplug_guard/
    return Path(__file__).resolve().parents[2]


def get_assets_dir() -> Path:
    """Locate the assets directory for both .venv/dev and PyInstaller builds."""
    candidates: list[Path] = []
    if is_frozen():
        meipass_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        candidates.append(meipass_dir / "assets")
        candidates.append(meipass_dir / "unplug_guard" / "assets")
        candidates.append(Path(sys.executable).resolve().parent / "assets")

    candidates.append(Path(__file__).resolve().parents[2] / "assets")
    candidates.append(Path.cwd() / "assets")

    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()

    return candidates[0].resolve()


def get_fonts_dir() -> Path:
    """Return the path to the assets/fonts directory."""
    return get_assets_dir() / "fonts"


def _resolve_icon_file(filename: str) -> str:
    """Return the absolute path to assets/icons/<filename> for both .venv and frozen builds."""
    candidates: list[Path] = []
    if is_frozen():
        meipass_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        candidates.append(meipass_dir / "assets" / "icons" / filename)
        candidates.append(meipass_dir / "unplug_guard" / "assets" / "icons" / filename)
        candidates.append(
            Path(sys.executable).resolve().parent / "assets" / "icons" / filename
        )

    # Repository root when running from src/unplug_guard/ (editable or source)
    repo_root = Path(__file__).resolve().parents[2]
    candidates.append(repo_root / "assets" / "icons" / filename)

    # Current working directory fallback
    candidates.append(Path.cwd() / "assets" / "icons" / filename)

    for candidate in candidates:
        if candidate.is_file():
            return os.path.abspath(str(candidate))

    return os.path.abspath(str(candidates[0]))


def get_icon_path(ext: Literal["ico", "png"] = "ico") -> str:
    """Return the absolute path to assets/icons/app.<ext> for both .venv and frozen builds."""
    clean_ext = ext.lstrip(".").lower()
    return _resolve_icon_file(f"app.{clean_ext}")


def get_notification_icon_path() -> str:
    """Return the absolute path to assets/icons/notification.png for both .venv and frozen builds."""
    return _resolve_icon_file("notification.png")
