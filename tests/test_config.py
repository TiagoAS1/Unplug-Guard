"""Unit tests for unplug_guard.core.config (persistence, paths, and clamping)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from unplug_guard.core.config import (
    AppConfig,
    get_config_dir,
    load_config,
    save_config,
)
from unplug_guard.core.i18n import get_current_language, set_language


class TestConfigPersistence(unittest.TestCase):
    """Tests for loading, saving, atomic writes, and error recovery."""

    def setUp(self) -> None:
        self._original_language = get_current_language()

    def tearDown(self) -> None:
        set_language(self._original_language)

    def test_first_run_without_file_returns_defaults_and_save_creates_dirs(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            nested_path = Path(tmp) / "nested" / "dir" / "config.json"

            # Act
            loaded = load_config(path=nested_path)
            saved_path = save_config(loaded, path=nested_path)

            # Assert
            self.assertEqual(loaded, AppConfig())
            self.assertEqual(saved_path, nested_path)
            self.assertTrue(nested_path.parent.is_dir())
            self.assertTrue(nested_path.is_file())
            self.assertFalse(nested_path.with_suffix(".json.tmp").exists())

    def test_save_and_load_round_trip_is_atomic_with_no_leftover_tmp(self) -> None:
        # Arrange
        original = AppConfig(
            charge_limit=85,
            check_interval_seconds=120,
            paused=True,
            notify_low_battery=True,
            low_limit=15,
            onboarding_completed=True,
            appearance_mode="Dark",
            language="pt-BR",
        )

        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"

            # Act
            save_config(original, path=config_path)
            reloaded = load_config(path=config_path)
            tmp_files = list(Path(tmp).glob("*.tmp"))

            # Assert
            self.assertEqual(reloaded, original)
            self.assertEqual(tmp_files, [])
            self.assertEqual(get_current_language(), "pt-BR")

    def test_corrupted_json_recovers_with_defaults(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text("{not valid json", encoding="utf-8")

            # Act
            loaded = load_config(path=config_path)

            # Assert
            self.assertEqual(loaded, AppConfig())

    def test_non_dict_json_payload_recovers_with_defaults(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.json"
            config_path.write_text(json.dumps(["unexpected", "list"]), encoding="utf-8")

            # Act
            loaded = load_config(path=config_path)

            # Assert
            self.assertEqual(loaded, AppConfig())


class TestConfigValidationAndPaths(unittest.TestCase):
    """Tests for clamping out-of-range values and OS-specific directory resolution."""

    def test_clamps_out_of_range_and_invalid_types(self) -> None:
        # Arrange
        raw_high = {
            "charge_limit": 150,
            "check_interval_seconds": 9999,
            "low_limit": 90,
            "appearance_mode": "Neon",
            "language": "   ",
            "paused": 1,
            "notify_low_battery": "yes",
        }
        raw_low = {
            "charge_limit": 10,
            "check_interval_seconds": 1,
            "low_limit": -5,
        }
        raw_bad_types = {
            "charge_limit": "abc",
            "check_interval_seconds": None,
            "low_limit": object(),
            "language": 123,
        }

        # Act
        cfg_high = AppConfig.from_dict(raw_high)
        cfg_low = AppConfig.from_dict(raw_low)
        cfg_bad = AppConfig.from_dict(raw_bad_types)

        # Assert
        self.assertEqual(cfg_high.charge_limit, 100)
        self.assertEqual(cfg_high.check_interval_seconds, 3600)
        self.assertEqual(cfg_high.low_limit, 50)
        self.assertEqual(cfg_high.appearance_mode, "System")
        self.assertEqual(cfg_high.language, "auto")
        self.assertTrue(cfg_high.paused)
        self.assertTrue(cfg_high.notify_low_battery)

        self.assertEqual(cfg_low.charge_limit, 50)
        self.assertEqual(cfg_low.check_interval_seconds, 5)
        self.assertEqual(cfg_low.low_limit, 5)

        self.assertEqual(cfg_bad.charge_limit, 80)
        self.assertEqual(cfg_bad.check_interval_seconds, 60)
        self.assertEqual(cfg_bad.low_limit, 20)
        self.assertEqual(cfg_bad.language, "auto")

    def test_get_config_dir_windows_uses_appdata(self) -> None:
        # Arrange & Act
        with (
            patch("sys.platform", "win32"),
            patch.dict(os.environ, {"APPDATA": r"C:\Users\Test\AppData\Roaming"}, clear=True),
        ):
            result = get_config_dir()

        # Assert
        self.assertEqual(result, Path(r"C:\Users\Test\AppData\Roaming") / "UnplugGuard")

    def test_get_config_dir_linux_uses_xdg_config_home(self) -> None:
        # Arrange & Act
        with (
            patch("sys.platform", "linux"),
            patch.dict(os.environ, {"XDG_CONFIG_HOME": "/tmp/xdg-cfg"}, clear=True),
        ):
            result = get_config_dir()

        # Assert
        self.assertEqual(result, Path("/tmp/xdg-cfg") / "unplug-guard")

    def test_get_config_dir_linux_falls_back_to_home_dot_config(self) -> None:
        # Arrange & Act
        fake_home = Path("/home/tester")
        with (
            patch("sys.platform", "linux"),
            patch.dict(os.environ, {}, clear=True),
            patch("pathlib.Path.home", return_value=fake_home),
        ):
            result = get_config_dir()

        # Assert
        self.assertEqual(result, fake_home / ".config" / "unplug-guard")


if __name__ == "__main__":
    unittest.main()
