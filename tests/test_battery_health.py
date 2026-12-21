"""Unit tests for unplug_guard.core.battery_health (Windows XML & Linux sysfs)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from unplug_guard.core.battery_health import (
    BatteryHealthInfo,
    parse_battery_report_xml,
    read_linux_battery_health,
    read_windows_battery_health,
)


class TestParseBatteryReportXml(unittest.TestCase):
    """Tests for dynamic-namespace Windows powercfg XML parsing."""

    def test_single_battery_with_default_namespace(self) -> None:
        xml = """<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <Batteries>
    <Battery>
      <Id>L23C4PF0</Id>
      <Manufacturer>Sunwoda</Manufacturer>
      <SerialNumber>SECRET-123456</SerialNumber>
      <Chemistry>LiP</Chemistry>
      <DesignCapacity>70000</DesignCapacity>
      <FullChargeCapacity>63000</FullChargeCapacity>
      <CycleCount>42</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""
        batteries = parse_battery_report_xml(xml)
        self.assertEqual(len(batteries), 1)
        bat = batteries[0]
        self.assertEqual(bat.battery_id, "L23C4PF0")
        self.assertEqual(bat.manufacturer, "Sunwoda")
        self.assertEqual(bat.chemistry, "LiP")
        self.assertEqual(bat.design_capacity_mwh, 70000)
        self.assertEqual(bat.full_charge_capacity_mwh, 63000)
        self.assertEqual(bat.cycle_count, 42)
        self.assertEqual(bat.health_percent, 90.0)
        self.assertEqual(bat.wear_percent, 10.0)
        # Privacy: ensure serial number is never exposed as an attribute
        self.assertFalse(hasattr(bat, "serial_number"))

    def test_dynamic_namespace_and_multiple_batteries(self) -> None:
        xml = """<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.example.com/battery/2099">
  <Batteries>
    <Battery>
      <Id>BAT0</Id>
      <Manufacturer>LGC</Manufacturer>
      <Chemistry>LION</Chemistry>
      <DesignCapacity>50000</DesignCapacity>
      <FullChargeCapacity>40000</FullChargeCapacity>
      <CycleCount>120</CycleCount>
    </Battery>
    <Battery>
      <Id>BAT1</Id>
      <Manufacturer>SMP</Manufacturer>
      <Chemistry>LiP</Chemistry>
      <DesignCapacity>24000</DesignCapacity>
      <FullChargeCapacity>18000</FullChargeCapacity>
      <CycleCount>85</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""
        batteries = parse_battery_report_xml(xml)
        self.assertEqual(len(batteries), 2)
        self.assertEqual(batteries[0].battery_id, "BAT0")
        self.assertEqual(batteries[0].health_percent, 80.0)
        self.assertEqual(batteries[1].battery_id, "BAT1")
        self.assertEqual(batteries[1].health_percent, 75.0)
        self.assertEqual(batteries[1].wear_percent, 25.0)

    def test_health_over_100_percent_clamps_wear_to_zero(self) -> None:
        xml = """<BatteryReport>
  <Batteries>
    <Battery>
      <Id>NEW-BAT</Id>
      <DesignCapacity>50000</DesignCapacity>
      <FullChargeCapacity>51800</FullChargeCapacity>
      <CycleCount>3</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""
        batteries = parse_battery_report_xml(xml)
        self.assertEqual(len(batteries), 1)
        bat = batteries[0]
        self.assertGreater(bat.health_percent, 100.0)
        self.assertEqual(bat.wear_percent, 0.0)

    def test_missing_zero_or_invalid_cycle_count_becomes_none(self) -> None:
        xml = """<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <Batteries>
    <Battery>
      <Id>ZERO-CYCLE</Id>
      <DesignCapacity>60000</DesignCapacity>
      <FullChargeCapacity>54000</FullChargeCapacity>
      <CycleCount>0</CycleCount>
    </Battery>
    <Battery>
      <Id>MISSING-CYCLE</Id>
      <DesignCapacity>60000</DesignCapacity>
      <FullChargeCapacity>54000</FullChargeCapacity>
    </Battery>
    <Battery>
      <Id>DASH-CYCLE</Id>
      <DesignCapacity>60000</DesignCapacity>
      <FullChargeCapacity>54000</FullChargeCapacity>
      <CycleCount>-</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""
        batteries = parse_battery_report_xml(xml)
        self.assertEqual(len(batteries), 3)
        for bat in batteries:
            self.assertIsNone(bat.cycle_count)

    def test_empty_batteries_node_for_desktop_or_vm(self) -> None:
        xml = """<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <Batteries />
