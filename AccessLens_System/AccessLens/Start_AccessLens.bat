@echo off
cd /d "%~dp0"
title AccessLens - Game Accessibility Review Analytics
where py >nul 2>&1
if %errorlevel% equ 0 (set "PY=py -3") else (set "PY=python")
%PY% --version >nul 2>&1
if errorlevel 1 (
  echo Please install Python 3.10 or later from python.org, then try again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import vaderSentiment, textblob" >nul 2>&1
if errorlevel 1 ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" server.py
pause
exit /b
:fail
echo Setup failed. Check your Python installation and internet connection.
pause
