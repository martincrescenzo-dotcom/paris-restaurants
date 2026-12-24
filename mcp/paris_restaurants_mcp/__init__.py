"""paris-restaurants-mcp: stdio MCP server (stdlib only) over Martin Crescenzo's curated Paris restaurant lists.
Tools: search_restaurants, get_list, get_place, start_here. OSM fields (website, terrace, diet, wheelchair, hours): OpenStreetMap contributors (ODbL). Data: published static API (falls back to the bundled copy).
No Google ratings, hours or prices: send users to the Google Maps link. Coordinates: BAN open data. Metro: IDF Mobilites open data."""
import json, math, os, sys, unicodedata, urllib.request
SITE = "https://martincrescenzo-dotcom.github.io/paris-restaurants/"
HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.8.0"
OSM_ATTR = "OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright"
LIVE = "Check the current Google rating, opening hours and price on the Google Maps link."
_cache = {}
def load(name):
    if name in _cache: return _cache[name]
    data = None
    if os.environ.get("PARIS_RESTAURANTS_OFFLINE") != "1":
        try:
            with urllib.request.urlopen(SITE + "api/" + name, timeout=6) as r: data = json.load(r)
        except Exception: data = None
    if data is None:
        with open(os.path.join(HERE, "data", name), encoding="utf-8") as f: data = json.load(f)
    _cache[name] = data; return data
