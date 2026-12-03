@echo off
chcp 65001 > nul
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\strann\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PYTHON_EXE%" (
    where py >nul 2>&1 && set "PYTHON_EXE=py" || set "PYTHON_EXE=python"
)

echo === Case 1: Test repository with cycles (max_depth = 4) ===
(
echo [settings]
echo package_name = A
echo repository_url = test_repo.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 4
) > temp_stage3.ini
%PYTHON_EXE% src\main.py temp_stage3.ini

echo.
echo === Case 2: Same test repository with limited depth (max_depth = 1) ===
(
echo [settings]
echo package_name = A
echo repository_url = test_repo.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 1
) > temp_stage3.ini
%PYTHON_EXE% src\main.py temp_stage3.ini

echo.
echo === Case 3: Self-cycle and mutual cycle in test repository ===
(
echo X: Y
echo Y: Z, Y
echo Z: X
) > temp_cycle_repo.txt
(
echo [settings]
echo package_name = X
echo repository_url = temp_cycle_repo.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 5
) > temp_stage3.ini
%PYTHON_EXE% src\main.py temp_stage3.ini

echo.
echo === Case 4: Real Cargo repository (serde 1.0.210, max_depth = 3) ===
%PYTHON_EXE% src\main.py config.ini

del temp_stage3.ini
del temp_cycle_repo.txt
pause