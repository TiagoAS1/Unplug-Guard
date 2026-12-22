"""Unplug Guard - Lightweight battery charge-limit notifier for Windows and Linux."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Literal

__app_name__ = "Unplug Guard"
__version__ = "0.2.0"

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


def resolve_bundled_path(
    *relative_paths: str | Path,
    is_dir: bool = False,
) -> Path:
    """Resolve a read-only bundled asset or package resource for dev and PyInstaller."""
    candidates: list[Path] = []
    rel_list = [Path(p) for p in relative_paths]

    if is_frozen():
        meipass_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        exe_dir = Path(sys.executable).resolve().parent
        for rel in rel_list:
            candidates.append(meipass_dir / rel)
        for rel in rel_list:
            candidates.append(exe_dir / rel)

    pkg_dir = Path(__file__).resolve().parent
    repo_root = pkg_dir.parents[1]
    cwd = Path.cwd()
    for rel in rel_list:
        candidates.append(repo_root / rel)
        candidates.append(pkg_dir / rel)
        candidates.append(cwd / rel)

    for candidate in candidates:
        if is_dir and candidate.is_dir():
            return candidate.resolve()
        if not is_dir and candidate.is_file():
            return candidate.resolve()

    return candidates[0].resolve()


def get_assets_dir() -> Path:
    """Locate the assets directory for both .venv/dev and PyInstaller builds."""
    return resolve_bundled_path(
        "assets",
        Path("unplug_guard") / "assets",
        is_dir=True,
    )


def get_fonts_dir() -> Path:
    """Return the path to the assets/fonts directory."""
    return get_assets_dir() / "fonts"


def _resolve_icon_file(filename: str) -> str:
    """Return the absolute path to assets/icons/<filename> for both .venv and frozen builds."""
    resolved = resolve_bundled_path(
        Path("assets") / "icons" / filename,
        Path("unplug_guard") / "assets" / "icons" / filename,
        is_dir=False,
    )
    return os.path.abspath(str(resolved))


def get_icon_path(ext: Literal["ico", "png"] = "ico") -> str:
    """Return the absolute path to assets/icons/app.<ext> for both .venv and frozen builds."""
    clean_ext = ext.lstrip(".").lower()
    return _resolve_icon_file(f"app.{clean_ext}")


def get_notification_icon_path() -> str:
    """Return the absolute path to assets/icons/notification.png for both .venv and frozen builds."""
    return _resolve_icon_file("notification.png")