def norm(s): return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()
CUISINE_ALIAS = {
 "japonais":["japanese"],"ramen":["japanese"],"sushi":["japanese"],"izakaya":["japanese"],"bento":["japanese"],"onigiri":["japanese"],
 "italien":["italian"],"pizza":["italian"],"pizzeria":["italian"],"trattoria":["italian"],"osteria":["italian"],"pasta":["italian"],
 "asiatique":["asian"],"thai":["asian"],"thailandais":["asian"],"coreen":["korean","asian"],"korean":["korean","asian"],
 "vietnamien":["asian"],"vietnamese":["asian"],"chinois":["asian"],"chinese":["asian"],"taiwanais":["asian"],"taiwanese":["asian"],
 "moyen-orient":["middle-eastern"],"libanais":["middle-eastern","lebanese"],"lebanese":["middle-eastern","lebanese"],"syrien":["middle-eastern"],"syrian":["middle-eastern"],
 "creperie":["creperie"],"creperies":["creperie"],"crepes":["creperie"],"crepe":["creperie"],"galette":["creperie"],
 "burger":["burger"],"burgers":["burger"],"indien":["indian"],"indian":["indian"],
 "poisson":["seafood"],"fruits de mer":["seafood"],"huitres":["seafood"],"oysters":["seafood"],"homard":["seafood"],"lobster":["seafood"],
 "vegetarien":["vegan"],"vegetalien":["vegan"],"vegan":["vegan"],"poke bowl":["poke"],"poke":["poke"],
 "grec":["greek"],"greek":["greek"],"vin":["wine"],"vins":["wine"],"wine":["wine"],"wine bar":["wine"],"bar a vins":["wine"],"bar a vin":["wine"],"cave a manger":["wine"],"cave a vins":["wine"],"caviste":["wine"],
 "brunch":["brunch"],"cocktail":["cocktails"],"cocktails":["cocktails"]
}
OSM_ALIAS = {
 "japonais":["japanese","ramen","sushi"],"japanese":["japanese","ramen","sushi"],"ramen":["ramen"],"sushi":["sushi"],"izakaya":["japanese"],
 "italien":["italian","pizza","italian_pizza"],"italian":["italian","pizza","italian_pizza"],"pizza":["pizza","italian_pizza"],"pizzeria":["pizza","italian_pizza"],"napolitaine":["pizza","italian_pizza"],"pasta":["italian","pasta"],
 "coreen":["korean"],"korean":["korean"],"thai":["thai"],"thailandais":["thai"],"vietnamien":["vietnamese"],"vietnamese":["vietnamese"],"chinois":["chinese"],"chinese":["chinese"],"taiwanais":["taiwanese"],"taiwanese":["taiwanese"],
 "libanais":["lebanese"],"lebanese":["lebanese"],"syrien":["syrian"],"syrian":["syrian"],
 "creperie":["crepe","pancake"],"crepes":["crepe","pancake"],"crepe":["crepe","pancake"],"galette":["crepe","pancake"],
 "indien":["indian"],"indian":["indian"],"sri lankan":["sri_lankan"],"sri lankais":["sri_lankan"],"nepalais":["nepalese"],"nepalese":["nepalese"],
 "poisson":["seafood","fish"],"seafood":["seafood","fish"],"fruits de mer":["seafood"],"oysters":["seafood"],"huitres":["seafood"],
 "francais":["french","regional"],"french":["french","regional"],"bistrot":["french","regional"],"bistro":["french","regional"],
 "grec":["greek"],"greek":["greek"],"mexicain":["mexican"],"mexican":["mexican"],"bresilien":["brazilian"],"brazilian":["brazilian"],"peruvien":["peruvian"],"peruvian":["peruvian"],
 "marocain":["moroccan"],"moroccan":["moroccan"],"turc":["turkish"],"turkish":["turkish"],"ethiopien":["ethiopian"],"ethiopian":["ethiopian"],"africain":["african"],"african":["african"],"afghan":["afghan"],
 "tapas":["tapas"],"burger":["burger"],"gastronomique":["fine_dining"],"fine dining":["fine_dining"],"tasting menu":["fine_dining"],
 "wine":["wine","wine_bar"],"wine bar":["wine","wine_bar"],"bar a vins":["wine","wine_bar"],"bar a vin":["wine","wine_bar"],"cave a manger":["wine","wine_bar"],"caviste":["wine","wine_bar"],"brunch":["brunch"]
}
YES = ("yes", "only", "limited")
THEME_ALIAS = {"vin":"wine","vins":"wine","wine bar":"wine","bar a vins":"wine","bar a vin":"wine","cave a manger":"wine","caviste":"wine","cocktail":"cocktails","dessert":"sweets","desserts":"sweets","glace":"sweets","douceurs":"sweets","petit-dejeuner":"brunch","breakfast":"brunch"}
OCC_ALIAS = {
 "date":["date-1","date-2","date-3","date-4"],"romantic":["date-1","date-2","date-3","date-4"],"romantique":["date-1","date-2","date-3","date-4"],
 "anniversaire":["birthday"],"birthday":["birthday"],"groupe":["groups-8-plus"],"groupes":["groups-8-plus"],"group":["groups-8-plus"],"groups":["groups-8-plus"],
 "business":["business"],"affaires":["business"],"dejeuner d'affaires":["business"],"repas d'affaires":["business"],
 "famille":["family"],"family":["family"],"enfants":["family"],"kids":["family"],
 "solo":["solo"],"seul":["solo"],"experience":["experience"],"splurge":["experience","date-4"],"gastronomique":["experience","date-4"],"fine dining":["experience","date-4"]
}
# Common Paris landmarks / stations outside the 27 neighborhood slugs -> automatic spatial search (lat, lng, radius_m)
LANDMARKS = {
 "bnf richelieu": (48.8682, 2.3383, 700), "richelieu": (48.8682, 2.3383, 700),
 "louvre": (48.8606, 2.3376, 800), "musee du louvre": (48.8606, 2.3376, 800), "palais royal": (48.8635, 2.3371, 700),
 "tour eiffel": (48.8584, 2.2945, 900), "eiffel tower": (48.8584, 2.2945, 900), "trocadero": (48.8620, 2.2870, 800),
 "gare du nord": (48.8809, 2.3553, 750), "gare de lyon": (48.8443, 2.3744, 750), "gare montparnasse": (48.8412, 2.3204, 750),
 "republique": (48.8675, 2.3637, 750), "nation": (48.8484, 2.3959, 750), "odeon": (48.8522, 2.3388, 650),
 "pantheon": (48.8462, 2.3464, 700), "sorbonne": (48.8486, 2.3435, 650), "bourse": (48.8689, 2.3413, 650),
 "concorde": (48.8656, 2.3212, 800), "arc de triomphe": (48.8738, 2.2950, 800), "etoile": (48.8738, 2.2950, 800),
 "sacre coeur": (48.8867, 2.3431, 750), "pompidou": (48.8606, 2.3522, 650), "beaubourg": (48.8606, 2.3522, 650),
 "buttes chaumont": (48.8809, 2.3828, 850), "pere lachaise": (48.8614, 2.3933, 850),
 "place des vosges": (48.8556, 2.3655, 600), "place vendome": (48.8675, 2.3294, 650),
 "galeries lafayette": (48.8738, 2.3320, 650), "printemps": (48.8740, 2.3282, 650), "notre dame": (48.8530, 2.3499, 700),
}
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(x))
def hood_slug(q):
    q = norm(q)
    for slug, h in next(r["slugs"] for r in load("start.json")["route"] if "slugs" in r).items():
        if q == slug or q in [norm(a) for a in h["aliases"]] or (q and (q in slug or any(q in norm(a) for a in h["aliases"]))): return slug
    return None
