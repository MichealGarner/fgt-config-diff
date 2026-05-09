#!/usr/bin/env bash
# One-shot helper to initialise the local git repo and push to GitHub.
# Edit the REPO_URL below if you want a different repo name.

set -euo pipefail

REPO_URL="https://github.com/MichealGarner/fgt-config-diff.git"

if [ ! -d .git ]; then
    git init
    git branch -M main
fi

git add .
git commit -m "Initial commit: fgt-config-diff CLI + web UI"

if ! git remote get-url origin >/dev/null 2>&1; then
    git remote add origin "$REPO_URL"
else
    git remote set-url origin "$REPO_URL"
fi

echo
echo "Local repo is ready. Next steps:"
echo "  1. Create a new public repo at https://github.com/new"
echo "     - Repository name: fgt-config-diff"
echo "     - Owner: MichealGarner"
echo "     - Do NOT initialise with README, .gitignore, or LICENSE (we already have those)."
echo "  2. Push:"
echo "       git push -u origin main"
