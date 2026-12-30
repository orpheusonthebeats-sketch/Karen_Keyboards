# Put this and installer.iss in the repo's Windows folder, then run:
#   powershell -ExecutionPolicy Bypass -File build.ps1
# Needs: MSKLC 1.4 and Inno Setup 6.3+
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$tool = "${env:ProgramFiles(x86)}\Microsoft Keyboard Layout Creator 1.4\bin\i386\kbdutool.exe"
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not (Test-Path $tool)) { throw "MSKLC not found: $tool" }
if (-not $iscc) { throw 'Inno Setup 6 (ISCC.exe) not found' }

# .klc file -> unique DLL name (max 8 characters)
$layouts = @{
  'KawthooleiSgaw' = 'karsgaw'; 'KawthooleiWestPwo' = 'karwpwo'
  'kjp-eastern'    = 'karepwo'; 'Plone' = 'karplone'; 'Sghaw' = 'karsghaw'
}
Remove-Item build -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory build\amd64, build\wow64 | Out-Null
foreach ($name in $layouts.Keys) {
  $dll = $layouts[$name]
  $klc = Join-Path $PSScriptRoot "build\$dll.klc"
  (Get-Content "$name.klc" -Raw -Encoding Unicode) -replace '(?m)^KBD\t\S+', "KBD`t$dll" |
    Set-Content $klc -Encoding Unicode
  foreach ($a in @(@('-m', 'amd64'), @('-o', 'wow64'))) {
    Push-Location "build\$($a[1])"
    & $tool -u $a[0] $klc
    Pop-Location
    if (-not (Test-Path "build\$($a[1])\$dll.dll")) { throw "compile failed: $name ($($a[1]))" }
  }
}
& $iscc installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup failed' }
Write-Host "Done: $PSScriptRoot\dist\KarenKeyboards-Setup.exe"
