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
INDEXNOW_KEY="$(python3 -c 'import json; print(json.load(open("site.json"))["indexnow_key"])')"
SITEMAP_FILE="$(pwd)/dist/sitemap.xml"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -r dist/. "$tmp/"
cd "$tmp"
git init -q
git add -A
git -c user.email=deploy@local -c user.name=deploy commit -qm "deploy: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
git push -q -f "$REMOTE" HEAD:gh-pages

HOST="$(printf %s "$BASE" | sed -e 's#https\?://##' -e 's#/.*##')"
URLS_JSON="$(grep -o '<loc>[^<]*</loc>' "$SITEMAP_FILE" | sed -e 's/<loc>//' -e 's#</loc>##' | python3 -c 'import sys, json; print(json.dumps([l.strip() for l in sys.stdin if l.strip()]))')"
curl -fsS -X POST "https://api.indexnow.org/indexnow" -H "Content-Type: application/json" \
  -d "{\"host\":\"$HOST\",\"key\":\"$INDEXNOW_KEY\",\"urlList\":$URLS_JSON}" \
  || echo "warning: IndexNow ping failed" >&2

echo "published: $BASE"
