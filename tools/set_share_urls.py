#!/usr/bin/env python3
"""Usage: python3 tools/set_share_urls.py shares.tsv   (columns: list_name<TAB>share_url; list_name = Google Maps name e.g. 'TOP MAP 9 ARRT'; header row allowed). Then run python3 build.py."""
import json, sys, os, csv
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "lists.json")
D = json.load(open(f, encoding="utf-8")); by = {l["maps_name"]: l for l in D["lists"] if l["maps_name"]}
n = 0
for row in csv.reader(open(sys.argv[1], encoding="utf-8"), delimiter="\t"):
    if len(row) >= 2 and row[0].strip() in by and row[1].strip().startswith("http"): by[row[0].strip()]["share_url"] = row[1].strip(); n += 1
json.dump(D, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("updated", n)
