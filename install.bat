@echo off
cd /d "%~dp0"
set "PY="
for %%V in (3.11 3.12 3.13 3.10) do if not defined PY py -%%V -c "" >nul 2>nul && set "PY=py -%%V"
if not defined PY set "PY=python"
%PY% install.py %*
if errorlevel 9009 echo Python was not found. Install Python 3.11 from https://www.python.org and try again.
pause
