@echo off
cd /d "%~dp0"
set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
set PYTHONUTF8=1
"%PY%" desktop3.py
if not errorlevel 1 exit /b
:fail
pause
