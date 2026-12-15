#!/usr/bin/env python3
"""Ingest Maps Manager's export (own curation) and open data into data/*.json. Re-runnable: drop new batches into the export folder and run again.
Inputs: EXPORT_DIR (default /workspace/restaurant-paris/export_for_pro): list_membership.tsv, coverage.tsv, occasions.tsv, evidence.tsv, martin_picks.tsv, occasions_skipped.tsv.
Private working files (never committed) live in PRIVATE (default ../private): restaurants_base.json (unfiltered base), geo_cache.json, metro.json.
Open data: coordinates from Base Adresse Nationale (api-adresse.data.gouv.fr, Licence Ouverte Etalab); metro stations from Ile-de-France Mobilites open data (data.iledefrance-mobilites.fr).
Outputs: data/restaurants.json (public, filtered), data/coverage.json. Places tagged Non by Martin, and places flagged as breaking the selection rules, are dropped. Non wins over Ok."""
import csv, json, math, os, re, subprocess, sys, unicodedata, urllib.request, urllib.parse, collections, io
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPORT = os.environ.get("EXPORT_DIR", "/workspace/restaurant-paris/export_for_pro")
PRIVATE = os.environ.get("PRIVATE_DIR", os.path.join(ROOT, "..", "private")); os.makedirs(PRIVATE, exist_ok=True)
def norm(s): return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
def chij(s):
    m = re.search(r"(ChIJ[\w-]+)", s or ""); return m.group(1) if m else None
def tsv(name):
    f = os.path.join(EXPORT, name)
    if not os.path.exists(f): return []
    return list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"))
def jl(f, default):
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else default
base_f = os.path.join(PRIVATE, "restaurants_base.json"); pub_f = os.path.join(ROOT, "data", "restaurants.json")
B = jl(base_f, None)
if B is None:
    B = json.load(open(pub_f, encoding="utf-8"))
    for p in B["restaurants"]:
        for k in ("lat","lng","location_fetched","place_id_stale"): p.pop(k, None)
LISTS = json.load(open(os.path.join(ROOT, "data", "lists.json"), encoding="utf-8"))["lists"]
LID = {l["maps_name"]: l["id"] for l in LISTS if l["maps_name"]}
P = B["restaurants"]
def find(name, pid=None, url=None, pc=None, index=None):
    pid = pid or chij(url)
    if pid and pid in index["pid"]: return index["pid"][pid]
    n = norm(name); c = index["name"].get(n)
    if c:
        if pc:
            m = [p for p in c if pc in (p.get("address") or "")]
            if m: return m[0]
        return c[0]
    return None
def reindex():
    ix = {"pid": {}, "name": collections.defaultdict(list)}
    for p in P:
        if p.get("place_id"): ix["pid"].setdefault(p["place_id"], p)
        ix["name"][norm(p["name"])].append(p)
    return ix
