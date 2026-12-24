; Windows installer. Installs for the current user, so it needs no administrator password.
[Setup]
AppId={{6B0E5C1D-3A54-4B0B-9D0F-5C8E6A2F41D7}
AppName=Vidfall
AppVersion={#Version}
DefaultDirName={autopf}\Vidfall
DefaultGroupName=Vidfall
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
SetupIconFile=app\icon.ico
UninstallDisplayIcon={app}\Vidfall.exe
OutputDir=dist
OutputBaseFilename=Vidfall-Windows
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=yes

[Tasks]
Name: desktopicon; Description: "Add a shortcut to the desktop"

[InstallDelete]
; Version 1.0 was called Go Downloader. Remove what it left behind.
Type: files; Name: "{autoprograms}\Go Downloader.lnk"
Type: files; Name: "{autodesktop}\Go Downloader.lnk"; Check: OldVersionInstalled
Type: filesandordirs; Name: "{localappdata}\Go Downloader"
Type: files; Name: "{app}\Go Downloader.exe"
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Vidfall\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Vidfall"; Filename: "{app}\Vidfall.exe"
Name: "{autodesktop}\Vidfall"; Filename: "{app}\Vidfall.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Vidfall.exe"; Description: "Open Vidfall"; Flags: nowait postinstall skipifsilent

[Code]
function OldVersionInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\Go Downloader.exe'));
end;

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\Vidfall"
