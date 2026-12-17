# Opens WhatsApp in its own app window (Chrome), where the Inferni Translator extension works.
$ErrorActionPreference = "SilentlyContinue"
Add-Type -AssemblyName PresentationFramework
$chrome = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LocalAppData\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $chrome) {
    [System.Windows.MessageBox]::Show("I could not find Google Chrome. Open web.whatsapp.com in your browser instead.", "Inferni Translator") | Out-Null
    exit
}
Start-Process -FilePath $chrome -ArgumentList "--app=https://web.whatsapp.com", "--window-size=1500,950"
