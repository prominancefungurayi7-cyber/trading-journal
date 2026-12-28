[Setup]
AppName=Trade Journal
AppVersion=1.0
DefaultDirName={localappdata}\Trade Journal
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=JournalSetup
Compression=lzma
[Files]
Source: "dist\TradeJournal\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Excludes: "*.db"
Source: "Journal.apk"; DestDir: "{app}"
[Icons]
Name: "{userdesktop}\Trade Journal"; Filename: "{app}\TradeJournal.exe"
Name: "{userprograms}\Trade Journal"; Filename: "{app}\TradeJournal.exe"
