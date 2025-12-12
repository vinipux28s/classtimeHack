; installer.iss
[Setup]
AppName=ClasstimeHack
AppVersion=1.0.0
AppPublisher=vinipux28
DefaultDirName={autopf}\ClasstimeHack
DefaultGroupName=ClasstimeHack
OutputBaseFilename=ClasstimeHack-1.0.0-setup
Compression=lzma
SolidCompression=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Default checked: adds app install folder to user's PATH
Name: "addtopath"; Description: "Add ClasstimeHack to PATH (recommended)"

[Files]
; The EXE from pyinstaller:
Source: "dist\classtime_hack.exe"; DestDir: "{app}"; Flags: ignoreversion
; Add docs and license:
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\ClasstimeHack"; Filename: "{app}\classtime_hack.exe"

[Run]
Filename: "{app}\classtime_hack.exe"; Description: "Run ClasstimeHack"; Flags: nowait postinstall skipifsilent

[Code]
const
  WM_SETTINGCHANGE = $1A;
  SMTO_ABORTIFHUNG = $0002;

function SendMessageTimeout(hWnd: LongWord; Msg: LongWord; wParam: LongWord; lParam: string; fuFlags: LongWord; uTimeout: LongWord; var pdwResult: LongWord): LongWord;
  external 'SendMessageTimeoutW@user32.dll stdcall';

procedure RefreshEnvironment;
var
  Dummy: DWORD;
begin
  // Notify the system that environment variables changed
  // Use string literal for lParam (PChar) and broadcast message
  SendMessageTimeout($FFFF, WM_SETTINGCHANGE, 0, 'Environment', SMTO_ABORTIFHUNG, 5000, Dummy);
end;

procedure SplitToList(const S: string; List: TStringList);
var
  i, start: Integer;
  token: string;
begin
  List.Clear;
  // Simple split on ';' without relying on PChar/ExtractStrings to avoid
  // compatibility issues with different Inno Setup versions.
  start := 1;
  for i := 1 to Length(S) do
  begin
    if S[i] = ';' then
    begin
      token := Trim(Copy(S, start, i - start));
      if token <> '' then List.Add(token);
      start := i + 1;
    end;
  end;
  if start <= Length(S) then
  begin
    token := Trim(Copy(S, start, MaxInt));
    if token <> '' then List.Add(token);
  end;
end;

function AddPathToUserEnv(const NewPath: string): Boolean;
var
  S: string;
  L: TStringList;
  i: Integer;
begin
  Result := False;
  if RegQueryStringValue(HKCU, 'Environment', 'Path', S) then
  begin
    L := TStringList.Create;
    try
      SplitToList(S, L);
      for i := 0 to L.Count - 1 do
        if CompareText(Trim(L[i]), NewPath) = 0 then
          Exit; // already present (Result is False)
      if S = '' then
        S := NewPath
      else
        S := S + ';' + NewPath;
      RegWriteStringValue(HKCU, 'Environment', 'Path', S);
      RefreshEnvironment;
      Result := True;
    finally
      L.Free;
    end;
  end
  else
  begin
    RegWriteStringValue(HKCU, 'Environment', 'Path', NewPath);
    RefreshEnvironment;
    Result := True;
  end;
end;

procedure RemovePathFromUserEnv(const ToRemove: string);
var
  S, NewS: string;
  L: TStringList;
  i: Integer;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', S) then
    Exit;
  L := TStringList.Create;
  try
    SplitToList(S, L);
    for i := L.Count - 1 downto 0 do
      if CompareText(Trim(L[i]), ToRemove) = 0 then
        L.Delete(i);
    NewS := '';
    for i := 0 to L.Count - 1 do
    begin
      if NewS = '' then NewS := L[i]
      else NewS := NewS + ';' + L[i];
    end;
    RegWriteStringValue(HKCU, 'Environment', 'Path', NewS);
    RefreshEnvironment;
  finally
    L.Free;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if IsTaskSelected('addtopath') then
    begin
      if AddPathToUserEnv(ExpandConstant('{app}')) then
      begin
        // write a marker so uninstall knows we added the PATH entry
        RegWriteStringValue(HKCU, 'Software\ClasstimeHack', 'AddedToPath', '1');
        MsgBox('ClasstimeHack directory added to your PATH. You may need to restart any open terminal windows for the change to take effect.', mbInformation, MB_OK);
      end
      else
      begin
        // PATH already contained the entry; do not set marker
        MsgBox('ClasstimeHack directory already appears in your PATH. No changes were made.', mbInformation, MB_OK);
      end;
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  marker: string;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    // Remove the app path from user PATH if we added it
    if RegQueryStringValue(HKCU, 'Software\ClasstimeHack', 'AddedToPath', marker) then
    begin
      if marker = '1' then
      begin
        RemovePathFromUserEnv(ExpandConstant('{app}'));
        // remove the marker
        RegDeleteValue(HKCU, 'Software\ClasstimeHack', 'AddedToPath');
      end;
    end;
  end;
end;