@echo off
title RuanZhu Workshop - Launcher
cd /d "%~dp0"
setlocal

echo ============================================
echo   RuanZhu Workshop - One-Click Launcher
echo   (Debug mode: window pauses on any error)
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.10 or newer first,
    echo         and CHECK "Add Python to PATH" during setup. Download:
    echo         https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

rem Rebuild .venv when it exists but lacks a Windows interpreter (copied from Mac/Linux)
if exist ".venv" if not exist ".venv\Scripts\python.exe" (
    echo [WARN] Invalid .venv detected (maybe copied from Mac/Linux). Rebuilding...
    rmdir /s /q ".venv"
)

if not exist ".venv" (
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
    if errorlevel 1 (
        echo.
        echo [WARN] Chromium install failed: only the screenshot feature is affected,
        echo        console and document generation still work.
        echo        To retry later run:
        echo        .venv\Scripts\python.exe -m playwright install chromium
        echo.
    )
) else (
    echo [1/2] Environment already ready.
)

echo.
echo Starting console: http://127.0.0.1:8765
echo The browser will open automatically once the console is ready.
echo Keep this window open; closing it stops the console.
echo.
".venv\Scripts\python.exe" -m webapp.app
if errorlevel 1 goto :fail

echo.
echo Console stopped. Double-click this script to start again.
pause
exit /b 0

:fail
echo.
echo ============================================
echo   [ERROR] Startup failed - see messages above.
echo   Common causes:
echo     1. pip timeout / network  -^> double-click this script to retry
echo     2. Port 8765 in use       -^> close the old process and retry
echo     3. Python too old         -^> install 3.10 or newer
echo   Take a screenshot of the full error above for feedback.
echo   Press any key to close.
echo ============================================
echo.
pause >nul
exit /b 1
