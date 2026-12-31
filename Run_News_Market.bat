@echo off
setlocal
cd /d "%~dp0"
title News Market (Hindi & English Voice)

set "PY_CMD="
where python >nul 2>&1 && set "PY_CMD=python"
if not defined PY_CMD ( where py >nul 2>&1 && set "PY_CMD=py -3" )
if not defined PY_CMD (
    echo [ERROR] Python not found!
    pause
    exit /b 1
)

if "%1"=="--auto" (
    %PY_CMD% news_engine.py --notify
    exit /b %ERRORLEVEL%
)

REM Check if local server is already running; if so, refresh & open browser
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8765/api/health' -TimeoutSec 1; exit 0 } catch { exit 1 }" >nul 2>&1
if %ERRORLEVEL%==0 (
    echo [INFO] Refreshing latest news and opening browser...
    powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -Method Post -Uri 'http://127.0.0.1:8765/api/refresh' -TimeoutSec 60 | Out-Null } catch {}"
    start "" "http://127.0.0.1:8765/"
    exit /b 0
)

echo [INFO] Starting News Market Server (Hindi Swara & English Neerja)...
%PY_CMD% app_server.py
