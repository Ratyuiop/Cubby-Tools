@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Cubby Tools 桌面版

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo 没找到 Python。
  echo 先装 Python 3.8 64 位，安装第一步一定勾选 "Add Python 3.8 to PATH"。
  echo 下载地址：https://www.python.org/downloads/release/python-3810/
  echo.
  pause
  exit /b
)

python -c "import PyQt5.QtWebEngineWidgets" >nul 2>nul
if errorlevel 1 (
  echo 第一次运行，正在装依赖（约 100MB，等几分钟）...
  python -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple
  python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
  if errorlevel 1 (
    echo 装依赖失败，检查网络后重试。
    pause
    exit /b
  )
)

python main.py
if errorlevel 1 pause
