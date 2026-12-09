@echo off
cd /d "%~dp0"
echo Checking for a new version of Job Finder...
if not exist ".venv\Scripts\python.exe" (
  echo Job Finder is not set up yet. Run "1 - Setup (run once).bat" first.
  pause
  exit /b
)
".venv\Scripts\python.exe" -m jobfinder.updater
