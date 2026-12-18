@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto pythonexe
py -3 -m venv .venv
if errorlevel 1 goto failed
goto deps
:pythonexe
where python >nul 2>nul
if errorlevel 1 goto nopy
python -m venv .venv
if errorlevel 1 goto failed
:deps
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 goto nopy
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" verify_local.py
if errorlevel 1 goto failed
echo.
echo Finished. Find local_run.json in the newest folder under runs.
pause
exit /b 0
:nopy
echo Please install Python 3.10 or later from https://www.python.org/downloads/windows/
:failed
echo.
echo The check did not finish. See the message above.
pause
exit /b 1