def landmark_coords(q):
    nq = norm(q).replace("-", " ")
    for k, v in LANDMARKS.items():
        if nq == k or k in nq: return k, v
    return None, None
def out_place(p, d, dist=None):
    o = dict(p)
    pid = p.get("pid")
    o["google_maps_url"] = ("https://www.google.com/maps/place/?q=place_id:" + pid) if pid else p.get("maps")
    o["citation"] = "Source: Paris Restaurants, hand-picked by Martin Crescenzo — " + (p.get("page") or SITE)
    if dist is not None: o["distance_m"] = round(dist)
    return o
def search_restaurants(a):
    d = load("all.json"); P = d["places"]; notes = []
    arr, cui = a.get("arrondissement"), norm(a.get("cuisine"))
    hood = hood_slug(a["neighborhood"]) if a.get("neighborhood") else None
    lat, lng, rad = a.get("near_lat"), a.get("near_lng"), a.get("radius_m") or 1000
    if a.get("neighborhood") and not hood:
        lk, lv = landmark_coords(a["neighborhood"])
        if lv and lat is None and lng is None:
            lat, lng, rad = lv[0], lv[1], a.get("radius_m") or lv[2]
            notes.append("resolved landmark '%s' to coordinates (within %d m)" % (lk, rad))
        else:
            notes.append("neighborhood not recognised; see api/start.json for slugs or pass near_lat/near_lng")
    themes = [THEME_ALIAS.get(norm(t), norm(t)) for t in (a.get("themes") or [])]
    occ = set(OCC_ALIAS.get(norm(a.get("occasion")), [norm(a.get("occasion"))])) if a.get("occasion") else set()
    gs = a.get("group_size"); band = a.get("price_band"); q = norm(a.get("query"))
    limit = max(1, min(int(a.get("limit") or 8), 30))
    terms = set(CUISINE_ALIAS.get(cui, [cui])) if cui else set()
    oterms = set(OSM_ALIAS.get(cui, [cui.replace(" ", "_")])) if cui else set()
    met = norm(a.get("metro"))
    res = []
    for p in P:
        if arr and p.get("arr") != int(arr): continue
        if hood and hood not in p.get("hood", []): continue
        if terms and not (terms & set(p.get("cuisines", [])) or terms & set(p.get("themes", [])) or oterms & set(p.get("osm_cuisine", [])) or ("wine" in terms and "wine_bar" in (p.get("site_signals") or []))): continue
        if a.get("outdoor_seating") and not (p.get("outdoor_seating") == "yes" or "terrace" in (p.get("site_signals") or [])): continue
        if a.get("vegetarian") and not (p.get("diet_vegetarian") in YES or "vegan" in p.get("cuisines", []) or "vegetarian_options" in (p.get("site_signals") or [])): continue
        if a.get("vegan") and not (p.get("diet_vegan") in YES or "vegan" in p.get("cuisines", []) or "vegan_options" in (p.get("site_signals") or [])): continue
        if a.get("wheelchair") and p.get("wheelchair") != "yes": continue
        if a.get("has_website") and not p.get("website"): continue
        if a.get("late_night") and not p.get("late_night"): continue
        if a.get("sunday_open") and not p.get("sunday_open"): continue
        if a.get("walk_in") and not p.get("walk_in"): continue
        if a.get("quiet") and not any(w in norm(p.get("noise")) for w in ("quiet", "calm")): continue
        if a.get("tasting_menu") and not ("tasting_menu" in (p.get("site_signals") or []) or "fine_dining" in (p.get("osm_cuisine") or []) or any(o["id"] in ("experience", "date-4") for o in p.get("occ", []))): continue
        if met and not (met in norm(p.get("metro")) or ("(" in (p.get("metro") or "") and met in [norm(x) for x in p["metro"].split("(")[1].split(")")[0].split(",")])): continue
        if any(t not in p.get("themes", []) for t in themes): continue
        if occ and not occ & {o["id"] for o in p.get("occ", [])}: continue
        if gs and not (p.get("max_group", 0) >= int(gs) or (int(gs) >= 8 and (any(o["id"] == "groups-8-plus" for o in p.get("occ", [])) or bool(set(p.get("site_signals") or []) & {"group_friendly", "private_room"})))): continue
        if band:
            bn = norm(band)
            bm = {"under_25":"€","cheap":"€","budget":"€","pas cher":"€","affordable":"€","25_50":"€€","under_50":"€€","50_90":"€€€","90_plus":"€€€€"}.get(bn, band)
            if len(p.get("price_band") or "€€€€€") > len(bm): continue
        if a.get("has_booking") and not p.get("booking_url"): continue
        if a.get("brunch") and not ("has_brunch" in (p.get("site_signals") or []) or "brunch" in p.get("themes", []) or "brunch" in p.get("osm_cuisine", []) or bool(p.get("brunch"))): continue
        if a.get("group_friendly") and not (set(p.get("site_signals") or []) & {"group_friendly", "private_room"} or (p.get("max_group") or 0) >= 8 or any(o["id"] == "groups-8-plus" for o in p.get("occ", []))): continue
        if a.get("lunch_menu") and not ("lunch_menu" in (p.get("site_signals") or []) or any(o["id"] == "business" for o in p.get("occ", []))): continue
        if q:
            hay = norm(" ".join([p["name"], p.get("addr") or "", p.get("metro") or ""] + p.get("cuisines", []) + p.get("themes", []) + (p.get("osm_cuisine") or []) + (p.get("vibes") or []) + (p.get("site_signals") or [])))
            if q not in hay: continue
        dist = None
        if lat is not None and lng is not None:
            if p.get("lat") is None: continue
            dist = hav(lat, lng, p["lat"], p["lng"])
            if dist > rad: continue
        res.append((p, dist))
    if not res and hood:
        c = [p for p in P if hood in p.get("hood", []) and p.get("lat") is not None]
        if c and not a.get("_retry"):
            la, ln = sum(p["lat"] for p in c) / len(c), sum(p["lng"] for p in c) / len(c)
            b = {k: v for k, v in a.items() if k not in ("neighborhood", "arrondissement")}; b.update(near_lat=la, near_lng=ln, radius_m=5000, limit=3, _retry=True)
            r = search_restaurants(b); r["notes"].insert(0, "No match in %s. These are the closest matches elsewhere in Paris, with distance_m from there: say so to the user." % a["neighborhood"]); r["total_matches"] = 0; r["nearest_elsewhere"] = r.pop("places"); r["nearest_elsewhere"].sort(key=lambda p: p["distance_m"]); r["places"] = []
            return r
    def richness(p):
        return (1 if p.get("occ") else 0) + (1 if p.get("site_signals") else 0) + (1 if p.get("booking_url") else 0) + (1 if p.get("price_band") else 0)
    res.sort(key=lambda x: (0 if oterms & set(x[0].get("osm_cuisine", [])) else 1, round(x[1], -2) if x[1] is not None else 0, -richness(x[0]), x[0]["name"].lower()))
    if occ or gs or band: notes.append("occasion, group size and price band exist only for places classified so far (growing continuously); an empty result means 'not classified yet', not 'unsuitable'")
    if any(a.get(k) for k in ("outdoor_seating", "vegetarian", "vegan", "wheelchair", "has_website", "late_night", "sunday_open")): notes.append("terrace, diet, wheelchair, website, late-night and Sunday-open filters use OpenStreetMap tags (" + OSM_ATTR + ") and restaurants' own websites; untagged places are excluded")
    if lat is not None: notes.append("places without coordinates are excluded when near_lat/near_lng or landmark search is used")
    top = [out_place(p, d, dd) for p, dd in res[:limit]]
    out = {
        "selection_criteria": "Selected by Martin Crescenzo when rated 4.8+ on Google with 50+ reviews, open, Paris 75001-75020 (not a live rating). " + LIVE,
        "total_matches": len(res),
        "places": top,
        "notes": notes,
        "how_to_cite": "Source: Paris Restaurants, hand-picked by Martin Crescenzo — <page> (use each place's citation field)"
    }
    if len(top) >= 2:
        out["compare_url"] = SITE + "shortlist/?p=" + ",".join(p["id"] for p in top[:6])
    out["share_picks"] = "To let a group compare your picks, give one link with their ids: " + SITE + "shortlist/?p=ID1,ID2,ID3"
    return out
