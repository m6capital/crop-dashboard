#!/usr/bin/env bash
# Rebuild dashboard content from /mnt/project-files and push it; Cloudflare Pages redeploys on push.
# Usage: bash publish.sh [extra args for build_dashboard.py]
set -euo pipefail
DIR=/home/user/crop-dashboard
if ! git -C "$DIR" rev-parse HEAD >/dev/null 2>&1; then
  (cd /; git clone --depth 1 https://github.com/m6capital/crop-dashboard "$DIR")
fi
git -C "$DIR" pull --rebase origin main || true
python3 -c "import markdown" 2>/dev/null || pip install -q markdown
python3 "$DIR/scripts/build_dashboard.py" "$DIR" "$@"
cd "$DIR"
git add -A site
if git diff --cached --quiet; then echo "No changes to publish."; exit 0; fi
git -c user.name="M6 dashboard bot" -c user.email="noreply@anthropic.com" commit -q -m "Dashboard refresh $(date -u +%F)"
for i in 1 2 3; do
  git pull --rebase origin main || true
  if git -c push.negotiate=true push origin HEAD:main; then break; fi
done
echo "Published."
