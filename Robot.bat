@echo off
title Kobo Robot
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Avval Ornatish.bat ni ishga tushiring.
  pause
  exit /b
)
".venv\Scripts\python.exe" run.py
pause
