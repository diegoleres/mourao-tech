; Instalador do Mourão Tech (Inno Setup 6)
; Gere o .exe com build_exe.cmd antes e depois compile este script no Inno Setup.
; Observação: o executável não é assinado digitalmente; em outros PCs o SmartScreen
; pode exibir "Windows protegeu seu PC" até o app ganhar reputação (ou ser assinado).

#define MyAppName "Mourão Tech"
#define MyAppVersion "1.3.0"
#define MyAppExeName "Mourao Tech.exe"

[Setup]
AppId={{8F6C3A52-6E1B-4D2B-9B0E-4B5C7E9A1D23}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Diego Mourão
AppCopyright=Criado por Diego Mourão
DefaultDirName={autopf}\Mourao Tech
DefaultGroupName={#MyAppName}
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=Mourao Tech Setup
SetupIconFile=..\assets\mourao_tech.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent
