@echo off
rem Kobo Robot - bir martalik o'rnatish (administrator huquqi kerak)
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ornatish.ps1"
pause
