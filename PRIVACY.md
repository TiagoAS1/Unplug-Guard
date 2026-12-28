# Privacy Policy - Unplug Guard

**Last updated:** December 17, 2026

**Unplug Guard** is a free, open-source desktop battery monitoring utility licensed under the **Apache License 2.0**, developed and maintained by **TiagoAS1**. This Privacy Policy explains how Unplug Guard handles information when you use the application on Windows or Linux.

---

## Data Collection

Unplug Guard **does not collect, store remotely, sell, rent, or share** any personal data, usage analytics, or telemetry.

Specifically, Unplug Guard contains:
- **No** telemetry or analytics services
- **No** advertising SDKs or tracking pixels
- **No** automated crash reporting
- **No** user accounts, sign-in, or cloud synchronization

---

## Local Processing and Storage

All core functionality runs **100% locally** on your device:

- **Battery status (in-memory only):** The app periodically reads your device's battery percentage, power-adapter state, and estimated remaining time via the operating system (`psutil`). This data is processed solely in memory to display live status and trigger local notifications; it is never logged to disk or transmitted.
- **On-demand Battery Health report (local & temporary only):** Only when you open the **Battery Health** view or click **Refresh**, Unplug Guard reads local design capacity, full-charge capacity, cycle count, manufacturer, and chemistry (`powercfg.exe /batteryreport /xml` into an automatically deleted temporary directory on Windows, or `/sys/class/power_supply/BAT*` on Linux). Battery serial numbers are never read or displayed, and no report data ever leaves your device.
- **Hardware diagnostics (read-only, in-memory only):** To detect whether your laptop supports a native firmware charge limit, Unplug Guard reads local OS/architecture details, non-sensitive BIOS manufacturer/model strings (`HKLM\HARDWARE\DESCRIPTION\System\BIOS` on Windows), or Linux kernel power-supply/DMI files (`/sys/class/dmi/id/`, `/sys/class/power_supply/`, `/sys/bus/platform/drivers/ideapad_acpi/`). This information is only shown to you inside the app and is never saved or transmitted.
- **User preferences (`config.json`):** Your settings are stored locally in a plain JSON file at:
  - **Windows:** `%APPDATA%\UnplugGuard\config.json`
  - **Linux:** `$XDG_CONFIG_HOME/unplug-guard/config.json` (or `~/.config/unplug-guard/config.json`)
  
  This file stores only application preferences: charge limit, low-battery alert toggle and threshold, check interval, pause state, onboarding completion flag, appearance mode (`System`/`Light`/`Dark`), and language preference.
- **Optional autostart ("Start with system"):** If you enable the autostart toggle, Unplug Guard writes a user-level startup entry to `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` on Windows or `~/.config/autostart/unplug-guard.desktop` on Linux. Disabling the toggle removes the startup entry (and any legacy Unplug Guard Task Scheduler entry or Startup folder shortcut on Windows).
- **Windows notification identity:** On Windows, Unplug Guard registers a user-level `AppUserModelID` under `HKCU\Software\Classes\AppUserModelId\UnplugGuard.App` (display name and local icon path) solely so native Windows notifications display the app's name and icon.
- **Single-instance lock:** The app binds a local loopback TCP socket (`127.0.0.1`, default port `47651`) strictly to prevent duplicate instances from running simultaneously. No external network connections are accepted or sent over this socket.
- **Logs:** Unplug Guard outputs standard runtime logs only to console output when run from a terminal and does not write persistent log files to disk.

---

## Network Requests and External Links

Unplug Guard makes **no automatic network requests** on startup or in the background.

- **Microsoft Store edition:** In the Microsoft Store (MSIX) version, the **About** screen does **not** query the GitHub API. Clicking the update button opens the Microsoft Store (`ms-windows-store://`) so updates are managed directly by the Store.
- **Manual "Check for Updates" (GitHub Releases / local builds):** Only when you explicitly click **Check for Updates** in the **About** screen does the app send a single HTTPS `GET` request to the public GitHub Releases API (`https://api.github.com/repos/TiagoAS1/unplug-guard/releases/latest`) with a standard `User-Agent: Unplug-Guard/<version>` header to check whether a newer release tag exists. The app never automatically downloads or executes installers; if an update is available, clicking **Download Update** opens the GitHub Releases page in your default web browser.
- **External links (About view):** The **About** screen includes optional buttons that open external websites in your default web browser only when you click them:
  - **Star on GitHub:** GitHub repository (`https://github.com/TiagoAS1/unplug-guard`)
  - **Contribute:** Contributing guide on GitHub (`https://github.com/TiagoAS1/unplug-guard/blob/main/CONTRIBUTING.md`)
  - **Buy Me a Coffee:** Optional developer support page (`https://buymeacoffee.com/tiagoas1`)

When you use **Check for Updates** or open any external link, your request is subject to the privacy policy of the respective third-party service (GitHub or Buy Me a Coffee).

---

## Children's Privacy

Because Unplug Guard does not collect any personal information from anyone, it does not knowingly collect personal data from children under the age of 13 (or the applicable age of digital consent in your jurisdiction).

---

## Changes to This Policy

If this Privacy Policy is updated in a future release, the revised version will be published in the public repository with an updated **Last updated** date at:

https://github.com/TiagoAS1/unplug-guard/blob/main/PRIVACY.md

---

## Contact

If you have questions or concerns about this Privacy Policy or how Unplug Guard handles local data, please open an issue on GitHub:

https://github.com/TiagoAS1/unplug-guard/issues