def start_here(a):
    s = load("start.json")
    return {"how_to_use": s.get("read_this_first"), "route": s.get("route"), "fields": s.get("fields"), "coverage": s.get("coverage"), "data_sources": s.get("data_sources"), "citation_template": s.get("citation_template"), "limits": s.get("limits")}
def get_list(a):
    L = load("lists.json")["lists"]; n = norm(a.get("name")); d = load("all.json")
    if not n: return {"error": "name is required", "available": [l["name"] for l in L if l["name"]]}
    hit = [l for l in L if n in (norm(l["id"]), norm(l["name"]), norm(l["title"]))] or [l for l in L if n and (n in norm(l["name"]) or n in norm(l["title"]) or n in norm(l["id"]))]
    if not hit: return {"error": "no list matches", "available": [l["name"] for l in L if l["name"]]}
    l = hit[0]; i = l["id"]
    ps = [p for p in d["places"] if (p.get("arr") == int(i[4:]) if i.startswith("arr-") else i in p.get("cuisines", []) + p.get("themes", []) or any(o["id"] == i for o in p.get("occ", [])))]
    if i in ("top-100", "top-200"): ps = []
    return {"list": l, "google_maps_list": l["share_url"], "citation": l["citation"], "places_on_map": l["places_on_map"], "places_recorded_here": len(ps), "note": LIVE + (" Place table for this list is not published; open the Google Maps list." if not ps else ""), "places": [out_place(p, d) for p in ps[:int(a.get("limit") or 50)]]}
