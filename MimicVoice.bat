@echo off
title MimicVoice
cd /d "%~dp0"
".venv\Scripts\python.exe" -c "" >nul 2>nul
if errorlevel 1 (
  echo MimicVoice is not installed yet, or the folder was moved. Run install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m mimicvoice %*
if errorlevel 1 pause
