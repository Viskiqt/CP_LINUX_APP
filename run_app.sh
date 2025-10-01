#!/bin/bash
# ESP32 Serial Monitor & Flasher Launcher

# Get the directory where this script is located
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Activate virtual environment and run the app
cd "$DIR"
source .venv/bin/activate
python cp_linux_app.py
