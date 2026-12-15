"""Lightweight GitHub Releases update checker using only the Python standard library."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Literal

from unplug_guard import (
    GITHUB_OWNER,
    GITHUB_RELEASES_URL,
    GITHUB_REPO,
    __version__,
)

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 6.0
GITHUB_API_LATEST_RELEASE_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)


@dataclass(frozen=True)
class UpdateCheckResult:
    """Result of a GitHub Releases version check."""

    status: Literal["up_to_date", "update_available", "error"]
    current_version: str
    latest_version: str | None
    release_url: str


def parse_version(version_str: str) -> tuple[int, ...]:
    """Parse a semantic version string (with optional 'v' prefix) into an integer tuple."""
    if not isinstance(version_str, str):
        return ()

    cleaned = version_str.strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:].strip()
    if not cleaned:
        return ()

    # Strip pre-release/build metadata (e.g., 1.2.3-beta.1+build -> 1.2.3)
    core = re.split(r"[-+]", cleaned, maxsplit=1)[0].strip()
    if not core:
        return ()

    parts: list[int] = []
    for segment in core.split("."):
        if not segment.isdigit():
            return ()
        parts.append(int(segment))
    return tuple(parts)


def is_newer_version(latest: str, current: str) -> bool:
    """Return True if ``latest`` represents a strictly newer version than ``current``."""
    latest_tuple = parse_version(latest)
    current_tuple = parse_version(current)
    if not latest_tuple or not current_tuple:
        return False

    max_len = max(len(latest_tuple), len(current_tuple))
    padded_latest = latest_tuple + (0,) * (max_len - len(latest_tuple))
    padded_current = current_tuple + (0,) * (max_len - len(current_tuple))
    return padded_latest > padded_current


def _normalize_display_version(version_str: str) -> str:
    cleaned = version_str.strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:].strip()
    return cleaned


def check_for_updates(
    current_version: str = __version__,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> UpdateCheckResult:
    """Query GitHub Releases API for the latest version without raising exceptions."""
    normalized_current = _normalize_display_version(current_version) or __version__
    request = urllib.request.Request(
        GITHUB_API_LATEST_RELEASE_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"Unplug-Guard/{normalized_current}",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw_body = response.read().decode("utf-8", errors="replace")
        payload = json.loads(raw_body)
    except urllib.error.HTTPError as exc:
        logger.debug("Update check HTTP error %s: %s", exc.code, exc.reason)
        return UpdateCheckResult(
            status="error",
            current_version=normalized_current,
            latest_version=None,
            release_url=GITHUB_RELEASES_URL,
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.debug("Update check network error: %s", exc)
        return UpdateCheckResult(
            status="error",
            current_version=normalized_current,
            latest_version=None,
            release_url=GITHUB_RELEASES_URL,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        logger.debug("Update check JSON parse error: %s", exc)
        return UpdateCheckResult(
            status="error",
            current_version=normalized_current,
            latest_version=None,
            release_url=GITHUB_RELEASES_URL,
        )

    if not isinstance(payload, dict):
        return UpdateCheckResult(
            status="error",
            current_version=normalized_current,
            latest_version=None,
            release_url=GITHUB_RELEASES_URL,
        )

    raw_tag = payload.get("tag_name")
    if not isinstance(raw_tag, str) or not parse_version(raw_tag):
        return UpdateCheckResult(
            status="error",
            current_version=normalized_current,
            latest_version=None,
            release_url=GITHUB_RELEASES_URL,
        )

    raw_html_url = payload.get("html_url")
    release_url = (
        raw_html_url.strip()
        if isinstance(raw_html_url, str) and raw_html_url.strip().startswith(("https://", "http://"))
        else GITHUB_RELEASES_URL
    )
    normalized_latest = _normalize_display_version(raw_tag)

    if is_newer_version(raw_tag, normalized_current):
        return UpdateCheckResult(
            status="update_available",
            current_version=normalized_current,
            latest_version=normalized_latest,
            release_url=release_url,
        )

    return UpdateCheckResult(
        status="up_to_date",
        current_version=normalized_current,
        latest_version=normalized_latest,
        release_url=release_url,
    )
