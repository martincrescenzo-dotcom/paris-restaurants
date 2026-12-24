#!/bin/sh
# Re-run whenever Maps Manager adds a batch to the export folder (or daily): ingest, rebuild, publish, ping IndexNow.
# No Google API key needed (coordinates: BAN open data; metro: IDF Mobilites open data). Safe to re-run.
set -e
cd "$(dirname "$0")/.."
python3 tools/ingest.py
python3 build.py
python3 mcp/tests/smoke.py
git add -A
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git commit -qm "Refresh data $(date +%F)"
git pull --rebase -q
git push -q
python3 - <<'PY' > /tmp/indexnow.json
import json
B = "https://martincrescenzo-dotcom.github.io"
print(json.dumps({"host": "martincrescenzo-dotcom.github.io", "key": "9825c5c6e82539191df6dec8a60ef61e", "keyLocation": B + "/9825c5c6e82539191df6dec8a60ef61e.txt", "urlList": [l.strip() for l in open("urls.txt") if l.strip()]}))
PY
for ep in https://api.indexnow.org/indexnow https://www.bing.com/indexnow https://yandex.com/indexnow; do curl -s -o /dev/null -w "$ep %{http_code}\n" -X POST -H 'Content-Type: application/json' -d @/tmp/indexnow.json $ep; done
