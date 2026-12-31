; Builds Sunday_Control_Setup.exe from dist\Sunday_Control (build the app first: python build\build.py)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{B6E1C5E2-6F0B-4B8E-9D2A-5A3C1E7D9F10}
AppName=Sunday Control
AppVersion={#AppVersion}
AppPublisher=Oladapo Adeniji
AppPublisherURL=https://github.com/Oladapo04/Sunday-Control
AppCopyright=Copyright (C) Oladapo Adeniji
VersionInfoCompany=Oladapo Adeniji
VersionInfoDescription=Sunday Control setup
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\Sunday Control
DefaultGroupName=Sunday Control
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\Sunday_Control.exe
SetupIconFile=..\src\sunday_control.ico
OutputDir=..\dist
OutputBaseFilename=Sunday_Control_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Put a Sunday Control shortcut on the desktop"

[Files]
Source: "..\dist\Sunday_Control\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Sunday Control"; Filename: "{app}\Sunday_Control.exe"
Name: "{group}\Sunday Control (safe graphics)"; Filename: "{app}\Sunday_Control.exe"; Parameters: "--safe-graphics"
Name: "{group}\Sunday Control (browser window)"; Filename: "{app}\Sunday_Control.exe"; Parameters: "--browser"
Name: "{autodesktop}\Sunday Control"; Filename: "{app}\Sunday_Control.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Sunday_Control.exe"; Description: "Start Sunday Control"; Flags: nowait postinstall