</BatteryReport>"""
        self.assertEqual(parse_battery_report_xml(xml), [])


class TestWindowsBatteryHealthErrors(unittest.TestCase):
    """Tests for Windows powercfg failure handling."""

    def test_powercfg_nonzero_exit_returns_friendly_error(self) -> None:
        fake_proc = MagicMock(returncode=1, stderr="Access denied", stdout="")
        with (
            patch("unplug_guard.core.battery_health._get_powercfg_path") as mock_path,
            patch("subprocess.run", return_value=fake_proc),
        ):
            mock_path.return_value.is_file.return_value = True
            report = read_windows_battery_health()
        self.assertTrue(report.has_error)
        self.assertEqual(report.error_code, "powercfg_failed")
        self.assertEqual(report.batteries, ())

    def test_powercfg_timeout_returns_friendly_error(self) -> None:
        with (
            patch("unplug_guard.core.battery_health._get_powercfg_path") as mock_path,
            patch(
                "subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="powercfg", timeout=15),
            ),
        ):
            mock_path.return_value.is_file.return_value = True
            report = read_windows_battery_health()
        self.assertTrue(report.has_error)
        self.assertEqual(report.error_code, "powercfg_timeout")

    def test_powercfg_missing_returns_friendly_error(self) -> None:
        with patch("unplug_guard.core.battery_health._get_powercfg_path") as mock_path:
            mock_path.return_value.is_file.return_value = False
            report = read_windows_battery_health()
        self.assertTrue(report.has_error)
        self.assertEqual(report.error_code, "powercfg_not_found")


class TestLinuxSysfsBatteryHealth(unittest.TestCase):
    """Tests for simulated Linux /sys/class/power_supply/BAT* reading."""

    def test_energy_uwh_battery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bat0 = Path(tmp) / "BAT0"
            bat0.mkdir()
            (bat0 / "manufacturer").write_text("Lenovo\n", encoding="utf-8")
            (bat0 / "technology").write_text("Li-poly\n", encoding="utf-8")
            (bat0 / "energy_full_design").write_text("57000000\n", encoding="utf-8")
            (bat0 / "energy_full").write_text("51300000\n", encoding="utf-8")
            (bat0 / "cycle_count").write_text("64\n", encoding="utf-8")

            report = read_linux_battery_health(tmp)
        self.assertFalse(report.has_error)
        self.assertEqual(len(report.batteries), 1)
        bat = report.batteries[0]
        self.assertEqual(bat.battery_id, "BAT0")
        self.assertEqual(bat.manufacturer, "Lenovo")
        self.assertEqual(bat.chemistry, "Li-poly")
        self.assertEqual(bat.design_capacity_mwh, 57000)
        self.assertEqual(bat.full_charge_capacity_mwh, 51300)
        self.assertEqual(bat.cycle_count, 64)
        self.assertEqual(bat.health_percent, 90.0)
        self.assertEqual(bat.wear_percent, 10.0)

    def test_charge_uah_with_voltage_converts_to_mwh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bat0 = Path(tmp) / "BAT0"
            bat0.mkdir()
            # 5,000,000 µAh * 11,400,000 µV / 1e9 = 57,000 mWh
            (bat0 / "charge_full_design").write_text("5000000\n", encoding="utf-8")
            (bat0 / "charge_full").write_text("4500000\n", encoding="utf-8")
            (bat0 / "voltage_min_design").write_text("11400000\n", encoding="utf-8")
            (bat0 / "cycle_count").write_text("0\n", encoding="utf-8")

            report = read_linux_battery_health(tmp)
        bat = report.batteries[0]
        self.assertEqual(bat.design_capacity_mwh, 57000)
        self.assertEqual(bat.full_charge_capacity_mwh, 51300)
        self.assertEqual(bat.health_percent, 90.0)
        self.assertIsNone(bat.cycle_count)

    def test_charge_uah_without_voltage_still_computes_health_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bat0 = Path(tmp) / "BAT0"
            bat0.mkdir()
            (bat0 / "charge_full_design").write_text("4000000\n", encoding="utf-8")
            (bat0 / "charge_full").write_text("3400000\n", encoding="utf-8")

            report = read_linux_battery_health(tmp)
        bat = report.batteries[0]
        self.assertIsNone(bat.design_capacity_mwh)
        self.assertIsNone(bat.full_charge_capacity_mwh)
        self.assertEqual(bat.health_percent, 85.0)
        self.assertEqual(bat.wear_percent, 15.0)

    def test_empty_power_supply_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = read_linux_battery_health(tmp)
        self.assertFalse(report.has_error)
        self.assertTrue(report.is_empty)
        self.assertEqual(report.batteries, ())

    def test_info_wear_never_negative(self) -> None:
        info = BatteryHealthInfo(
            battery_id="BAT0",
            design_capacity_mwh=40000,
            full_charge_capacity_mwh=42000,
        )
        self.assertEqual(info.health_percent, 105.0)
        self.assertEqual(info.wear_percent, 0.0)


if __name__ == "__main__":
    unittest.main()
