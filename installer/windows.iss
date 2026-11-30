#ifndef AppVersion
  #define AppVersion "3.1.0"
#endif
[Setup]
AppId={{829601B0-EB78-4E22-9D9C-4F06CF09A0D1}
AppName=Image Segment Tool 3.0
AppVersion={#AppVersion}
AppPublisher=bangcyrae9AI
AppPublisherURL=https://github.com/bangcyrae9AI/image-segment-tool
DefaultDirName={localappdata}\Programs\Image Segment Tool 3.0
DefaultGroupName=Image Segment Tool 3.0
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=Image-Segment-Tool-{#AppVersion}-Windows-x64-Setup
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\Image Segment Tool 3.0.exe
CloseApplications=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "바탕 화면 바로 가기 만들기"; Flags: unchecked

[Files]
Source: "..\release\portable\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Image Segment Tool 3.0"; Filename: "{app}\Image Segment Tool 3.0.exe"
Name: "{autodesktop}\Image Segment Tool 3.0"; Filename: "{app}\Image Segment Tool 3.0.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Image Segment Tool 3.0.exe"; Description: "Image Segment Tool 3.0 실행"; Flags: nowait postinstall skipifsilent
