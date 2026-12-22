"""Unit tests for unplug_guard.platform.windows (MSIX detection and build channels)."""

from __future__ import annotations

import ctypes
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from unplug_guard.platform import windows as win_platform
from unplug_guard.platform.windows import (
    APPMODEL_ERROR_NO_PACKAGE,
    ERROR_INSUFFICIENT_BUFFER,
    MICROSOFT_STORE_UPDATES_URL,
    get_build_channel,
    get_microsoft_store_url,
    is_msix_package,
)


def _make_fake_windll(return_value: int | None = None, side_effect: Exception | None = None) -> SimpleNamespace:
    """Build a fake ctypes.windll object exposing kernel32.GetCurrentPackageFullName."""
    mock_fn = MagicMock()
    if side_effect is not None:
        mock_fn.side_effect = side_effect
    else:
        mock_fn.return_value = return_value
    return SimpleNamespace(kernel32=SimpleNamespace(GetCurrentPackageFullName=mock_fn))


class TestIsMsixPackage(unittest.TestCase):
    """Tests for Windows MSIX/Store package identity detection."""

    def test_returns_true_on_win32_frozen_with_error_insufficient_buffer(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=ERROR_INSUFFICIENT_BUFFER)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            result = is_msix_package()

        # Assert
        self.assertTrue(result)
        fake_windll.kernel32.GetCurrentPackageFullName.assert_called_once()

    def test_returns_false_on_win32_frozen_with_no_package_code(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=APPMODEL_ERROR_NO_PACKAGE)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            result = is_msix_package()

        # Assert
        self.assertFalse(result)

    def test_returns_false_on_unexpected_return_code(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=5)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            result = is_msix_package()

        # Assert
        self.assertFalse(result)

    def test_returns_false_without_raising_on_oserror_or_attribute_error(self) -> None:
        # Arrange
        for exc in (OSError("win32 failure"), AttributeError("missing symbol")):
            fake_windll = _make_fake_windll(side_effect=exc)

            # Act
            with (
                patch.object(sys, "platform", "win32"),
                patch.object(sys, "frozen", True, create=True),
                patch.object(ctypes, "windll", fake_windll, create=True),
            ):
                result = is_msix_package()

            # Assert
            self.assertFalse(result)

    def test_returns_false_on_non_windows_platform(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=ERROR_INSUFFICIENT_BUFFER)

        # Act
        with (
            patch.object(sys, "platform", "linux"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            result = is_msix_package()

        # Assert
        self.assertFalse(result)
        fake_windll.kernel32.GetCurrentPackageFullName.assert_not_called()

    def test_returns_false_when_not_frozen_even_if_kernel32_returns_122(self) -> None:
        # Arrange: avoids false positive when dev Python itself is installed from Store
        fake_windll = _make_fake_windll(return_value=ERROR_INSUFFICIENT_BUFFER)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", False, create=True),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            result = is_msix_package()

        # Assert
        self.assertFalse(result)
        fake_windll.kernel32.GetCurrentPackageFullName.assert_not_called()


class TestGetBuildChannel(unittest.TestCase):
    """Tests for build channel resolution ('store', 'github', 'local')."""

    def test_returns_store_when_win32_frozen_and_msix_detected(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=ERROR_INSUFFICIENT_BUFFER)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(win_platform, "BUILD_CHANNEL", None),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            channel = get_build_channel()

        # Assert
        self.assertEqual(channel, "store")

    def test_returns_github_when_win32_frozen_and_not_msix(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=APPMODEL_ERROR_NO_PACKAGE)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(win_platform, "BUILD_CHANNEL", None),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            channel = get_build_channel()

        # Assert
        self.assertEqual(channel, "github")

    def test_returns_local_when_not_frozen_even_with_msix_return_code(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=ERROR_INSUFFICIENT_BUFFER)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", False, create=True),
            patch.object(win_platform, "BUILD_CHANNEL", None),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            channel = get_build_channel()

        # Assert
        self.assertEqual(channel, "local")

    def test_explicit_build_channel_override_is_respected_when_frozen(self) -> None:
        # Arrange & Act & Assert
        for expected in ("local", "github", "store"):
            with (
                patch.object(sys, "platform", "win32"),
                patch.object(sys, "frozen", True, create=True),
                patch.object(win_platform, "BUILD_CHANNEL", expected),
                patch.object(win_platform, "is_msix_package", return_value=False),
            ):
                self.assertEqual(get_build_channel(), expected)

    def test_invalid_build_channel_falls_back_to_runtime_detection(self) -> None:
        # Arrange
        fake_windll = _make_fake_windll(return_value=APPMODEL_ERROR_NO_PACKAGE)

        # Act
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(sys, "frozen", True, create=True),
            patch.object(win_platform, "BUILD_CHANNEL", "invalid-channel"),
            patch.object(ctypes, "windll", fake_windll, create=True),
        ):
            channel = get_build_channel()

        # Assert
        self.assertEqual(channel, "github")


class TestMicrosoftStoreUrl(unittest.TestCase):
    """Tests for Microsoft Store URI builder."""

    def test_defaults_to_downloads_and_updates_when_product_id_is_empty(self) -> None:
        # Arrange & Act
        with patch.object(win_platform, "MICROSOFT_STORE_PRODUCT_ID", ""):
            url = get_microsoft_store_url()

        # Assert
        self.assertEqual(url, MICROSOFT_STORE_UPDATES_URL)

    def test_builds_pdp_uri_when_product_id_is_configured(self) -> None:
        # Arrange & Act
        url = get_microsoft_store_url(product_id="9NBLGGH4NNS1")

        # Assert
        self.assertEqual(url, "ms-windows-store://pdp/?ProductId=9NBLGGH4NNS1")


if __name__ == "__main__":
    unittest.main()
