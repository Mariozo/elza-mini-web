param(
    [int]$Port = 8000,
    [string]$Host = "127.0.0.1",
    [string]$VenvDir = ".venv",
    [string]$Requirements = "requirements.txt",
    [switch]$Reinstall
)

$ErrorActionPreference = "Stop"

# Always work relative to this script
Set-Location -Path (Split-Path -Parent $PSCommandPath)

Write-Host "=== Elza UI starter ==="
Write-Host "Port: $Port  Host: $Host"

# 1) Python check
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Error "Python was not found in PATH. Install Python 3.10+ and reopen PowerShell."
    exit 1
}

# 2) Prepare venv
if ($Reinstall -and (Test-Path $VenvDir)) {
    Write-Host "Removing existing venv at $VenvDir ..."
    Remove-Item -Recurse -Force $VenvDir
}
if (!(Test-Path $VenvDir)) {
    Write-Host "Creating venv at $VenvDir ..."
    python -m venv $VenvDir
}

# 3) Activate venv
$activate = Join-Path $VenvDir "Scripts\Activate.ps1"
. $activate

# 4) Install deps (if any)
python -m pip install --upgrade pip
if (Test-Path $Requirements) {
    Write-Host "Installing requirements from $Requirements ..."
    pip install -r $Requirements
}

# 5) Try to start the server
$serverPy = "web\server.py"
$appPy    = "web\app.py"

function Try-Run {
    param([string]$CommandLine)

    Write-Host "> $CommandLine"
    try {
        iex $CommandLine
        exit $LASTEXITCODE
    } catch {
        Write-Warning $_.Exception.Message
        return $false
    }
}

# Prefer Uvicorn if available
$haveUvicorn = $false
try {
    python - << 'PY'
import importlib, sys
sys.exit(0 if importlib.util.find_spec("uvicorn") else 1)
PY
    if ($LASTEXITCODE -eq 0) { $haveUvicorn = $true }
} catch { $haveUvicorn = $false }

if ($haveUvicorn -and (Test-Path $serverPy)) {
    Try-Run "python -m uvicorn web.server:app --host $Host --port $Port --reload" | Out-Null
}

if (Test-Path $serverPy) {
    # Flask or plain script mode with --port support
    Try-Run "python `"$serverPy`" --port $Port" | Out-Null
}

if (Test-Path $appPy) {
    Try-Run "python `"$appPy`" --port $Port" | Out-Null
}

Write-Error "Could not find a way to start the UI. Ensure web\server.py or web\app.py exists and is runnable."
exit 1
