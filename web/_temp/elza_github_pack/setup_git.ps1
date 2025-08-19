param(
    [Parameter(Mandatory=$true)]
    [string]$RepoUrl,                         # e.g. https://github.com/Mariozo/Elza-Agent.git
    [string]$DefaultBranch = "main",
    [string]$CommitMessage = "Init: Elza web project",
    [switch]$Force
)

$ErrorActionPreference = "Stop"

# Work at the folder where this script lives (recommended to place it in project ROOT)
Set-Location -Path (Split-Path -Parent $PSCommandPath)

# 0) Git presence
$git = Get-Command git -ErrorAction SilentlyContinue
if (-not $git) {
    Write-Error "Git not found. Install Git and ensure 'git' is in PATH."
    exit 1
}

# 1) Init repo if needed
if (!(Test-Path ".git")) {
    Write-Host "Initializing new Git repository..."
    git init -b $DefaultBranch
}

# 2) Create a solid .gitignore if missing
if (!(Test-Path ".gitignore")) {
@"
# Python
__pycache__/
*.py[cod]
*.so
*.egg-info/
dist/
build/
pip-wheel-metadata/

# Virtual env
.venv/

# OS / IDE
.DS_Store
Thumbs.db
.idea/
.vscode/

# Logs & env
*.log
.env
.env.*

# Node (if ever used)
node_modules/
"@ | Out-File -Encoding utf8 ".gitignore"
    Write-Host "Wrote .gitignore"
}

# 3) Stage and commit
git add -A

# Allow empty commit if Force
$commitArgs = @("-m", $CommitMessage)
if ($Force) { $commitArgs += "--allow-empty" }

try {
    git commit @commitArgs
} catch {
    Write-Warning "Commit skipped or failed (maybe nothing changed)."
}

# 4) Remote
$haveOrigin = git remote | Select-String -Pattern "^origin$"
if (-not $haveOrigin) {
    git remote add origin $RepoUrl
}

# 5) Push
Write-Host "Pushing to $RepoUrl ($DefaultBranch) ..."
git push -u origin $DefaultBranch
