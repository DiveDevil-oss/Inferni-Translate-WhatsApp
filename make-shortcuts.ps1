# Puts "Inferni WhatsApp" and "Stop Inferni Translator" on your desktop.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = [Environment]::GetFolderPath("Desktop")
$shell = New-Object -ComObject WScript.Shell
function Make($name, $script, $desc) {
    $s = $shell.CreateShortcut((Join-Path $desktop "$name.lnk"))
    $s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $s.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\$script`""
    $s.WorkingDirectory = $here
    $s.IconLocation = "$here\inferni-translator.ico"
    $s.Description = $desc
    $s.WindowStyle = 7
    $s.Save()
}
Make "Inferni WhatsApp" "launch.ps1" "WhatsApp with Inferni Translator"
Make "Stop Inferni Translator" "stop.ps1" "Switch the translator off"
$answer = Read-Host "Start the translator quietly when Windows starts? It only adds the tray icon, no windows (y/n)"
$startup = Join-Path ([Environment]::GetFolderPath("Startup")) "Inferni Translator.lnk"
if ($answer -match "^[yY]") {
    $s = $shell.CreateShortcut($startup)
    $s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $s.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\tray.ps1`""
    $s.WorkingDirectory = $here; $s.IconLocation = "$here\inferni-translator.ico"; $s.WindowStyle = 7; $s.Save()
    Write-Host "It will start quietly with Windows."
} elseif (Test-Path $startup) { Remove-Item $startup }
Write-Host "Done. 'Inferni WhatsApp' and 'Stop Inferni Translator' are on your desktop."
Write-Host "Tip: right-click Inferni WhatsApp and choose Pin to taskbar."
