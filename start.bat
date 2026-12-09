@echo off
setlocal
title Goon Cumpilation Generator Alpha
cd /d "%~dp0"

set "PYTHON="
set "VENV_PY=.venv\Scripts\python.exe"

echo ==========================================
echo   Step 1/3: Checking Python (3.12 or 3.13)
echo ==========================================

py -3.13 --version >nul 2>&1
if not errorlevel 1 ( set "PYTHON=py -3.13" & goto :found_python )
py -3.12 --version >nul 2>&1
if not errorlevel 1 ( set "PYTHON=py -3.12" & goto :found_python )

python -c "import sys; sys.exit(0 if sys.version_info[:2] in ((3,12),(3,13)) else 1)" >nul 2>&1
if not errorlevel 1 ( set "PYTHON=python" & goto :found_python )

echo [X] Python 3.12 or 3.13 was not found.
echo.
choice /c YN /n /m "Install Python 3.12 now via winget? [Y/N]: "
if errorlevel 2 goto :manual_install

echo.
echo Installing Python 3.12 via winget (this can take a minute)...
winget install --id Python.Python.3.12 -e --silent --accept-source-agreements --accept-package-agreements
if errorlevel 1 goto :winget_failed
echo.
echo [OK] Python was installed.
echo Please CLOSE this window and start start.bat again so Windows finds Python.
pause
exit /b 0

:winget_failed
echo [!] Automatic install failed (winget missing or blocked).

:manual_install
echo.
echo Please install Python manually:
echo   1. Go to https://www.python.org/downloads/
echo   2. Download Python 3.12 (or 3.13)
echo   3. In the installer, CHECK "Add python.exe to PATH"
echo   4. Start start.bat again
pause
exit /b 1

:found_python
%PYTHON% --version
echo [OK] Python found.

echo.
echo ==========================================
echo   Step 2/3: Preparing libraries
echo ==========================================

if not exist requirements.txt (
    echo [X] requirements.txt not found next to start.bat!
    pause
    exit /b 1
)

if not exist "%VENV_PY%" (
    echo Creating private environment in .venv ...
    %PYTHON% -m venv .venv
    if errorlevel 1 (
        echo [X] Could not create the .venv environment.
        pause
        exit /b 1
    )
)

:: Reinstall only when requirements.txt changed since the last successful install
fc /b requirements.txt ".venv\requirements.installed" >nul 2>&1
if not errorlevel 1 (
    echo [OK] Libraries already installed and up to date.
    goto :start_generator
)

echo Installing pinned libraries - first run needs internet, please wait...
"%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo [X] Library installation failed. See the messages above.
    echo     Check your internet connection and start start.bat again.
    pause
    exit /b 1
)
copy /y requirements.txt ".venv\requirements.installed" >nul
echo [OK] All libraries installed.

:start_generator
echo.
echo ==========================================
echo   Step 3/3: Starting generator (GUI)
echo ==========================================

if not exist app\gui.py (
    echo [X] app\gui.py not found in %CD%
    pause
    exit /b 1
)

"%VENV_PY%" app\gui.py

echo.
pause
endlocal
