@echo off
setlocal
set "ROOT=%~dp0"
cd /d "%ROOT%"
if "%~1"=="--cli" (
    "%ROOT%.venv\Scripts\python.exe" -m cuotian %*
) else (
    start "" /D "%ROOT%" "%ROOT%.venv\Scripts\pythonw.exe" -m cuotian %*
)