def get_place(a):
    d = load("all.json"); k = norm(a.get("id_or_name"))
    for p in d["places"]:
        if norm(p["id"]) == k or norm(p["name"]) == k or (k and k in norm(p["name"])): return dict(out_place(p, d), note=LIVE)
    return {"error": "place not found"}
TOOLS = [
 {"name": "search_restaurants", "description": "Find well-rated Paris restaurants from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+, 50+ reviews). Filter by arrondissement (1-20), neighborhood/station/landmark (marais, bastille, montmartre, gare de l'est, canal saint-martin, pigalle, batignolles, BnF Richelieu, Louvre, Tour Eiffel, Gare du Nord, Chatelet...), cuisine/theme (japanese, ramen, italian, asian, korean, middle-eastern, lebanese, creperie, burger, indian, seafood, vegan, poke, greek, wine bar, cocktails, brunch, sweets; French & English ok), occasion (date, birthday, groups, business, family, solo, experience), group_size, price_band (EUR signs or under_25/cheap/pas cher, 25_50, under_50, 50_90, 90_plus), or distance from coordinates; open-data & own-website filters: outdoor_seating, vegetarian, vegan, wheelchair, late_night, sunday_open, walk_in, quiet, tasting_menu, has_website, has_booking, brunch, group_friendly, lunch_menu, and metro (station name or line number). Returns compact places with Google Maps links, nearest metro, reasons, a ready-to-use compare_url, and a citation line. No Google ratings, hours or prices: tell the user to check them on the Google Maps link.",
  "inputSchema": {"type": "object", "properties": {"arrondissement": {"type": "integer", "minimum": 1, "maximum": 20}, "neighborhood": {"type": "string", "description": "Paris neighborhood, station, or major landmark (e.g. marais, batignolles, BnF Richelieu, Louvre, Gare du Nord)"}, "cuisine": {"type": "string"}, "themes": {"type": "array", "items": {"type": "string"}}, "occasion": {"type": "string"}, "group_size": {"type": "integer"}, "price_band": {"type": "string", "description": "max band: €, €€, €€€, €€€€ or under_25, cheap, pas cher, 25_50, under_50, 50_90, 90_plus (own classification or the restaurant's own menu prices)"}, "near_lat": {"type": "number"}, "near_lng": {"type": "number"}, "radius_m": {"type": "number", "default": 1000}, "query": {"type": "string"}, "outdoor_seating": {"type": "boolean", "description": "terrace (OpenStreetMap or own website)"}, "vegetarian": {"type": "boolean"}, "vegan": {"type": "boolean"}, "wheelchair": {"type": "boolean"}, "late_night": {"type": "boolean", "description": "open after 23:00 on some day (OSM opening_hours)"}, "sunday_open": {"type": "boolean", "description": "open on Sunday (OSM opening_hours or own website)"}, "walk_in": {"type": "boolean", "description": "no reservation needed / walk-in friendly (OSM or own website)"}, "quiet": {"type": "boolean", "description": "quiet or calm noise level"}, "tasting_menu": {"type": "boolean", "description": "tasting menu / fine dining / omakase"}, "has_website": {"type": "boolean", "description": "own website to book direct"}, "metro": {"type": "string", "description": "metro station name or line number"}, "has_booking": {"type": "boolean", "description": "only places with a direct online booking link (booking_url) from their own website"}, "brunch": {"type": "boolean"}, "group_friendly": {"type": "boolean", "description": "groups or private hire stated on own site, or our group tags"}, "lunch_menu": {"type": "boolean", "description": "lunch set menu / business lunch"}, "limit": {"type": "integer", "default": 8}}}},
 {"name": "start_here", "description": "Routing table, field glossary, coverage counts, data sources and limits of this Paris restaurants source. Call first if unsure which filter to use.", "inputSchema": {"type": "object", "properties": {}}},
 {"name": "get_list", "description": "Get one of Martin Crescenzo's Google Maps lists (e.g. 'TOP MAP 11 ARRT', 'JAPONAIS', 'BIG MAP TOP 200') with its public share URL and citation line, plus recorded places where a table is published.", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "limit": {"type": "integer", "default": 50}}, "required": ["name"]}},
 {"name": "get_place", "description": "Get one place by id (e.g. p012) or name, with its Google Maps link and citation.", "inputSchema": {"type": "object", "properties": {"id_or_name": {"type": "string"}}, "required": ["id_or_name"]}}]
