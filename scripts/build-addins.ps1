param(
    [string]$ZdsrDir = 'C:\Program Files (x86)\zdsr\zdsr',
    [string]$Configuration = 'Release'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$buildRoot = Join-Path $env:LOCALAPPDATA 'zdsr-local-ocr-build'

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    throw 'dotnet was not found. Install the .NET SDK (or Visual Studio with the .NET desktop workload) first.'
}
foreach ($sdk in @('ZDSROCRAddin.dll', 'ZDSRTranslationAddin.dll')) {
    if (-not (Test-Path (Join-Path $ZdsrDir $sdk))) {
        throw "$sdk was not found in $ZdsrDir. Pass -ZdsrDir with your ZDSR installation directory."
    }
}

foreach ($name in @('LocalOCRAddin', 'LocalTranslationAddin')) {
    $project = Join-Path $root "addin\$name\$name.csproj"
    $out = Join-Path $buildRoot $name
    New-Item -ItemType Directory -Force $out | Out-Null
    dotnet build $project -c $Configuration -o $out `
        -p:ZdsrDir="$ZdsrDir" -p:BaseIntermediateOutputPath="$out\obj\"
    if ($LASTEXITCODE -ne 0) { throw "Build failed: $name" }
    Write-Host "Output: $out\$name.dll"
}
