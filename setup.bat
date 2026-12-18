@echo off
setlocal
set "ROOT=%~dp0"
cd /d "%ROOT%"

echo.
echo [1/3] Checking Python...
where python >nul 2>nul
if errorlevel 1 (
    echo Python is not installed or not in PATH.
    echo Install Python 3.12 with:
    echo   winget install -e --id Python.Python.3.12 --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1"
    echo Then restart your terminal and run .\setup again.
    exit /b 1
)

if not exist "%ROOT%.venv\Scripts\python.exe" (
    echo [2/3] Creating virtual environment (.venv)...
    python -m venv "%ROOT%.venv"
    if errorlevel 1 (
        echo Failed to create .venv.
        exit /b 1
    )
) else (
    echo [2/3] Virtual environment (.venv) already exists.
)

echo [3/3] Installing dependencies...
"%ROOT%.venv\Scripts\python.exe" -m pip install -q --upgrade pip
"%ROOT%.venv\Scripts\python.exe" -m pip install -q -r "%ROOT%requirements.txt"
if errorlevel 1 (
    echo Failed to install dependencies.
    exit /b 1
)

"%ROOT%.venv\Scripts\python.exe" -m cuotian.setup_wizard
