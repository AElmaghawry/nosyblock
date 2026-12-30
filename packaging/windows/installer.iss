; Per-user installer: no admin rights needed. Built by build.ps1.
[Setup]
AppId=io.github.aelmaghawry.NosyBlock
AppName=NosyBlock
AppVersion={#AppVersion}
AppPublisher=AElmaghawry
AppPublisherURL=https://github.com/AElmaghawry/nosyblock
DefaultDirName={autopf}\NosyBlock
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
OutputDir=..\..\dist
OutputBaseFilename=NosyBlock-Setup-{#AppVersion}
SetupIconFile=..\..\data\nosyblock.ico
UninstallDisplayIcon={app}\NosyBlock.exe
; PrepareToInstall below closes the running copy itself
CloseApplications=no

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\NosyBlock\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"

[Icons]
Name: "{autoprograms}\NosyBlock"; Filename: "{app}\NosyBlock.exe"; Parameters: "--settings"

[Run]
Filename: "{app}\NosyBlock.exe"; Parameters: "--settings"; Description: "Open NosyBlock"; Flags: nowait postinstall skipifsilent

[Code]
{ --quit returns only after the running copy is gone, so no file is locked. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\NosyBlock.exe')) then
    if not Exec(ExpandConstant('{app}\NosyBlock.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
      Result := 'NosyBlock is still running. Quit it from its tray icon, then try again.';
end;

{ Also stops the running copy. Before any file is removed, and with a way out if it fails. }
function InitializeUninstall(): Boolean;
var
  Code: Integer;
begin
  Result := Exec(ExpandConstant('{app}\NosyBlock.exe'), '--remove-integration', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
  if not Result then
    Result := SuppressibleMsgBox('NosyBlock could not be stopped. Uninstall anyway?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
end;
