@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
python --version >nul 2>&1 || set PY=py -3
if not exist .venv (
  %PY% -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
python main.py
echo.
pause
