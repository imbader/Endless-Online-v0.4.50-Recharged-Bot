@echo off
setlocal
cd /d "%~dp0"
set "NSBOT_WIN_PRIORITY=high"
py -3.11 "%~dp0eo_launcher.py"
if errorlevel 1 pause
endlocal
