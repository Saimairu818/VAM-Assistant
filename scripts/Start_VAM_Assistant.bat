@echo off
title VAM Assistant
set "PROJ_DIR=%~dp0.."
powershell -NoProfile -Command "if (-not (Test-NetConnection -ComputerName 127.0.0.1 -Port 8765 -InformationLevel Quiet -WarningAction SilentlyContinue)) { Start-Process -FilePath 'python' -ArgumentList '\"%PROJ_DIR%\src\server.py\"' -WindowStyle Minimized; Start-Sleep -Milliseconds 900 }"
start "" "http://127.0.0.1:8765"
