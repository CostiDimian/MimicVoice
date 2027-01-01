@echo off
rem MimicVoice installer for Windows. Uses Python 3.10-3.13 if there is one;
rem otherwise it puts a private Python in .python, inside this folder.
rem Options: --cpu  --dry-run  --no-pause
setlocal EnableExtensions DisableDelayedExpansion

rem uv from https://github.com/astral-sh/uv/releases (the checksum is the one published there).
set "UV_VERSION=0.14.0"
set "UV_SHA256=4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"
set "PYVER=3.11.18"

set "RC=1"
set "NOPAUSE="
for %%A in (%*) do if /i "%%~A"=="--no-pause" set "NOPAUSE=1"

pushd "%~dp0" || (set "MSG=Cannot open this folder. Copy MimicVoice to a folder on this computer." & goto fail)
if not exist "install.py" (set "MSG=install.py is missing. Unpack the whole ZIP first, then run install.bat." & goto fail)

rem Never let the "py" command install a Python somewhere else.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="

rem Running the check also rejects the Microsoft Store stub python.exe.
set "CHECK=import sys, venv, ensurepip; raise SystemExit(not ((3, 10) <= sys.version_info[:2] <= (3, 13) and sys.maxsize > 2**32))"
set "PY="
for %%V in (3.11 3.12 3.13 3.10) do if not defined PY call py -%%V -c "%CHECK%" >nul 2>nul && set "PY=py -%%V"
if not defined PY call python -c "%CHECK%" >nul 2>nul && set "PY=python"
if defined PY goto run

rem ---- Private Python ----
if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 (set "MSG=MimicVoice needs 64-bit Windows." & goto fail)
set "PYTHONHOME="
set "PYTHONPATH="
set "PIP_CACHE_DIR=%CD%\.python\pip-cache"
set "HF_HOME=%CD%\.python\huggingface"
set "UV_NO_CONFIG=1"
set "UV_CACHE_DIR=%CD%\.python\uv-cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.python\install"
set "PRIVATE=.python\install\cpython-%PYVER%-windows-x86_64-none\python.exe"
"%PRIVATE%" -c "%CHECK%" >nul 2>nul && goto private_ready

set "SYS=%SystemRoot%\System32"
if not exist "%SYS%\curl.exe" (set "MSG=curl.exe is missing. Install Python 3.11 from https://www.python.org and run this again." & goto fail)
if not exist "%SYS%\tar.exe" (set "MSG=tar.exe is missing. Install Python 3.11 from https://www.python.org and run this again." & goto fail)
if not exist ".python\uv" mkdir ".python\uv"
if not exist ".python\uv" (set "MSG=Cannot write here. Move MimicVoice to a folder such as Documents and run this again." & goto fail)

echo No suitable Python found. Getting a private copy for this folder only...
call :check_hash && goto unpack
"%SYS%\curl.exe" -fL --retry 3 --connect-timeout 30 --speed-limit 1000 --speed-time 60 --progress-bar -o ".python\uv.zip" "https://github.com/astral-sh/uv/releases/download/%UV_VERSION%/uv-x86_64-pc-windows-msvc.zip"
if errorlevel 1 (set "MSG=The download failed. Check your internet connection and run install.bat again." & goto fail)
call :check_hash && goto unpack
del ".python\uv.zip"
set "MSG=The downloaded file has the wrong checksum, so it was deleted and not run. Run install.bat again; if this repeats, try another network."
goto fail

:unpack
"%SYS%\tar.exe" -xf ".python\uv.zip" -C ".python\uv"
if errorlevel 1 (set "MSG=Could not unpack uv. Check free disk space and run install.bat again." & goto fail)
".python\uv\uv.exe" python install cpython-%PYVER%-windows-x86_64-none --reinstall --no-bin --no-registry
if errorlevel 1 (set "MSG=Could not get Python. Check your internet connection and run install.bat again." & goto fail)
"%PRIVATE%" -c "%CHECK%"
if errorlevel 1 (set "MSG=The private Python does not start. Delete the .python folder and run install.bat again." & goto fail)
rmdir /s /q ".python\uv-cache" 2>nul

:private_ready
set PY="%PRIVATE%"

:run
call %PY% install.py %*
set "RC=%errorlevel%"
rem Downloaded packages are only needed again if the installation was interrupted.
if "%RC%"=="0" if exist ".python\pip-cache" rmdir /s /q ".python\pip-cache"
goto end

:check_hash
if not exist ".python\uv.zip" exit /b 1
"%SystemRoot%\System32\certutil.exe" -hashfile ".python\uv.zip" SHA256 | "%SystemRoot%\System32\findstr.exe" /i /x "%UV_SHA256%" >nul
exit /b %errorlevel%

:fail
echo ERROR: %MSG%

:end
if not defined NOPAUSE pause
exit /b %RC%
