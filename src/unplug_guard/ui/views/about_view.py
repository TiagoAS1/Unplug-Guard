"""Embedded About view for Unplug Guard with GitHub Releases update check and community links."""

from __future__ import annotations

import logging
import os
import threading
import tkinter as tk
import webbrowser
from typing import Callable

import customtkinter as ctk
from PIL import Image

from unplug_guard import (
    BUY_ME_A_COFFEE_URL,
    GITHUB_CONTRIBUTING_URL,
    GITHUB_RELEASES_URL,
    GITHUB_REPO_URL,
    __app_name__,
    __version__,
)
from unplug_guard.core.i18n import t
from unplug_guard.core.updater import UpdateCheckResult, check_for_updates
from unplug_guard.platform.windows import (
    get_build_channel,
    get_microsoft_store_url,
)
from unplug_guard.ui.theme import (
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_DESTRUCTIVE,
    COLOR_FG,
    COLOR_MUTED_FG,
    COLOR_PRIMARY,
    COLOR_PRIMARY_FG,
    COLOR_PRIMARY_HOVER,
    COLOR_SECONDARY,
    COLOR_SECONDARY_HOVER,
    get_icon_path,
)

logger = logging.getLogger(__name__)


def _open_url_safely(url: str) -> None:
    """Open an external URL in the user's default web browser."""
    try:
        webbrowser.open(url, new=2)
    except Exception as exc:
        logger.warning("Failed to open URL %s: %s", url, exc)


