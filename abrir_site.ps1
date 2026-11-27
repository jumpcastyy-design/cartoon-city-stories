# Abre a fábrica Cartoon City Stories como um site privado (só neste PC).
# Se o servidor ainda não estiver a correr, arranca-o numa janela minimizada.
# Para desligar: fecha a janela "Cartoon City Stories - servidor".
$ErrorActionPreference = "SilentlyContinue"
$dir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$port = if ($env:PORT) { $env:PORT } else { 5050 }
$url  = "http://127.0.0.1:$port"

function Test-Fabrica {
    try { (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

if (-not (Test-Fabrica)) {
    $cmd = "title Cartoon City Stories - servidor && cd /d `"$dir`" && python app.py"
    Start-Process cmd.exe -ArgumentList "/k", $cmd -WindowStyle Minimized
    for ($i = 0; $i -lt 60 -and -not (Test-Fabrica); $i++) { Start-Sleep -Milliseconds 500 }
    if (-not (Test-Fabrica)) {
        Add-Type -AssemblyName PresentationFramework
        [System.Windows.MessageBox]::Show("O servidor não arrancou. Abre a janela 'Cartoon City Stories - servidor' para ver o erro.", "Cartoon City Stories") | Out-Null
        exit 1
    }
}

$chrome = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($chrome) { Start-Process $chrome -ArgumentList "--app=$url" } else { Start-Process $url }
