param([switch]$NoBrowser)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
$stamp = Join-Path $PSScriptRoot ".venv\.requirements.sha256"
$logs = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force $logs | Out-Null

if (-not (Test-Path $venvPython)) {
    $systemPython = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $systemPython) {
        throw "Python 3.10 or newer was not found. Install Python and run this launcher again."
    }
    & $systemPython -m venv (Join-Path $PSScriptRoot ".venv")
}

$requiredHash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
$installedHash = if (Test-Path $stamp) { (Get-Content -LiteralPath $stamp -Raw).Trim() } else { "" }
if ($requiredHash -ne $installedHash) {
    Write-Host "Preparing the FinInsight-CN environment..." -ForegroundColor Cyan
    & $venvPython -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Check the network and retry." }
    Set-Content -LiteralPath $stamp -Value $requiredHash -Encoding ascii
}

$env:PYTHONPATH = Join-Path $PSScriptRoot "src"
$listener = Get-NetTCPConnection -LocalPort 8790 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $listener) {
    Start-Process -FilePath $venvPython `
        -ArgumentList "-m", "fininsight_cn.web" `
        -WorkingDirectory $PSScriptRoot `
        -RedirectStandardOutput (Join-Path $logs "server.out.log") `
        -RedirectStandardError (Join-Path $logs "server.err.log") `
        -WindowStyle Hidden
}

$deadline = (Get-Date).AddSeconds(30)
do {
    Start-Sleep -Milliseconds 400
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8790/health" -TimeoutSec 2
    } catch {
        $health = $null
    }
} until ($health.status -eq "ok" -or (Get-Date) -gt $deadline)

if ($health.status -ne "ok") {
    throw "FinInsight-CN startup timed out. See logs\server.err.log."
}

Write-Host "FinInsight-CN is ready: http://127.0.0.1:8790/" -ForegroundColor Green
if (-not $NoBrowser) { Start-Process "http://127.0.0.1:8790/" }