class AboutView(ctk.CTkFrame):
    """Embedded About view managed inside MainWindow on the Tk main thread."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_back: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color="transparent", border_width=0)
        self._on_back = on_back
        self._build_channel: str = get_build_channel()
        self._checking_updates = False
        self._download_url: str = GITHUB_RELEASES_URL
        self._logo_image: ctk.CTkImage | None = None

        self._build_ui()

    def _load_logo_image(self) -> ctk.CTkImage | None:
        """Load assets/icons/app.png at 64x64 for high-DPI display."""
        png_path = get_icon_path("png")
        if not os.path.isfile(png_path):
            return None
        try:
            with Image.open(png_path) as img:
                rgba = img.convert("RGBA")
                return ctk.CTkImage(light_image=rgba, dark_image=rgba, size=(64, 64))
        except Exception as exc:
            logger.debug("Could not load logo image for AboutView: %s", exc)
            return None

    def _build_ui(self) -> None:
        # Top navigation row
        top_bar = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        top_bar.pack(fill="x", pady=(0, 12))

        ctk.CTkButton(
            top_bar,
            text=f"←  {t('about.back')}",
            width=96,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self._on_back,
        ).pack(side="left")

        ctk.CTkLabel(
            top_bar,
            text=t("about.title", app_name=__app_name__),
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLOR_MUTED_FG,
        ).pack(side="right")

        # 1. Identity section
        identity = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        identity.pack(fill="x", pady=(6, 18))

        self._logo_image = self._load_logo_image()
        if self._logo_image is not None:
            ctk.CTkLabel(
                identity,
                text="",
                image=self._logo_image,
            ).pack(pady=(0, 10))

        ctk.CTkLabel(
            identity,
            text=__app_name__,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=COLOR_FG,
        ).pack()

        version_badge = ctk.CTkLabel(
            identity,
            text=t("about.version_badge", version=__version__),
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_PRIMARY,
            fg_color=COLOR_SECONDARY,
            corner_radius=6,
            padx=10,
            pady=3,
        )
        version_badge.pack(pady=(6, 10))

        ctk.CTkLabel(
            identity,
            text=t("about.description"),
            font=ctk.CTkFont(size=12),
            text_color=COLOR_MUTED_FG,
            wraplength=410,
            justify="center",
        ).pack()

        # 2. Updates section
        updates_card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        updates_card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            updates_card,
            text=t("about.updates_heading"),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_FG,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 4))

        initial_status_text = ""
        if self._build_channel == "store":
            initial_status_text = t("about.status_store_managed")
        elif self._build_channel == "local":
            initial_status_text = t("about.status_local_dev")

        self._update_status_label = ctk.CTkLabel(
            updates_card,
            text=initial_status_text,
            font=ctk.CTkFont(size=12),
            text_color=COLOR_MUTED_FG,
            anchor="w",
            wraplength=410,
            justify="left",
        )
        self._update_status_label.pack(fill="x", padx=16, pady=(0, 10))

        updates_actions = ctk.CTkFrame(
            updates_card, fg_color="transparent", border_width=0
        )
        updates_actions.pack(fill="x", padx=16, pady=(0, 14))

        is_store_channel = self._build_channel == "store"
        self._btn_check_updates = ctk.CTkButton(
            updates_actions,
            text=(
                t("about.btn_open_store")
                if is_store_channel
                else t("about.btn_check_updates")
            ),
            height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=(
                self._handle_open_store
                if is_store_channel
                else self._handle_check_updates
            ),
        )
        self._btn_check_updates.pack(side="left", fill="x", expand=True)

        self._btn_download_update = ctk.CTkButton(
            updates_actions,
            text=t("about.btn_download_update"),
            height=38,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            text_color=COLOR_PRIMARY_FG,
            command=self._handle_download_update,
        )
        # Hidden until an update is detected

        # 3. Support & Contribute section
        community_card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        community_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            community_card,
            text=t("about.community_heading"),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLOR_FG,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 10))

        links_row = ctk.CTkFrame(
            community_card, fg_color="transparent", border_width=0
        )
        links_row.pack(fill="x", padx=16, pady=(0, 10))

        ctk.CTkButton(
            links_row,
            text=t("about.btn_star_github"),
            height=36,
            font=ctk.CTkFont(size=12),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=lambda: _open_url_safely(GITHUB_REPO_URL),
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            links_row,
            text=t("about.btn_contribute"),
            height=36,
            font=ctk.CTkFont(size=12),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=lambda: _open_url_safely(GITHUB_CONTRIBUTING_URL),
        ).pack(side="right", fill="x", expand=True, padx=(6, 0))

        ctk.CTkButton(
            community_card,
            text=t("about.btn_buy_coffee"),
            height=36,
            font=ctk.CTkFont(size=12),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=lambda: _open_url_safely(BUY_ME_A_COFFEE_URL),
        ).pack(fill="x", padx=16, pady=(0, 14))

        # 4. Footer
        footer = ctk.CTkFrame(self, fg_color="transparent", border_width=0)
        footer.pack(fill="x", side="bottom")

        ctk.CTkLabel(
            footer,
            text=t("about.license"),
            font=ctk.CTkFont(size=11),
            text_color=COLOR_MUTED_FG,
            anchor="center",
        ).pack(fill="x")

    def _handle_open_store(self) -> None:
        _open_url_safely(get_microsoft_store_url())

    def _handle_check_updates(self) -> None:
        if self._build_channel == "store":
            self._handle_open_store()
            return
        if self._checking_updates:
            return
        self._checking_updates = True
        self._btn_check_updates.configure(state="disabled")
        self._btn_download_update.pack_forget()
        self._update_status_label.configure(
            text=t("about.status_checking"),
            text_color=COLOR_MUTED_FG,
        )

        thread = threading.Thread(
            target=self._run_update_check,
            name="UnplugGuard-UpdateCheck",
            daemon=True,
        )
        thread.start()

    def _run_update_check(self) -> None:
        result = check_for_updates(current_version=__version__)
        try:
            self.after(0, lambda r=result: self._apply_update_result(r))
        except (tk.TclError, RuntimeError):
            pass

    def _apply_update_result(self, result: UpdateCheckResult) -> None:
        if not self.winfo_exists():
            return
        self._checking_updates = False
        self._btn_check_updates.configure(state="normal")
        self._download_url = result.release_url

        if result.status == "update_available" and result.latest_version:
            self._update_status_label.configure(
                text=t("about.status_update_available", version=result.latest_version),
                text_color=COLOR_PRIMARY,
            )
            self._btn_download_update.pack(
                side="right", fill="x", expand=True, padx=(8, 0)
            )
        elif result.status == "up_to_date":
            self._btn_download_update.pack_forget()
            self._update_status_label.configure(
                text=t("about.status_up_to_date", version=result.current_version),
                text_color=COLOR_PRIMARY,
            )
        else:
            self._btn_download_update.pack_forget()
            self._update_status_label.configure(
                text=t("about.status_error"),
                text_color=COLOR_DESTRUCTIVE,
            )

    def _handle_download_update(self) -> None:
        _open_url_safely(self._download_url)
