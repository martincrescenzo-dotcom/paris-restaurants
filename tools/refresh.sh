#!/bin/sh
# Daily: fetch locations (id + location only), rebuild, publish, ping IndexNow. Safe to re-run; stops quietly on Google quota errors.
# Needs GOOGLE_PLACES_API_KEY in the environment. Locations older than 25 days are re-fetched; build.py never publishes locations older than 30 days.
set -e
cd "$(dirname "$0")/.."
python3 tools/enrich.py
python3 build.py
git add -A
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git commit -qm "Refresh locations $(date +%F)"
git push -q
python3 - <<'PY' > /tmp/indexnow.json
import json
B = "https://martincrescenzo-dotcom.github.io"
print(json.dumps({"host": "martincrescenzo-dotcom.github.io", "key": "9825c5c6e82539191df6dec8a60ef61e", "keyLocation": B + "/9825c5c6e82539191df6dec8a60ef61e.txt", "urlList": [l.strip() for l in open("urls.txt")]}))
PY
for ep in https://api.indexnow.org/indexnow https://www.bing.com/indexnow https://yandex.com/indexnow; do curl -s -o /dev/null -w "$ep %{http_code}\n" -X POST -H 'Content-Type: application/json' -d @/tmp/indexnow.json $ep; done
