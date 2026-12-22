#!/bin/sh
set -e

REPO_RAW="https://raw.githubusercontent.com/anow2008/time-fix/main"
PLUGIN_DIR="/usr/lib/enigma2/python/Plugins/Extensions/TimeFix"

rm -rf "$PLUGIN_DIR"
mkdir -p "$PLUGIN_DIR"

wget -qO "$PLUGIN_DIR/__init__.py" "$REPO_RAW/__init__.py" || : > "$PLUGIN_DIR/__init__.py"
wget -qO "$PLUGIN_DIR/plugin.py" "$REPO_RAW/plugin.py"
wget -qO "$PLUGIN_DIR/plugin.png" "$REPO_RAW/plugin.png" || true

chmod 644 "$PLUGIN_DIR/__init__.py" "$PLUGIN_DIR/plugin.py" "$PLUGIN_DIR/plugin.png" 2>/dev/null || true

init 4
sleep 3
init 3
