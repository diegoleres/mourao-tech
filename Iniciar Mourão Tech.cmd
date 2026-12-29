@echo off
rem Mourao Tech - sempre executa como administrador (UAC)
cd /d "%~dp0"
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw -m mourao_tech
) else (
  start "" pyw -3 -m mourao_tech
)
