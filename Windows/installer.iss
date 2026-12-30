[Setup]
AppName=Karen Keyboards
AppVersion=1.0
DefaultDirName={autopf}\Karen Keyboards
DefaultGroupName=Karen Keyboards
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=KarenKeyboards-Setup
PrivilegesRequired=admin
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
AlwaysShowComponentsList=yes
AlwaysRestart=yes

[Types]
Name: "custom"; Description: "Choose keyboards"; Flags: iscustom

[Components]
Name: "sgaw"; Description: "S'gaw Karen"; Types: custom
Name: "wpwo"; Description: "Western Pwo Karen"; Types: custom
Name: "epwo"; Description: "Eastern Pwo Karen"; Types: custom
Name: "plone"; Description: "Extra: Plone"
Name: "sghaw"; Description: "Extra: Sghaw"
Name: "winsgaw"; Description: "Windows built-in: S'gaw Karen (Myanmar Visual order)"
Name: "winwpwo"; Description: "Windows built-in: Western Pwo Karen (Myanmar Visual order)"
Name: "winepwo"; Description: "Windows built-in: Eastern Pwo Karen (Myanmar Visual order)"

[Files]
Source: "input.ps1"; DestDir: "{app}"
Source: "EasternPwoKaren-Regular.ttf"; DestDir: "{autofonts}"; FontInstall: "Eastern Pwo Karen"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "build\amd64\karsgaw.dll"; DestDir: "{sys}"; Components: sgaw; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "build\wow64\karsgaw.dll"; DestDir: "{syswow64}"; Components: sgaw; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "KawthooleiSgaw.svg"; DestDir: "{app}\preview"; Components: sgaw; Flags: skipifsourcedoesntexist
Source: "build\amd64\karwpwo.dll"; DestDir: "{sys}"; Components: wpwo; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "build\wow64\karwpwo.dll"; DestDir: "{syswow64}"; Components: wpwo; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "KawthooleiWestPwo.svg"; DestDir: "{app}\preview"; Components: wpwo; Flags: skipifsourcedoesntexist
Source: "build\amd64\karepwo.dll"; DestDir: "{sys}"; Components: epwo; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "build\wow64\karepwo.dll"; DestDir: "{syswow64}"; Components: epwo; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "kjp-eastern.svg"; DestDir: "{app}\preview"; Components: epwo; Flags: skipifsourcedoesntexist
Source: "build\amd64\karplone.dll"; DestDir: "{sys}"; Components: plone; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "build\wow64\karplone.dll"; DestDir: "{syswow64}"; Components: plone; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "Plone.svg"; DestDir: "{app}\preview"; Components: plone; Flags: skipifsourcedoesntexist
Source: "build\amd64\karsghaw.dll"; DestDir: "{sys}"; Components: sghaw; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "build\wow64\karsghaw.dll"; DestDir: "{syswow64}"; Components: sghaw; Flags: ignoreversion restartreplace uninsrestartdelete
Source: "Sghaw.svg"; DestDir: "{app}\preview"; Components: sghaw; Flags: skipifsourcedoesntexist

[Icons]
Name: "{group}\Keyboard previews"; Filename: "{app}\preview"
Name: "{group}\Uninstall Karen Keyboards"; Filename: "{uninstallexe}"

[Registry]
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f10c00"; ValueType: string; Components: sgaw; Flags: uninsdeletekey; ValueName: "Layout File"; ValueData: "karsgaw.dll"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f10c00"; ValueType: string; Components: sgaw; Flags: uninsdeletekey; ValueName: "Layout Text"; ValueData: "S'gaw Karen"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f10c00"; ValueType: string; Components: sgaw; Flags: uninsdeletekey; ValueName: "Layout Id"; ValueData: "0f01"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f20c00"; ValueType: string; Components: wpwo; Flags: uninsdeletekey; ValueName: "Layout File"; ValueData: "karwpwo.dll"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f20c00"; ValueType: string; Components: wpwo; Flags: uninsdeletekey; ValueName: "Layout Text"; ValueData: "Western Pwo Karen"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f20c00"; ValueType: string; Components: wpwo; Flags: uninsdeletekey; ValueName: "Layout Id"; ValueData: "0f02"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f30c00"; ValueType: string; Components: epwo; Flags: uninsdeletekey; ValueName: "Layout File"; ValueData: "karepwo.dll"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f30c00"; ValueType: string; Components: epwo; Flags: uninsdeletekey; ValueName: "Layout Text"; ValueData: "Eastern Pwo Karen"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f30c00"; ValueType: string; Components: epwo; Flags: uninsdeletekey; ValueName: "Layout Id"; ValueData: "0f03"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f40c00"; ValueType: string; Components: plone; Flags: uninsdeletekey; ValueName: "Layout File"; ValueData: "karplone.dll"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f40c00"; ValueType: string; Components: plone; Flags: uninsdeletekey; ValueName: "Layout Text"; ValueData: "Plone"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f40c00"; ValueType: string; Components: plone; Flags: uninsdeletekey; ValueName: "Layout Id"; ValueData: "0f04"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f50c00"; ValueType: string; Components: sghaw; Flags: uninsdeletekey; ValueName: "Layout File"; ValueData: "karsghaw.dll"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f50c00"; ValueType: string; Components: sghaw; Flags: uninsdeletekey; ValueName: "Layout Text"; ValueData: "Sghaw"
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Keyboard Layouts\a0f50c00"; ValueType: string; Components: sghaw; Flags: uninsdeletekey; ValueName: "Layout Id"; ValueData: "0f05"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f10c00 -Lang ksw-Mymr -Replace"; Components: sgaw; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f20c00 -Lang pwo-Mymr -Replace"; Components: wpwo; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f30c00 -Lang kjp-Mymr -Replace"; Components: epwo; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f40c00 -Lang pwo-Mymr"; Components: plone; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f50c00 -Lang ksw-Mymr"; Components: sghaw; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid 00130C00 -Lang ksw-Mymr"; Components: winsgaw; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid 00130C00 -Lang pwo-Mymr"; Components: winwpwo; Flags: runhidden runasoriginaluser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid 00130C00 -Lang kjp-Mymr"; Components: winepwo; Flags: runhidden runasoriginaluser waituntilterminated

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f10c00 -Lang ksw-Mymr -Remove"; Components: sgaw; Flags: runhidden waituntilterminated; RunOnceId: "sgaw"
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f20c00 -Lang pwo-Mymr -Remove"; Components: wpwo; Flags: runhidden waituntilterminated; RunOnceId: "wpwo"
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f30c00 -Lang kjp-Mymr -Remove"; Components: epwo; Flags: runhidden waituntilterminated; RunOnceId: "epwo"
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f40c00 -Lang pwo-Mymr -Remove"; Components: plone; Flags: runhidden waituntilterminated; RunOnceId: "plone"
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\input.ps1"" -Klid a0f50c00 -Lang ksw-Mymr -Remove"; Components: sghaw; Flags: runhidden waituntilterminated; RunOnceId: "sghaw"
