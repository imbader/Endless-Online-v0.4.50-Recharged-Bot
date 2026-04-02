@echo off
setlocal
REM Run from repo root (double-click this file, or run from any folder via full path to this .bat).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\copy_public_release.ps1" %*
if errorlevel 1 pause
endlocal
