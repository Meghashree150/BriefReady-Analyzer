@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m flask --app app:create_app db upgrade
if errorlevel 1 goto error
".venv\Scripts\python.exe" serve.py
goto end
:error
echo Setup failed. Check Python and your internet connection.
pause
exit /b 1
:end
endlocal

