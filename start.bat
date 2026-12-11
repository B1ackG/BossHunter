@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Recreate with: python -m venv .venv
  pause
  exit /b 1
)
echo Starting BossHunter workbench at http://127.0.0.1:8686
echo Keep this window open while using the dashboard.
".venv\Scripts\python.exe" -m bosshunter.main web --no-open
if errorlevel 1 (
  echo.
  echo [ERROR] BossHunter exited with code %errorlevel%.
  echo Check the messages above before closing this window.
  pause
)
