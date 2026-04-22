#!/bin/bash
echo "Starting AlgoTrader India..."
source venv/bin/activate

# Try to open browser (works on most systems)
if command -v xdg-open &>/dev/null; then
    sleep 2 && xdg-open "http://127.0.0.1:5050" &
elif command -v open &>/dev/null; then
    sleep 2 && open "http://127.0.0.1:5050" &
fi

python3 main.py
