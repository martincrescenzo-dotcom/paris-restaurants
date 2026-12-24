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
for p in P:
    if not p.get("arrondissement"):
        a = [int(i[4:]) for i in p["lists"] if i.startswith("arr-")]
        if len(set(a)) == 1: p["arrondissement"] = a[0]; stats["arr_from_list"] += 1
# 1b. merge duplicates (same street address + compatible name), e.g. a list copy without place_id
def addr_key(a):
    m = re.search(r"75\d{3}", a or ""); st = re.sub(r"\bste\b", "sainte", re.sub(r"\bst\b", "saint", (a or "").split(",")[0], flags=re.I), flags=re.I)
    return (norm(st), m.group(0)) if m and re.match(r"\s*\d", st) else None
def nm_ok(a, b):
    na, nb = norm(a), norm(b)
    return bool(na and nb and (na in nb or nb in na or na[:5] == nb[:5]))
def merge(keep, dup):
    for i in dup["lists"]:
        if i not in keep["lists"]: keep["lists"].append(i)
    if not keep.get("place_id") and dup.get("place_id"): keep["place_id"] = dup["place_id"]; keep["maps_url"] = dup.get("maps_url") or keep.get("maps_url")
    if not keep.get("address") and dup.get("address"): keep["address"] = dup["address"]
    if not keep.get("arrondissement") and dup.get("arrondissement"): keep["arrondissement"] = dup["arrondissement"]
    if not keep.get("osm") and dup.get("osm"): keep["osm"] = dup["osm"]
rank = lambda p: (0 if p.get("place_id") else 1, -len(p["lists"]), p["id"])
groups = collections.defaultdict(list)
for p in P:
    k = addr_key(p.get("address"))
    if k: groups[k].append(p)
gone = set()
for k, g in groups.items():
    g.sort(key=rank)
    for d in g[1:]:
        if d["id"] not in gone and nm_ok(g[0]["name"], d["name"]): merge(g[0], d); gone.add(d["id"])
P = [p for p in P if p["id"] not in gone]; IX = reindex(); stats["merged_dupes"] = len(gone)
# 2. exclusions
non = set(); ok = set()
for r in tsv("martin_picks.tsv"):
    if r.get("martin_tag") not in ("Ok", "Non"): continue
    p = find(r["place_name"], pid=chij(r["maps_url_or_place_id"]), index=IX)
    (non if r["martin_tag"] == "Non" else ok).add(p["id"] if p else "name:" + norm(r["place_name"]))
bad = set()
for r in tsv("occasions_skipped.tsv"):
    why = r["why_skipped"].strip().lower()
    # Maps Manager exclusions: rule-breaking rows, EXCLUDE rows (closed, below 4.8, not a restaurant, ambiguous) and closed places
    if why.startswith("row skipped: status") or r.get("tag_or_field", "").strip() == "EXCLUDE" or why.startswith("permanently closed"):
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
        if not a and g["pc"].startswith("750"): p["arrondissement"] = int(g["pc"][-2:])
