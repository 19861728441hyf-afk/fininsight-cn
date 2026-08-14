$ErrorActionPreference = "Stop"
$listeners = Get-NetTCPConnection -LocalPort 8790 -State Listen -ErrorAction SilentlyContinue
if (-not $listeners) {
    Write-Host "FinInsight-CN is not running." -ForegroundColor DarkGray
    exit 0
}
foreach ($listener in $listeners) {
    Stop-Process -Id $listener.OwningProcess -ErrorAction Stop
}
Write-Host "FinInsight-CN has stopped." -ForegroundColor Green
