# Puts one Karen layout under its own language for the current user.
param([string]$Klid, [string]$Lang, [switch]$Replace, [switch]$Remove)
$builtin = '00130C00'   # Windows "Myanmar (Visual order)"

# Windows 10 shows the Karen tags as "Unknown Locale" (qaa, qab, qac),
# so before Windows 11 everything goes under Burmese and nothing is replaced.
if ([Environment]::OSVersion.Version.Build -lt 22000) {
  $Lang = 'my'
  $Replace = $false
}

function Find-Lang($list) { foreach ($x in $list) { if ($x.LanguageTag -eq $Lang) { return $x } } }

$list = Get-WinUserLanguageList
$l = Find-Lang $list
if (-not $l) {
  if ($Remove) { exit }
  $list.Add($Lang)
  Set-WinUserLanguageList $list -Force
  $list = Get-WinUserLanguageList
  $l = Find-Lang $list
}
# the 2000/2400/2800 prefix differs between PCs, so read it from this one
$prefix = ($l.InputMethodTips[0] -split ':')[0]

if ($Remove) {
  foreach ($t in @($l.InputMethodTips)) { if ($t -like "*:$Klid") { [void]$l.InputMethodTips.Remove($t) } }
  if ($l.InputMethodTips.Count -eq 0) { $l.InputMethodTips.Add("${prefix}:$builtin") }
} else {
  if (-not (@($l.InputMethodTips) -like "*:$Klid")) { $l.InputMethodTips.Add("${prefix}:$Klid") }
  if ($Replace) {
    foreach ($t in @($l.InputMethodTips)) { if ($t -like "*:$builtin") { [void]$l.InputMethodTips.Remove($t) } }
  }
}
Set-WinUserLanguageList $list -Force
