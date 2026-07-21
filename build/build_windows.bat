@echo off
REM Build the Windows .exe for Lainj Bulk Photo Cropper.
REM Run this FROM WINDOWS, from the project root folder (double-click it,
REM or run it from a Command Prompt opened in this folder).

echo === Lainj Bulk Photo Cropper - Windows build ===

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found on PATH. Install Python 3.10-3.12 from
    echo https://www.python.org/downloads/ and check "Add python.exe to PATH"
    echo during setup, then run this script again.
    pause
    exit /b 1
)

echo.
echo [1/4] Creating a virtual environment (.venv)...
python -m venv .venv
call .venv\Scripts\activate.bat

echo.
echo [2/4] Installing dependencies (this can take a few minutes)...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo [3/4] Downloading optional AI models (face landmarks + background removal)...
python download_models.py

echo.
echo [4/4] Building LainjBulkPhotoCropper.exe with PyInstaller...
pyinstaller build\lainj.spec --noconfirm --distpath dist --workpath build\work

echo.
if exist dist\LainjBulkPhotoCropper\LainjBulkPhotoCropper.exe (
    echo SUCCESS. Your app is at: dist\LainjBulkPhotoCropper\LainjBulkPhotoCropper.exe
    echo Copy the whole "dist\LainjBulkPhotoCropper" folder to any Windows PC to run it there.
) else (
    echo Build finished, but the expected .exe wasn't found — check the log above for errors.
)
pause
