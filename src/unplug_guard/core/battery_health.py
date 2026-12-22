"""Cross-platform battery health reader using only the Python standard library.

Windows: silently invokes ``powercfg.exe /batteryreport /xml`` into a temporary directory.
Linux: reads ``/sys/class/power_supply/BAT*`` energy/charge design and full-charge metrics.

Privacy guarantee: Serial numbers are never read, stored, or exposed.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_POWERCFG_TIMEOUT_SECONDS = 15.0


@dataclass(frozen=True)
class BatteryHealthInfo:
    """Normalized health metrics for a single battery (no serial number stored)."""

    battery_id: str
    manufacturer: str | None = None
    chemistry: str | None = None
    design_capacity_mwh: int | None = None
    full_charge_capacity_mwh: int | None = None
    cycle_count: int | None = None
    _raw_health_percent: float | None = None

    @property
    def health_percent(self) -> float | None:
        """Return battery health percentage (full / design * 100), or None if unavailable."""
        if (
            self.design_capacity_mwh is not None
            and self.design_capacity_mwh > 0
            and self.full_charge_capacity_mwh is not None
            and self.full_charge_capacity_mwh >= 0
        ):
            return round(
                (self.full_charge_capacity_mwh / self.design_capacity_mwh) * 100.0, 1
            )
        if self._raw_health_percent is not None and self._raw_health_percent >= 0.0:
            return round(self._raw_health_percent, 1)
        return None

    @property
    def wear_percent(self) -> float | None:
        """Return estimated wear percentage clamped at >= 0.0 (never negative)."""
        health = self.health_percent
        if health is None:
            return None
        return max(0.0, round(100.0 - health, 1))


@dataclass(frozen=True)
class BatteryHealthReport:
    """Structured result of an on-demand battery health query."""

    batteries: tuple[BatteryHealthInfo, ...] = ()
    error_code: str | None = None
    error_detail: str | None = None

    @property
    def has_error(self) -> bool:
        return self.error_code is not None

    @property
    def is_empty(self) -> bool:
        return not self.has_error and len(self.batteries) == 0


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned or cleaned in ("-", "N/A", "Unknown", "0"):
        return None
    return cleaned


def _parse_positive_int(value: str | None) -> int | None:
    if value is None:
        return None
    cleaned = value.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        parsed = int(cleaned)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def _parse_non_negative_int(value: str | None) -> int | None:
    if value is None:
        return None
    cleaned = value.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        parsed = int(cleaned)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def _extract_xml_namespace(tag: str) -> str:
    """Extract the Clark-notation XML namespace prefix (e.g. '{uri}') from a root tag."""
    if tag.startswith("{") and "}" in tag:
        return tag.split("}", 1)[0] + "}"
    return ""


def parse_battery_report_xml(xml_content: str) -> list[BatteryHealthInfo]:
    """Parse Windows ``powercfg /batteryreport /xml`` output dynamically across namespaces.

    Intentionally ignores ``SerialNumber`` for user privacy.
    """
    root = ET.fromstring(xml_content)
    ns = _extract_xml_namespace(root.tag)

    batteries_node = root.find(f"{ns}Batteries")
    if batteries_node is None:
        return []

    results: list[BatteryHealthInfo] = []
    for index, battery_el in enumerate(batteries_node.findall(f"{ns}Battery"), start=1):
        raw_id = battery_el.findtext(f"{ns}Id")
        battery_id = (raw_id or "").strip() or f"BAT{index}"

        manufacturer = _clean_text(battery_el.findtext(f"{ns}Manufacturer"))
        chemistry = _clean_text(battery_el.findtext(f"{ns}Chemistry"))
        design_mwh = _parse_positive_int(battery_el.findtext(f"{ns}DesignCapacity"))
        full_mwh = _parse_non_negative_int(
            battery_el.findtext(f"{ns}FullChargeCapacity")
        )
        # Treat missing, invalid, or 0 cycle count as None (unreported by firmware)
        cycle_count = _parse_positive_int(battery_el.findtext(f"{ns}CycleCount"))

        results.append(
            BatteryHealthInfo(
                battery_id=battery_id,
                manufacturer=manufacturer,
                chemistry=chemistry,
                design_capacity_mwh=design_mwh,
                full_charge_capacity_mwh=full_mwh,
                cycle_count=cycle_count,
            )
        )

    return results


def _get_powercfg_path() -> Path:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    return Path(system_root) / "System32" / "powercfg.exe"


def read_windows_battery_health(
    timeout: float = DEFAULT_POWERCFG_TIMEOUT_SECONDS,
) -> BatteryHealthReport:
    """Run ``powercfg.exe /batteryreport /xml`` inside a temporary directory and parse it."""
    powercfg = _get_powercfg_path()
    if not powercfg.is_file():
        logger.warning("powercfg.exe not found at %s", powercfg)
        return BatteryHealthReport(
            error_code="powercfg_not_found",
            error_detail=str(powercfg),
        )

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        with tempfile.TemporaryDirectory(prefix="unplug_guard_bat_") as tmp_dir:
            xml_path = Path(tmp_dir) / "battery-report.xml"
            proc = subprocess.run(
                [str(powercfg), "/batteryreport", "/xml", "/output", str(xml_path)],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
                check=False,
                creationflags=creation_flags,
            )

            if proc.returncode != 0 or not xml_path.is_file():
                detail = (proc.stderr or proc.stdout or "").strip() or (
                    f"exit code {proc.returncode}"
                )
                logger.warning("powercfg /batteryreport failed: %s", detail)
                return BatteryHealthReport(
                    error_code="powercfg_failed",
                    error_detail=detail,
                )

            xml_text = xml_path.read_text(encoding="utf-8", errors="replace")
            batteries = parse_battery_report_xml(xml_text)
            return BatteryHealthReport(batteries=tuple(batteries))
    except subprocess.TimeoutExpired:
        logger.warning("powercfg /batteryreport timed out after %.1fs", timeout)
        return BatteryHealthReport(
            error_code="powercfg_timeout",
            error_detail=f"Timed out after {timeout:.0f}s",
        )
    except ET.ParseError as exc:
        logger.warning("Failed to parse powercfg XML report: %s", exc)
        return BatteryHealthReport(
            error_code="xml_parse_error",
            error_detail=str(exc),
        )
    except OSError as exc:
        logger.warning("OS error running powercfg /batteryreport: %s", exc)
        return BatteryHealthReport(
            error_code="powercfg_failed",
            error_detail=str(exc),
        )


def export_windows_battery_report_html(
    output_path: Path | str,
    timeout: float = DEFAULT_POWERCFG_TIMEOUT_SECONDS,
) -> tuple[bool, str | None]:
    """Export the full Windows HTML battery report to a user-selected file path."""
    if sys.platform != "win32":
        return False, "HTML battery report export is only supported on Windows."

    powercfg = _get_powercfg_path()
    if not powercfg.is_file():
        return False, f"powercfg.exe not found at {powercfg}"

    target = Path(output_path)
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(
            [str(powercfg), "/batteryreport", "/output", str(target)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=creation_flags,
        )
        if proc.returncode != 0 or not target.is_file():
            detail = (proc.stderr or proc.stdout or "").strip() or (
                f"exit code {proc.returncode}"
            )
            return False, detail
        return True, None
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, str(exc)


def _read_sysfs_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return None


def read_linux_battery_health(
    power_supply_dir: Path | str = "/sys/class/power_supply",
) -> BatteryHealthReport:
    """Read battery health metrics directly from Linux ``/sys/class/power_supply/BAT*``."""
    base_dir = Path(power_supply_dir)
    if not base_dir.is_dir():
        return BatteryHealthReport(batteries=())

    try:
        bat_dirs = sorted(
            p for p in base_dir.iterdir() if p.is_dir() and p.name.startswith("BAT")
        )
    except OSError as exc:
        logger.warning("Failed to list Linux power supplies in %s: %s", base_dir, exc)
        return BatteryHealthReport(error_code="sysfs_error", error_detail=str(exc))

    results: list[BatteryHealthInfo] = []
    for bat_dir in bat_dirs:
        manufacturer = _clean_text(_read_sysfs_text(bat_dir / "manufacturer"))
        chemistry = _clean_text(_read_sysfs_text(bat_dir / "technology"))
        cycle_count = _parse_positive_int(_read_sysfs_text(bat_dir / "cycle_count"))

        design_mwh: int | None = None
        full_mwh: int | None = None
        raw_health_pct: float | None = None

        # Prefer energy_* (microWatt-hours -> milliWatt-hours)
        energy_design_uwh = _parse_positive_int(
            _read_sysfs_text(bat_dir / "energy_full_design")
        )
        energy_full_uwh = _parse_non_negative_int(
            _read_sysfs_text(bat_dir / "energy_full")
        )

        if energy_design_uwh is not None and energy_full_uwh is not None:
            design_mwh = int(round(energy_design_uwh / 1000.0))
            full_mwh = int(round(energy_full_uwh / 1000.0))
        else:
            # Fallback: charge_* (microAmp-hours)
            charge_design_uah = _parse_positive_int(
                _read_sysfs_text(bat_dir / "charge_full_design")
            )
            charge_full_uah = _parse_non_negative_int(
                _read_sysfs_text(bat_dir / "charge_full")
            )
            if charge_design_uah is not None and charge_full_uah is not None:
                voltage_uv = _parse_positive_int(
                    _read_sysfs_text(bat_dir / "voltage_min_design")
                ) or _parse_positive_int(_read_sysfs_text(bat_dir / "voltage_now"))
                if voltage_uv is not None:
                    # (µAh * µV) / 1e9 = mWh
                    design_mwh = int(round((charge_design_uah * voltage_uv) / 1_000_000_000))
                    full_mwh = int(round((charge_full_uah * voltage_uv) / 1_000_000_000))
                else:
                    # Compute exact percentage ratio even without voltage metadata
                    raw_health_pct = round(
                        (charge_full_uah / charge_design_uah) * 100.0, 1
                    )

        results.append(
            BatteryHealthInfo(
                battery_id=bat_dir.name,
                manufacturer=manufacturer,
                chemistry=chemistry,
                design_capacity_mwh=design_mwh,
                full_charge_capacity_mwh=full_mwh,
                cycle_count=cycle_count,
                _raw_health_percent=raw_health_pct,
            )
        )

    return BatteryHealthReport(batteries=tuple(results))


def read_battery_health() -> BatteryHealthReport:
    """Query battery health on demand for the current operating system."""
    if sys.platform == "win32":
        return read_windows_battery_health()
    if sys.platform.startswith("linux"):
        return read_linux_battery_health()
    return BatteryHealthReport(
        error_code="unsupported_os",
        error_detail=sys.platform,
    )
