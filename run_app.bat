@echo off
chcp 65001 > nul
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\strann\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PYTHON_EXE%" (
    where py >nul 2>&1 && set "PYTHON_EXE=py" || set "PYTHON_EXE=python"
)

echo === Running valid configuration ===
%PYTHON_EXE% src\main.py config.ini
pause