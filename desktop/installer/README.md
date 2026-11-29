# Windows 安装包

## 推荐：GitHub Actions

`.github/workflows/build-windows.yml` 会在 Windows runner 上用 PyInstaller + Inno Setup
生成 `CubbyTools-Setup.exe`，并上传到 Release。Release 里的文件名固定为
`CubbyTools-Setup.exe`，主站下载按钮直接指向它。

## 备用：便携 Python + NSIS（可在 Linux 上生成）

如果不想用 PyInstaller，可以用“绿色 Python 运行时 + NSIS”方案：

1. 下载 `python-3.8.10-embed-amd64.zip` 解压到 `runtime/`；
2. `pip download --platform win_amd64 --python-version 38 --abi cp38` 下载
   `PyQt5==5.15.11`、`PyQt5-Qt5`、`PyQt5-sip`、`PyQtWebEngine==5.15.7`、`PyQtWebEngine-Qt5`，
   解压到 `app/vendor/`；
3. 拷贝 `main.py`、`pages/`、`assets/` 到 `app/`；
4. 在 `runtime/python38._pth` 写：
   ```
   python38.zip
   .
   ..\app
   ..\app\vendor
   import site
   ```
5. 安装 NSIS，执行：
   ```
   makensis CubbyTools-Portable.nsi
   ```

生成的 `CubbyTools-Setup.exe` 约 86MB，安装到 `%LOCALAPPDATA%\Programs\Cubby Tools`，
不需要管理员权限。
