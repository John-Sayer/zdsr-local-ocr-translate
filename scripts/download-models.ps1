param(
    [ValidateSet('small', 'medium')]
    [string]$Size = 'small',
    [string]$Destination = ''
)

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
if (-not $Destination) {
    $Destination = Join-Path $env:LOCALAPPDATA 'zdsr-local-ocr\service\models\ppocrv6'
}
New-Item -ItemType Directory -Force $Destination | Out-Null
$Destination = (Resolve-Path $Destination).Path

$base = 'https://modelscope.cn/models/RapidAI/RapidOCR/resolve/master'
$files = @(
    @{
        Name = "PP-OCRv6_det_$Size.onnx"
        Url = "$base/onnx/PP-OCRv6/det/PP-OCRv6_det_$Size.onnx"
        MinBytes = 1MB
    },
    @{
        Name = "PP-OCRv6_rec_$Size.onnx"
        Url = "$base/onnx/PP-OCRv6/rec/PP-OCRv6_rec_$Size.onnx"
        MinBytes = 1MB
    },
    @{
        Name = 'ppocrv6_dict.txt'
        Url = "$base/paddle/PP-OCRv6/rec/PP-OCRv6_rec_small/ppocrv6_dict.txt"
        MinBytes = 10KB
    }
)

foreach ($file in $files) {
    $path = Join-Path $Destination $file.Name
    if ((Test-Path $path) -and ((Get-Item $path).Length -ge $file.MinBytes)) {
        Write-Host "Already present: $($file.Name)"
        continue
    }
    Write-Host "Downloading $($file.Name)"
    Invoke-WebRequest -Uri $file.Url -OutFile $path -UseBasicParsing
    if ((Get-Item $path).Length -lt $file.MinBytes) {
        throw "Download is too small: $path"
    }
}

Write-Host "OCR models installed in $Destination"
if ($Size -eq 'medium') {
    Write-Host 'Set "ocr.size" to "medium" in service\config.json.'
}
