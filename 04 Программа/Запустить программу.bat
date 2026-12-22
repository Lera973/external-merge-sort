@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3.12 -m src.app
if errorlevel 1 (
 echo Не удалось запустить программу. Установите Python 3.12 с компонентом Python Launcher.
 pause
)
