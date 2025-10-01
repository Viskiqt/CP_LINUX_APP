#!/bin/bash
# CP Tool launcher script

DIR="/opt/cp-tool"
cd "$DIR"
source venv/bin/activate

# Set environment variables for proper window grouping
export RESOURCE_NAME="cp-tool"

# Run with proper application name and exit cleanly
python cp_linux_app.py "$@"
exit 0
