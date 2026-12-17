# Inferni WhatsApp shortcut: makes sure the translator is running (quietly, with a tray icon),
# then opens WhatsApp in its own window with Inferni Translator built in (press T in the chat's top bar).
$ErrorActionPreference = "SilentlyContinue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
Add-Type -AssemblyName PresentationFramework

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    [System.Windows.MessageBox]::Show("First time: please double-click 'Start Translator.bat' once so it can set itself up, then close it and use this shortcut again.", "Inferni Translator") | Out-Null
    exit
}

# The tray keeps the translator running; it does nothing if it is already there.
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\tray.ps1`"" -WindowStyle Hidden

# Open WhatsApp straight away: the extension connects by itself as soon as the translator is ready.
try {
    & "$here\open-whatsapp.ps1"
} catch {
    Add-Content -Path "$here\data\launch.log" -Value ("$(Get-Date) " + $_.Exception.Message)
}
