@echo off
setlocal enabledelayedexpansion
REM ============================================================
REM  Lainj Bulk Photo Cropper - one-time Windows installer
REM
REM  Run this ONCE by double-clicking it. When it's done, you'll
REM  have a "Lainj Bulk Photo Cropper" icon on your Desktop that
REM  you just double-click from then on - no Python, no terminal,
REM  no scripts, ever again.
REM ============================================================

cd /d "%~dp0\.."
set PROJECT_ROOT=%CD%

echo.
echo ==========================================================
echo   Lainj Bulk Photo Cropper - first-time setup
echo   This window will close itself and open the app when done.
echo ==========================================================
echo.

REM ---- 1. Find or install Python -----------------------------
REM NOTE: many Windows PCs have a fake "python" command on PATH that
REM just opens the Microsoft Store instead of running Python (an "App
REM Execution Alias" living under WindowsApps). We explicitly detect
REM and skip that, and verify every candidate actually runs before
REM trusting it.
set "PYTHON_EXE="

REM 1a. Check common install locations directly (any 3.x version).
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do (
    if exist "%%D\python.exe" set "PYTHON_EXE=%%D\python.exe"
)

REM 1b. Check "python" on PATH, but reject the WindowsApps store stub
REM     and confirm it actually runs before trusting it.
for /f "delims=" %%P in ('where python 2^>nul') do (
    echo %%P | findstr /I "WindowsApps" >nul
    if errorlevel 1 (
        "%%P" --version >nul 2>nul
        if not errorlevel 1 set "PYTHON_EXE=%%P"
    )
)

REM 1c. The "py" launcher is the most reliable signal if present —
REM     let it win over the above if it works.
py -3 --version >nul 2>nul
if not errorlevel 1 (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
)

if not defined PYTHON_EXE (
    echo [1/5] No working Python found - downloading it now ^(one-time, ~25MB^)...
    powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe -OutFile '%TEMP%\python-installer.exe'"

    set "INSTALLER_OK=0"
    if exist "%TEMP%\python-installer.exe" (
        for %%S in ("%TEMP%\python-installer.exe") do if %%~zS GTR 1000000 set "INSTALLER_OK=1"
    )
    if "!INSTALLER_OK!"=="0" (
        echo.
        echo Could not download Python automatically ^(this can happen on
        echo restricted networks, VPNs, or work computers that block installers^).
        echo.
        echo Please install it yourself instead:
        echo   1. Go to https://www.python.org/downloads/
        echo   2. Run the installer and TICK "Add python.exe to PATH"
        echo   3. Double-click this script again afterward
        pause
        exit /b 1
    )

    echo         Installing Python for your user account ^(no admin needed^)...
    start /wait "" "%TEMP%\python-installer.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
    del "%TEMP%\python-installer.exe" >nul 2>nul

    for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do (
        if exist "%%D\python.exe" set "PYTHON_EXE=%%D\python.exe"
    )
)

if not defined PYTHON_EXE (
    echo.
    echo Python installation didn't complete as expected.
    echo Please install Python manually from https://www.python.org/downloads/
    echo ^(tick "Add python.exe to PATH"^), then double-click this script again.
    pause
    exit /b 1
)

"%PYTHON_EXE%" --version >nul 2>nul
if errorlevel 1 (
    echo.
    echo Found "%PYTHON_EXE%" but it doesn't run correctly.
    echo Please install Python manually from https://www.python.org/downloads/
    echo ^(tick "Add python.exe to PATH"^), then double-click this script again.
    pause
    exit /b 1
)
echo [1/5] Using Python at: %PYTHON_EXE%

set "LOGFILE=%PROJECT_ROOT%\install_log.txt"
echo Lainj install log - %DATE% %TIME% > "%LOGFILE%"

REM ---- 2. Set up an isolated environment + dependencies ------
echo [2/5] Creating a clean Python environment...
"%PYTHON_EXE%" -m venv "%PROJECT_ROOT%\.venv" >> "%LOGFILE%" 2>&1
if not exist "%PROJECT_ROOT%\.venv\Scripts\python.exe" (
    echo.
    echo Could not create the Python environment. Full details were saved to:
    echo   %LOGFILE%
    echo Please open that file and send me what it says.
    pause
    exit /b 1
)
call "%PROJECT_ROOT%\.venv\Scripts\activate.bat"

echo         Installing dependencies ^(first run only, a few minutes^)...
python -m pip install --upgrade pip >> "%LOGFILE%" 2>&1
pip install -r "%PROJECT_ROOT%\requirements.txt" >> "%LOGFILE%" 2>&1
if errorlevel 1 (
    echo.
    echo Dependency installation failed. The last part of the log:
    echo ----------------------------------------------------------
    powershell -NoProfile -Command "Get-Content -Tail 25 '%LOGFILE%'"
    echo ----------------------------------------------------------
    echo Full details were saved to: %LOGFILE%
    echo Please send me that file.
    pause
    exit /b 1
)

where pyinstaller >nul 2>nul
if errorlevel 1 (
    echo.
    echo PyInstaller didn't install correctly. Full details were saved to:
    echo   %LOGFILE%
    echo Please open that file and send me what it says.
    pause
    exit /b 1
)

REM ---- 3. Optional AI models ----------------------------------
echo [3/5] Downloading optional AI models ^(better faces/background^)...
python "%PROJECT_ROOT%\download_models.py" >> "%LOGFILE%" 2>&1

REM ---- 4. Build the standalone .exe ---------------------------
echo [4/5] Building LainjBulkPhotoCropper.exe ^(this takes a few minutes^)...
pyinstaller "%PROJECT_ROOT%\build\lainj.spec" --noconfirm --distpath "%PROJECT_ROOT%\dist" --workpath "%PROJECT_ROOT%\build\work" >> "%LOGFILE%" 2>&1

set "EXE_PATH=%PROJECT_ROOT%\dist\LainjBulkPhotoCropper\LainjBulkPhotoCropper.exe"
if not exist "%EXE_PATH%" (
    echo.
    echo Build finished, but the expected .exe wasn't found. The last part of the log:
    echo ----------------------------------------------------------
    powershell -NoProfile -Command "Get-Content -Tail 40 '%LOGFILE%'"
    echo ----------------------------------------------------------
    echo Full details were saved to: %LOGFILE%
    echo Please send me that file — it has the exact error.
    pause
    exit /b 1
)
echo         Build succeeded.

REM ---- 5. Create a Desktop shortcut you can just double-click -
echo [5/5] Creating a Desktop shortcut...
set VBS=%TEMP%\lainj_shortcut.vbs
> "%VBS%" echo Set oWS = WScript.CreateObject("WScript.Shell")
>> "%VBS%" echo sLinkFile = oWS.SpecialFolders("Desktop") ^& "\Lainj Bulk Photo Cropper.lnk"
>> "%VBS%" echo Set oLink = oWS.CreateShortcut(sLinkFile)
>> "%VBS%" echo oLink.TargetPath = "%EXE_PATH%"
>> "%VBS%" echo oLink.WorkingDirectory = "%PROJECT_ROOT%\dist\LainjBulkPhotoCropper"
>> "%VBS%" echo oLink.IconLocation = "%PROJECT_ROOT%\assets\logo.ico"
>> "%VBS%" echo oLink.Description = "Crop Smarter. Finish Faster."
>> "%VBS%" echo oLink.Save
cscript //nologo "%VBS%"
del "%VBS%"

echo.
echo ==========================================================
echo   Done! A "Lainj Bulk Photo Cropper" icon is now on your
echo   Desktop. Double-click it any time - this setup step
echo   never needs to run again.
echo ==========================================================
echo.
timeout /t 3 >nul
start "" "%EXE_PATH%"
exit /b 0
