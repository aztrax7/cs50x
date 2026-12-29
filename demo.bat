@echo off
rem OpenAI Codex generated this Windows demo launcher.
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PYTHON=python") else (set "PYTHON=py -3")
if not exist ".venv\Scripts\python.exe" (
    %PYTHON% -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Visit http://127.0.0.1:5000/ in a browser after the server starts.
".venv\Scripts\python.exe" app.py --demo
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start the demo. See README.md for Python setup and alternate ports.
pause
exit /b 1
