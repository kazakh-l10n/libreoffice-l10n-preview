@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHON=python"
if exist "%USERPROFILE%\venv-po\Scripts\python.exe" set "PYTHON=%USERPROFILE%\venv-po\Scripts\python.exe"
if defined VIRTUAL_ENV if exist "%VIRTUAL_ENV%\Scripts\python.exe" set "PYTHON=%VIRTUAL_ENV%\Scripts\python.exe"
"%PYTHON%" preview_gui.py
if errorlevel 1 (
    echo Check that Python with Tkinter is installed.
    pause
    exit /b 1
)
