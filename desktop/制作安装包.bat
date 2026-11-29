@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo   Cubby Tools 一键做安装包
echo   1. 先用 PyInstaller 打 exe
echo   2. 再用 Inno Setup 包成 Setup.exe
echo ==========================================
echo.

if not exist "dist\CubbyTools\CubbyTools.exe" (
  echo 没找到 dist\CubbyTools\CubbyTools.exe，先打包 exe...
  call "打包exe.bat"
  if not exist "dist\CubbyTools\CubbyTools.exe" (
    echo 打包失败，先解决上面的报错。
    pause
    exit /b
  )
)

set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if "%ISCC%"=="" (
  echo 没装 Inno Setup，正在用 winget 装...
  winget install --id JRSoftware.InnoSetup -e --accept-source-agreements --accept-package-agreements
  if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
)

if "%ISCC%"=="" (
  echo.
  echo 自动装失败，手动装一下：https://jrsoftware.org/isdl.php
  echo 装完再双击本文件。
  pause
  exit /b
)

echo 用 Inno Setup 编译安装包...
"%ISCC%" "installer\CubbyTools.iss"
if errorlevel 1 (
  echo 编译失败，看上面的报错。
  pause
  exit /b
)

echo.
echo 完成：Output\CubbyTools-Setup-1.0.0.exe
echo 直接双击就能安装，装完桌面有快捷方式。
pause
