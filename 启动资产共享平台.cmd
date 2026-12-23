@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0启动试验版服务.ps1"
start "资产共享平台" "http://127.0.0.1:8787/"
endlocal
