"""Design System tokens, theme JSON loader, custom font registration, and icon helpers."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import customtkinter as ctk

from unplug_guard import (
    get_assets_dir,
    get_fonts_dir,
    get_icon_path,
    get_notification_icon_path,
)

logger = logging.getLogger(__name__)

# Design System semantic tokens matching theme_ds.json
COLOR_BG = ("#FFFFFF", "#121212")
COLOR_CARD = ("#FFFFFF", "#1A1A1A")
COLOR_SECONDARY = ("#F4F5F6", "#262626")
COLOR_SECONDARY_HOVER = ("#E3E3E3", "#333333")
COLOR_BORDER = ("#E3E3E3", "#2E2E2E")
COLOR_FG = ("#2B2B2B", "#F5F5F5")
COLOR_MUTED_FG = ("#878787", "#A6A6A6")
COLOR_PRIMARY = ("#5DC9A5", "#5DC9A5")
COLOR_PRIMARY_HOVER = ("#48B591", "#4AB894")
COLOR_PRIMARY_FG = ("#0D0D0D", "#0D0D0D")
COLOR_WARNING = ("#D9822B", "#F0A84B")
COLOR_DESTRUCTIVE = ("#FF3838", "#FF3838")


def get_theme_path() -> Path:
    """Return the absolute path to theme_ds.json (supports dev and PyInstaller)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass_dir = Path(sys._MEIPASS)  # type: ignore[attr-defined]
        for candidate in (
            meipass_dir / "unplug_guard" / "ui" / "theme_ds.json",
            meipass_dir / "theme_ds.json",
        ):
            if candidate.is_file():
                return candidate
    return Path(__file__).resolve().parent / "theme_ds.json"


def load_custom_fonts() -> list[str]:
    """Dynamically load any .ttf font files placed in assets/fonts/."""
    loaded: list[str] = []
    fonts_dir = get_fonts_dir()
    if not fonts_dir.is_dir():
        return loaded

    for font_file in sorted(fonts_dir.glob("*.ttf")):
        try:
            ctk.FontManager.load_font(str(font_file))
            loaded.append(font_file.name)
            logger.info("Loaded custom font: %s", font_file.name)
        except Exception as exc:
            logger.warning("Could not load font %s: %s", font_file.name, exc)
    return loaded


def initialize_theme(appearance_mode: str = "System") -> None:
    """Apply the external CustomTkinter theme, appearance mode, and custom fonts."""
    ctk.set_default_color_theme(str(get_theme_path()))
    ctk.set_appearance_mode(appearance_mode)
    load_custom_fonts()


__all__ = [
    "COLOR_BG",
    "COLOR_BORDER",
    "COLOR_CARD",
    "COLOR_DESTRUCTIVE",
    "COLOR_FG",
    "COLOR_MUTED_FG",
    "COLOR_PRIMARY",
    "COLOR_PRIMARY_FG",
    "COLOR_PRIMARY_HOVER",
    "COLOR_SECONDARY",
    "COLOR_SECONDARY_HOVER",
    "COLOR_WARNING",
    "get_assets_dir",
    "get_fonts_dir",
    "get_icon_path",
    "get_notification_icon_path",
    "get_theme_path",
    "initialize_theme",
    "load_custom_fonts",
]
