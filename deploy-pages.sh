#!/usr/bin/env bash
# Build and publish the site to GitHub Pages (branch gh-pages).
#
#   ./deploy-pages.sh                                  # publish to the Pages URL
#   BP_BASE_URL=https://beyondpump.app ./deploy-pages.sh   # publish for the real domain
#
# Override the repository with BP_DEPLOY_REMOTE=git@github.com:owner/repo.git
set -euo pipefail
cd "$(dirname "$0")"

BASE="${BP_BASE_URL:-https://tianzeteam.github.io/beyondpump-website}"
REMOTE="${BP_DEPLOY_REMOTE:-https://github.com/tianzeteam/beyondpump-website.git}"

echo "base url: $BASE"
BP_BASE_URL="$BASE" python3 build.py
python3 check.py

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -r dist/. "$tmp/"
cd "$tmp"
git init -q
git add -A
git -c user.email=deploy@local -c user.name=deploy commit -qm "deploy: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
git push -q -f "$REMOTE" HEAD:gh-pages

echo "published: $BASE"
