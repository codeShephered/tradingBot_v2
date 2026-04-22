@echo off
echo Starting AlgoTrader India...
call venv\Scripts\activate.bat
start "" "http://127.0.0.1:5050"
python main.py
pause
