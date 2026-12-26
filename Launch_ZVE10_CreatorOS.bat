@echo off
setlocal
title ZVE10-CreatorOS Visual Studio v3
cd /d "%~dp0"
echo ================================================================
echo   ZVE10-CreatorOS Visual Studio v3  (Zero-Reflash Workbench)
echo   Starting local server at http://127.0.0.1:8765 ...
echo ================================================================
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m zve10_creator.cli web --open
) else (
    where uv >nul 2>nul
    if %errorlevel%==0 (
        uv run --with pillow zve10-creator web --open
    ) else (
        python -m zve10_creator.cli web --open
    )
)
pause
