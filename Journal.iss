[Setup]
AppName=Trade Journal
AppVersion=1.1
DefaultDirName={localappdata}\Trade Journal
PrivilegesRequired=lowest
OutputDir=installers
OutputBaseFilename=JournalSetup
Compression=lzma
[Files]
Source: "dist\TradeJournal\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Excludes: "*.db"
Source: "installers\Journal.apk"; DestDir: "{app}"
[Icons]
Name: "{userdesktop}\Trade Journal"; Filename: "{app}\TradeJournal.exe"
Name: "{userprograms}\Trade Journal"; Filename: "{app}\TradeJournal.exe"
