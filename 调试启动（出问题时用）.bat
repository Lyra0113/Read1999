@echo off
cd /d "%~dp0"
title Read 1999 debug
if not exist ".venv\Scripts\python.exe" goto noinstall
".venv\Scripts\python.exe" "%~dp0app\main.py"
chcp 65001 >nul
echo.
echo 程序已退出。如果上面有红字或 Traceback 错误信息，可以截图到 GitHub 项目页提 Issue。
pause
exit /b

:noinstall
chcp 65001 >nul
echo 还没安装，请先双击「启动 Read1999.bat」。
pause
