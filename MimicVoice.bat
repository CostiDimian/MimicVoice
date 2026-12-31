@echo off
title MimicVoice
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m mimicvoice %*
if errorlevel 1 pause
