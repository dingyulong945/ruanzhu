@echo off
cd /d "%~dp0"
setlocal
title RuanZhu Workshop Launcher

echo ============================================
echo   RuanZhu Workshop - One-Click Launcher
echo   (Debug mode: window pauses on any error)
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 goto :nopython

if exist ".venv\Scripts\python.exe" goto :ready
if not exist ".venv" goto :mkvenv
echo [WARN] Invalid .venv detected (copied from Mac/Linux?). Rebuilding...
rmdir /s /q ".venv"

:mkvenv
echo [1/3] Creating virtual environment...
python -m venv .venv
if errorlevel 1 goto :fail
echo.
echo [2/3] Installing dependencies (Tsinghua mirror, 1-3 min, keep this window open)...
".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
if errorlevel 1 goto :fail
echo.
echo [3/3] Installing Chromium for screenshots (1-2 min)...
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 echo [WARN] Chromium install failed: only screenshots are affected. Retry later with: ".venv\Scripts\python.exe" -m playwright install chromium

:ready
echo.
echo Environment ready. Starting console: http://127.0.0.1:8765
echo The browser opens automatically once the console is up.
echo Keep this window open; closing it stops the console.
echo.
".venv\Scripts\python.exe" -m webapp.app
echo.
echo Console stopped. Double-click this script to start again.
pause
exit /b 0

:nopython
echo.
echo [ERROR] Python not found.
echo Install Python 3.10 or newer, and CHECK "Add Python to PATH" during setup.
echo Download: https://www.python.org/downloads/
echo.
echo Press any key to close.
pause >nul
exit /b 1

:fail
echo.
echo [ERROR] Startup failed - see the error message above.
echo   1. pip timeout / network problem  - retry by double-clicking this script
echo   2. Port 8765 already in use       - close the old console process first
echo   3. Python version too old         - install 3.10 or newer
echo Press any key to close.
pause >nul
exit /b 1
