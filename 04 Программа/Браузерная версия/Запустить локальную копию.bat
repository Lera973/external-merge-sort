@echo off
chcp 65001 >nul
cd /d "%~dp0Исходный код"
echo Локальная копия браузерной версии. Для остановки нажмите Ctrl+C.
start "" "http://127.0.0.1:8786/"
py -3 -m http.server 8786 --bind 127.0.0.1
pause
