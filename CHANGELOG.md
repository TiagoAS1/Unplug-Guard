# Changelog

All notable changes to **Unplug Guard** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-14

### Added
- **Layered architecture with symmetric views:** Clean separation across `core/` (pure domain logic with zero UI/tray dependencies), `platform/` (OS integrations), `ui/` (`MainWindow` shell, `theme.py`, and symmetric `DashboardView`, `HardwareView`, and `AboutView` components), and `main.py` as Composition Root (documented in [ARCHITECTURE.md](ARCHITECTURE.md)).
- **Background battery monitoring with hysteresis:** Lightweight daemon thread (`core/battery_monitor.py`) reading `psutil.sensors_battery()` with `0–100` clamping and non-finite guards, notifying once per charging cycle at the configured charge limit (default `80%`) and optional low-battery threshold (`20%`).
- **Native system tray & OS integrations:** Non-blocking `pystray` tray icon (`platform/tray.py`) using the official Unplug Guard icon (`assets/icons/app.png` / `app.ico`) with discreet state overlays, Windows HKCU `AppUserModelID` registration (`platform/windows.py`) pointing to metadata-free `64x64` `assets/icons/notification.png`, and `notify-send` fallback on Linux.
- **Initial hardware & firmware diagnostics (no admin required):**
  - Detects Linux kernel charge-limit interfaces (`/sys/class/power_supply/BAT*/charge_control_end_threshold` and `/sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode`).
  - Reads Windows BIOS registry metadata (`SystemManufacturer`, `SystemProductName`, `SystemFamily`) and CPU architecture, including dedicated detection for 1st-gen **Lenovo ARM64 / Yoga Slim 7x (14Q8X9)** Snapdragon models and official utility guides for Lenovo Vantage, MyASUS, Dell Power Manager / MyDell, Samsung Settings, and Acer Care Center.
- **Single-window CustomTkinter UI & Design System:** Styled via external tokens in [`src/unplug_guard/ui/theme_ds.json`](src/unplug_guard/ui/theme_ds.json) (Light/Dark/System modes) with dynamic `.ttf` font loading from `assets/fonts/` and unified dev + `PyInstaller` resource resolution.
- **Embedded About view & privacy-first update checker:** On-demand GitHub Releases version check (`core/updater.py`, stdlib-only) opening the release page in the user's browser, paired with GitHub Star, Contribute, and Buy Me a Coffee links inside `AboutView` (`ui/views/about_view.py`) and accessible directly from the tray menu.
- **Plug-and-play internationalization (i18n):** Automatic OS language detection and live in-app switching across **English (`en-US`)**, **Português (`pt-BR`)**, and **Español (`es-ES`)** with key-level fallback to `en-US`.
- **Single-instance lock & silent autostart scripts:** Loopback TCP socket guard (`platform/instance_lock.py`), Windows Task Scheduler installer (`scripts/install_autostart.ps1`), Linux `systemd --user` installer with `--uninstall` support (`scripts/install_autostart.sh`), and icon generator (`scripts/generate_icons.py`).
- **Multi-architecture CI/CD pipelines:** Automated validation in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and native `PyInstaller` release builds in [`.github/workflows/release.yml`](.github/workflows/release.yml) for `windows-x64`, `windows-arm64`, `linux-x64`, and `linux-arm64` with `SHA256SUMS.txt`.

[0.1.0]: https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.1.0
