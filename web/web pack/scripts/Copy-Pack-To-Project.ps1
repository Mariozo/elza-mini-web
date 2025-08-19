param(
  [string]$DestPath = "E:\Burtnieks\Elza_Agent\elza_web"
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $DestPath)) { New-Item -ItemType Directory -Path $DestPath | Out-Null }

function Copy-Safe($src, $dst) {
  if (Test-Path $dst) { Copy-Item $dst "$dst.bak" -Force }
  Copy-Item $src $dst -Force
}

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Copy-Safe (Join-Path $here "..\README.md") (Join-Path $DestPath "README.md")
Copy-Safe (Join-Path $here "..\.gitignore") (Join-Path $DestPath ".gitignore")
Copy-Safe (Join-Path $here "..\.env.example") (Join-Path $DestPath ".env.example")
Copy-Safe (Join-Path $here "..\requirements.txt") (Join-Path $DestPath "requirements.txt")
Copy-Safe (Join-Path $here "..\run_dev.cmd") (Join-Path $DestPath "run_dev.cmd")
Copy-Safe (Join-Path $here "..\run_dev.ps1") (Join-Path $DestPath "run_dev.ps1")
$docs = Join-Path $DestPath "docs"; if (-not (Test-Path $docs)) { New-Item -ItemType Directory -Path $docs | Out-Null }
Copy-Safe (Join-Path $here "..\docs\DoD.md") (Join-Path $docs "DoD.md")
Write-Host "✓ Pakete nokopēta uz $DestPath"
