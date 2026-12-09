@echo off
setlocal
cd /d "%~dp0"
echo [AI Office] Dong cac cua so AI Office cu (neu con)...
taskkill /FI "WINDOWTITLE eq AI Office API*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq AI Office Web*" /T /F >nul 2>&1
python "%~dp0scripts\stop_old.py"
timeout /t 2 >nul
echo [AI Office] Tim cong trong...
for /f "tokens=1,2 delims==" %%a in ('python "%~dp0scripts\pick_ports.py"') do set "%%a=%%b"
if "%API_PORT%"=="" (
  echo [AI Office] Khong chay duoc Python. Kiem tra lenh: python --version
  pause
  exit /b 1
)
set "PORT=%API_PORT%"
set "API_URL=http://127.0.0.1:%API_PORT%"
echo [AI Office] Dia chi app: http://127.0.0.1:%WEB_PORT%   (API noi bo: %API_PORT%)
start "AI Office API" "%~dp0apps\api\run-api.bat"
start "AI Office Web" "%~dp0apps\web\run-web.bat"
echo Trinh duyet se mo sau 25 giay. Lan dau co the lau hon vi phai cai thu vien.
timeout /t 25 >nul
start "" "http://127.0.0.1:%WEB_PORT%"
endlocal
