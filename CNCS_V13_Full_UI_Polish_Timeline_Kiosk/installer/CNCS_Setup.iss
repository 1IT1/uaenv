#define MyAppName "CNCS Naval Command System"
#define MyAppVersion "V4 Branded Edition"
#define MyAppPublisher "Humaid Alkaabi"
#define MyAppExeName "CNCS_V4_Branded.exe"

[Setup]
AppId={{C1B6B08A-2E98-4D26-BC7F-702CA3B53F17}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\CNCS Naval Command System
DefaultGroupName=CNCS Naval Command System
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=CNCS_Setup_V4
SetupIconFile=..\static\branding\cncs_logo.ico
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\static\branding\cncs_logo.svg"; DestDir: "{app}\branding"; Flags: ignoreversion

[Icons]
Name: "{group}\CNCS Naval Command System"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\CNCS Naval Command System"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch CNCS Naval Command System"; Flags: nowait postinstall skipifsilent
