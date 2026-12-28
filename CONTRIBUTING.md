# Contributing to Unplug Guard

Thank you for your interest in contributing to **Unplug Guard**! Contributions of all kinds are welcome, from laptop hardware compatibility reports to UI refinements, translations, and bug fixes.

---

## 1. Report Hardware Support

If your laptop supports (or lacks) a physical battery charge limit via firmware or an official OEM utility and our automatic diagnostics can be improved, please open an issue using the **[Hardware Support Report](.github/ISSUE_TEMPLATE/hardware-support.md)** template.

---

## 2. Local Development Setup

```bash
git clone https://github.com/TiagoAS1/unplug-guard.git
cd unplug-guard

python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
pip install -e .
```

Run locally from any directory:

```bash
python -m unplug_guard.main
```

---

## 3. Architecture & Layer Boundaries

Before adding features or fixing bugs, review **[ARCHITECTURE.md](ARCHITECTURE.md)** and place new code in the appropriate layer:

- **`src/unplug_guard/core/`** (Domain & Application Logic):
  - Battery health reader (`battery_health.py`), battery monitoring (`battery_monitor.py`), configuration persistence (`config.py`), hardware diagnostics (`hardware_check.py`), i18n (`i18n.py`), and update checks (`updater.py`).
  - **Strict rule:** Modules in `core/` must **never** import `tkinter`, `customtkinter`, `pystray`, `unplug_guard.ui`, or `unplug_guard.platform`.
- **`src/unplug_guard/platform/`** (OS Integrations):
  - Lazy package exports (`__init__.py` for headless X11 safety), autostart with MSIX guard (`autostart.py`), single-instance lock (`instance_lock.py`), system tray and native notifications (`tray.py`), and MSIX detection / build channels / Windows AUMID (`windows.py`).
- **`src/unplug_guard/ui/`** (Presentation Layer):
  - Shared tokens and resource loaders (`theme.py`, `theme_ds.json`), thin window shell (`main_window.py`), and symmetric `CTkFrame` views under `src/unplug_guard/ui/views/` (`dashboard_view.py`, `battery_health_view.py`, `hardware_view.py`, `about_view.py`).
- **`src/unplug_guard/main.py`** (Composition Root):
  - Instantiates and wires the layers together without embedding business logic or UI widgets.

---

## 4. Code Quality & Standards

- **Language:** Write all Python code, identifiers, comments, docstrings, logs, scripts, and documentation in **English** (localized user strings belong exclusively in `src/unplug_guard/locales/`).
- **Display Name:** Use **`Unplug Guard`** (with a space) in user-visible copy and documentation; keep technical identifiers (`unplug_guard`, `unplug-guard`, `UnplugGuard.exe`) only in code, paths, and CLI commands.
- **Python 3.10+** with clear type hints (`from __future__ import annotations`).
- **Thread safety (critical):**
  - All `CustomTkinter` widget creation and manipulation must run strictly on the **main thread**.
  - UI updates triggered from background threads (`BatteryMonitor`, `pystray`, or `AboutView` update checks) must be dispatched via `after(0, ...)`.
  - Never destroy the `CTk` instance on `WM_DELETE_WINDOW`; call `withdraw()` to hide into the system tray.
- **Zero admin privileges:** Hardware diagnostics in [`src/unplug_guard/core/hardware_check.py`](src/unplug_guard/core/hardware_check.py) must never require administrator or root elevation.
- **Line endings & hygiene:** Save all text files (`.py`, `.json`, `.sh`, `.yml`, `.md`) with Unix **LF (`\n`)** line endings. Run quick validations with `python -B -c "..."` to avoid leaving `__pycache__/` or temporary files in the repository.

---

## 5. Adding a New Language (i18n)

Unplug Guard discovers translations dynamically from JSON files in `src/unplug_guard/locales/`. You can contribute a new language without touching any Python code:

1. **Copy the base locale:** Duplicate [`src/unplug_guard/locales/en-US.json`](src/unplug_guard/locales/en-US.json) to `src/unplug_guard/locales/<locale-code>.json` (for example, `fr-FR.json`, `de-DE.json`, `it-IT.json`).
2. **Fill in the `_meta` block:** Set the BCP-47 language code and native display name shown in the language selector:
   ```json
   "_meta": {
     "code": "fr-FR",
     "name": "Français (France)"
   }
   ```
3. **Translate all strings:** Keep **100% key parity** with `en-US.json` and preserve every formatting placeholder (`{app_name}`, `{version}`, `{percent}`, `{limit}`, `{manufacturer}`, `{model}`, `{app}`, `{guide}`, `{paths}`, `{device}`, `{state}`, `{arch}`, `{port}`).
4. **Verify and open a Pull Request:** Launch the app, select your language in Settings, check the Dashboard, Hardware, About views, and tray menu, and submit a PR.

---

## 6. Testing & Pull Request Workflow

Run the deterministic unit test suite locally using the virtual environment interpreter:

```powershell
# Windows:
.venv\Scripts\python.exe -m unittest discover -s tests -v
# Linux / macOS:
.venv/bin/python -m unittest discover -s tests -v
```

1. Create a descriptive branch from `main` (e.g., `feat/add-french-locale`, `fix/battery-hysteresis`).
2. Validate unit tests, Python syntax, layer isolation, i18n parity, `theme_ds.json` schema, and `LF` line endings before opening the PR.
3. Clearly describe your changes and which OS(es) (Windows / Linux) you tested on.

---

## License & Attribution

All contributions are submitted under the **Apache License 2.0** (see **[LICENSE](LICENSE)**). By contributing, you agree that your changes will be distributed under the same license while preserving original copyright and attribution notices.
