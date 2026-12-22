@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3.12 -m venv .venv
if errorlevel 1 goto error
.venv\Scripts\python.exe -m pip install -r requirements-experiments.txt
if errorlevel 1 goto error
echo Инструменты измерений установлены. Команды повторного опыта приведены в материалах защиты.
pause
exit /b 0
:error
echo Установка не завершена. Проверьте Python 3.12 и подключение к интернету.
pause
exit /b 1
