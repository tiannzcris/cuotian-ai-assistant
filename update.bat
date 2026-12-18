@echo off
setlocal
set "ROOT=%~dp0"
cd /d "%ROOT%"

echo.
echo [1/3] Pulling latest Cuotian updates from GitHub...
git pull --ff-only
if errorlevel 1 (
    echo Warning: git pull could not fast-forward. Check git status if you have local edits.
)

if not exist "%ROOT%.venv\Scripts\python.exe" (
    echo Creating .venv...
    python -m venv "%ROOT%.venv"
)

echo [2/3] Updating Python dependencies...
"%ROOT%.venv\Scripts\python.exe" -m pip install -q --upgrade -r "%ROOT%requirements.txt"

echo [3/3] Checking for known dependency vulnerabilities...
"%ROOT%.venv\Scripts\python.exe" -m pip show pip-audit >nul 2>nul
if errorlevel 1 (
    echo Tip: run .\.venv\Scripts\python.exe -m pip install pip-audit then .\update to scan packages for CVEs.
) else (
    "%ROOT%.venv\Scripts\python.exe" -m pip_audit
)

echo.
echo Update complete! Run .\cuotian to launch.
