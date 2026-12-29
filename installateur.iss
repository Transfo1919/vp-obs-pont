; Installateur du pont VideoPsalm -> OBS (Inno Setup 6)
; Fabriquer : ISCC installateur.iss  (après PyInstaller, voir LISEZMOI)
#define Nom "Pont VideoPsalm OBS"
#define Version "1.1"
#define Exe "Pont VideoPsalm OBS.exe"

[Setup]
AppId={{6C3E2A71-5B0D-4F2E-9C1A-0B7D3E8F4A21}
AppName={#Nom}
AppVersion={#Version}
AppVerName={#Nom} {#Version}
AppPublisher={#Nom}
DefaultDirName={autopf}\{#Nom}
DefaultGroupName={#Nom}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=dist
OutputBaseFilename=Installer-Pont-VideoPsalm-OBS-{#Version}
SetupIconFile=ressources\icone.ico
UninstallDisplayIcon={app}\{#Exe}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Mettre une icône sur le Bureau"

[Files]
Source: "dist\{#Exe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#Nom}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#Nom}"; Filename: "{app}\{#Exe}"; Tasks: bureau

[Run]
; Pare-feu : OBS sur l'autre PC doit pouvoir joindre le pont (réseaux privés seulement)
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#Nom}"""; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""{#Nom}"" dir=in action=allow program=""{app}\{#Exe}"" protocol=TCP localport=8765 profile=private enable=yes"; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""{#Nom}"" dir=in action=allow program=""{app}\{#Exe}"" protocol=UDP localport=8766 profile=private enable=yes"; Flags: runhidden
Filename: "{app}\{#Exe}"; Description: "Ouvrir le pont maintenant"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#Nom}"""; Flags: runhidden; RunOnceId: "parefeu"
