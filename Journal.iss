[Setup]
AppName=Trade Journal
AppVersion=1.2
SetupIconFile=journal.ico
UninstallDisplayIcon={app}\journal.ico
DefaultDirName={localappdata}\Trade Journal
PrivilegesRequired=lowest
OutputDir=installers
OutputBaseFilename=JournalSetup
Compression=lzma
[Files]
Source: "journal.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\TradeJournal\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Excludes: "*.db"
Source: "installers\Journal.apk"; DestDir: "{app}"
[Icons]
Name: "{userdesktop}\Trade Journal"; Filename: "{app}\TradeJournal.exe"; IconFilename: "{app}\journal.ico"
Name: "{userprograms}\Trade Journal"; Filename: "{app}\TradeJournal.exe"; IconFilename: "{app}\journal.ico"
