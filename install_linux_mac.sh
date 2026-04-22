#!/bin/bash
echo "====================================================="
echo " AlgoTrader India — Linux / macOS Installer"
echo "====================================================="

# Check Python3
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found."
    echo "  Ubuntu/Debian: sudo apt install python3 python3-pip python3-venv"
    echo "  macOS:         brew install python3"
    exit 1
fi

echo "[1/3] Creating virtual environment..."
python3 -m venv venv || { echo "ERROR creating venv"; exit 1; }

echo "[2/3] Activating venv and installing packages..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt || { echo "ERROR installing requirements"; exit 1; }

echo "[3/3] Creating logs directory..."
mkdir -p logs

chmod +x start_linux_mac.sh

echo ""
echo "====================================================="
echo " Installation COMPLETE!"
echo " To start the system, run:"
echo "    ./start_linux_mac.sh"
echo "====================================================="
