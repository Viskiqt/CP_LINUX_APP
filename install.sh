#!/bin/bash
# CP Tool Installer for Ubuntu/Debian systems
# This script installs CP Tool and all its dependencies

set -e  # Exit on error

echo "======================================"
echo "CP Tool Installer"
echo "======================================"
echo ""

# Check if running on Ubuntu/Debian
if ! command -v apt &> /dev/null; then
    echo "Error: This installer requires apt (Ubuntu/Debian-based system)"
    exit 1
fi

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="$HOME/.local/share/cp-tool"
DESKTOP_FILE="$HOME/.local/share/applications/cp-tool.desktop"
DESKTOP_SHORTCUT="$HOME/Desktop/CP-Tool.desktop"

echo "Installing system dependencies..."
echo "You may be asked for your password to install system packages."
echo ""

# Install system dependencies
sudo apt update
sudo apt install -y python3 python3-pip python3-venv python3-pyqt5 \
    libxcb-xinerama0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 \
    libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0

echo ""
echo "Creating installation directory..."
mkdir -p "$INSTALL_DIR"

echo "Copying application files..."
cp "$SCRIPT_DIR/cp_linux_app.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/cp-tool-icon.png" "$INSTALL_DIR/" 2>/dev/null || true

echo "Installing icon..."
mkdir -p "$HOME/.local/share/icons"
cp "$SCRIPT_DIR/cp-tool-icon.png" "$HOME/.local/share/icons/cp-tool.png" 2>/dev/null || true

echo "Setting up Python virtual environment..."
cd "$INSTALL_DIR"
python3 -m venv venv
source venv/bin/activate

echo "Installing Python dependencies..."
pip install --upgrade pip
pip install pyserial pyqt5

echo "Creating launcher script..."
cat > "$INSTALL_DIR/run.sh" << 'EOF'
#!/bin/bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
source venv/bin/activate
python cp_linux_app.py
EOF
chmod +x "$INSTALL_DIR/run.sh"

echo "Creating desktop entry..."
mkdir -p "$HOME/.local/share/applications"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=CP Tool
Comment=Serial communication and ESP32 flashing tool
Exec=$INSTALL_DIR/run.sh
Icon=$HOME/.local/share/icons/cp-tool.png
Terminal=false
Categories=Development;Utility;
Keywords=cp;esp32;serial;flash;monitor;
EOF
chmod +x "$DESKTOP_FILE"

echo "Creating desktop shortcut..."
mkdir -p "$HOME/Desktop"
cp "$DESKTOP_FILE" "$DESKTOP_SHORTCUT"
chmod +x "$DESKTOP_SHORTCUT"
gio set "$DESKTOP_SHORTCUT" metadata::trusted true 2>/dev/null || true

# Add user to dialout group if not already
if ! groups | grep -q dialout; then
    echo ""
    echo "Adding user to 'dialout' group for serial port access..."
    sudo usermod -a -G dialout $USER
    echo "⚠️  IMPORTANT: You need to LOG OUT and LOG BACK IN for serial port access to work!"
fi

# Update desktop database
update-desktop-database "$HOME/.local/share/applications/" 2>/dev/null || true

echo ""
echo "======================================"
echo "✓ Installation complete!"
echo "======================================"
echo ""
echo "CP Tool has been installed to: $INSTALL_DIR"
echo ""
echo "You can now:"
echo "  1. Double-click 'CP Tool' icon on your Desktop"
echo "  2. Search for 'CP Tool' in your application menu"
echo ""
if ! groups | grep -q dialout; then
    echo "⚠️  REMEMBER: Log out and log back in for serial port access!"
    echo ""
fi
echo "To uninstall, run: $INSTALL_DIR/uninstall.sh"
echo ""
