# CP Tool

A Linux application for ESP32 serial communication and flashing.

## Features

- **Serial Monitor**: Real-time serial communication with ESP32/Arduino devices
- **ESP32 Flasher**: Flash bootloader, partition table, OTA data, and firmware
- **Device Info**: Automatically detects firmware version and serial number
- **Pop-out Terminal**: Resizable terminal window with independent controls
- **Auto-scroll**: Toggle auto-scrolling for terminal output
- **Font Control**: Adjustable font sizes for better readability

## Installation

### Easy Installation (Recommended)

1. Copy the entire `CP_Linux_App` folder to any location on your Ubuntu system
2. Open a terminal in that folder
3. Run the installer:
   ```bash
   ./install.sh
   ```
4. **Log out and log back in** (required for serial port access)
5. Launch CP Tool from your application menu or desktop icon

### Manual Installation

If you prefer to run without installing:

1. Install dependencies:
   ```bash
   sudo apt install python3 python3-pip python3-venv python3-pyqt5 libxcb-xinerama0
   sudo usermod -a -G dialout $USER
   ```
2. Create virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install pyserial pyqt5
   ```
3. Run the app:
   ```bash
   python cp_linux_app.py
   ```

## Usage

### Serial Monitor

1. Connect your ESP32/Arduino device via USB
2. Click "🔄 Refresh" to detect available serial ports
3. Select your device from the Port dropdown
4. Choose the baud rate (default: 115200)
5. Click "Connect"
6. Send commands using the input field at the bottom

### ESP32 Flashing

1. Select all 4 binary files:
   - Bootloader (0x1000)
   - Partition Table (0x8000)
   - OTA Data (0xe000)
   - Firmware (0x10000)
2. Make sure your ESP32 is connected
3. Click "⚡ Flash ESP32"
4. Wait for the flashing process to complete

### Advanced Features

- **Pop-out Terminal**: Click "⤢ Pop Out" to open a resizable terminal window
- **Font Size**: Adjust font size from 8pt to 24pt for better readability
- **Auto-scroll**: Uncheck to prevent automatic scrolling when reviewing logs
- **Device Info**: Firmware version and S/N are automatically detected from serial output

## Requirements

- Ubuntu 20.04 or later (or any Debian-based Linux)
- Python 3.8+
- PyQt5
- PySerial
- esptool (for ESP32 flashing): `pip install esptool`

## Permissions

To access serial ports, your user must be in the `dialout` group. The installer does this automatically, but you must **log out and log back in** for it to take effect.

Manual command:
```bash
sudo usermod -a -G dialout $USER
```

## Uninstallation

Run the uninstaller script:
```bash
~/.local/share/cp-tool/uninstall.sh
```

Or manually remove:
```bash
rm -rf ~/.local/share/cp-tool
rm ~/.local/share/applications/cp-tool.desktop
rm ~/Desktop/CP-Tool.desktop
```

## Troubleshooting

### "Permission denied" on serial port
- Make sure you're in the `dialout` group: `groups | grep dialout`
- If not, run: `sudo usermod -a -G dialout $USER` and log out/in

### "Could not load Qt platform plugin"
- Install missing Qt dependencies:
  ```bash
  sudo apt install libxcb-xinerama0 libxcb-cursor0 libxcb-icccm4 libxcb-image0
  ```

### "esptool not found" when flashing
- Install esptool: `pip install esptool` or in virtual environment

## License

© 2025 - CP Tool

## Support

For issues and feature requests, please contact the developer.
# CP_LINUX_APP
