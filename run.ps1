param(
    [string]$PythonExe = "C:\Users\yadav\AppData\Local\Python\pythoncore-3.14-64\python.exe",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

if (-not (Test-Path "frontend\dist\index.html")) {
    Write-Host "[VoiceGuard AI] Building frontend bundle..."
    Push-Location frontend
    if (-not (Test-Path "node_modules")) {
        & npm.cmd install
    }
    & npm.cmd run build
    Pop-Location
}

$env:VOICEGUARD_SEED_SAMPLES = "1"
Write-Host "[VoiceGuard AI] Starting unified dashboard + API on http://127.0.0.1:$Port"
& $PythonExe -m uvicorn src.main:app --host 127.0.0.1 --port $Port
