@echo off
chcp 65001 > nul
cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\strann\AppData\Local\Programs\Python\Python39\python.exe"
if not exist "%PYTHON_EXE%" (
    where py >nul 2>&1 && set "PYTHON_EXE=py" || set "PYTHON_EXE=python"
)

echo === Test 1: Missing config file ===
%PYTHON_EXE% src\main.py missing.ini

echo.
echo === Test 2: Invalid package_name ===
(
echo [settings]
echo package_name =
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 1.0.210
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

echo.
echo === Test 3: Invalid repository_url ===
(
echo [settings]
echo package_name = serde
echo repository_url = not_a_valid_url
echo test_repo_mode = false
echo package_version = 1.0.210
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

echo.
echo === Test 4: Missing test repository file ===
(
echo [settings]
echo package_name = serde
echo repository_url = nonexistent_repo.txt
echo test_repo_mode = true
echo package_version = 1.0.210
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

echo.
echo === Test 5: Invalid max_depth ===
(
echo [settings]
echo package_name = serde
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 1.0.210
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = -5
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

echo.
echo === Test 6: Invalid output_image extension ===
(
echo [settings]
echo package_name = serde
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 1.0.210
echo output_image = graph.exe
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

echo.
echo === Test 7: Non-existent Cargo package or version ===
(
echo [settings]
echo package_name = nonexistent_crate_xyz_999
echo repository_url = https://crates.io
echo test_repo_mode = false
echo package_version = 99.99.99
echo output_image = graph.png
echo ascii_tree_mode = true
echo max_depth = 3
) > temp_bad.ini
%PYTHON_EXE% src\main.py temp_bad.ini

del temp_bad.ini
pause