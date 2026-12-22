#!/bin/sh
set -e

TAR_URL="https://github.com/anow2008/time-fix/archive/refs/heads/main.tar.gz"
TMP_DIR="/tmp/timefix_install"
PLUGIN_DIR="/usr/lib/enigma2/python/Plugins/Extensions/TimeFix"

/etc/init.d/timeguard stop 2>/dev/null || true
killall timeguard.sh 2>/dev/null || true
rm -f /etc/rc3.d/S13timeguard /etc/init.d/timeguard /usr/bin/timeguard.sh

rm -rf "$TMP_DIR"
mkdir -p "$TMP_DIR"

wget --no-check-certificate -qO "$TMP_DIR/time-fix.tar.gz" "$TAR_URL"
[ -s "$TMP_DIR/time-fix.tar.gz" ] || { echo "tar.gz download failed"; exit 1; }

tar -xzf "$TMP_DIR/time-fix.tar.gz" -C "$TMP_DIR"

SRC_DIR=$(find "$TMP_DIR" -maxdepth 2 -type f -name "plugin.py" | head -n 1 | xargs dirname 2>/dev/null || true)
[ -n "$SRC_DIR" ] || { echo "plugin.py not found inside archive"; exit 1; }

rm -rf "$PLUGIN_DIR"
mkdir -p "$PLUGIN_DIR"

cp -f "$SRC_DIR/plugin.py" "$PLUGIN_DIR/plugin.py"
[ -f "$SRC_DIR/__init__.py" ] && cp -f "$SRC_DIR/__init__.py" "$PLUGIN_DIR/__init__.py" || : > "$PLUGIN_DIR/__init__.py"
[ -f "$SRC_DIR/plugin.png" ] && cp -f "$SRC_DIR/plugin.png" "$PLUGIN_DIR/plugin.png" || true

sed -i 's/\r$//' "$PLUGIN_DIR/__init__.py" "$PLUGIN_DIR/plugin.py" 2>/dev/null || true
rm -rf "$PLUGIN_DIR/__pycache__" "$PLUGIN_DIR"/*.pyc "$PLUGIN_DIR"/*.pyo "$TMP_DIR" 2>/dev/null || true
chmod 644 "$PLUGIN_DIR/__init__.py" "$PLUGIN_DIR/plugin.py" "$PLUGIN_DIR/plugin.png" 2>/dev/null || true

init 4
sleep 3
init 3
