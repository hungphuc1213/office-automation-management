@echo off
cd /d "%~dp0"
if "%WEB_PORT%"=="" set "WEB_PORT=3210"
if "%API_URL%"=="" set "API_URL=http://127.0.0.1:8000"
if not exist node_modules (
  echo [AI Office] Cai thu vien web lan dau, mat 1-3 phut...
  call npm install
)
echo [AI Office] Mo app tai http://127.0.0.1:%WEB_PORT%  (API: %API_URL%)
call npm run dev -- -H 127.0.0.1 -p %WEB_PORT%
pause
