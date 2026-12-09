@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run setup_windows.bat first.
 pause
 exit /b 1
)
echo Stop the running app before retraining. Research files will be overwritten by regenerated outputs.
".venv\Scripts\python.exe" backend\research.py
if errorlevel 1 echo Training failed. Check the error above.
pause
