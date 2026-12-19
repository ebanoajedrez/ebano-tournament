; Instalador de Windows para ÉbanoTournament (Inno Setup 6).
; Uso: ISCC.exe /DMyAppVersion=0.1.0 instalador\EbanoTournament.iss
; Debe existir antes la carpeta ..\dist\EbanoTournament (generada con PyInstaller).

#define MyAppName "ÉbanoTournament"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Club de Ajedrez Ébano
AppComments=Arbitraje de torneos de ajedrez: suizo FIDE, liga, QR y clasificaciones
DefaultDirName={localappdata}\EbanoTournament
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=EbanoTournament-Setup-{#MyAppVersion}
SetupIconFile=..\etournament\static\icono.ico
UninstallDisplayIcon={app}\EbanoTournament.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\EbanoTournament\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\EbanoTournament.exe"; IconFilename: "{app}\EbanoTournament.exe"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\EbanoTournament.exe"; IconFilename: "{app}\EbanoTournament.exe"; Tasks: escritorio
Name: "{userprograms}\{#MyAppName}"; Filename: "{app}\EbanoTournament.exe"; IconFilename: "{app}\EbanoTournament.exe"

[Run]
Filename: "{app}\EbanoTournament.exe"; Description: "Abrir {#MyAppName} ahora"; Flags: nowait postinstall skipifsilent