stats["geocoded"] = sum(1 for p in P if p.get("lat") is not None)
# 4b. OpenStreetMap open data (ODbL). Cached Overpass response; conservative match: <= 45 m and normalised name match.
OSM_F = os.environ.get("OSM_CACHE", os.path.join(ROOT, "..", "cache", "overpass_paris.json"))
STOP = {"restaurant","le","la","les","l","chez","paris","cafe","bistrot","bistro","bar","the","de","du","des","et","au","aux"}
def toks(s):
    t = re.sub(r"[^a-z0-9 ]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split()
    return [x for x in t if x not in STOP and len(x) > 1]
def name_match(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb: return False
    if na == nb: return True
    ta, tb = toks(a), toks(b)
    if not ta or not tb: return False
    ka, kb = "".join(ta), "".join(tb)
    if ka == kb: return True
    if min(len(ka), len(kb)) >= 4 and (kb.startswith(ka) or ka.startswith(kb)): return True
    sa, sb = set(ta), set(tb)
    return len(sa & sb) >= 1 and len(sa & sb) / min(len(sa), len(sb)) >= 0.99 and max(len(x) for x in sa & sb) >= 4
def near_info(p):
    near = min(M, key=lambda s: hav(p["lat"], p["lng"], s["lat"], s["lng"]))
    p["metro"] = {"name": near["name"], "lines": near["lines"], "straight_line_m": round(hav(p["lat"], p["lng"], near["lat"], near["lng"]) / 10) * 10}
    p["neighborhoods"] = [h["slug"] for h in HOODS if hav(p["lat"], p["lng"], h["lat"], h["lng"]) <= h["radius_m"]]
for p in P: p.pop("osm", None)
if os.path.exists(OSM_F):
    els = []
    for x in json.load(open(OSM_F, encoding="utf-8")).get("elements", []):
        t = x.get("tags", {}); la = x.get("lat") or (x.get("center") or {}).get("lat"); lo = x.get("lon") or (x.get("center") or {}).get("lon")
        if la and t.get("name"): els.append((la, lo, t, "%s/%s" % (x["type"], x["id"])))
    grid = collections.defaultdict(list)
    for e in els: grid[(int(e[0] * 500), int(e[1] * 330))].append(e)
    byname = collections.defaultdict(list)
    for e in els: byname[norm(e[2]["name"])].append(e)
    def cands(la, lo):
        gi, gj = int(la * 500), int(lo * 330)
        return [e for di in (-1, 0, 1) for dj in (-1, 0, 1) for e in grid.get((gi + di, gj + dj), [])]
    for p in P:
        hit = None
        if p.get("lat") is not None:
            cs = [(hav(p["lat"], p["lng"], e[0], e[1]), e) for e in cands(p["lat"], p["lng"]) if name_match(p["name"], e[2]["name"])]
            cs = [c for c in cs if c[0] <= 45]
            if cs: hit = min(cs, key=lambda c: c[0])[1]
        else:
            cs = byname.get(norm(p["name"]), [])
            if len(cs) == 1 and len(norm(p["name"])) >= 5:
                e = cs[0]; pcode = e[2].get("addr:postcode", "")
                if not p.get("arrondissement") or not pcode or pcode == "750%02d" % p["arrondissement"]:
                    hit = e; p["lat"], p["lng"], p["coord_source"] = round(e[0], 5), round(e[1], 5), "OpenStreetMap (ODbL) position of the unique same-name venue in Paris"
                    near_info(p); stats["coords_from_osm"] += 1
                    if not p.get("arrondissement") and pcode.startswith("750"): p["arrondissement"] = int(pcode[-2:])
        if not hit: continue
        t = hit[2]; o = {"osm_id": hit[3]}
        w = t.get("website") or t.get("contact:website")
        if w and re.match(r"https?://", w) and not re.search(r"google\.|facebook\.com|instagram\.com", w): o["website"] = w.split(";")[0].strip()
        elif w and re.match(r"https?://", w): o["social"] = w.split(";")[0].strip()
        if t.get("cuisine"): o["osm_cuisine"] = sorted({c.strip().lower() for c in t["cuisine"].split(";") if c.strip()})
        if t.get("outdoor_seating") in ("yes", "no"): o["outdoor_seating"] = t["outdoor_seating"]
        if t.get("wheelchair") in ("yes", "no", "limited"): o["wheelchair"] = t["wheelchair"]
        for k in ("vegetarian", "vegan"):
            v = t.get("diet:" + k)
            if v in ("yes", "only", "limited", "no"): o["diet_" + k] = v
        if t.get("opening_hours"): o["opening_hours_osm"] = t["opening_hours"]
        if t.get("reservation") in ("yes", "required", "recommended", "no"): o["reservation_osm"] = t["reservation"]
        if t.get("amenity"): o["osm_type"] = t["amenity"]
        p["osm"] = o; stats["osm_matched"] += 1
        for k in ("website", "outdoor_seating", "wheelchair", "diet_vegetarian", "diet_vegan", "osm_cuisine", "opening_hours_osm"):
            if k in o: stats["osm_" + k] += 1
byosm = collections.defaultdict(list)
for p in P:
    if p.get("osm"): byosm[p["osm"]["osm_id"]].append(p)
gone = set()
for g in byosm.values():
    g.sort(key=rank)
    for d in g[1:]: merge(g[0], d); gone.add(d["id"])
P = [p for p in P if p["id"] not in gone]; IX = reindex(); stats["merged_dupes_osm"] = len(gone)
stats["geocoded"] = sum(1 for p in P if p.get("lat") is not None)
# 5. occasions / evidence (own curation from Maps Manager)
def okey(s):
    t = norm(s.replace("–", "-"))
    for pre, key, sub in [("date30", "date-2", None), ("date60", "date-3", None), ("date100", "date-4", None), ("date", "date-1", None), ("anniversairepetit", "birthday", "small"), ("anniversairegrande", "birthday", "large"), ("anniversaireprivat", "birthday", "private"),
                          ("groupes", "groups-8-plus", None), ("business", "business", None), ("famille", "family", None), ("solocomptoir", "solo", "counter"), ("solorapide", "solo", "quick"), ("experience", "experience", None)]:
        if t.startswith(pre): return key, sub
    return None, None
# Publication rules: no Google counts, prices, attributes or reviewer-attributed text ever reach the public files.
# The export's price bands and price_band_eur come from Google's price field, so they are not published; bands come only from restaurants' own websites or the venue format (build.py).
PRIVATE_TAGS = {"price_band", "price_band_eur", "about_attributes", "occasion_summary"}
def own_words(t):
    t = re.sub(r"\((?:[^()]*\b(?:reviews?|reviewers?|reports?|reported|mention\w*|about|listing)\b[^()]*)\)", "", t or "", flags=re.I)
    parts = [x.strip() for x in re.split(r"[;,]", t) if x.strip() and not re.search(r"\b(per listing|listing|per about|google|about tab)\b|\d[.,]\d|\brating\b", x, re.I)]
    t = ", ".join(parts)
    for a, b in ((r"described as romantic by (some|a) reviewers?", "suits a romantic dinner"), (r"reviewers call it ideal for", "suits"), (r"reviewers (mention|suggest)", "suits"), (r"mentioned in older reviews", "served in the past, check first"), (r"^kids mentioned$", "families come with kids"), (r"^kids mentioned", "families come with kids"), (r"^groups mentioned", "takes groups"), (r"^birthdays mentioned", "used for birthdays"), (r"\b(noise )?mention(ed|s)?( once)?\b", ""), (r"\b(per|in|by|from) (some |several |older |recent )?(reviews?|reviewers?)\b", ""), (r"\s+([,.])", r"\1")):
        t = re.sub(a, b, t, flags=re.I)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,;()")
    if t.count("(") != t.count(")"): t = re.sub(r"\s*\([^)]*$", "", t).replace(")", "") if t.count("(") > t.count(")") else t.replace(")", "")
    return None if not t or re.search(r"\breview", t, re.I) else t
for p in P:
    for k in ("occ", "price_band", "vibes", "max_group", "noise", "book_ahead", "kids", "evidence", "evidence_count", "brunch_evidence"): p.pop(k, None)
unm = 0
for r in tsv("occasions.tsv"):
    p = find(r["place_name"], url=r["maps_url_or_postcode"], index=IX)
    k, sub = okey(r["occasion_list"])
    if not p or not k: unm += 1; continue
    why = own_words(r["reason"])
    if not why: stats["occ_dropped_listing_only"] += 1; continue
    o = {"id": k, "reason": why}
    if sub: o["sub"] = sub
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
    pid, name = r["place_id"] or "", r["place_name"] or ""; tag, text = r["tag"], r["conclusion"] or ""
    if name.startswith("http") or re.fullmatch(r"75\d{3}", name): pid, name = name, pid  # later batches write name first
    if tag in PRIVATE_TAGS: continue
    p = find(name, pid=chij(pid), url=pid, pc=pid if re.fullmatch(r"75\d{3}", pid) else None, index=IX)
    if not p: unm += 1; continue
    if tag == "vibe_and_logistics":
        m = re.search(r"group size: *(?:up to )?(\d+)", text)
        if m and not p.get("max_group"): p["max_group"] = int(m.group(1))
        m = re.search(r"noise: *(very quiet|quiet|calm|moderate/lively|moderate|lively|loud)\b", text)
        if m and not p.get("noise"): p["noise"] = m.group(1)
        continue
    c = own_words(text)
    if not c: continue
    p.setdefault("evidence", []).append({"tag": tag, "conclusion": c})
    if tag == "group_max_size":
        nums = [int(x) for x in re.findall(r"\d+", c)]
        if nums: p["max_group"] = max(nums)
    elif tag == "noise": p["noise"] = c
    elif tag == "booking_lead_time": p["book_ahead"] = c
    elif tag == "kids": p["kids"] = c
    elif tag in ("business_lunch", "brunch"): p.setdefault("_ev_occ", []).append((tag, c))
for p in P:
    for tag, concl in p.pop("_ev_occ", []):
        p.setdefault("occ", [])
        if tag == "business_lunch" and not any(o["id"] == "business" for o in p["occ"]): p["occ"].append({"id": "business", "reason": concl})
        elif tag == "brunch": p["brunch_evidence"] = concl
    if not p.get("occ"): p.pop("occ", None)
stats["occ_places"] = sum(1 for p in P if p.get("occ")); stats["evidence_places"] = sum(1 for p in P if p.get("evidence")); stats["unmatched_rows"] = unm
# 6. signals from each restaurant's OWN website (tools/enrich_websites.py; never Google)
WEB_F = os.path.join(ROOT, "..", "cache", "websites", "extracted.json")
GOODBOOK = re.compile(r"(?i)bookings\.zenchef\.com/results|widget\.thefork\.|thefork\.[a-z.]+/restaurant/|module\.lafourchette\.com|sevenrooms\.com/(explore|reservations)|opentable\.[a-z.]+/(r/|restref|restaurant)|resy\.com/cities|exploretock\.com/[a-z]|formitable\.com|guestonline\.|covermanager\.com/reserv")
WEB = jl(WEB_F, {})
DISC = jl(os.path.join(ROOT, "..", "cache", "websites", "discovered.json"), {})
for p in P:
    p.pop("site", None); w = WEB.get(p["id"])
    if not w or not w.get("fetched"): continue
    site = {}
    if w.get("booking_provider"):
        u = w.get("booking_url") or ""
        site["booking_provider"] = w["booking_provider"]
        if w["booking_provider"] == "own_site" or GOODBOOK.search(u): site["booking_url"] = u
        elif w["booking_provider"] == "own_site": pass
    if w.get("price_band_site"): site["price_band_site"] = w["price_band_site"]; site["price_basis"] = w.get("price_basis")
    if w.get("site_signals"): site["signals"] = w["site_signals"]
    if w.get("site_cuisines"): site["cuisines"] = w["site_cuisines"]
    if w.get("site_themes"): site["themes"] = w["site_themes"]
    if p["id"] in DISC: site["website"] = DISC[p["id"]]
    if site:
        site["source"] = "restaurant_website"; p["site"] = site
        stats["site_" + "_".join(sorted(k for k in site if k in ("booking_url","price_band_site")) or ["signals"])] += 1
        # Add conservative occasion tags backed directly by the restaurant's own website (never Google)
        ss = site.get("signals") or {}
        have_occ = {o["id"] for o in p.get("occ", [])}
        if ss.get("lunch_menu") and "business" not in have_occ:
            p.setdefault("occ", []).append({"id": "business", "reason": "lunch set menu stated on the restaurant's own website"})
            have_occ.add("business")
        if ss.get("tasting_menu") and "experience" not in have_occ:
            p.setdefault("occ", []).append({"id": "experience", "reason": "tasting menu stated on the restaurant's own website"})
            have_occ.add("experience")
        if (ss.get("group_friendly") or ss.get("private_room")) and "groups-8-plus" not in have_occ:
            p.setdefault("occ", []).append({"id": "groups-8-plus", "reason": "groups or private dining stated on the restaurant's own website"})
            have_occ.add("groups-8-plus")
stats["site_places"] = sum(1 for p in P if p.get("site"))
stats["occ_places"] = sum(1 for p in P if p.get("occ"))
B2 = {"generated": __import__("datetime").date.today().isoformat(), "note": "Places recorded as added to Martin Crescenzo's Google Maps lists (own curation). Field osm: OpenStreetMap contributors (ODbL), matched by name within 45 m. Coordinates: geocoded from the address with the open Base Adresse Nationale; nearest metro: Ile-de-France Mobilites open data. Occasion tags, reasons and vibes: our own words (no review text or counts, no Google ratings, prices, hours or attributes). Price bands: restaurants' own websites or venue format only.", "restaurants": P}
json.dump(B2, open(pub_f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"confident_lists": sorted(conf), "partial_lists": sorted(LID[n] for n in cov if n in LID and LID[n] not in conf)}, open(os.path.join(ROOT, "data", "coverage.json"), "w"), indent=1)
print(dict(stats), "| places public:", len(P))
