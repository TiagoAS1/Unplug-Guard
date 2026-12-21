"""System tray controller using pystray and the official Unplug Guard icon."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from typing import Callable

import pystray
from PIL import Image, ImageDraw

from unplug_guard import __app_name__, get_icon_path
from unplug_guard.core.battery_monitor import BatteryStatus
from unplug_guard.core.i18n import t

logger = logging.getLogger(__name__)

TRAY_ICON_SIZE = (64, 64)
BADGE_BORDER = (18, 18, 18, 255)
BADGE_CHARGING = (93, 201, 165, 255)    # #5DC9A5
BADGE_ALERT = (255, 56, 56, 255)        # #FF3838
BADGE_PAUSED = (140, 140, 140, 255)     # #8C8C8C

_base_icon_cache: Image.Image | None = None


def _load_official_base_icon() -> Image.Image:
    """Load assets/icons/app.png resized to 64x64 with LANCZOS resampling."""
    global _base_icon_cache
    if _base_icon_cache is not None:
        return _base_icon_cache.copy()

    png_path = get_icon_path("png")
    if os.path.isfile(png_path):
        try:
            with Image.open(png_path) as img:
                _base_icon_cache = img.convert("RGBA").resize(
                    TRAY_ICON_SIZE, Image.Resampling.LANCZOS
                )
                return _base_icon_cache.copy()
        except Exception as exc:
            logger.warning("Failed to load official tray icon %s: %s", png_path, exc)

    # Minimal fallback if app.png is missing on disk
    return Image.new("RGBA", TRAY_ICON_SIZE, (26, 26, 26, 255))


def _apply_opacity(image: Image.Image, factor: float) -> Image.Image:
    """Scale the alpha channel of an RGBA image by the given factor (0.0..1.0)."""
    rgba = image.convert("RGBA")
    r, g, b, a = rgba.split()
    a = a.point(lambda px: int(round(px * factor)))
    return Image.merge("RGBA", (r, g, b, a))


def _apply_status_badge(
    image: Image.Image,
    badge_color: tuple[int, int, int, int],
) -> Image.Image:
    """Draw a discreet circular status dot in the bottom-right corner of the icon."""
    out = image.copy()
    draw = ImageDraw.Draw(out)
    w, h = out.size
    radius = 9
    cx, cy = w - radius - 2, h - radius - 2

    draw.ellipse(
        [cx - radius - 2, cy - radius - 2, cx + radius + 2, cy + radius + 2],
        fill=BADGE_BORDER,
    )
    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=badge_color,
    )
    return out


def load_or_create_icon(
    state: str,
    percent: int | None = None,
    limit_reached: bool = False,
) -> Image.Image:
    """Return the official 64x64 app.png with a discreet state overlay when needed."""
    _ = percent  # kept for signature compatibility
    icon = _load_official_base_icon()

    if state == "paused":
        icon = _apply_opacity(icon, 0.55)
        return _apply_status_badge(icon, BADGE_PAUSED)

    if limit_reached:
        return _apply_status_badge(icon, BADGE_ALERT)

    if state == "charging":
        return _apply_status_badge(icon, BADGE_CHARGING)

    return icon


class TrayController:
    """Manages the non-blocking pystray System Tray icon and localized menu."""

    def __init__(
        self,
        on_open_settings: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_hardware_check: Callable[[], None],
        on_about: Callable[[], None],
        on_quit: Callable[[], None],
        get_status_text: Callable[[], str],
        is_paused: Callable[[], bool],
        on_battery_health: Callable[[], None] | None = None,
    ) -> None:
        self._on_open_settings = on_open_settings
        self._on_toggle_pause = on_toggle_pause
        self._on_hardware_check = on_hardware_check
        self._on_battery_health = on_battery_health or (lambda: None)
        self._on_about = on_about
        self._on_quit = on_quit
        self._get_status_text = get_status_text
        self._is_paused = is_paused

        initial_icon = load_or_create_icon("monitoring")
        self._icon = pystray.Icon(
            name="unplug-guard",
            icon=initial_icon,
            title=__app_name__,
            menu=self._build_menu(),
        )

    @property
    def icon(self) -> pystray.Icon:
        return self._icon

    def notify(self, title: str, message: str) -> bool:
        """Send a native notification reusing the existing tray icon handle (no duplicates)."""
        if self.icon and self.icon.HAS_NOTIFICATION:
            try:
                self.icon.notify(message, title)
                return True
            except Exception as exc:
                logger.warning("pystray notification failed: %s", exc)

        # Fallback for Linux environments without pystray notification support
        notify_send = shutil.which("notify-send")
        if notify_send:
            try:
                icon_path = os.path.abspath(get_icon_path("png"))
                cmd = [notify_send, "-a", __app_name__]
                if os.path.isfile(icon_path):
                    cmd.extend(["-i", icon_path])
                cmd.extend([title, message])
                result = subprocess.run(cmd, timeout=5, check=False)
                return result.returncode == 0
            except subprocess.TimeoutExpired as exc:
                logger.warning("notify-send fallback timed out: %s", exc)
            except Exception as exc:
                logger.warning("notify-send fallback failed: %s", exc)

        logger.warning("No native notification backend available.")
        return False

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem(
                lambda _item: self._get_status_text(),
                None,
                enabled=False,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda _item: t("tray.open_settings"),
                lambda _icon, _item: self._on_open_settings(),
                default=True,
            ),
            pystray.MenuItem(
                lambda _item: (
                    t("tray.resume_monitoring")
                    if self._is_paused()
                    else t("tray.pause_monitoring")
                ),
                lambda _icon, _item: self._on_toggle_pause(),
            ),
            pystray.MenuItem(
                lambda _item: t("tray.battery_health"),
                lambda _icon, _item: self._on_battery_health(),
            ),
            pystray.MenuItem(
                lambda _item: t("tray.check_hardware"),
                lambda _icon, _item: self._on_hardware_check(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda _item: t("tray.about"),
                lambda _icon, _item: self._on_about(),
            ),
            pystray.MenuItem(
                lambda _item: t("tray.quit"),
                lambda _icon, _item: self._on_quit(),
            ),
        )

    def start(self) -> None:
        """Start the system tray icon without blocking the Tk main thread."""
        self._icon.run_detached()

    def update(
        self,
        status: BatteryStatus,
        paused: bool,
        charge_limit: int,
    ) -> None:
        """Refresh tray icon graphic, tooltip, and dynamic localized menu labels."""
        if paused:
            state = "paused"
            limit_reached = False
        elif status.present and status.power_plugged:
            state = "charging"
            limit_reached = (
                status.percent is not None and status.percent >= charge_limit
            )
        else:
            state = "monitoring"
            limit_reached = False

        try:
            self._icon.icon = load_or_create_icon(
                state=state,
                percent=status.percent,
                limit_reached=limit_reached,
            )
            self._icon.title = f"{__app_name__} - {status.summary_text(paused=paused)}"
            self._icon.update_menu()
        except Exception as exc:
            logger.debug("Tray update skipped: %s", exc)

    def stop(self) -> None:
        """Remove and stop the system tray icon."""
        try:
            self._icon.stop()
        except Exception as exc:
            logger.debug("Tray stop error: %s", exc)
