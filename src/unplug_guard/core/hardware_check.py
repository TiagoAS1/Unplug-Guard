"""Hardware and firmware charge-limit capability diagnostics (no admin required)."""

from __future__ import annotations

import glob
import logging
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from unplug_guard.core.i18n import t

logger = logging.getLogger(__name__)


@dataclass
class HardwareReport:
    """Language-agnostic hardware diagnostics result rendered via i18n keys."""

    os_name: str
    architecture: str
    manufacturer: str
    product_name: str
    family: str
    support_status: str
    message_key: str
    params: dict[str, str] = field(default_factory=dict)
    has_native_support: bool = False
    recommend_unplug_guard: bool = True
    native_app_name: str | None = None
    detected_paths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a structured dict representation with support_status, message_key, and params."""
        return {
            "os_name": self.os_name,
            "architecture": self.architecture,
            "manufacturer": self.manufacturer,
            "product_name": self.product_name,
            "family": self.family,
            "support_status": self.support_status,
            "message_key": self.message_key,
            "params": dict(self.params),
            "has_native_support": self.has_native_support,
            "recommend_unplug_guard": self.recommend_unplug_guard,
            "native_app_name": self.native_app_name,
            "detected_paths": list(self.detected_paths),
        }

    def _render_params(self) -> dict[str, str]:
        unknown = t("hardware.unknown")
        rendered = {
            "manufacturer": self.manufacturer or unknown,
            "model": self.product_name or unknown,
            "arch": self.architecture or unknown,
            **self.params,
        }
        path_key = self.params.get("path_key")
        if path_key:
            rendered["guide"] = t(path_key)
        return rendered

    @property
    def title(self) -> str:
        return t(f"{self.message_key}.title", **self._render_params())

    @property
    def summary(self) -> str:
        return t(f"{self.message_key}.summary", **self._render_params())

    @property
    def instructions(self) -> str:
        return t(f"{self.message_key}.instructions", **self._render_params())

    @property
    def device_label(self) -> str:
        parts = [p for p in (self.manufacturer, self.product_name) if p]
        if parts:
            return " ".join(parts)
        return f"{self.os_name} ({self.architecture})"


def _read_linux_dmi(field_name: str) -> str:
    path = Path("/sys/class/dmi/id") / field_name
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def _safe_glob(pattern: str) -> list[str]:
    try:
        return sorted(glob.glob(pattern))
    except OSError:
        return []


def _check_linux() -> HardwareReport:
    arch = platform.machine() or "unknown"
    manufacturer = _read_linux_dmi("sys_vendor")
    product_name = _read_linux_dmi("product_name")
    family = _read_linux_dmi("product_family")

    threshold_paths = _safe_glob(
        "/sys/class/power_supply/BAT*/charge_control_end_threshold"
    )
    ideapad_paths = _safe_glob(
        "/sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode"
    )
    detected_paths = threshold_paths + ideapad_paths

    if detected_paths:
        paths_text = "\n".join(f"• {p}" for p in detected_paths)
        return HardwareReport(
            os_name="Linux",
            architecture=arch,
            manufacturer=manufacturer,
            product_name=product_name,
            family=family,
            support_status="linux_supported",
            message_key="hardware.linux_supported",
            params={"paths": paths_text},
            has_native_support=True,
            recommend_unplug_guard=False,
            native_app_name="Linux Kernel / TLP",
            detected_paths=detected_paths,
        )

    return HardwareReport(
        os_name="Linux",
        architecture=arch,
        manufacturer=manufacturer,
        product_name=product_name,
        family=family,
        support_status="linux_unsupported",
        message_key="hardware.linux_unsupported",
        params={},
        has_native_support=False,
        recommend_unplug_guard=True,
        native_app_name=None,
        detected_paths=[],
    )


def _read_windows_bios_info() -> tuple[str, str, str]:
    manufacturer = ""
    product_name = ""
    family = ""

    try:
        import winreg  # type: ignore[import-not-found]

        key_path = r"HARDWARE\DESCRIPTION\System\BIOS"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            for value_name, target in (
                ("SystemManufacturer", "manufacturer"),
                ("SystemProductName", "product_name"),
                ("SystemFamily", "family"),
            ):
                try:
                    val, _ = winreg.QueryValueEx(key, value_name)
                    if isinstance(val, str) and val.strip():
                        if target == "manufacturer":
                            manufacturer = val.strip()
                        elif target == "product_name":
                            product_name = val.strip()
                        elif target == "family":
                            family = val.strip()
                except OSError:
                    continue
    except (ImportError, OSError) as exc:
        logger.debug("Could not read Windows BIOS registry info: %s", exc)

    return manufacturer, product_name, family


def _check_windows() -> HardwareReport:
    arch = platform.machine() or "unknown"
    arch_lower = arch.lower()
    manufacturer, product_name, family = _read_windows_bios_info()

    mfr_lower = manufacturer.lower()
    prod_upper = product_name.upper()
    fam_upper = family.upper()

    is_arm64 = "arm64" in arch_lower or "aarch64" in arch_lower

    # Specific rule: Lenovo ARM64 / Yoga Slim 7x Snapdragon (14Q8X9)
    if "lenovo" in mfr_lower and (
        is_arm64 or "14Q8X9" in prod_upper or "14Q8X9" in fam_upper
    ):
        return HardwareReport(
            os_name="Windows",
            architecture=arch,
            manufacturer=manufacturer,
            product_name=product_name,
            family=family,
            support_status="lenovo_arm",
            message_key="hardware.lenovo_arm",
            params={
                "manufacturer": manufacturer,
                "model": product_name,
                "arch": arch,
            },
            has_native_support=False,
            recommend_unplug_guard=True,
            native_app_name="Lenovo Vantage",
        )

    brand_guides: list[tuple[tuple[str, ...], str, str]] = [
        (("lenovo",), "Lenovo Vantage", "hardware.oem_paths.lenovo"),
        (("asus", "asustek"), "MyASUS", "hardware.oem_paths.asus"),
        (("dell",), "Dell Power Manager / MyDell", "hardware.oem_paths.dell"),
        (("samsung",), "Samsung Settings", "hardware.oem_paths.samsung"),
        (("acer",), "Acer Care Center", "hardware.oem_paths.acer"),
    ]

    for keywords, app_name, path_key in brand_guides:
        if any(kw in mfr_lower for kw in keywords):
            return HardwareReport(
                os_name="Windows",
                architecture=arch,
                manufacturer=manufacturer,
                product_name=product_name,
                family=family,
                support_status="oem_supported",
                message_key="hardware.oem_guide",
                params={
                    "manufacturer": manufacturer,
                    "model": product_name,
                    "app": app_name,
                    "path_key": path_key,
                },
                has_native_support=True,
                recommend_unplug_guard=False,
                native_app_name=app_name,
            )

    return HardwareReport(
        os_name="Windows",
        architecture=arch,
        manufacturer=manufacturer,
        product_name=product_name,
        family=family,
        support_status="windows_unknown",
        message_key="hardware.windows_unknown",
        params={
            "manufacturer": manufacturer,
            "model": product_name,
            "arch": arch,
        },
        has_native_support=False,
        recommend_unplug_guard=True,
        native_app_name=None,
    )


def run_hardware_check() -> HardwareReport:
    """Inspect the current OS and hardware for native battery charge-limit support."""
    if sys.platform.startswith("win"):
        return _check_windows()
    if sys.platform.startswith("linux"):
        return _check_linux()

    return HardwareReport(
        os_name=platform.system() or sys.platform,
        architecture=platform.machine() or "unknown",
        manufacturer="",
        product_name="",
        family="",
        support_status="other_os",
        message_key="hardware.other_os",
        params={},
        has_native_support=False,
        recommend_unplug_guard=True,
    )
