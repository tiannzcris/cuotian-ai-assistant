@echo off
setlocal
set "ROOT=%~dp0"
if "%~1"=="--cli" (
    "%ROOT%.venv\Scripts\python.exe" -m naitou %*
) else (
    start "" "%ROOT%.venv\Scripts\pythonw.exe" -m naitou %*
)
