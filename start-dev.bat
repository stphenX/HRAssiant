@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
setlocal EnableExtensions
cd /d "%~dp0"
set "ROOT=%~dp0"
set "PYTHON=%ROOT%.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo [ERROR] Python environment not found. Follow README to create .venv first.
    goto :failed
)
where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm not found. Install Node.js first.
    goto :failed
)
if not exist "%ROOT%frontend\node_modules" (
    echo [ERROR] Frontend dependencies missing. Run npm install in frontend.
    goto :failed
)
if not exist "%ROOT%.env" (
    echo [INFO] No .env found. Resume management works; AI chat needs model settings.
)

echo Initializing sample resumes...
"%PYTHON%" "%ROOT%backend\scripts\init_data.py"
if errorlevel 1 (
    echo [ERROR] Sample resume initialization failed.
    goto :failed
)

curl.exe -sS --max-time 2 http://127.0.0.1:8000/api/health >nul 2>&1
if errorlevel 1 (
    echo Starting backend...
    powershell -NoProfile -Command "Start-Process -FilePath '%PYTHON%' -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory '%ROOT%backend' -WindowStyle Hidden"
) else (
    echo Backend is already running. Skipping.
)

curl.exe -sS --max-time 2 -I http://127.0.0.1:5173 >nul 2>&1
if errorlevel 1 (
    echo Starting frontend...
    powershell -NoProfile -Command "Start-Process -FilePath 'npm.cmd' -ArgumentList 'run','dev','--','--host','127.0.0.1','--port','5173' -WorkingDirectory '%ROOT%frontend' -WindowStyle Hidden"
) else (
    echo Frontend is already running. Skipping.
)

set /a WAITED=0
:wait_backend
curl.exe -sS --max-time 2 http://127.0.0.1:8000/api/health >nul 2>&1
if not errorlevel 1 goto :ready
set /a WAITED+=1
if %WAITED% GEQ 20 (
    echo [WARNING] Backend is not responding. Check settings and ports.
    goto :show_urls
)
timeout /t 1 /nobreak >nul
goto :wait_backend

:ready
echo Backend is ready.
:show_urls
echo.
echo ============================================
echo   Agentic Resume
echo   Frontend: http://127.0.0.1:5173
echo   API docs: http://127.0.0.1:8000/docs
echo ============================================
echo.
if /i "%~1"=="--no-pause" exit /b 0
pause
exit /b 0

:failed
if /i "%~1"=="--no-pause" exit /b 1
pause
exit /b 1