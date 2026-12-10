@echo off
rem ============================================================
rem  Network Inventory - ChatOps Bot (Task Scheduler)
rem  Carga las variables de ..\.env y ejecuta el bot.
rem ============================================================
setlocal
cd /d %~dp0

for /f "usebackq eol=# tokens=1,2 delims==" %%A in ("..\.env") do set "%%A=%%B"

if not defined API_URL set "API_URL=http://13.61.174.72:8000"
if not defined AWS_INSTANCE_ID set "AWS_INSTANCE_ID=i-0ef7d4fc556bf6f82"
if not defined AWS_REGION set "AWS_REGION=eu-north-1"
if not defined AWS_CLI set "AWS_CLI=C:\Program Files\Amazon\AWSCLIV2\aws.exe"

echo %DATE% %TIME% - Inicio ChatOps >> "%~dp0chatops.log"
python bot.py >> "%~dp0chatops.log" 2>&1
set "BOT_EXIT=%ERRORLEVEL%"
echo %DATE% %TIME% - ChatOps detenido >> "%~dp0chatops.log"
exit /b %BOT_EXIT%
