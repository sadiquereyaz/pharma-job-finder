@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (echo Please run "1 - Setup (run once).bat" first. & pause & exit /b)
start "" ".venv\Scripts\pythonw.exe" -m jobfinder.server --open
