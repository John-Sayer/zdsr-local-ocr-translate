param(
    [string]$ServiceRoot = ''
)

$ErrorActionPreference = 'Stop'
if (-not $ServiceRoot) {
    $ServiceRoot = Join-Path $env:LOCALAPPDATA 'zdsr-local-ocr'
}
if (-not (Test-Path $ServiceRoot)) {
    throw "$ServiceRoot was not found. Run scripts\install.ps1 first."
}
$ServiceRoot = (Resolve-Path $ServiceRoot).Path
$server = Join-Path $ServiceRoot 'service\server.py'

# Stop only this service's Python process.
Get-CimInstance Win32_Process | Where-Object {
    ($_.Name -eq 'pythonw.exe' -or $_.Name -eq 'python.exe') -and
    $_.CommandLine -like "*$server*"
} | ForEach-Object {
    Write-Host "Stopping service process $($_.ProcessId)"
    Stop-Process -Id $_.ProcessId -Force
}

# Stop the llama-server started by this service, if its PID file is present.
$pidFile = Join-Path $ServiceRoot 'service\llama-server.pid'
if (Test-Path $pidFile) {
    $llamaPid = (Get-Content $pidFile -Raw).Trim()
    if ($llamaPid -match '^\d+$') {
        $proc = Get-Process -Id ([int]$llamaPid) -ErrorAction SilentlyContinue
        if ($proc -and $proc.ProcessName -eq 'llama-server') {
            Write-Host "Stopping llama-server $llamaPid"
            Stop-Process -Id ([int]$llamaPid) -Force
        }
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

$vbs = Join-Path $ServiceRoot 'start.vbs'
if (-not (Test-Path $vbs)) {
    throw "start.vbs was not found in $ServiceRoot. Run scripts\install.ps1 first."
}

Start-Sleep -Seconds 1
Start-Process -FilePath 'wscript.exe' -ArgumentList "`"$vbs`"" -WindowStyle Hidden
Write-Host 'Service restarted.'
