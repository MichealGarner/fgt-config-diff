# PowerShell helper to initialise the local git repo and push to GitHub.
# Edit $RepoUrl below if you want a different repo name.

$ErrorActionPreference = "Stop"
$RepoUrl = "https://github.com/MichealGarner/fgt-config-diff.git"

if (-not (Test-Path ".git")) {
    git init
    git branch -M main
}

git add .
git commit -m "Initial commit: fgt-config-diff CLI + web UI"

$existing = (git remote get-url origin 2>$null)
if ($LASTEXITCODE -ne 0) {
    git remote add origin $RepoUrl
} else {
    git remote set-url origin $RepoUrl
}

Write-Host ""
Write-Host "Local repo is ready. Next steps:"
Write-Host "  1. Create a new public repo at https://github.com/new"
Write-Host "     - Repository name: fgt-config-diff"
Write-Host "     - Owner: MichealGarner"
Write-Host "     - Do NOT initialise with README, .gitignore, or LICENSE (we already have those)."
Write-Host "  2. Push:"
Write-Host "       git push -u origin main"
