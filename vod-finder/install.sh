#!/usr/bin/env bash
# Installs the VOD finder as a systemd user timer, using wherever this folder lives.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
UNIT_DIR="$HOME/.config/systemd/user"
mkdir -p "$UNIT_DIR"
cat > "$UNIT_DIR/ow-vod-finder.service" <<UNIT
[Unit]
Description=Find Overwatch VOD-review posts on Reddit

[Service]
Type=oneshot
WorkingDirectory=$DIR
ExecStart=/usr/bin/python3 $DIR/finder.py
UNIT
cp "$DIR/ow-vod-finder.timer" "$UNIT_DIR/"
systemctl --user daemon-reload
systemctl --user enable --now ow-vod-finder.timer
echo "Installed. Runs every 20 minutes from $DIR"
systemctl --user list-timers --no-pager | grep -i vod || true
