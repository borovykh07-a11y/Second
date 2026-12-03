@echo off
chcp 65001 > nul
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\strann\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PYTHON_EXE%" (
    where py >nul 2>&1 && set "PYTHON_EXE=py" || set "PYTHON_EXE=python"
)

echo === Package 1: serde (1.0.210) ===
(
echo [settings]
echo package_name = serde
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 1.0.210
echo output_image = graph_serde.png
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_stage5.ini
%PYTHON_EXE% src\main.py temp_stage5.ini

echo.
echo === Package 2: rand (0.8.5) ===
(
echo [settings]
echo package_name = rand
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 0.8.5
echo output_image = graph_rand.png
echo ascii_tree_mode = true
echo max_depth = 2
) > temp_stage5.ini
%PYTHON_EXE% src\main.py temp_stage5.ini

echo.
echo === Package 3: anyhow (1.0.89) ===
(
echo [settings]
echo package_name = anyhow
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 1.0.89
echo output_image = graph_anyhow.png
echo ascii_tree_mode = true
echo max_depth = 2
) > temp_stage5.ini
%PYTHON_EXE% src\main.py temp_stage5.ini

del temp_stage5.ini
pause