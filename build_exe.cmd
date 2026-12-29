@echo off
cd /d "%~dp0"
echo === Mourao Tech - build do executavel ===
python -m pip install --upgrade pyinstaller
if errorlevel 1 goto :err
python tools\make_icon.py
python -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin --name "Mourao Tech" ^
  --icon "assets\mourao_tech.ico" ^
  --version-file "tools\version_info.txt" ^
  --add-data "assets\mourao_tech.ico;assets" ^
  run_mourao_tech.py
if errorlevel 1 goto :err
echo.
echo OK! Executavel gerado em: dist\Mourao Tech.exe (solicita administrador ao abrir)
goto :eof
:err
echo.
echo Falha no build. Verifique as mensagens acima.
exit /b 1
