# Unplug Guard Architecture

This document describes the layered software architecture of **Unplug Guard** and the engineering decisions behind its concurrency model, OS integrations, resource resolution, and release pipelines.

---

## 1. Layered Architecture Overview

Unplug Guard follows a clean **Layered Architecture with Symmetric Views**. Dependencies flow strictly inward toward `core/`, keeping business logic independent of UI frameworks and OS-specific bindings.

```text
src/unplug_guard/
├── __init__.py                 # Global metadata, version, URLs, and resolve_bundled_path()
├── main.py                     # Composition Root (wires core, platform, and ui layers)
├── core/                       # Pure domain & application logic (zero UI/tray imports)
│   ├── __init__.py
│   ├── battery_health.py       # On-demand Windows powercfg XML & Linux sysfs health reader
│   ├── battery_monitor.py      # Sanitized battery polling, daemon loop, and hysteresis
│   ├── config.py               # AppConfig schema, clamping constants, and JSON persistence
│   ├── hardware_check.py       # OEM & Linux sysfs native charge-limit diagnostics
│   ├── i18n.py                 # Plug-and-play localization engine and OS locale detection
│   └── updater.py              # Semantic version comparison and GitHub Releases client
├── platform/                   # OS-specific infrastructure abstractions
│   ├── __init__.py             # Lazy exports for tray symbols (headless X11 safety)
│   ├── autostart.py            # Native OS autostart (Windows HKCU Run / MSIX guard & Linux XDG)
│   ├── instance_lock.py        # Cross-platform loopback socket single-instance lock
│   ├── tray.py                 # pystray system tray controller, overlays, and notifications
│   └── windows.py              # MSIX detection, build channel, Store URI, and Win32 AUMID
├── ui/                         # Decoupled CustomTkinter presentation layer
│   ├── __init__.py
│   ├── theme.py                # Design System tokens, theme_ds.json loader, fonts, and icons
│   ├── theme_ds.json           # External Design System visual tokens
│   ├── main_window.py          # Thin CTk window shell (chrome, hide-to-tray, view routing)
│   └── views/                  # Symmetric CTkFrame screen components
│       ├── __init__.py
│       ├── dashboard_view.py       # Primary status card, charge limit controls, and settings
│       ├── battery_health_view.py  # On-demand capacity/wear screen and HTML report export
│       ├── hardware_view.py        # Initial onboarding & hardware/OEM diagnostics screen
│       └── about_view.py           # Version info, channel-aware updates, and community links
└── locales/                    # Dynamically discovered BCP-47 JSON translation files
    ├── en-US.json
    ├── pt-BR.json
    └── es-ES.json

tests/                          # Deterministic stdlib unittest suite (zero network/GUI required)
```

### Layer Responsibilities & Boundaries

| Layer | Modules | Strict Rule |
| :--- | :--- | :--- |
| **Composition Root** | [`main.py`](src/unplug_guard/main.py) | Instantiates and connects `core`, `platform`, and `ui` via callbacks. Contains no widgets or business rules. |
| **Domain / Core** | [`core/`](src/unplug_guard/core/__init__.py) | **Zero imports** of `tkinter`, `customtkinter`, `pystray`, `unplug_guard.ui`, or `unplug_guard.platform`. |
| **Platform** | [`platform/`](src/unplug_guard/platform/__init__.py) | Isolates OS-specific mechanisms (MSIX detection and build channel, Win32 registry AUMID, autostart with MSIX guard, loopback socket lock, `pystray` icon and `notify-send` fallback). `TrayController` and `load_or_create_icon` are lazily imported via `__getattr__` so headless Linux imports never touch X11. |
| **Presentation** | [`ui/`](src/unplug_guard/ui/__init__.py) | `MainWindow` acts as a thin shell managing window chrome, hide-to-tray (`withdraw()`), `<Escape>` navigation, and routing between the symmetric `CTkFrame` views (`DashboardView`, `BatteryHealthView`, `HardwareView`, `AboutView`). |

---

## 2. Key Engineering Decisions

### Concurrency & Thread-Safety
- **Single-threaded GUI rule:** `Tkinter` / `CustomTkinter` is not thread-safe. All widget creation, updates, and destruction run strictly on the **main thread**.
- **Background workers:**
  - `BatteryMonitor` runs in a lightweight daemon thread (`UnplugGuard-BatteryMonitor`) that wakes on configuration changes via `threading.Event` and emits snapshots through callbacks.
  - `BatteryHealthView` runs on-demand `powercfg.exe /batteryreport` queries and optional HTML exports in short-lived daemon threads (`UnplugGuard-BatteryHealth`, `UnplugGuard-BatteryExport`).
  - `AboutView` runs on-demand GitHub Releases checks in a short-lived daemon thread (`UnplugGuard-UpdateCheck`).
  - `TrayController` runs `pystray.Icon.run_detached()` on its own thread.
- **Main-thread dispatch:** Every cross-thread UI update (live battery percentage, pause sync, opening Dashboard/Hardware/About views, update-check results, or clean shutdown) is marshaled onto the Tk event loop via `after(0, ...)`.
- **Clean shutdown:** Closing the window with `X` calls `withdraw()` to keep the app running in the tray. Selecting **Quit** stops the battery monitor, stops the `pystray` icon, destroys the Tk mainloop, and releases the `SingleInstanceLock` TCP socket in a `finally` block.

