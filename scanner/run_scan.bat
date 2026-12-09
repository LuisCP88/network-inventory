@echo off
rem ============================================================
rem  Network Inventory - escaneo programado (Task Scheduler)
rem  Carga las variables de ..\.env y ejecuta el agente.
rem ============================================================
setlocal
cd /d %~dp0

rem Cargar variables del .env (API_KEY, etc.)
for /f "usebackq eol=# tokens=1,2 delims==" %%A in ("..\.env") do set "%%A=%%B"

set "PATH=C:\Program Files (x86)\Nmap;%PATH%"
set "API_URL=http://13.61.174.72:8000"
set "SCAN_SUBNET=192.168.1.0/24"
rem -e eth0: evita el fallo de Npcap "not enough memory" al abrir lo0 (loopback)
set "NMAP_ARGS=-e eth0 -T4 -sV --top-ports 100"

echo %DATE% %TIME% - Inicio escaneo >> "%~dp0scan.log"
python agent.py >> "%~dp0scan.log" 2>&1
echo %DATE% %TIME% - Fin escaneo >> "%~dp0scan.log"
