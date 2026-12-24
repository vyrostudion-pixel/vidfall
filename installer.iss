; Windows installer. Installs for the current user, so it needs no administrator password.
[Setup]
AppId={{6B0E5C1D-3A54-4B0B-9D0F-5C8E6A2F41D7}
AppName=Go Downloader
AppVersion={#Version}
DefaultDirName={autopf}\Go Downloader
DefaultGroupName=Go Downloader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=app\icon.ico
UninstallDisplayIcon={app}\Go Downloader.exe
OutputDir=dist
OutputBaseFilename=GoDownloader-Windows
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "Add a shortcut to the desktop"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Go Downloader\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Go Downloader"; Filename: "{app}\Go Downloader.exe"
Name: "{autodesktop}\Go Downloader"; Filename: "{app}\Go Downloader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Go Downloader.exe"; Description: "Open Go Downloader"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Go Downloader"
