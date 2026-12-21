"""Unit tests for unplug_guard.core.i18n (locales, fallbacks, and interpolation)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from unplug_guard.core.i18n import (
    DEFAULT_LANGUAGE,
    get_available_languages,
    get_current_language,
    reload_locales,
    set_language,
    t,
)


class TestI18nLocalesAndSwitching(unittest.TestCase):
    """Tests for loading supported locales, runtime switching, and fallbacks."""

    def setUp(self) -> None:
        self._original_language = get_current_language()

    def tearDown(self) -> None:
        reload_locales()
        set_language(self._original_language)

    def test_loads_all_three_supported_locales_and_returns_real_keys(self) -> None:
        # Arrange
        expected_save = {
            "en-US": "Save",
            "pt-BR": "Salvar",
            "es-ES": "Guardar",
        }

        # Act
        available = get_available_languages(include_auto=False)

        # Assert
        for code, expected_label in expected_save.items():
            self.assertIn(code, available)
            resolved = set_language(code)
            self.assertEqual(resolved, code)
            self.assertEqual(t("window.btn_save"), expected_label)

    def test_runtime_language_switch_updates_subsequent_translations(self) -> None:
        # Arrange & Act
        set_language("en-US")
        en_text = t("tray.quit")

        set_language("pt-BR")
        pt_text = t("tray.quit")

        set_language("es-ES")
        es_text = t("tray.quit")

        # Assert
        self.assertEqual(en_text, "Quit")
        self.assertEqual(pt_text, "Sair")
        self.assertEqual(es_text, "Salir")

    def test_unknown_locale_falls_back_to_default_language(self) -> None:
        # Arrange & Act
        resolved = set_language("fr-FR")

        # Assert
        self.assertEqual(resolved, DEFAULT_LANGUAGE)
        self.assertEqual(get_current_language(), DEFAULT_LANGUAGE)
        self.assertEqual(t("window.btn_save"), "Save")

    def test_missing_key_in_all_locales_returns_key_string(self) -> None:
        # Arrange
        set_language("pt-BR")
        missing_key = "nonexistent.section.missing_key"

        # Act
        result = t(missing_key)

        # Assert
        self.assertEqual(result, missing_key)

    def test_missing_key_in_active_locale_falls_back_to_en_us(self) -> None:
        # Arrange: isolated temporary locales directory with partial pt-BR translation
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "en-US.json").write_text(
                json.dumps(
                    {
                        "_meta": {"code": "en-US", "name": "English (US)"},
                        "demo": {"only_en": "English fallback", "shared": "Hello"},
                    }
                ),
                encoding="utf-8",
            )
            (tmp_dir / "pt-BR.json").write_text(
                json.dumps(
                    {
                        "_meta": {"code": "pt-BR", "name": "Portugues (Brasil)"},
                        "demo": {"shared": "Ola"},
                    }
                ),
                encoding="utf-8",
            )

            # Act
            with patch("unplug_guard.core.i18n.get_locales_dir", return_value=tmp_dir):
                reload_locales()
                set_language("pt-BR")
                shared_val = t("demo.shared")
                fallback_val = t("demo.only_en")

        # Assert
        self.assertEqual(shared_val, "Ola")
        self.assertEqual(fallback_val, "English fallback")


class TestI18nPlaceholderFormatting(unittest.TestCase):
    """Tests for safe placeholder interpolation in t(...)."""

    def setUp(self) -> None:
        self._original_language = get_current_language()
        set_language("en-US")

    def tearDown(self) -> None:
        set_language(self._original_language)

    def test_valid_placeholders_interpolate_cleanly(self) -> None:
        # Arrange & Act
        rendered = t(
            "notifications.charge_limit_body",
            percent=82,
            limit=80,
        )

        # Assert
        self.assertIn("82%", rendered)
        self.assertIn("80%", rendered)

    def test_missing_placeholder_argument_returns_unformatted_template(self) -> None:
        # Arrange & Act: charge_limit_body requires both percent and limit
        rendered = t("notifications.charge_limit_body", percent=82)

        # Assert
        self.assertIn("{percent}", rendered)
        self.assertIn("{limit}", rendered)

    def test_extra_unused_placeholder_argument_is_ignored_safely(self) -> None:
        # Arrange & Act
        rendered = t(
            "window.btn_about",
            version="0.1.0",
            unexpected_extra="ignored",
        )

        # Assert
        self.assertIn("0.1.0", rendered)
        self.assertNotIn("ignored", rendered)


if __name__ == "__main__":
    unittest.main()