### Design System & Unified Resource Resolution
- **External tokens:** Visual tokens (`["#Light", "#Dark"]` color pairs, borders, corner radii) live in [`src/unplug_guard/ui/theme_ds.json`](src/unplug_guard/ui/theme_ds.json) and are loaded through [`src/unplug_guard/ui/theme.py`](src/unplug_guard/ui/theme.py). Any `.ttf` fonts placed in `assets/fonts/` are registered dynamically at startup.
- **Dev + Frozen (`PyInstaller`) dual resolution:** A single helper `resolve_bundled_path()` in `src/unplug_guard/__init__.py` backs every resource resolver (`get_icon_path`, `get_notification_icon_path`, `get_assets_dir`, `get_fonts_dir`, `get_theme_path`, `get_locales_dir`) without relying on the current working directory (`cwd`):
  1. **Development / `.venv`:** Resolves paths relative to `Path(__file__).resolve()`.
  2. **Frozen binary (`PyInstaller`):** Checks `getattr(sys, "frozen", False)` and resolves bundled assets inside `Path(sys._MEIPASS)`.
- **User configuration persistence:** [`src/unplug_guard/core/config.py`](src/unplug_guard/core/config.py) stores `config.json` atomically (via `.json.tmp` replace) in the OS-standard user directory (`%APPDATA%\UnplugGuard\config.json` on Windows, `$XDG_CONFIG_HOME/unplug-guard/config.json` on Linux), completely decoupled from the installation folder or `_MEIPASS`.

### Native Windows & Linux Integration
- **Windows notifications & WIC color fidelity:** [`src/unplug_guard/platform/windows.py`](src/unplug_guard/platform/windows.py) sets the process `AppUserModelID` (`UnplugGuard.App`) and registers `DisplayName = "Unplug Guard"` and `IconUri` under `HKCU\Software\Classes\AppUserModelId\UnplugGuard.App` (no admin elevation required). `IconUri` points to `assets/icons/notification.png`, a dedicated `64x64` RGBA PNG stripped of embedded `iCCP`/`gAMA`/`cHRM` color-profile chunks by [`scripts/generate_icons.py`](scripts/generate_icons.py) to prevent Windows Imaging Component (WIC) color inversion in toast notifications.
- **Linux window icon & notifications:** On Linux, `MainWindow` loads `assets/icons/app.png` resized to `64x64` via `iconphoto`, and `TrayController` falls back to `notify-send -a "Unplug Guard" -i <icon>` when `pystray` native notifications are unavailable.
- **Native OS autostart (no admin required):** [`src/unplug_guard/platform/autostart.py`](src/unplug_guard/platform/autostart.py) provides an in-app **Start with system** toggle backed by `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` on standalone Windows builds and XDG `~/.config/autostart/unplug-guard.desktop` on Linux, automatically synchronizing the stored command on startup (`sync_autostart_path()`) if the app folder is moved. When running as a Microsoft Store MSIX package (`is_msix_package() == True`), it skips `HKCU\...\Run` writes and legacy `schtasks.exe`/Startup folder cleanup to avoid interfering with portable `.zip` installations.
- **Zero-privilege hardware diagnostics:** [`src/unplug_guard/core/hardware_check.py`](src/unplug_guard/core/hardware_check.py) inspects Linux kernel sysfs interfaces (`/sys/class/power_supply/BAT*/charge_control_end_threshold`, `/sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode`) and Windows BIOS registry metadata (`HKLM\HARDWARE\DESCRIPTION\System\BIOS`), including dedicated detection for 1st-gen **Lenovo ARM64 (Snapdragon / 14Q8X9)** laptops that lack Conservation Mode in Lenovo Vantage.

### Privacy, Build Channels & Zero-Telemetry Update Checks
- **No background network calls:** Unplug Guard never phones home on startup, never collects telemetry, and never auto-downloads or self-replaces binaries.
- **Distribution channels (`get_build_channel()`):** Detects `store` (frozen Windows MSIX package via `GetCurrentPackageFullName`), `github` (standalone PyInstaller release), or `local` (source/dev run), with an optional `BUILD_CHANNEL` override.
- **Microsoft Store channel (`store`):** Never queries the GitHub API. `AboutView` informs that updates are managed by the Microsoft Store and opens `ms-windows-store://pdp/?ProductId=9NF79Z4NVZV4`.
- **GitHub Releases / local check:** Only when the user explicitly clicks **Check for Updates** in `AboutView` does [`src/unplug_guard/core/updater.py`](src/unplug_guard/core/updater.py) send a single `GET` request (stdlib `urllib.request`, 6-second timeout) to `https://api.github.com/repos/TiagoAS1/unplug-guard/releases/latest`. If a newer semantic version is found, the UI displays a **Download Update** button that opens the HTTPS release page in the user's default browser via `webbrowser.open`.

### Multi-Architecture CI/CD Pipelines
- **Continuous Integration ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):** Runs on every push and PR to `main`, validating LF line endings, `+x` executable permissions on `scripts/install_autostart.sh`, AST syntax and imports under `Xvfb` on Linux (Python 3.10 and 3.12), the `unittest` suite (`tests/`), 100% i18n key/placeholder parity, `theme_ds.json` schema compliance, official icon integrity, `python -m build` packaging, and a full Windows `PyInstaller` smoke build with unit tests.
- **Automated Multi-Arch Releases ([`.github/workflows/release.yml`](.github/workflows/release.yml)):** Triggered by `v*` tags, compiles standalone `PyInstaller` bundles natively on a 4-target matrix (`windows-x64`, `windows-arm64`, `linux-x64`, `linux-arm64`), generates `SHA256SUMS.txt`, and publishes all archives to GitHub Releases.
