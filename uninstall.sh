#!/usr/bin/env bash
set -euo pipefail
TARGET_DIR="$HOME/Projects/Fan_Control"
SERVICE_NAME="fan-control-v2.service"

sudo systemctl disable --now "$SERVICE_NAME" 2>/dev/null || true
sudo rm -f "/etc/systemd/system/$SERVICE_NAME"
sudo systemctl daemon-reload
rm -f "$HOME/.local/share/applications/fan-control-v2.desktop"

echo "Fan Control V2 service and launcher removed."
read -r -p "Also delete $TARGET_DIR and its settings? [y/N] " answer
if [[ "$answer" =~ ^[Yy]$ ]]; then
    rm -rf "$TARGET_DIR"
    echo "Project directory removed."
else
    echo "Project files retained."
fi
