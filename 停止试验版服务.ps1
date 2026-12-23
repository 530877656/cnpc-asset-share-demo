$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $root 'server.pid'
if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Output 'No server.pid file was found.'
    exit 0
}

$serverId = [int](Get-Content -LiteralPath $pidFile -Raw)
$process = Get-CimInstance Win32_Process -Filter "ProcessId = $serverId" -ErrorAction SilentlyContinue
if ($process -and $process.CommandLine -like '*server.py*') {
    Stop-Process -Id $serverId -Force
    Write-Output 'Shared trial server stopped.'
} else {
    Write-Output 'The recorded process is no longer the shared trial server.'
}
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
