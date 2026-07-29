@echo off
echo ========================================
echo   Build Douyin Monitor
echo ========================================
echo.

cd /d "%~dp0"

echo [1/4] Cleaning old build...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

echo [2/4] Compiling QRC resources...
pyrcc5 resources\resources.qrc -o resources\resources_rc.py
if errorlevel 1 (
    echo Failed to compile QRC!
    pause
    exit /b 1
)

echo [3/4] Converting icon PNG to ICO...
python -c "from PIL import Image; img = Image.open('resources/icons/favicon.png'); img.save('resources/icons/favicon.ico', format='ICO', sizes=[(256,256)])"
if errorlevel 1 (
    echo Failed to convert icon!
    pause
    exit /b 1
)

echo [4/4] Building executable...
pyinstaller douyin_toolkit.spec --clean
if errorlevel 1 (
    echo Build failed!
    pause
    exit /b 1
)

echo.
echo ========================================
echo   Build complete!
echo   Output: dist\douyin_toolkit.exe
echo ========================================
echo.
pause
