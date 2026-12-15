#!/usr/bin/env python3
"""One-off data prep: reads Martin's working files, writes data/lists.json and data/restaurants.json (only when they don't exist or --force)."""
import csv, json, re, sys, unicodedata, urllib.parse, os
SRC = "/workspace/restaurant-paris/"
OUT = sys.argv[1]
def norm(s): 
    s = unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+","",s)
def clean_addr(a):
    a = re.sub(r"\s+(75\d{3}) Paris,? France\s*$", r"  \1 Paris  France", a.strip())
    return _ca(a)
def _ca(a): return ", ".join(p.strip() for p in re.split(r"\s{2,}", a.strip()) if p.strip())
def arr_of(addr):
    m = re.search(r"\b75(0\d\d|1[0-9]\d|[0-2]\d)\b", addr or "")
    if not m: return None
    n = int(m.group(0)[2:]); 
    return n if 1 <= n <= 20 else (n-100 if 101<=n<=120 else None)
def pid_of(url):
    m = re.search(r"query_place_id=([^&]+)", url) or re.search(r"place_id:([^&\s]+)", url)
    return m.group(1) if m else None
def maps_url(name, addr, pid=None, hexid=None):
    if pid: return "https://www.google.com/maps/search/?api=1&query=%s&query_place_id=%s" % (urllib.parse.quote_plus(name), pid)
    if hexid and ":" in hexid:
        try: return "https://www.google.com/maps?cid=%d" % int(hexid.split(":")[1],16)
        except Exception: pass
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote_plus((name+" "+(addr or "Paris")).strip())

places = {}  # key -> dict
def add(name, addr, url, lst, rating=None, reviews=None):
    name = re.sub(r"\s+"," ",name)
    addr = clean_addr(addr or ""); a = arr_of(addr)
    k = norm(name)[:12]
    for pk, p in places.items():
        if pk.split("|")[0]==k and (p["arrondissement"] is None or a is None or p["arrondissement"]==a):
            if lst not in p["lists"]: p["lists"].append(lst)
            if a and not p["arrondissement"]: p["arrondissement"]=a; p["address"]=addr
            if "query_place_id" in url and "query_place_id" not in p["maps_url"]: p["maps_url"]=url
            if rating and not p.get("rating"): p["rating"]=rating; p["reviews"]=reviews
            return
    places[k+"|"+str(len(places))] = dict(name=name.strip(), address=addr, arrondissement=a, maps_url=url, lists=[lst], rating=rating, reviews=reviews)

# ranked index for filling missing addresses
RK = {}
for row in csv.DictReader(open(SRC+"restaurant_ranked_all.csv", encoding="utf-8")): RK.setdefault(norm(row["name"])[:12], row)
# top200
for row in csv.DictReader(open(SRC+"maps_big_map_top_200.csv", encoding="utf-8")):
    addr = row["address"]; pid = None
    if not addr:
        k = RK.get(norm(row["name"])[:12])
        if k: addr = k["address"]; pid = k["place_id"]
    add(row["name"], addr, maps_url(row["name"], addr, pid=pid, hexid=row["place_id_if_found"]), "top-200")
print("top200 places", len(places))

def parse_cand(path):
    out = []
    for line in open(path, encoding="utf-8").read().splitlines():
        if not line.strip() or line.startswith("TOP MAP"): continue
        if "\t" in line: f = line.split("\t")
        elif "|" in line: f = line.split("|")
        else: f = line.strip().split(",")
        if len(f) < 6: continue
        try: float(f[2])
        except ValueError: continue
        out.append(dict(idx=f[0].strip(), name=f[1].strip(), rating=float(f[2]), reviews=int(re.sub(r"\D","",f[3]) or 0), addr=f[4], url=f[-1].strip()))
    return out
def cand_place(c):
    return c["name"], c["addr"], maps_url(c["name"], c["addr"], pid=pid_of(c["url"])), c["rating"], c["reviews"]

