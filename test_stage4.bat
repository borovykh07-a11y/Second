@echo off
chcp 65001 > nul
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\strann\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PYTHON_EXE%" (
    where py >nul 2>&1 && set "PYTHON_EXE=py" || set "PYTHON_EXE=python"
)

echo === Case 1: Diamond dependency graph in test repository ===
(
echo A: B, C
echo B: D
echo C: D, E
echo D:
echo E:
) > temp_diamond.txt
(
echo [settings]
echo package_name = A
echo repository_url = temp_diamond.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 4
) > temp_stage4.ini
%PYTHON_EXE% src\main.py temp_stage4.ini

echo.
echo === Case 2: Linear chain with max_depth = 2 ===
(
echo P: Q
echo Q: R
echo R: S
echo S:
) > temp_chain.txt
(
echo [settings]
echo package_name = P
echo repository_url = temp_chain.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 2
) > temp_stage4.ini
%PYTHON_EXE% src\main.py temp_stage4.ini

echo.
echo === Case 3: Cyclic dependencies in test_repo.txt ===
(
echo [settings]
echo package_name = A
echo repository_url = test_repo.txt
echo test_repo_mode = true
echo package_version = 1.0.0
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 4
) > temp_stage4.ini
%PYTHON_EXE% src\main.py temp_stage4.ini

echo.
echo === Case 4: Real Cargo package (serde 1.0.210) ===
%PYTHON_EXE% src\main.py config.ini

del temp_diamond.txt
del temp_chain.txt
del temp_stage4.ini
pause