@echo off
setlocal
set "DOOMBOT_ENV_FILE=%LOCALAPPDATA%\DoomBot\.env"
set "WSLENV=DOOMBOT_ENV_FILE/p:%WSLENV%"
cd /d "%~dp0"
wsl.exe -d Ubuntu -u doombot -- bash ./iniciar_wsl.sh
if errorlevel 1 pause
