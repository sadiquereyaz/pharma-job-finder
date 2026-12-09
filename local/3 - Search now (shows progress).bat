@echo off
cd /d "%~dp0"
echo Searching careers sites... this window shows what happens. It takes 10-20 minutes.
".venv\Scripts\python.exe" -m jobfinder.collect
pause