IX = reindex()
stats = collections.Counter()
# 1. membership (confident lists are authoritative)
cov = {r["list_name"]: r for r in tsv("coverage.tsv")}
conf = {LID[n] for n, r in cov.items() if r.get("confident") == "yes" and n in LID}
rows = [r for r in tsv("list_membership.tsv") if r["list_name"] in LID and LID[r["list_name"]] in conf]
if rows:
    for p in P: p["lists"] = [i for i in p["lists"] if i not in conf]
    nid = max(int(p["id"][1:]) for p in P) + 1
    for r in rows:
        pid = r["place_id"] if r["place_id"].startswith("ChIJ") else chij(r["maps_url"]); pc = (re.search(r"75\d{3}", r["address_or_postcode"]) or [None])[0]
        p = find(r["place_name"], pid=pid, pc=pc, index=IX)
        if not p:
            addr = re.sub(r"\s{2,}", ", ", r["address_or_postcode"].strip()) if r["address_or_postcode"] else None
            a = int(pc[2:]) if pc and int(pc[2:]) <= 20 else None
            q = {"id": "p%03d" % nid, "name": r["place_name"].strip(), "address": addr, "arrondissement": a, "maps_url": ("https://www.google.com/maps/search/?api=1&query=%s&query_place_id=%s" % (urllib.parse.quote_plus(r["place_name"]), pid)) if pid else "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote_plus(r["place_name"] + " Paris"), "lists": []}
            if pid: q["place_id"] = pid
            nid += 1; P.append(q); IX = reindex(); p = q; stats["new_places"] += 1
        if LID[r["list_name"]] not in p["lists"]: p["lists"].append(LID[r["list_name"]])
    P[:] = [p for p in P if p["lists"] or p.get("arrondissement") is None and False]
    IX = reindex()
stats["membership_rows"] = len(rows)
# 2. exclusions
non = set(); ok = set()
for r in tsv("martin_picks.tsv"):
    if r.get("martin_tag") not in ("Ok", "Non"): continue
    p = find(r["place_name"], pid=chij(r["maps_url_or_place_id"]), index=IX)
    (non if r["martin_tag"] == "Non" else ok).add(p["id"] if p else "name:" + norm(r["place_name"]))
bad = set()
for r in tsv("occasions_skipped.tsv"):
    if r["why_skipped"].startswith("row skipped: status"):
        p = find(r["place_name"], index=IX); bad.add(p["id"] if p else "name:" + norm(r["place_name"]))
drop = {k for k in non | bad}
stats["non"] = len([1 for k in non if not k.startswith("name:")]); stats["rule_breakers"] = len([1 for k in bad if not k.startswith("name:")]); stats["picks_unmatched"] = len([1 for k in non | bad if k.startswith("name:")])
json.dump(B, open(base_f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
P = [p for p in P if p["id"] not in drop and "name:" + norm(p["name"]) not in drop]
IX = reindex()
# 3. geocode addresses (BAN, open data)
geo = jl(os.path.join(PRIVATE, "geo_cache.json"), {})
todo = [p for p in P if p.get("address") and p["address"] not in geo and re.search(r"75\d{3}", p["address"])]
if todo:
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(["addr"])
    for p in todo: w.writerow([re.sub(r",?\s*France$", "", p["address"])])
    fn = os.path.join(PRIVATE, "ban_in.csv"); open(fn, "w", encoding="utf-8").write(buf.getvalue())
    out = subprocess.run(["curl", "-s", "-m", "120", "-F", "data=@" + fn, "-F", "columns=addr", "https://api-adresse.data.gouv.fr/search/csv/"], capture_output=True, text=True).stdout
    for p, r in zip(todo, csv.DictReader(io.StringIO(out))):
        try: geo[p["address"]] = {"lat": float(r["latitude"]), "lng": float(r["longitude"]), "score": float(r["result_score"]), "pc": r["result_postcode"]}
        except Exception: geo[p["address"]] = None
    json.dump(geo, open(os.path.join(PRIVATE, "geo_cache.json"), "w", encoding="utf-8"), ensure_ascii=False)
# 4. metro stations (IDF Mobilites open data)
mf = os.path.join(PRIVATE, "metro.json"); M = jl(mf, None)
if M is None:
    st = {}
    for off in range(0, 500, 100):
        d = json.load(urllib.request.urlopen("https://data.iledefrance-mobilites.fr/api/explore/v2.1/catalog/datasets/emplacement-des-gares-idf/records?limit=100&offset=%d&where=%s" % (off, urllib.parse.quote('mode="METRO"')), timeout=60))
        for r in d["results"]:
            s = st.setdefault(r["nom_zdc"], {"name": r["nom_zdc"], "lines": set(), "pts": []}); s["lines"].add(str(r["indice_lig"])); s["pts"].append((r["geo_point_2d"]["lat"], r["geo_point_2d"]["lon"]))
    M = [{"name": s["name"], "lines": sorted(s["lines"]), "lat": sum(x[0] for x in s["pts"]) / len(s["pts"]), "lng": sum(x[1] for x in s["pts"]) / len(s["pts"])} for s in st.values() if 48.8 < s["pts"][0][0] < 48.92 and 2.2 < s["pts"][0][1] < 2.5]
    json.dump(M, open(mf, "w", encoding="utf-8"), ensure_ascii=False)
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(x))
HOODS = json.load(open(os.path.join(ROOT, "data", "neighborhoods.json"), encoding="utf-8"))["neighborhoods"]
for p in P:
    for k in ("lat", "lng", "coord_source", "metro", "neighborhoods"): p.pop(k, None)
    g = geo.get(p.get("address") or "")
    a = p.get("arrondissement")
    if g and g["score"] >= 0.5 and g["pc"].startswith("75") and (not a or g["pc"][-2:] == "%02d" % a):
        p["lat"], p["lng"], p["coord_source"] = round(g["lat"], 5), round(g["lng"], 5), "BAN (Etalab open data) geocoding of the address"
        near = min(M, key=lambda s: hav(p["lat"], p["lng"], s["lat"], s["lng"]))
        p["metro"] = {"name": near["name"], "lines": near["lines"], "straight_line_m": round(hav(p["lat"], p["lng"], near["lat"], near["lng"]) / 10) * 10}
        p["neighborhoods"] = [h["slug"] for h in HOODS if hav(p["lat"], p["lng"], h["lat"], h["lng"]) <= h["radius_m"]]
stats["geocoded"] = sum(1 for p in P if p.get("lat") is not None)
# 5. occasions / evidence (own curation from Maps Manager)
def okey(s):
    t = norm(s.replace("–", "-"))
    for pre, key, sub in [("date30", "date-2", None), ("date60", "date-3", None), ("date100", "date-4", None), ("date", "date-1", None), ("anniversairepetit", "birthday", "small"), ("anniversairegrande", "birthday", "large"), ("anniversaireprivat", "birthday", "private"),
                          ("groupes", "groups-8-plus", None), ("business", "business", None), ("famille", "family", None), ("solocomptoir", "solo", "counter"), ("solorapide", "solo", "quick"), ("experience", "experience", None)]:
        if t.startswith(pre): return key, sub
    return None, None
for p in P:
    for k in ("occ", "price_band", "vibes", "max_group", "noise", "book_ahead", "kids", "evidence", "evidence_count"): p.pop(k, None)
unm = 0
for r in tsv("occasions.tsv"):
    p = find(r["place_name"], url=r["maps_url_or_postcode"], index=IX)
    k, sub = okey(r["occasion_list"])
    if not p or not k: unm += 1; continue
    o = {"id": k, "reason": r["reason"].strip()}
    if sub: o["sub"] = sub
    if r.get("price_band"): o["price_band"] = r["price_band"].strip()
    if r.get("vibe_tags"): o["vibes"] = [v.strip() for v in r["vibe_tags"].split(",") if v.strip()]
    p.setdefault("occ", [])
    if not any(x["id"] == k and x.get("sub") == sub for x in p["occ"]): p["occ"].append(o)
for p in P:
    if p.get("occ"):
        bands = [o["price_band"] for o in p["occ"] if o.get("price_band")]
        if bands: p["price_band"] = collections.Counter(bands).most_common(1)[0][0]
        v = sorted({x for o in p["occ"] for x in o.get("vibes", [])})
        if v: p["vibes"] = v
for r in tsv("evidence.tsv"):
    p = find(r["place_name"], pid=chij(r["place_id"]), url=r["place_id"], index=IX)
    if not p: unm += 1; continue
    n = int(r["supporting_reviews"]) if (r.get("supporting_reviews") or "").strip().isdigit() else None
    e = {"tag": r["tag"], "conclusion": r["conclusion"].strip(), "supporting_reviews": n}
    p.setdefault("evidence", []).append(e)
    if r["tag"] == "group_max_size":
        nums = [int(x) for x in re.findall(r"\d+", r["conclusion"])]
        if nums: p["max_group"] = max(nums)
    elif r["tag"] == "noise": p["noise"] = e["conclusion"]
    elif r["tag"] == "booking_lead_time": p["book_ahead"] = e["conclusion"]
    elif r["tag"] == "kids": p["kids"] = e["conclusion"]
    elif r["tag"] == "price_band" and not p.get("price_band"): p["price_band"] = e["conclusion"]
for p in P:
    if p.get("evidence"):
        ns = [e["supporting_reviews"] for e in p["evidence"] if e["supporting_reviews"] is not None]
        p["evidence_count"] = sum(ns) if ns else None
stats["occ_places"] = sum(1 for p in P if p.get("occ")); stats["evidence_places"] = sum(1 for p in P if p.get("evidence")); stats["unmatched_rows"] = unm
B2 = {"generated": __import__("datetime").date.today().isoformat(), "note": "Places recorded as added to Martin Crescenzo's Google Maps lists (own curation). Coordinates: geocoded from the address with the open Base Adresse Nationale; nearest metro: Ile-de-France Mobilites open data. Occasion tags, reasons, price bands and vibes: our own words, from Maps Manager's review-based classification (no review text, no Google ratings, prices or hours).", "restaurants": P}
json.dump(B2, open(pub_f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"confident_lists": sorted(conf), "partial_lists": sorted(LID[n] for n in cov if n in LID and LID[n] not in conf)}, open(os.path.join(ROOT, "data", "coverage.json"), "w"), indent=1)
print(dict(stats), "| places public:", len(P))
