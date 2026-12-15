#!/usr/bin/env python3
"""Fetch/refresh Google locations only. Requests ONLY id + location (Place Details Essentials), nothing else is stored or published.
Fetches places that have a place_id but no location, or whose location is older than 25 days (Google allows caching lat/lng for at most 30 days).
Stops on any quota/auth/billing error; safe to re-run daily. Needs env GOOGLE_PLACES_API_KEY."""
import json, os, re, sys, datetime, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(ROOT, "data", "restaurants.json")
KEY = os.environ["GOOGLE_PLACES_API_KEY"]; TODAY = datetime.date.today()
D = json.load(open(F, encoding="utf-8")); P = D["restaurants"]
def stale(p):
    if p.get("place_id_stale"): return False
    if p.get("lat") is None: return True
    try: return (TODAY - datetime.date.fromisoformat(p.get("location_fetched",""))).days > 25
    except ValueError: return True
todo = [p for p in P if p.get("place_id") and stale(p)]
print("to fetch:", len(todo), "| no place_id (not fetched):", sum(1 for p in P if not p.get("place_id")))
abort = []; calls = [0]
def get(p):
    if abort: return
    calls[0] += 1
    r = urllib.request.Request("https://places.googleapis.com/v1/places/" + urllib.parse.quote(p["place_id"]), headers={"X-Goog-Api-Key": KEY, "X-Goog-FieldMask": "id,location"})
    try:
        with urllib.request.urlopen(r, timeout=20) as f: d = json.load(f)
        loc = d.get("location") or {}
        if loc.get("latitude") is not None: p["lat"], p["lng"], p["location_fetched"] = loc["latitude"], loc["longitude"], TODAY.isoformat()
        if d.get("id") and d["id"] != p["place_id"]: p["place_id"] = d["id"]
    except urllib.error.HTTPError as e:
        if e.code == 404: p["place_id_stale"] = True
        else: abort.append("HTTP %d: %s" % (e.code, e.read().decode()[:160].replace("\n"," ")))
    except Exception as e: abort.append(str(e))
with ThreadPoolExecutor(3) as ex: list(ex.map(get, todo))
# drop locations older than 30 days from the data file (compliance)
for p in P:
    try: old = p.get("lat") is not None and (TODAY - datetime.date.fromisoformat(p["location_fetched"])).days > 30
    except Exception: old = p.get("lat") is not None
    if old: p.pop("lat", None); p.pop("lng", None); p.pop("location_fetched", None)
D["generated"] = TODAY.isoformat()
json.dump(D, open(F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
have = sum(1 for p in P if p.get("lat") is not None)
print("calls:", calls[0], "| with location now:", have, "of", len(P), "| remaining:", sum(1 for p in P if p.get("place_id") and stale(p)))
if abort: print("STOPPED:", abort[0]); sys.exit(0)
