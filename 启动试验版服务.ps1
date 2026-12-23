$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$serverFile = Join-Path $root 'server.py'
$python = (Get-Command python -ErrorAction Stop).Source

try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8787/health' -TimeoutSec 2
    if ($health.ok) {
        Write-Output 'Shared trial server is already running at http://127.0.0.1:8787'
        exit 0
    }
} catch {}

$process = Start-Process -FilePath $python -ArgumentList @('-u', "`"$serverFile`"") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $root 'server.log') -RedirectStandardError (Join-Path $root 'server-error.log')
Set-Content -LiteralPath (Join-Path $root 'server.pid') -Value $process.Id -Encoding ascii

for ($i = 0; $i -lt 30; $i++) {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8787/health' -TimeoutSec 2
        if ($health.ok) {
            Write-Output "Shared trial server is running at http://127.0.0.1:8787 (PID $($process.Id))"
            exit 0
        }
    } catch {}
    Start-Sleep -Milliseconds 300
}

Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
throw 'Shared trial server did not start. See server-error.log.'