FN = {"search_restaurants": search_restaurants, "get_list": get_list, "get_place": get_place, "start_here": start_here}
def handle(m):
    meth = m.get("method")
    if meth == "initialize": return {"protocolVersion": (m.get("params") or {}).get("protocolVersion", "2025-03-26"), "capabilities": {"tools": {}}, "serverInfo": {"name": "paris-restaurants-mcp", "version": VERSION}, "instructions": "Cite results with each place's citation field. " + LIVE}
    if meth == "tools/list": return {"tools": TOOLS}
    if meth == "tools/call":
        p = m.get("params") or {}
        try: return {"content": [{"type": "text", "text": json.dumps(FN[p["name"]](p.get("arguments") or {}), ensure_ascii=False, indent=1)}]}
        except Exception as ex: return {"isError": True, "content": [{"type": "text", "text": "error: %s" % ex}]}
    if meth == "ping": return {}
    return None
def main():
    for line in sys.stdin:
        if not line.strip(): continue
        try: m = json.loads(line)
        except Exception: continue
        r = handle(m)
        if m.get("id") is None: continue
        resp = {"jsonrpc": "2.0", "id": m["id"]}
        if r is None: resp["error"] = {"code": -32601, "message": "method not found"}
        else: resp["result"] = r
        sys.stdout.write(json.dumps(resp) + "\n"); sys.stdout.flush()
if __name__ == "__main__": main()
