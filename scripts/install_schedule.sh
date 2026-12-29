#!/bin/bash
# Runs "jobassist run" every day at 08:00 using macOS launchd.
# Remove with: launchctl bootout gui/$(id -u)/com.roopchand.jobassist
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
PLIST="$HOME/Library/LaunchAgents/com.roopchand.jobassist.plist"
[ -x "$PYTHON" ] || { echo "Create the virtual environment first (see README.md)"; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.roopchand.jobassist</string>
  <key>ProgramArguments</key><array>
    <string>$PYTHON</string><string>-m</string><string>jobassist</string><string>run</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>8</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>$ROOT/data/schedule.log</string>
  <key>StandardErrorPath</key><string>$ROOT/data/schedule.log</string>
</dict></plist>
EOF
launchctl bootout "gui/$(id -u)/com.roopchand.jobassist" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Scheduled for 08:00 daily."
