# Inferni Translator tray icon: one quiet icon by the clock while the translator runs.
# Menu: Open WhatsApp, Learned phrases, Restart translator, Stop. No sounds, no pop-ups.
$ErrorActionPreference = "SilentlyContinue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

$created = $false
$mutex = New-Object System.Threading.Mutex($true, "Local\InferniTranslatorTray", [ref]$created)
if (-not $created) { exit }  # already in the tray

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

function Test-Translator {
    try { Invoke-RestMethod -Uri "http://127.0.0.1:8778/health" -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}
function Start-Translator {
    if (Test-Translator) { return }
    if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
    # python.exe in a hidden window (pythonw has no console, which stops uvicorn starting). Output goes to data\server.log.
    New-Item -ItemType Directory -Force -Path "$here\data" | Out-Null
    Start-Process -FilePath "$here\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn server.app:app --host 127.0.0.1 --port 8778 --no-access-log" `
        -WorkingDirectory $here -WindowStyle Hidden `
        -RedirectStandardOutput "$here\data\server.log" -RedirectStandardError "$here\data\server-errors.log"
    for ($i = 0; $i -lt 40 -and -not (Test-Translator); $i++) { Start-Sleep -Milliseconds 500 }
}
function Stop-Translator {
    Get-NetTCPConnection -LocalPort 8778 -State Listen -ErrorAction SilentlyContinue |
        ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}
function Open-WhatsApp { & "$here\open-whatsapp.ps1" }

$icon = New-Object System.Windows.Forms.NotifyIcon
$icon.Icon = New-Object System.Drawing.Icon("$here\inferni-translator.ico")
$icon.Text = "Inferni Translator"
$icon.Visible = $true

$menu = New-Object System.Windows.Forms.ContextMenuStrip
$status = $menu.Items.Add("Starting...")
$status.Enabled = $false
[void]$menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator))
$menu.Items.Add("Open WhatsApp").add_Click({ Open-WhatsApp })
$menu.Items.Add("Check translations").add_Click({ Start-Process "http://127.0.0.1:8778/review" })
$menu.Items.Add("Learned phrases").add_Click({ Start-Process "http://127.0.0.1:8778/" })
$menu.Items.Add("Restart translator").add_Click({ Stop-Translator; Start-Sleep 1; Start-Translator })
[void]$menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator))
$menu.Items.Add("Stop and close").add_Click({
    Stop-Translator
    $icon.Visible = $false
    $icon.Dispose()
    [System.Windows.Forms.Application]::Exit()
})
$icon.ContextMenuStrip = $menu
$icon.add_MouseDoubleClick({ Open-WhatsApp })

# Keep the status line honest, and bring the translator back if it ever stops on its own.
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 15000
$timer.add_Tick({
    if (Test-Translator) { $status.Text = "Translator ready"; $icon.Text = "Inferni Translator: ready" }
    else { $status.Text = "Waking the translator..."; $icon.Text = "Inferni Translator: waking"; Start-Translator }
})
$timer.Start()

Start-Translator
$status.Text = if (Test-Translator) { "Translator ready" } else { "Translator not responding" }
[System.Windows.Forms.Application]::Run()
$mutex.ReleaseMutex()
