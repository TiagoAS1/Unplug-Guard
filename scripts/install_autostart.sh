#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME="unplug-guard.service"
SERVICE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SERVICE_FILE="$SERVICE_DIR/$SERVICE_NAME"

# Support clean removal via --uninstall or --remove
if [[ "${1:-}" == "--uninstall" || "${1:-}" == "--remove" ]]; then
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now "$SERVICE_NAME" 2>/dev/null || true
    fi
    rm -f "$SERVICE_FILE"
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload
    fi
    echo "Service '$SERVICE_NAME' disabled and removed successfully."
    exit 0
fi

# Verify that systemd is available in the environment
if ! command -v systemctl >/dev/null 2>&1; then
    echo "Error: 'systemctl' not found. This script requires a Linux distribution with systemd." >&2
    exit 1
fi

# Locate the project root (anchored to script location, with CWD fallback)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/../.venv/bin/python" ]]; then
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
elif [[ -f "./.venv/bin/python" ]]; then
    PROJECT_ROOT="$(pwd)"
else
    echo "Error: Virtual environment (.venv) not found." >&2
    echo "Create it from the project root with: python3 -m venv .venv && pip install -r requirements.txt && pip install -e ." >&2
    exit 1
fi

VENV_PYTHON="$PROJECT_ROOT/.venv/bin/python"

# Validate that the unplug_guard package is installed in .venv
if ! "$VENV_PYTHON" -c "import unplug_guard" >/dev/null 2>&1; then
    echo "Error: Package 'unplug_guard' is not installed in .venv." >&2
    echo "Run 'pip install -e .' inside the virtual environment before continuing." >&2
    exit 1
fi

mkdir -p "$SERVICE_DIR"

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=Unplug Guard Battery Charge Monitor
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
WorkingDirectory="$PROJECT_ROOT"
ExecStartPre=/usr/bin/env sleep 3
ExecStart="$VENV_PYTHON" -m unplug_guard.main
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now "$SERVICE_NAME"

echo "Success! Service '$SERVICE_NAME' installed and enabled for: $VENV_PYTHON"
echo "Check service status: systemctl --user status $SERVICE_NAME"
echo "Remove in the future: bash $SCRIPT_DIR/install_autostart.sh --uninstall"

# Helpful note for modern GNOME desktop environments
if [[ "${XDG_CURRENT_DESKTOP:-}" == *"GNOME"* ]]; then
    echo ""
    echo "Note (GNOME): Make sure the 'AppIndicator and KStatusNotifierItem Support' extension is enabled to view the tray icon in the top bar."
fi