# arrondissements 11-20
for n in range(11, 21):
    cands = {}
    for line in open(SRC+"top%d_candidates.txt"%n, encoding="utf-8").read().splitlines():
        m = re.match(r"^(\d+)\. rank=[^|]*\| (.*)$", line)
        if not m: continue
        f = m.group(2).split(" | ")
        cands[m.group(1)] = (" | ".join(f[:-4]), f[-3], f[-1])
    saved = []
    for line in open(SRC+"top%d_progress.txt"%n, encoding="utf-8").read().splitlines():
        m = re.match(r"^(\d+)\b.*\bSAVED\s*$", line) if "NOT SAVED" not in line else None
        if m: saved.append(m.group(1))
    for i in saved:
        nm, addr, url = cands[i]
        add(nm, addr, maps_url(nm, clean_addr(addr), pid=pid_of(url)), "arr-%d"%n)
    print("arr", n, len(saved))

# themes
THEMES = {
 "japanese":("japanese_candidates.txt","japanese_progress.txt","idx"),
 "italian":("italian_candidates.txt","italian_progress.txt","idx"),
 "asian":("asian_candidates.txt","asian_progress.txt","idx"),
 "middle-eastern":("mideast_candidates.txt","mideast_progress.txt","idx"),
 "creperies":("crepes_candidates.txt","crepes_progress.txt","idx"),
 "burgers":("burger_candidates.txt","burger_progress.txt","idx"),
 "indian":("indian_candidates.txt","indian_progress.txt","idx"),
 "cocktails":("cocktail_candidates.txt","cocktail_progress.txt","idx"),
 "brunch":("brunch_candidates.txt","brunch_progress.txt","idx"),
 "vegan":("vegan_candidates.txt","vegan_progress.txt","name"),
 "wine":("wine_candidates.txt","wine_progress.txt","names"),
 "seafood":("seafood_candidates.txt","seafood_progress.txt","names"),
}
for slug,(cf,pf,mode) in THEMES.items():
    cands = parse_cand(SRC+cf); ptxt = open(SRC+pf, encoding="utf-8").read()
    chosen = []
    if mode == "idx":
        for line in ptxt.splitlines():
            m = re.match(r"^(\d+)\s*\|\s*.*\|\s*(?i:saved)\s*$", line) or re.match(r"^(\d+) .*: saved\b", line)
            if m:
                h = [c for c in cands if c["idx"]==m.group(1)]
                if not h: print("  no cand idx", slug, m.group(1))
                chosen += [c for c in h if c not in chosen]
    else:
        if mode == "name": names = [m.group(1) for m in re.finditer(r"^\d+\. (.*?) — saved", ptxt, re.M)]
        else:
            m = re.search(r"^saved \d+: (.*)$", ptxt, re.M); names = [x.strip() for x in m.group(1).split(", ")]
        for nm in names:
            nn = norm(nm); hit = [c for c in cands if norm(c["name"])==nn] or [c for c in cands if nn and (nn in norm(c["name"]) or norm(c["name"]) in nn)]
            if hit: chosen.append(hit[0])
            else: print("  UNMATCHED", slug, nm)
    for c in chosen: add(*cand_place(c)[:3], slug, *cand_place(c)[3:])
    print(slug, len(chosen))
# sweets: no progress file -> candidates only listed as candidates, not added
tsv = list(csv.DictReader(open(SRC+"lists_for_pro.tsv", encoding="utf-8"), delimiter="\t"))
json.dump({"tsv":[{k:r[k] for k in ("list_name","places","desc")} for r in tsv]}, open(OUT+"/tsv_clean.json","w"), ensure_ascii=False, indent=1)
plist = sorted(places.values(), key=lambda p:(p["arrondissement"] or 99, p["name"].lower()))
for p in plist:
    p["lists"] = sorted(set(p["lists"]))
    if not p.get("rating"): p.pop("rating",None); p.pop("reviews",None)
json.dump(plist, open(OUT+"/restaurants_raw.json","w"), ensure_ascii=False, indent=1)
print("total places", len(plist), "no arr", sum(1 for p in plist if not p["arrondissement"]))
from collections import Counter
print(Counter(l for p in plist for l in p["lists"]))
