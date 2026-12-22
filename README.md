# Unplug Guard

[![Microsoft Store](https://img.shields.io/badge/Microsoft_Store-Download-0078D4?logo=microsoft&logoColor=white)](https://apps.microsoft.com/store/detail/9NF79Z4NVZV4?cid=DevShareMWAPCS)
[![GitHub Release](https://img.shields.io/github/v/release/TiagoAS1/unplug-guard?label=GitHub%20Releases)](https://github.com/TiagoAS1/unplug-guard/releases)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-5DC9A5.svg)](LICENSE)

Lightweight battery monitor for **Windows** and **Linux** that runs quietly in the **System Tray**, tracks charge level and power state, and sends a native OS notification when your battery reaches a configured threshold (default: **80%**) to help preserve battery cycles and long-term lifespan.

<p align="center">
  <img src="assets/screenshots/main.png" alt="Unplug Guard main dashboard interface" width="460" />
</p>

---

## Features

- **Silent background monitoring with hysteresis:** Low memory and CPU footprint with hysteresis logic so you are notified once per charging cycle (with optional low-battery alerts).
- **Initial hardware diagnostics:** Detects native Linux kernel physical charge-limit interfaces (`/sys/class/power_supply/`) and guides Windows users to official OEM utilities (Lenovo Vantage, MyASUS, Dell Power Manager / MyDell, Samsung Settings, Acer Care Center), including dedicated detection for 1st-gen **Lenovo ARM64 (Snapdragon)** laptops.
- **On-demand Battery Health diagnostics:** Inspect design capacity, full-charge capacity, estimated wear, cycle count, manufacturer, and chemistry locally on Windows (`powercfg.exe /batteryreport /xml`, with optional HTML report export) and Linux (`/sys/class/power_supply/BAT*`). Battery serial numbers are never read or exposed.
- **Single-window modular UI:** Native `CustomTkinter` interface styled via external JSON Design Tokens (`theme_ds.json`), with Light, Dark, and System appearance modes and seamless internal navigation between **Dashboard** (`DashboardView`), **Battery Health** (`BatteryHealthView`), **Hardware Diagnostics** (`HardwareView`), and **About** (`AboutView`).
- **Privacy-first update channels:** Zero background network traffic on startup. The Microsoft Store edition delegates updates automatically to the Microsoft Store; standalone GitHub Releases builds let you check for newer versions on demand inside the **About** view.
- **Plug-and-play internationalization (i18n):** Native support for **English (`en-US`)**, **Português (`pt-BR`)**, and **Español (`es-ES`)**, with automatic OS language detection and live in-app switching.

---

## Download & Installation

### Option 1: Microsoft Store (Recommended for Windows)

Install **Unplug Guard** directly from the **[Microsoft Store](https://apps.microsoft.com/store/detail/9NF79Z4NVZV4?cid=DevShareMWAPCS)** (supports Windows x64 and ARM64).

In the Microsoft Store edition, updates are managed automatically by the Microsoft Store, so you do not need to download archives manually.

---

### Option 2: Pre-built Releases (GitHub Releases)

Download the latest standalone archive for your OS and architecture directly from **[GitHub Releases](https://github.com/TiagoAS1/unplug-guard/releases)**:

- **Windows (Portable):** `UnplugGuard-vX.Y.Z-windows-x64.zip` or `UnplugGuard-vX.Y.Z-windows-arm64.zip`
- **Linux:** `UnplugGuard-vX.Y.Z-linux-x64.tar.gz` or `UnplugGuard-vX.Y.Z-linux-arm64.tar.gz`

Extract the archive and run `UnplugGuard.exe` (Windows) or `./UnplugGuard` (Linux). Verify archive integrity anytime against the attached `SHA256SUMS.txt`.

---

### Option 3: Install from Source (`.venv`)

#### 1. Prerequisites

- **Python 3.10** or higher
- **Linux system packages for GUI and native notifications:**
  - **Ubuntu / Debian:**
    ```bash
    sudo apt install python3-venv python3-tk libnotify-bin
    ```
  - **Arch Linux:**
    ```bash
    sudo pacman -S tk libnotify
    ```
  - **Fedora:**
    ```bash
    sudo dnf install python3-tkinter libnotify
    ```

#### 2. Clone the repository and create the virtual environment

**Windows (PowerShell):**
```powershell
git clone https://github.com/TiagoAS1/unplug-guard.git
cd unplug-guard

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install -e .
```

**Linux (Bash / Zsh):**
```bash
git clone https://github.com/TiagoAS1/unplug-guard.git
cd unplug-guard

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
pip install -e .
```

#### 3. (Optional - Windows) Display as `Unplug Guard` in Task Manager

By default, source-run Python apps appear grouped under `pythonw.exe` in Windows Task Manager. To display the process as **Unplug Guard** with the official icon:

```powershell
Invoke-WebRequest -Uri "https://github.com/electron/rcedit/releases/latest/download/rcedit-x64.exe" -OutFile "$env:TEMP\rcedit-x64.exe"
Copy-Item ".\.venv\Scripts\pythonw.exe" ".\.venv\Scripts\UnplugGuard.exe" -Force
& "$env:TEMP\rcedit-x64.exe" ".\.venv\Scripts\UnplugGuard.exe" --set-version-string "FileDescription" "Unplug Guard" --set-version-string "ProductName" "Unplug Guard" --set-icon "assets/icons/app.ico"
```

---

## Manual Execution

With the virtual environment active, launch the application:

```bash
python -m unplug_guard.main
```

On first launch, Unplug Guard displays the **Hardware Diagnostics** view and remains accessible via the shield icon in the system tray.

---

## Autostart

### Built-in Toggle (Recommended)

The easiest way to start **Unplug Guard** automatically at login is to enable the **"Start with system"** switch directly inside the app's main dashboard. It works with zero administrator privileges for both pre-built binaries (`PyInstaller`) and `.venv` source installations:

- **Windows:** Writes a user-level entry under `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` and automatically keeps the path synchronized if you move the extracted folder.
- **Linux:** Creates an XDG autostart entry at `~/.config/autostart/unplug-guard.desktop`.

### Advanced CLI Scripts (Task Scheduler / systemd)

If you prefer managing autostart through Windows Task Scheduler or a Linux `systemd` user service, automated scripts are also included:

### Windows ([`scripts/install_autostart.ps1`](scripts/install_autostart.ps1))

Creates a **Windows Task Scheduler** entry triggered at user logon (with a 5-second delay so the system tray finishes initializing), configured to run normally on battery without requiring administrator privileges. It automatically prefers `.venv\Scripts\UnplugGuard.exe` (if created) and falls back to `.venv\Scripts\pythonw.exe`.

1. **Register autostart (run from the project root):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\install_autostart.ps1
   ```

2. **Start immediately without rebooting:**
   ```powershell
   Start-ScheduledTask -TaskName "UnplugGuard"
   ```

3. **Remove from autostart:**
   ```powershell
   Unregister-ScheduledTask -TaskName "UnplugGuard" -Confirm:$false
   ```

### Linux ([`scripts/install_autostart.sh`](scripts/install_autostart.sh))

Creates and enables a **systemd** user service (`~/.config/systemd/user/unplug-guard.service`) bound to `graphical-session.target`, with a 3-second startup delay and automatic restart on failure.

1. **Make executable and install the service:**
   ```bash
   chmod +x scripts/install_autostart.sh
   ./scripts/install_autostart.sh
   ```

2. **Check service status or logs:**
   ```bash
   systemctl --user status unplug-guard.service
   ```

3. **Disable and remove the service:**
   ```bash
   ./scripts/install_autostart.sh --uninstall
   ```

> **Note for GNOME users (Ubuntu / Fedora):** Modern GNOME desktops hide legacy tray icons by default. If the service is `active (running)` but the icon does not appear in the top bar, install and enable the **AppIndicator and KStatusNotifierItem Support** extension (`gnome-shell-extension-appindicator`).

---

## Architecture Overview & Customization

Unplug Guard uses a clean layered structure separating pure domain logic (`src/unplug_guard/core/`), OS integrations (`src/unplug_guard/platform/`), and symmetric `CustomTkinter` views (`src/unplug_guard/ui/views/`), wired together in `src/unplug_guard/main.py`.

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for the full architecture diagram, thread-safety model, PyInstaller resource resolution, and engineering decisions.

- **Regenerate icons (`.png`, `64x64` `notification.png`, and multi-resolution `.ico`):**
  If you replace the source artwork in `assets/icons/app.png`, run:
  ```bash
  python scripts/generate_icons.py
  ```
- **Visual tokens & custom fonts:** Colors (`["#Light", "#Dark"]` pairs), corner radii, and borders are defined in [`src/unplug_guard/ui/theme_ds.json`](src/unplug_guard/ui/theme_ds.json). Any `.ttf` fonts placed in `assets/fonts/` are loaded automatically at startup.

---

## Supported Languages

- **English (`en-US`)**
- **Português (`pt-BR`)**
- **Español (`es-ES`)**

New languages can be added without modifying any Python code. See **[CONTRIBUTING.md](CONTRIBUTING.md)** for translation instructions.

---

## Community, Support & License

- **Contribute code or translations:** Read **[CONTRIBUTING.md](CONTRIBUTING.md)**.
- **Report laptop hardware support:** Open a **[Hardware Support Report](.github/ISSUE_TEMPLATE/hardware-support.md)**.
- **Support the project:** You can star the repository on GitHub or support ongoing development via **Buy Me a Coffee** (accessible directly inside the app's **About** screen).
- **Privacy Policy:** Unplug Guard collects zero telemetry or personal data. See **[PRIVACY.md](PRIVACY.md)** for full details.

Distributed under the **Apache License 2.0**. See **[LICENSE](LICENSE)** for full details. When using, redistributing, or creating derivative works from **Unplug Guard**, please retain the original author attribution and copyright notice as required by the Apache License 2.0.
