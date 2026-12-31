@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title News Market - 1-Click Setup ^& Start

powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath '%~dp0' -Recurse | Unblock-File -ErrorAction SilentlyContinue" >nul 2>&1

set "PY_CMD="
where python >nul 2>&1 && set "PY_CMD=python"
if not defined PY_CMD ( where py >nul 2>&1 && set "PY_CMD=py -3" )
if not defined PY_CMD (
    echo [ERROR] Python is not installed. Please install Python 3.11+ from python.org.
    if /I not "%~1"=="--setup-only" pause
    exit /b 1
)

echo [1/3] Installing required libraries...
if exist "%~dp0requirements.txt" (
    %PY_CMD% -m pip install --quiet -r "%~dp0requirements.txt"
    if errorlevel 1 %PY_CMD% -m pip install --user --quiet -r "%~dp0requirements.txt"
)

echo [2/3] Configuring Windows automation (portable path)...
%PY_CMD% "%~dp0register_task.py"

if /I "%~1"=="--setup-only" (
    echo [OK] Setup complete for News Market.
    exit /b 0
)

echo [3/3] Starting News Market...
call "%~dp0Run_News_Market.bat"
exit /b 0
