[CmdletBinding()]
param(
    [string]$Video = $env:REPLAY_VIDEO,
    [int]$Port = $(if ($env:VESPER_PORT) { [int]$env:VESPER_PORT } else { 8000 })
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$repo = $PSScriptRoot
if (-not $Video) { $Video = Join-Path $repo 'samples/drone-field-demo.mp4' }
$env:REPLAY_VIDEO = (Resolve-Path -LiteralPath $Video).Path
$logs = Join-Path $repo '.run'
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$env:PYTHONPATH = $repo
$env:PYTHONUTF8 = '1'
$env:YOLO_CONFIG_DIR = Join-Path $logs 'ultralytics'
$env:PIP_CACHE_DIR = Join-Path $logs 'pip-cache'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:npm_config_cache = Join-Path $logs 'npm-cache'
if (-not $env:DATABASE_URL) {
    $env:DATABASE_URL = 'sqlite:///' + (Join-Path $logs 'vesper.db').Replace('\', '/')
}

Push-Location -LiteralPath $repo
try {
    $python = Join-Path $repo '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv .venv }
        else { & python -m venv .venv }
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python 3.12 environment' }
    }
    & $python -m pip --timeout 30 --retries 2 install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not install Python dependencies' }
    & npm.cmd --prefix frontend ci --legacy-peer-deps --prefer-offline --fetch-timeout=30000 --fetch-retries=2
    if ($LASTEXITCODE -ne 0) { throw 'Could not install frontend dependencies' }
    & npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { throw 'Could not build the frontend' }
    Write-Host "Open http://127.0.0.1:$Port/demo"
    & $python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'The replay service exited with an error' }
}
finally {
    Pop-Location
}
