; Cubby Tools 安装包脚本（Inno Setup 6）
; 用法：先跑 ..\打包exe.bat 生成 dist\CubbyTools，
;       再用 Inno Setup 打开本文件按 F9，或双击 ..\制作安装包.bat。
; 架构：ISCC.exe /DMyArch=x86 或 /DMyArch=x64（默认 x64）。

#ifndef MyArch
  #define MyArch "x64"
#endif
#define MyAppName "Cubby Tools"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Cubby Tools"
#define MyAppExeName "CubbyTools.exe"

[Setup]
AppId={{8E1B7C3A-5D2F-4A6B-9C81-3F0D2E7A4B55}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Cubby Tools
DefaultGroupName=Cubby Tools
DisableProgramGroupPage=yes
; 装到当前用户目录，不需要管理员权限，机房/学校电脑也能装
PrivilegesRequired=lowest
OutputDir=..\Output
OutputBaseFilename=CubbyTools-Setup-{#MyArch}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
#if MyArch == "x86"
ArchitecturesAllowed=x86 x64
#else
ArchitecturesAllowed=x64
#endif
MinVersion=6.1
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"; Flags: checkedonce

[Files]
; 整个 PyInstaller 产物目录，包含 exe、Qt 运行库、pages（主站+10 个工具）
Source: "..\dist\CubbyTools\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Cubby Tools"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 Cubby Tools"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Cubby Tools"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即运行 Cubby Tools"; Flags: nowait postinstall skipifsilent
