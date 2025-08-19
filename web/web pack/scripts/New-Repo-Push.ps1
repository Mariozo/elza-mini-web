param(
  [string]$RepoUrl = "https://github.com/<lietotajvards>/elza_web.git"
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path ".git")) { git init }
git branch -M main
git add .
git commit -m "chore: Elza-Mini Web MVP + docs" | Out-Null
git remote remove origin 2>$null
git remote add origin $RepoUrl
git push -u origin main
Write-Host "✓ Izsūtīts uz main → $RepoUrl"
