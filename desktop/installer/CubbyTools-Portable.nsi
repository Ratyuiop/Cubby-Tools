Unicode true
SetCompressor /SOLID lzma
Name "Cubby Tools"
OutFile "CubbyTools-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\Cubby Tools"
InstallDirRegKey HKCU "Software\CubbyTools" "InstallDir"
RequestExecutionLevel user
BrandingText "Cubby Tools · 本地工具箱"
VIProductVersion "1.0.0.0"
VIAddVersionKey /LANG=2052 "ProductName" "Cubby Tools"
VIAddVersionKey /LANG=2052 "FileDescription" "Cubby Tools 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion" "1.0.0.0"
VIAddVersionKey /LANG=2052 "LegalCopyright" "Cubby Tools"

!include "MUI2.nsh"
!define MUI_ABORTWARNING
!define MUI_ICON "payload\app\assets\icon.ico"
!define MUI_UNICON "payload\app\assets\icon.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Cubby Tools.lnk"

!define MUI_FINISHPAGE_RUN_TEXT "现在打开 Cubby Tools"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

Section "Cubby Tools" SecMain
  SetOutPath "$INSTDIR"
  File /r "payload\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  CreateDirectory "$SMPROGRAMS\Cubby Tools"
  CreateShortCut "$SMPROGRAMS\Cubby Tools\Cubby Tools.lnk" "$INSTDIR\runtime\pythonw.exe" '"$INSTDIR\app\main.py"' "$INSTDIR\app\assets\icon.ico" 0 SW_SHOWNORMAL
  CreateShortCut "$INSTDIR\Cubby Tools.lnk" "$INSTDIR\runtime\pythonw.exe" '"$INSTDIR\app\main.py"' "$INSTDIR\app\assets\icon.ico" 0 SW_SHOWNORMAL
  CreateShortCut "$DESKTOP\Cubby Tools.lnk" "$INSTDIR\runtime\pythonw.exe" '"$INSTDIR\app\main.py"' "$INSTDIR\app\assets\icon.ico" 0 SW_SHOWNORMAL

  WriteRegStr HKCU "Software\CubbyTools" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "DisplayName" "Cubby Tools"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "DisplayVersion" "1.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "DisplayIcon" "$INSTDIR\app\assets\icon.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools" "NoRepair" 1
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\Cubby Tools.lnk"
  Delete "$SMPROGRAMS\Cubby Tools\Cubby Tools.lnk"
  RMDir "$SMPROGRAMS\Cubby Tools"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CubbyTools"
  DeleteRegKey HKCU "Software\CubbyTools"
  RMDir /r "$INSTDIR"
SectionEnd
