Set-Location E:\Burtnieks\Elza_Agent\elza_web

# 0) Pārbaude – ja atrod "<< 'PY'", tad fails ir vecais:
Select-String -Path .\run_ui.ps1 -Pattern "<< 'PY'" -SimpleMatch

# 1) Rezerves kopija
Rename-Item .\run_ui.ps1 .\run_ui_old.ps1 -Force

# 2) Uzrakstām JAUNO saturu (PowerShell-saderīgs, bez heredoc)
@'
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
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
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
    & python -m venv $VenvDir
}

# Choose interpreter: prefer venv python
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$Py = if (Test-Path $VenvPython) { $VenvPython } else { "python" }
Write-Host "Using Python: $Py"

# 3) Install deps (if any)
& $Py -m pip install --upgrade pip
if (Test-Path $Requirements) {
    Write-Host "Installing requirements from $Requirements ..."
    & $Py -m pip install -r $Requirements
}

# 4) Paths
$serverPy = Join-Path "web" "server.py"
$appPy    = Join-Path "web" "app.py"

function Try-RunCommand {
    param(
        [string]$Exe,
        [string[]]$Args
    )
    Write-Host "> $Exe $($Args -join ' ')"
    try {
        & $Exe @Args
        if ($LASTEXITCODE -ne $null -and $LASTEXITCODE -ne 0) {
            throw "Process exited with code $LASTEXITCODE"
        }
        exit 0
    } catch {
        Write-Warning $_.Exception.Message
        return $false
    }
}

# Detect uvicorn (PowerShell-friendly, no heredoc)
$haveUvicorn = $false
try {
    & $Py -c "import importlib, sys; sys.exit(0 if importlib.util.find_spec('uvicorn') else 1)"
    if ($LASTEXITCODE -eq 0) { $haveUvicorn = $true }
} catch { $haveUvicorn = $false }

# Prefer Uvicorn if available and server.py exists (FastAPI)
if ($haveUvicorn -and (Test-Path $serverPy)) {
    if (Try-RunCommand $Py @("-m","uvicorn","web.server:app","--host",$Host,"--port",$Port.ToString(),"--reload")) { exit 0 }
}

# Flask / plain server.py with --port support
if (Test-Path $serverPy) {
    if (Try-RunCommand $Py @($serverPy,"--port",$Port.ToString())) { exit 0 }
    if (Try-RunCommand $Py @($serverPy)) { exit 0 }
}

# Alternative entry: app.py
if (Test-RunCommand $Py @($appPy,"--port",$Port.ToString())) { exit 0 }
if (Test-RunCommand $Py @($appPy)) { exit 0 }

Write-Error "Could not find a way to start the UI. Ensure web\server.py or web\app.py exists and is runnable."
exit 1
'@ | Set-Content -Path .\run_ui.ps1 -Encoding UTF8

# 3) (Ja vajag) atbloķē failu un palaiž ar īslaicīgu politiku
Unblock-File .\run_ui.ps1
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\run_ui.ps1 -Port 8000
