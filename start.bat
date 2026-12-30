@echo off
rem Double-click to start the Touchline Lab dashboard + Ctrl+Alt+T capture hotkey.
rem Keep this window open while you play; close it to stop.
cd /d "%~dp0"
title Touchline Lab
".venv\Scripts\python.exe" run.py
pause
