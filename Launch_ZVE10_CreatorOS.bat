@echo off
chcp 65001 >nul
setlocal
title ZVE10-CreatorOS v4.1 - Foolproof All-in-One Personal Studio
cd /d "%~dp0"
echo ========================================================================
echo   ZVE10-CreatorOS v4.1 (All-in-One Foolproof Personal Edition)
echo   Zero-Brick · Read-Only SD · Sony ZV-E10 / ZV-E10 II Compatible
echo   Opening browser automatically at http://127.0.0.1:8765 ...
echo ========================================================================
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m zve10_creator.cli easy
) else (
    where uv >nul 2>nul
    if %errorlevel%==0 (
        uv run --with pillow zve10-creator easy
    ) else (
        python -m zve10_creator.cli easy
    )
)
pause
