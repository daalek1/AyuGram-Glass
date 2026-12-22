; Offline, per-user installer. This template is copied next to a fixed,
; allowlisted stage by package-release.ps1. No command fetches a payload.
#define Product "AyuGram ChatProfileGlass"
#define ProductId "773B276C-B875-4BE7-A248-AA229AFC517A"
#define ProductExe "ChatProfileGlass.exe"
#define Profile "{app}\TelegramForcePortable"

[Setup]
AppId={{{#ProductId}}
AppName={#Product}
AppVersion=7.2.9
AppVerName={#Product} 7.2.9
AppPublisher=ChatProfileGlass (unofficial build)
DefaultDirName={localappdata}\Programs\AyuGram ChatProfileGlass
DefaultGroupName={#Product}
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#ProductExe}
OutputDir=out
OutputBaseFilename=AyuGram-ChatProfileGlass-7.2.9-x64-Setup
CloseApplications=no
RestartApplications=no
VersionInfoVersion=7.2.9.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Dirs]
Name: "{#Profile}"; Flags: uninsneveruninstall

[Files]
Source: "{#ProductExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload-manifest.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "product-id.txt"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "LICENSE"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "LEGAL"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "AyuGram-7.2.9-ChatProfileGlass.patch"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "windows-isolation.patch"; DestDir: "{app}\source"; Flags: ignoreversion
Source: "windows-msys2-ucrt64.patch"; DestDir: "{app}\source"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\{#Product}\{#Product}"; Filename: "{app}\{#ProductExe}"; Parameters: "-noupdate -workdir ""{#Profile}"""; WorkingDir: "{#Profile}"; AppUserModelID: "AyuGram.ChatProfileGlass.Desktop"
Name: "{userdesktop}\{#Product}"; Filename: "{app}\{#ProductExe}"; Parameters: "-noupdate -workdir ""{#Profile}"""; WorkingDir: "{#Profile}"; AppUserModelID: "AyuGram.ChatProfileGlass.Desktop"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ProductExe}"; Parameters: "-noupdate -workdir ""{#Profile}"""; WorkingDir: "{#Profile}"; Description: "{cm:LaunchProgram,{#Product}}"; Flags: postinstall nowait skipifsilent unchecked

[Code]
function GetFileAttributesW(lpFileName: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';
function Reparse(const Path: String): Boolean;
var Attr: LongWord;
begin
  Attr := GetFileAttributesW(Path);
  Result := (Attr <> $FFFFFFFF) and ((Attr and $400) <> 0);
end;

function NotEmpty(const Directory: String): Boolean;
var Entry: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Directory) + '*', Entry) then begin
    try
      repeat
        Result := (Entry.Name <> '.') and (Entry.Name <> '..');
        if Result then break;
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var D, P, Marker: String; Saved: AnsiString;
begin
  D := ExpandFileName(ExpandConstant('{app}'));
  P := ExpandConstant('{#Profile}');
  Marker := AddBackslash(D) + 'product-id.txt';
  Result := 'Installation refused: this installer only uses its separate ChatProfileGlass folder.';
  if CompareText(D, ExpandFileName(ExpandConstant('{localappdata}\Programs\AyuGram ChatProfileGlass'))) <> 0 then exit;
  if Reparse(D) or Reparse(P) or Reparse(Marker) or Reparse(AddBackslash(P) + 'tdata') or Reparse(AddBackslash(D) + 'source') then exit;
  if DirExists(D) and NotEmpty(D) then begin
    if not LoadStringFromFile(Marker, Saved) then exit;
    if Trim(String(Saved)) <> '{#ProductId}' then exit;
  end;
  Result := '';
end;
