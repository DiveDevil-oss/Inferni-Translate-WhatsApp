@echo off
title Inferni Translator
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo First run: setting up Python environment...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python.exe -m pip install --upgrade pip
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
if not exist .env copy .env.example .env >nul
for /f "tokens=2 delims==" %%p in ('findstr /b "TRANSLATOR_PORT=" .env') do set PORT=%%p
if "%PORT%"=="" set PORT=8778
echo Inferni Translator on http://localhost:%PORT%   (close this window to stop)
.venv\Scripts\python.exe -m uvicorn server.app:app --host 127.0.0.1 --port %PORT% --reload --reload-dir server
pause
