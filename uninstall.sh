#!/bin/bash
# CP Tool Uninstaller

set -e

INSTALL_DIR="$HOME/.local/share/cp-tool"
DESKTOP_FILE="$HOME/.local/share/applications/cp-tool.desktop"
DESKTOP_SHORTCUT="$HOME/Desktop/CP-Tool.desktop"

echo "======================================"
echo "CP Tool Uninstaller"
echo "======================================"
echo ""

if [ ! -d "$INSTALL_DIR" ]; then
    echo "CP Tool is not installed."
    exit 0
fi

echo "Removing CP Tool..."

# Remove installation directory
rm -rf "$INSTALL_DIR"

# Remove desktop files
rm -f "$DESKTOP_FILE"
rm -f "$DESKTOP_SHORTCUT"

# Update desktop database
update-desktop-database "$HOME/.local/share/applications/" 2>/dev/null || true

echo ""
echo "✓ CP Tool has been uninstalled."
echo ""
