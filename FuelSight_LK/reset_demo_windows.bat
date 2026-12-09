@echo off
setlocal
cd /d "%~dp0"
echo Stop the application before resetting. This deletes local demo stock, deliveries, sessions and audit history only.
choice /M "Reset demo database"
if errorlevel 2 exit /b 0
if exist data\demo.sqlite3 del data\demo.sqlite3
if exist data\demo.sqlite3-wal del data\demo.sqlite3-wal
if exist data\demo.sqlite3-shm del data\demo.sqlite3-shm
echo Restart FuelSight LK to create a fresh demo database.
pause
