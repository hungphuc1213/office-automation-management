@echo off
cd /d "%~dp0"
if "%PORT%"=="" set "PORT=8000"
if not exist .venv (
  echo [AI Office] Tao moi truong Python...
  python -m venv .venv
)
rem Dung "python -m pip" thay vi pip.exe (pip.exe co the bi Device Guard chan)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo [AI Office] Cai bang moi truong ao that bai, thu cai vao Python he thong...
  python -m pip install --user -q -r requirements.txt
  echo [AI Office] API dang chay tai http://127.0.0.1:%PORT%
  python -m aioffice.main
) else (
  echo [AI Office] API dang chay tai http://127.0.0.1:%PORT%
  .venv\Scripts\python.exe -m aioffice.main
)
pause
