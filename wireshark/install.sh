#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PLUGIN_DIR="${HOME}/.local/lib/wireshark/plugins"
CONFIG_DIR="${HOME}/.config/wireshark"

mkdir -p "$PLUGIN_DIR" "$CONFIG_DIR"

cp "$SCRIPT_DIR/imc.lua" "$PLUGIN_DIR/imc.lua"
echo "Installed dissector to $PLUGIN_DIR/imc.lua"

BUTTONS_FILE="$CONFIG_DIR/dfilter_buttons"
if [ -f "$BUTTONS_FILE" ]; then
    echo "Existing $BUTTONS_FILE found — merging"
    grep -vF 'imc.mgid\|imc.src' "$BUTTONS_FILE" > "${BUTTONS_FILE}.tmp" 2>/dev/null || true
    cat "$SCRIPT_DIR/dfilter_buttons" >> "${BUTTONS_FILE}.tmp"
    mv "${BUTTONS_FILE}.tmp" "$BUTTONS_FILE"
else
    cp "$SCRIPT_DIR/dfilter_buttons" "$BUTTONS_FILE"
fi
echo "Installed filter buttons to $BUTTONS_FILE"

echo ""
echo "Restart Wireshark to load. Filter buttons appear in the display filter toolbar."
