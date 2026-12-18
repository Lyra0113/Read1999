@echo off
cd /d "%~dp0"
title Read 1999
if not exist ".venv\installed.ok" goto install
if not exist ".venv\Scripts\pythonw.exe" goto install
start "" ".venv\Scripts\pythonw.exe" "%~dp0app\main.py"
exit /b

:install
chcp 65001 >nul
echo.
echo ==== 第一次运行：正在安装需要的组件 ====
echo 大约需要 3 到 10 分钟（要下载 200MB 左右），请不要关闭这个窗口。
echo.
python --version
if errorlevel 1 goto nopython
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo ok> ".venv\installed.ok"
echo.
echo 安装完成！正在启动……
start "" ".venv\Scripts\pythonw.exe" "%~dp0app\main.py"
exit /b

:nopython
echo 没找到 Python。请先到 https://www.python.org/downloads/ 安装 Python 3.10 或更新版本，
echo 安装时记得勾选「Add python.exe to PATH」，装好后再双击这个文件。
pause
exit /b

:fail
echo.
echo 安装失败了。请检查网络后重试；还不行的话，把这个窗口截图到 GitHub 项目页提 Issue。
pause
