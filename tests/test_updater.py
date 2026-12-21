"""Unit tests for unplug_guard.core.updater (version comparison and GitHub API)."""

from __future__ import annotations

import io
import json
import unittest
import urllib.error
from typing import Any
from unittest.mock import MagicMock, patch

from unplug_guard import GITHUB_RELEASES_URL
from unplug_guard.core.updater import (
    check_for_updates,
    is_newer_version,
    parse_version,
)


def _mock_urlopen_response(body: str) -> MagicMock:
    """Create a context-manager mock mimicking urllib.request.urlopen."""
    response = MagicMock()
    response.read.return_value = body.encode("utf-8")
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


class TestVersionParsingAndComparison(unittest.TestCase):
    """Tests for semantic version parsing and comparison helpers."""

    def test_parse_version_handles_v_prefix_and_metadata(self) -> None:
        # Arrange & Act & Assert
        self.assertEqual(parse_version("0.1.0"), (0, 1, 0))
        self.assertEqual(parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(parse_version("V2.0.1-beta.1+build.4"), (2, 0, 1))

    def test_parse_version_rejects_invalid_formats(self) -> None:
        # Arrange
        invalid_inputs: list[Any] = ["", "   ", "v", "abc", "1.2.x", None, 123]

        # Act & Assert
        for raw in invalid_inputs:
            self.assertEqual(parse_version(raw), ())

    def test_is_newer_version_compares_newer_equal_older_and_invalid(self) -> None:
        # Arrange & Act & Assert
        self.assertTrue(is_newer_version("0.2.0", "0.1.0"))
        self.assertTrue(is_newer_version("v1.0.0", "0.9.9"))
        self.assertTrue(is_newer_version("1.2.1", "1.2"))

        self.assertFalse(is_newer_version("0.1.0", "0.1.0"))
        self.assertFalse(is_newer_version("v0.1.0", "0.1.0"))
        self.assertFalse(is_newer_version("1.2.0", "1.2"))

        self.assertFalse(is_newer_version("0.0.9", "0.1.0"))
        self.assertFalse(is_newer_version("invalid", "0.1.0"))
        self.assertFalse(is_newer_version("0.2.0", "invalid"))


class TestCheckForUpdates(unittest.TestCase):
    """Tests for GitHub Releases API parsing, HTTPS enforcement, and error handling."""

    def test_valid_api_response_detects_newer_release(self) -> None:
        # Arrange
        payload = {
            "tag_name": "v0.2.0",
            "html_url": "https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.2.0",
        }
        mock_resp = _mock_urlopen_response(json.dumps(payload))

        # Act
        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = check_for_updates(current_version="0.1.0")

        # Assert
        self.assertEqual(result.status, "update_available")
        self.assertEqual(result.current_version, "0.1.0")
        self.assertEqual(result.latest_version, "0.2.0")
        self.assertEqual(
            result.release_url,
            "https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.2.0",
        )

    def test_valid_api_response_reports_up_to_date(self) -> None:
        # Arrange
        payload = {
            "tag_name": "v0.1.0",
            "html_url": "https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.1.0",
        }
        mock_resp = _mock_urlopen_response(json.dumps(payload))

        # Act
        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = check_for_updates(current_version="0.1.0")

        # Assert
        self.assertEqual(result.status, "up_to_date")
        self.assertEqual(result.latest_version, "0.1.0")

    def test_html_url_accepts_https_and_rejects_non_https_schemes(self) -> None:
        # Arrange
        rejected_urls = [
            "http://github.com/TiagoAS1/unplug-guard/releases/tag/v0.2.0",
            "javascript:alert(1)",
            "file:///C:/Windows/System32/cmd.exe",
            "ftp://example.com/release",
            "",
            None,
        ]

        # Act & Assert: non-HTTPS falls back to GITHUB_RELEASES_URL
        for bad_url in rejected_urls:
            payload = {"tag_name": "v0.2.0", "html_url": bad_url}
            mock_resp = _mock_urlopen_response(json.dumps(payload))
            with patch("urllib.request.urlopen", return_value=mock_resp):
                result = check_for_updates(current_version="0.1.0")
            self.assertEqual(result.status, "update_available")
            self.assertEqual(result.release_url, GITHUB_RELEASES_URL)

        # Act & Assert: HTTPS is accepted
        valid_https = "https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.2.0"
        mock_resp = _mock_urlopen_response(
            json.dumps({"tag_name": "v0.2.0", "html_url": valid_https})
        )
        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = check_for_updates(current_version="0.1.0")
        self.assertEqual(result.release_url, valid_https)

    def test_network_timeout_and_url_error_return_error_result(self) -> None:
        # Arrange
        errors: list[Exception] = [
            TimeoutError("timed out"),
            urllib.error.URLError("connection refused"),
        ]

        # Act & Assert
        for err in errors:
            with patch("urllib.request.urlopen", side_effect=err):
                result = check_for_updates(current_version="0.1.0")
            self.assertEqual(result.status, "error")
            self.assertIsNone(result.latest_version)
            self.assertEqual(result.release_url, GITHUB_RELEASES_URL)

    def test_http_403_404_500_return_error_result(self) -> None:
        # Arrange & Act & Assert
        for status_code in (403, 404, 500):
            http_err = urllib.error.HTTPError(
                url="https://api.github.com/repos/TiagoAS1/unplug-guard/releases/latest",
                code=status_code,
                msg="Error",
                hdrs=None,  # type: ignore[arg-type]
                fp=io.BytesIO(b""),
            )
            with patch("urllib.request.urlopen", side_effect=http_err):
                result = check_for_updates(current_version="0.1.0")
            self.assertEqual(result.status, "error")
            self.assertIsNone(result.latest_version)
            self.assertEqual(result.release_url, GITHUB_RELEASES_URL)

    def test_malformed_or_incomplete_json_returns_error_result(self) -> None:
        # Arrange
        bad_bodies = [
            "{not valid json",
            json.dumps(["not", "a", "dict"]),
            json.dumps({}),
            json.dumps({"tag_name": "not-a-version"}),
        ]

        # Act & Assert
        for body in bad_bodies:
            mock_resp = _mock_urlopen_response(body)
            with patch("urllib.request.urlopen", return_value=mock_resp):
                result = check_for_updates(current_version="0.1.0")
            self.assertEqual(result.status, "error")
            self.assertIsNone(result.latest_version)
            self.assertEqual(result.release_url, GITHUB_RELEASES_URL)


if __name__ == "__main__":
    unittest.main()
