# Changelog

All notable changes to **Unplug Guard** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.1] - 2026-12-28

### Fixed
- **MSIX autostart isolation (`AUD-01`):** Added `is_msix_package()` guards in `platform/autostart.py` (`is_autostart_enabled()`, `set_autostart()`, and `sync_autostart_path()`) so Microsoft Store MSIX builds skip `HKCU\...\Run` writes and legacy `schtasks.exe`/Startup folder cleanup, preventing conflicts with portable `.zip` installations.
- **Timer cleanup exception handling (`AUD-06`):** Narrowed `except Exception: pass` to `except (tk.TclError, RuntimeError) as exc:` with `logger.debug(...)` inside `cancel_pending_timers()` in `BatteryHealthView` and `DashboardView`.
- **Privacy & link consistency (`AUD-04`, `AUD-07`):** Documented in `PRIVACY.md` that the Microsoft Store edition opens `ms-windows-store://` without querying the GitHub API, and standardized repository URLs to `TiagoAS1/unplug-guard`.

### Changed
- **Documentation & Git hygiene (`AUD-02`, `AUD-05`):** Updated `ARCHITECTURE.md` and `CONTRIBUTING.md` to reflect `v0.2.0+` (`battery_health.py`, `battery_health_view.py`, `tests/`, `resolve_bundled_path()`, lazy `platform/__init__.py` exports, build channels, and the `unittest` command), and ignored MSIX packaging artifacts (`dist-msix/`, `*.msix`, `*.msixbundle`, `*.appx`) in `.gitignore`.

### Added
- **Expanded unit test coverage (`AUD-03`):** Added 19 deterministic stdlib unit tests across `tests/test_tray.py` (lazy import and `notify-send` `timeout=5`), `tests/test_autostart.py` (MSIX guards, `schtasks.exe`, Linux XDG `.desktop`), and `tests/test_hardware_check.py`.

## [0.2.0] - 2026-12-21

### Added
- **On-demand Battery Health report & view:** Added `core/battery_health.py` and `ui/views/battery_health_view.py` (accessible from the Dashboard and system tray) to inspect battery health percentage, estimated wear, full-charge vs. design capacity, cycle count, manufacturer, and chemistry on Windows (`powercfg.exe /batteryreport /xml` inside an automatically cleaned temporary directory, with optional full HTML export) and Linux (`/sys/class/power_supply/BAT*`). Battery `SerialNumber` fields are explicitly ignored for privacy (documented in [PRIVACY.md](PRIVACY.md)).
- **Update channel detection (Microsoft Store, GitHub Releases, and local/dev):** Added `is_msix_package()`, `get_build_channel()`, and `get_microsoft_store_url()` in `platform/windows.py` (`ProductId=9NF79Z4NVZV4`). In Microsoft Store MSIX builds, `AboutView` informs that updates are managed by the Microsoft Store and opens the Store directly instead of querying the GitHub API.
- **Deterministic unit test suite & CI integration:** Added 60 stdlib-only unit tests across `tests/test_battery_health.py`, `tests/test_battery_monitor.py`, `tests/test_config.py`, `tests/test_i18n.py`, `tests/test_updater.py`, and `tests/test_windows_platform.py`, and integrated `python -m unittest discover -s tests -v` into `.github/workflows/ci.yml` for Linux and Windows.

### Fixed
- **UI thread safety:** Removed `winfo_exists()` calls from background worker threads in `AboutView` and `BatteryHealthView`, marshaling UI updates strictly via `after(0, ...)` with `(tk.TclError, RuntimeError)` handling.
- **Subprocess hardening:** Resolved `schtasks.exe` via `%SystemRoot%\System32` with `timeout=10` in `platform/autostart.py`, and added `timeout=5` with `TimeoutExpired` handling for Linux `notify-send` in `platform/tray.py`.
- **Core guards, security & i18n polish:** Replaced runtime `assert` with an explicit guard clause in `core/battery_monitor.py`, restricted update `html_url` validation to `https://` in `core/updater.py`, localized the Windows HTML export filetype and hardware fallback string, and removed literal Markdown backticks from UI strings across `en-US`, `pt-BR`, and `es-ES`.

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

[0.2.1]: https://github.com/TiagoAS1/unplug-guard/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/TiagoAS1/unplug-guard/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/TiagoAS1/unplug-guard/releases/tag/v0.1.0
