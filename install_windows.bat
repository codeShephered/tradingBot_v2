@echo off
echo =====================================================
echo  AlgoTrader India — Windows Installer
echo =====================================================

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install from https://python.org/downloads
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
python -m venv venv
if errorlevel 1 ( echo ERROR creating venv & pause & exit /b 1 )

echo [2/3] Activating venv and installing packages...
call venv\Scripts\activate.bat
pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 ( echo ERROR installing requirements & pause & exit /b 1 )

echo [3/3] Creating logs directory...
if not exist logs mkdir logs

echo.
echo =====================================================
echo  Installation COMPLETE!
echo  To start the system, run:
echo     start_windows.bat
echo =====================================================
pause
