@echo off
REM QuoteSnap one-command start for Windows.
REM Needs Python 3.11 or 3.12 (python.org, "Add to PATH" ticked) and Node.js 20+ (nodejs.org).
REM Works with no API keys (demo mode).
setlocal
cd /d "%~dp0"

REM --- pick Python: the "py" launcher with 3.12/3.11 if present, else "python"
set "PY=python"
py -3.12 -c "1" >nul 2>&1 && set "PY=py -3.12" && goto :havepy
py -3.11 -c "1" >nul 2>&1 && set "PY=py -3.11" && goto :havepy
:havepy

if not exist backend\.venv (
  echo [QuoteSnap] Creating virtual environment with %PY% ...
  %PY% -m venv backend\.venv || goto :err
)
call backend\.venv\Scripts\activate.bat || goto :err

REM --- reinstall Python packages only when requirements.txt changed
fc /b backend\requirements.txt backend\.venv\requirements.installed >nul 2>&1
if errorlevel 1 (
  echo [QuoteSnap] Installing Python packages...
  python -m pip install --upgrade pip >nul
  pip install -r backend\requirements.txt || goto :err
  copy /y backend\requirements.txt backend\.venv\requirements.installed >nul
)

if not exist .env (
  copy .env.example .env >nul
  echo [QuoteSnap] Created .env from .env.example. Add GROQ_API_KEY for vision extraction ^(optional^).
)

REM --- build the UI (npm install only when package.json changed)
where npm >nul 2>&1
if errorlevel 1 (
  if not exist frontend\dist\index.html (
    echo [QuoteSnap] Node.js not found and the UI is not built. Install Node.js 20+ from nodejs.org.
    goto :err
  )
  goto :start
)
pushd frontend
fc /b package.json node_modules\.package.installed >nul 2>&1
if errorlevel 1 (
  echo [QuoteSnap] Installing UI packages...
  call npm install --no-audit --no-fund || (popd & goto :err)
  copy /y package.json node_modules\.package.installed >nul
)
echo [QuoteSnap] Building the UI...
call npm run build --silent || (popd & goto :err)
popd

:start
if "%PORT%"=="" set "PORT=8000"
echo.
echo [QuoteSnap] Running on http://localhost:%PORT%  (Ctrl+C to stop)
start "" http://localhost:%PORT%
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
goto :eof

:err
echo [QuoteSnap] Setup failed - see the message above.
pause
exit /b 1
