param(
    [string]$ZdsrDir = 'C:\Program Files (x86)\zdsr\zdsr',
    [string]$ServiceRoot = '',
    [string]$PythonExe = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if (-not $ServiceRoot) {
    $ServiceRoot = Join-Path $env:LOCALAPPDATA 'zdsr-local-ocr'
}
New-Item -ItemType Directory -Force $ServiceRoot | Out-Null
$ServiceRoot = (Resolve-Path $ServiceRoot).Path

foreach ($sdk in @('ZDSROCRAddin.dll', 'ZDSRTranslationAddin.dll')) {
    if (-not (Test-Path (Join-Path $ZdsrDir $sdk))) {
        throw "$sdk was not found in $ZdsrDir. Pass -ZdsrDir with your ZDSR installation directory."
    }
}
if (-not (Test-Path (Join-Path $root 'service\server.py'))) {
    throw 'service\server.py was not found in the repository.'
}

$buildRoot = Join-Path $env:LOCALAPPDATA 'zdsr-local-ocr-build'
$dlls = @{
    LocalOCRAddin = Join-Path $buildRoot 'LocalOCRAddin\LocalOCRAddin.dll'
    LocalTranslationAddin = Join-Path $buildRoot 'LocalTranslationAddin\LocalTranslationAddin.dll'
}
if (-not (Test-Path $dlls.LocalOCRAddin) -or -not (Test-Path $dlls.LocalTranslationAddin)) {
    & (Join-Path $PSScriptRoot 'build-addins.ps1') -ZdsrDir $ZdsrDir
}

if (Get-Process ZDSRMain, ZDSRMain_x64, ZDSRMultiEngine, ZDSRDaemon -ErrorAction SilentlyContinue) {
    Write-Warning 'Please exit ZDSR before installing: the addin DLLs are in use while ZDSR is running.'
    exit 1
}

# Install the runtime service outside the repository.
$svc = Join-Path $ServiceRoot 'service'
New-Item -ItemType Directory -Force $svc | Out-Null
$serviceFiles = @(
    'server.py', 'ocr_engine.py', 'filters.py', 'stabilizer.py',
    'config.example.json', 'glossary.example.txt', 'filter.example.txt',
    'requirements.txt'
)
foreach ($name in $serviceFiles) {
    Copy-Item (Join-Path $root "service\$name") $svc -Force
}
$config = Join-Path $svc 'config.json'
if (-not (Test-Path $config)) {
    Copy-Item (Join-Path $root 'service\config.example.json') $config
    Write-Host "Created $config; edit it before first use."
}
$sourceModels = Join-Path $root 'service\models'
if (Test-Path $sourceModels) {
    $targetModels = Join-Path $svc 'models'
    New-Item -ItemType Directory -Force $targetModels | Out-Null
    Copy-Item (Join-Path $sourceModels '*') $targetModels -Recurse -Force
}
Copy-Item (Join-Path $PSScriptRoot 'start-service.vbs') (Join-Path $ServiceRoot 'start.vbs') -Force

# Record which Python interpreter the service should use. The OCR
# dependencies must be installed into this interpreter.
if ($PythonExe) {
    $PythonExe = (Resolve-Path $PythonExe).Path
} else {
    $command = Get-Command python -ErrorAction SilentlyContinue
    if ($command) { $PythonExe = $command.Source }
}
if ($PythonExe) {
    $pythonw = Join-Path (Split-Path $PythonExe -Parent) 'pythonw.exe'
    if (-not (Test-Path $pythonw)) { $pythonw = $PythonExe }
    # Write without a BOM: start-service.vbs reads this file with
    # OpenTextFile, which would otherwise keep the BOM in the path.
    [System.IO.File]::WriteAllText(
        (Join-Path $ServiceRoot 'python_path.txt'),
        $pythonw,
        (New-Object System.Text.UTF8Encoding -ArgumentList $false))
    Write-Host "Python: $pythonw"
} else {
    Write-Warning 'python was not found. Install Python 3.14.7 (the tested version) and run this script again, or start the service manually.'
}

# Install the addins next to the ZDSR installation.
$targets = @(
    @{ Dll = $dlls.LocalOCRAddin; Dir = Join-Path $ZdsrDir 'addins\OCR\LocalOCRAddin' },
    @{ Dll = $dlls.LocalTranslationAddin; Dir = Join-Path $ZdsrDir 'addins\Translation\LocalTranslationAddin' }
)
foreach ($target in $targets) {
    New-Item -ItemType Directory -Force $target.Dir | Out-Null
    Copy-Item $target.Dll $target.Dir -Force
    [System.IO.File]::WriteAllText(
        (Join-Path $target.Dir 'service_root.txt'),
        $ServiceRoot,
        (New-Object System.Text.UTF8Encoding -ArgumentList $false))
    Write-Host "Addin installed to $($target.Dir)"
}

Write-Host "Service installed to $ServiceRoot"
Write-Host 'Next: run scripts\download-models.ps1 to fetch the OCR models.'
Write-Host 'Then edit service\config.json for the translation model and start ZDSR.'
Write-Host 'In ZDSR choose "本地OCR" as the OCR engine and "本地翻译" as the translation engine.'
