#!/usr/bin/env bash
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$HOME/Projects/Fan_Control"
sudo apt-get update
sudo apt-get install -y python3 python3-pyqt6 python3-psutil stress-ng
mkdir -p "$HOME/Projects"
if [[ "$SRC" != "$DEST" ]]; then mkdir -p "$DEST"; cp -a "$SRC"/. "$DEST"/; fi
mkdir -p "$DEST/config" "$HOME/.local/share/applications"
if [[ ! -f "$DEST/config/state.json" ]]; then cp "$DEST/config/state.example.json" "$DEST/config/state.json"; fi
sudo chmod 666 "$DEST/config/state.json"
chmod +x "$DEST/fancontrol/service/fan_daemon.py" "$DEST/fancontrol/gui/picontrol_gui.py"
sudo tee /etc/systemd/system/fan-control-v2.service >/dev/null <<EOF
[Unit]
Description=PiControl Center V3 fan controller
After=multi-user.target
[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 $DEST/fancontrol/service/fan_daemon.py --state $DEST/config/state.json
Restart=on-failure
RestartSec=3
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=$DEST/config /sys
[Install]
WantedBy=multi-user.target
EOF
cat > "$HOME/.local/share/applications/picontrol-center.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PiControl Center
Comment=Raspberry Pi 5 system monitoring and fan control
Exec=/usr/bin/python3 $DEST/fancontrol/gui/picontrol_gui.py
Icon=utilities-system-monitor
Terminal=false
Categories=System;Utility;
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now fan-control-v2.service
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Installed at $DEST"
