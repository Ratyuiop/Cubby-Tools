@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/3] 安装打包工具 PyInstaller 5.13.2（对老电脑更友好）
python -m pip install pyinstaller==5.13.2 -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
  echo PyInstaller 装失败，检查网络。
  pause
  exit /b
)

echo [2/3] 打包中，第一次会慢一点...
pyinstaller --noconfirm --windowed --name CubbyTools --icon assets\icon.ico --add-data "pages;pages" main.py
if errorlevel 1 (
  echo 打包失败，看上面的报错。
  pause
  exit /b
)

echo [3/3] 压成 zip（方便传到 GitHub Release）
if exist CubbyTools-Windows.zip del CubbyTools-Windows.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist\CubbyTools' -DestinationPath 'CubbyTools-Windows.zip' -Force"

echo.
echo 完成：
echo   程序目录：dist\CubbyTools\CubbyTools.exe
echo   发布压缩包：CubbyTools-Windows.zip
echo.
echo 把 CubbyTools-Windows.zip 传到 GitHub Release，文件名别改，
echo 下载直链就是 releases/latest/download/CubbyTools-Windows.zip
pause
