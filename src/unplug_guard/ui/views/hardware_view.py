"""Hardware diagnostics and onboarding view for Unplug Guard."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from unplug_guard import __app_name__
from unplug_guard.core.hardware_check import HardwareReport
from unplug_guard.core.i18n import t
from unplug_guard.ui.theme import (
    COLOR_BORDER,
    COLOR_CARD,
    COLOR_FG,
    COLOR_MUTED_FG,
    COLOR_PRIMARY,
    COLOR_PRIMARY_FG,
    COLOR_PRIMARY_HOVER,
    COLOR_SECONDARY,
    COLOR_SECONDARY_HOVER,
)


class HardwareView(ctk.CTkFrame):
    """Initial hardware and firmware charge-limit diagnostics screen."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        hardware_report: HardwareReport,
        on_continue: Callable[[], None],
        on_quit: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color="transparent", border_width=0)
        self._on_continue = on_continue
        self._on_quit = on_quit

        self._build_ui()
        self.populate_report(hardware_report)

    def _build_ui(self) -> None:
        eyebrow = ctk.CTkLabel(
            self,
            text=t("window.eyebrow_hardware"),
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLOR_PRIMARY,
        )
        eyebrow.pack(anchor="w", pady=(0, 4))

        heading = ctk.CTkLabel(
            self,
            text=t("window.welcome_heading", app_name=__app_name__),
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=COLOR_FG,
        )
        heading.pack(anchor="w", pady=(0, 14))

        card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            border_color=COLOR_BORDER,
            border_width=1,
            corner_radius=8,
        )
        card.pack(fill="both", expand=True, pady=(0, 16))

        self._hw_device_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLOR_MUTED_FG,
            anchor="w",
        )
        self._hw_device_label.pack(fill="x", padx=16, pady=(16, 4))

        self._hw_title_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=COLOR_FG,
            justify="left",
            wraplength=420,
            anchor="w",
        )
        self._hw_title_label.pack(fill="x", padx=16, pady=(0, 10))

        self._hw_summary_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=COLOR_FG,
            justify="left",
            wraplength=420,
            anchor="w",
        )
        self._hw_summary_label.pack(fill="x", padx=16, pady=(0, 12))

        self._hw_instructions_box = ctk.CTkTextbox(
            card,
            height=210,
            fg_color=COLOR_SECONDARY,
            border_color=COLOR_BORDER,
            border_width=1,
            text_color=COLOR_FG,
            font=ctk.CTkFont(size=12),
            wrap="word",
        )
        self._hw_instructions_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        btn_use_app = ctk.CTkButton(
            self,
            text=t("window.btn_use_app"),
            height=42,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=COLOR_PRIMARY,
            hover_color=COLOR_PRIMARY_HOVER,
            text_color=COLOR_PRIMARY_FG,
            command=self._on_continue,
        )
        btn_use_app.pack(fill="x", pady=(0, 10))

        btn_native_quit = ctk.CTkButton(
            self,
            text=t("window.btn_native_quit"),
            height=40,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=COLOR_SECONDARY,
            hover_color=COLOR_SECONDARY_HOVER,
            text_color=COLOR_FG,
            border_width=1,
            border_color=COLOR_BORDER,
            command=self._on_quit,
        )
        btn_native_quit.pack(fill="x")

    def populate_report(self, report: HardwareReport) -> None:
        """Render the localized hardware diagnostics report inside the view."""
        self._hw_device_label.configure(
            text=f"{report.os_name} • {report.architecture} • {report.device_label}"
        )
        self._hw_title_label.configure(text=report.title)
        self._hw_summary_label.configure(text=report.summary)

        self._hw_instructions_box.configure(state="normal")
        self._hw_instructions_box.delete("1.0", "end")
        self._hw_instructions_box.insert("1.0", report.instructions)
        self._hw_instructions_box.configure(state="disabled")
