#define MyAppName "JS PC Control"
#define MyAppExeName "jspccontrol.exe"
#define MyAppVersion "1.0"

[Setup]
AppId={{JS-PC-CONTROL}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName=D:\JS PC CONTROL
DisableDirPage=no
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=JS_PC_Control_Setup
SetupIconFile=Resources\Images\icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; Main EXE
Source: "dist\jspccontrol.exe"; DestDir: "{app}"; Flags: ignoreversion

; Resources
Source: "Resources\*"; DestDir: "{app}\Resources"; Flags: recursesubdirs createallsubdirs

; JSON + guide
Source: "bot_settings.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "bot_state.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "guide.pdf"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userdesktop}\JS PC Control"; Filename: "{app}\jspccontrol.exe"; IconFilename: "{app}\Resources\Images\icon.ico"

[Run]
Filename: "{app}\jspccontrol.exe"; Description: "Launch JS PC Control"; Flags: nowait postinstall skipifsilent
