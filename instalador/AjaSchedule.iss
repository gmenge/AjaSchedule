; ==============================================================================
; Instalador do AjaSchedule (Inno Setup 6)
;
; Gerado por compilar.bat, que passa a versão lida de config.py:
;     ISCC.exe /DAppVersion=1.05 instalador\AjaSchedule.iss
;
; Instala por usuário, sem pedir administrador, em
; %LOCALAPPDATA%\Programs\AjaSchedule. O programa grava config.json,
; agendamentos.json, labels.json e logs\ na própria pasta, então ela precisa
; ser gravável: em "Arquivos de Programas" isso falharia sem administrador.
;
; Atualizar ou desinstalar não apaga os dados (eles não vêm do instalador).
; ==============================================================================

#ifndef AppVersion
  #define AppVersion "0.0"
#endif

#define AppName "AjaSchedule"
#define AppExe "AjaSchedule.exe"

[Setup]
AppId={{E52B4193-6059-43D0-B780-E01B1762E50D}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Gabriel Menge
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist\instalador
OutputBaseFilename=AjaSchedule-{#AppVersion}-instalador
SetupIconFile=..\logo.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Impede instalar/desinstalar com o programa aberto (mutex criado pelo AjaSchedule)
AppMutex=AjaScheduleApp
LicenseFile=..\LICENSE

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
ptbr.TarefaInicializar=Iniciar o AjaSchedule junto com o Windows (recomendado para o agendador funcionar sem intervenção)
en.TarefaInicializar=Start AjaSchedule with Windows (recommended so the scheduler runs unattended)
es.TarefaInicializar=Iniciar AjaSchedule con Windows (recomendado para que el programador funcione sin intervención)
ptbr.GrupoInicializar=Inicialização:
en.GrupoInicializar=Startup:
es.GrupoInicializar=Inicio:

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "iniciarwindows"; Description: "{cm:TarefaInicializar}"; GroupDescription: "{cm:GrupoInicializar}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: iniciarwindows

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
