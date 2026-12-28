"""Cross-platform OS autostart integration for Unplug Guard (Windows Registry & Linux XDG)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from unplug_guard import __app_name__, get_base_dir, get_icon_path
from unplug_guard.platform.windows import is_msix_package

logger = logging.getLogger(__name__)

AUTOSTART_VALUE_NAME = "UnplugGuard"
WINDOWS_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
LINUX_DESKTOP_FILENAME = "unplug-guard.desktop"


def get_autostart_command() -> str:
    """Build the OS launch command for both frozen PyInstaller builds and .venv runs."""
    exe_path = Path(sys.executable).resolve()

    if getattr(sys, "frozen", False):
        return f'"{exe_path}"'

    if sys.platform == "win32":
        scripts_dir = exe_path.parent
        custom_exe = scripts_dir / "UnplugGuard.exe"
        pythonw_exe = scripts_dir / "pythonw.exe"
        if custom_exe.is_file():
            launch_exe = custom_exe
        elif pythonw_exe.is_file():
            launch_exe = pythonw_exe
        else:
            launch_exe = exe_path
        return f'"{launch_exe}" -m unplug_guard.main'

    return f'"{exe_path}" -m unplug_guard.main'


def _get_autostart_working_dir() -> Path:
    """Return the working directory for the Linux XDG .desktop entry."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return get_base_dir()


def get_linux_autostart_path() -> Path:
    """Return the XDG autostart .desktop file path for Linux."""
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    config_home = Path(xdg_config) if xdg_config else (Path.home() / ".config")
    return config_home / "autostart" / LINUX_DESKTOP_FILENAME


def _build_linux_desktop_entry(command: str) -> str:
    work_dir = _get_autostart_working_dir()
    icon_path = get_icon_path("png")
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={__app_name__}",
        "Comment=Battery charge monitor and notification utility",
        f"Exec={command}",
        f"Path={work_dir}",
        f"Icon={icon_path}",
        "Terminal=false",
        "Categories=Utility;System;",
        "X-GNOME-Autostart-enabled=true",
    ]
    return "\n".join(lines) + "\n"


def _read_windows_autostart_value() -> str | None:
    import winreg  # type: ignore[import-not-found]

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            WINDOWS_RUN_KEY,
            0,
            winreg.KEY_READ,
        ) as key:
            val, _ = winreg.QueryValueEx(key, AUTOSTART_VALUE_NAME)
            if isinstance(val, str) and val.strip():
                return val.strip()
            return None
    except FileNotFoundError:
        return None
    except OSError as exc:
        logger.warning("Failed to read Windows autostart registry key: %s", exc)
        return None


def _is_linux_autostart_enabled(desktop_path: Path) -> bool:
    if not desktop_path.is_file():
        return False
    try:
        content = desktop_path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        logger.warning("Failed to read Linux autostart file %s: %s", desktop_path, exc)
        return False

    for raw_line in content.splitlines():
        line = raw_line.strip().lower()
        if line == "hidden=true" or line == "x-gnome-autostart-enabled=false":
            return False
    return True


def is_autostart_enabled() -> bool:
    """Return True if Unplug Guard is currently configured to start with the OS."""
    if sys.platform == "win32":
        if is_msix_package():
            logger.debug(
                "MSIX package autostart is managed via Windows Startup Apps "
                "(AppxManifest StartupTask 'UnplugGuardStartup'); skipping HKCU Run read."
            )
            return False
        return _read_windows_autostart_value() is not None

    if sys.platform.startswith("linux"):
        return _is_linux_autostart_enabled(get_linux_autostart_path())

    return False


def _cleanup_legacy_windows_autostart() -> None:
    """Silently remove legacy Windows Scheduled Task and Startup folder shortcuts."""
    # 1. Remove legacy Scheduled Task created by scripts/install_autostart.ps1
    try:
        system_root = os.environ.get("SystemRoot", r"C:\Windows")
        schtasks_path = Path(system_root) / "System32" / "schtasks.exe"
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            [str(schtasks_path), "/Delete", "/TN", AUTOSTART_VALUE_NAME, "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            creationflags=creation_flags,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.debug("Could not invoke schtasks during legacy autostart cleanup: %s", exc)

    # 2. Remove any manual .lnk shortcuts in the user Startup folder
    appdata = os.environ.get("APPDATA")
    startup_dir = (
        Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        if appdata
        else Path.home()
        / "AppData"
        / "Roaming"
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
    )
    if not startup_dir.is_dir():
        return

    try:
        for lnk_file in startup_dir.glob("*.lnk"):
            lower_name = lnk_file.name.lower()
            if "unplugguard" in lower_name or "unplug guard" in lower_name:
                try:
                    lnk_file.unlink(missing_ok=True)
                    logger.info("Removed legacy Startup shortcut: %s", lnk_file.name)
                except OSError as exc:
                    logger.warning(
                        "Failed to remove legacy Startup shortcut %s: %s", lnk_file, exc
                    )
    except OSError as exc:
        logger.debug("Could not scan Windows Startup folder %s: %s", startup_dir, exc)


def set_autostart(enabled: bool) -> bool:
    """Enable or disable OS autostart for the current user without requiring admin rights."""
    if sys.platform == "win32":
        if is_msix_package():
            logger.info(
                "Skipping HKCU Run and legacy autostart cleanup in MSIX build "
                "(managed by Windows Startup Apps 'UnplugGuardStartup')."
            )
            return False

        import winreg  # type: ignore[import-not-found]

        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER,
                WINDOWS_RUN_KEY,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                if enabled:
                    command = get_autostart_command()
                    winreg.SetValueEx(
                        key,
                        AUTOSTART_VALUE_NAME,
                        0,
                        winreg.REG_SZ,
                        command,
                    )
                else:
                    try:
                        winreg.DeleteValue(key, AUTOSTART_VALUE_NAME)
                    except FileNotFoundError:
                        pass
            if not enabled:
                _cleanup_legacy_windows_autostart()
            return True
        except OSError as exc:
            logger.warning("Failed to update Windows autostart registry entry: %s", exc)
            return False

    if sys.platform.startswith("linux"):
        desktop_path = get_linux_autostart_path()
        try:
            if enabled:
                desktop_path.parent.mkdir(parents=True, exist_ok=True)
                payload = _build_linux_desktop_entry(get_autostart_command())
                desktop_path.write_text(payload, encoding="utf-8", newline="\n")
            else:
                desktop_path.unlink(missing_ok=True)
            return True
        except OSError as exc:
            logger.warning("Failed to update Linux autostart file %s: %s", desktop_path, exc)
            return False

    logger.warning("Autostart is not supported on platform '%s'.", sys.platform)
    return False


def sync_autostart_path() -> None:
    """Silently refresh the stored autostart command if enabled and the app path moved."""
    if sys.platform == "win32" and is_msix_package():
        logger.debug("Skipping autostart path sync inside MSIX package.")
        return

    if not is_autostart_enabled():
        return

    expected_cmd = get_autostart_command()

    if sys.platform == "win32":
        current_cmd = _read_windows_autostart_value()
        if current_cmd != expected_cmd:
            logger.info("Synchronizing Windows autostart path to current executable.")
            set_autostart(True)
        return

    if sys.platform.startswith("linux"):
        desktop_path = get_linux_autostart_path()
        try:
            content = desktop_path.read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            logger.warning("Failed to inspect Linux autostart file %s: %s", desktop_path, exc)
            return

        expected_exec_line = f"Exec={expected_cmd}"
        if expected_exec_line not in content.splitlines():
            logger.info("Synchronizing Linux autostart entry to current executable.")
            set_autostart(True)
