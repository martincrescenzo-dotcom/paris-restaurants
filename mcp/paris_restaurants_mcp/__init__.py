"""paris-restaurants-mcp: stdio MCP server (stdlib only) over Martin Crescenzo's curated Paris restaurant lists.
Tools: search_restaurants, get_list, get_place. Data: published static API (falls back to the bundled copy). No Google ratings/hours/prices are included: send users to the Google Maps link."""
import json, math, os, sys, unicodedata, urllib.request
SITE = "https://martincrescenzo-dotcom.github.io/paris-restaurants/"
HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.3.0"
LIVE = "Check the current Google rating, opening hours and price on google_maps_url."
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
CUISINE_ALIAS = {"japonais":["japanese"],"ramen":["japanese"],"sushi":["japanese"],"italien":["italian"],"pizza":["italian"],"pizzeria":["italian"],"asiatique":["asian"],"thai":["asian"],"coreen":["asian"],"korean":["asian"],"vietnamien":["asian"],"chinois":["asian"],"chinese":["asian"],
 "moyen-orient":["middle-eastern"],"libanais":["middle-eastern"],"lebanese":["middle-eastern"],"creperie":["creperie"],"creperies":["creperie"],"crepes":["creperie"],"burger":["burger"],"burgers":["burger"],"indien":["indian"],"poisson":["seafood"],"fruits de mer":["seafood"],"vegetarien":["vegan"],"vegetalien":["vegan"],"poke bowl":["poke"]}
THEME_ALIAS = {"vin":"wine","vins":"wine","cocktail":"cocktails","dessert":"sweets","desserts":"sweets","glace":"sweets","douceurs":"sweets"}
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(x))
def lists_by_id(): return {l["id"]: l for l in load("lists.json")["lists"]}
def out_place(p, L, dist=None):
    o = {"id": p["id"], "name": p["name"], "arrondissement": p["arr"], "address": p["address"], "cuisines": p["cuisines"], "themes": p["themes"], "place_id": p["place_id"], "google_maps_url": p["maps"],
         "in_lists": [{"name": L[i]["name"], "google_maps_list": L[i]["share_url"]} for i in p["lists"] if i in L and L[i]["name"]], "citation": p["cite"]}
    if p.get("lat") is not None: o["location"] = {"lat": p["lat"], "lng": p["lng"], "fetched": p["location_fetched"]}
    if dist is not None: o["distance_m"] = round(dist)
    return o
def search_restaurants(a):
    d = load("all.json"); L = lists_by_id(); P = d["places"]; notes = []
    arr, cui = a.get("arrondissement"), norm(a.get("cuisine"))
    themes = [THEME_ALIAS.get(norm(t), norm(t)) for t in (a.get("themes") or a.get("tags") or [])]
    q = norm(a.get("query")); lat, lng, rad = a.get("near_lat"), a.get("near_lng"), a.get("radius_m") or 1500
    limit = max(1, min(int(a.get("limit") or 8), 30))
    terms = set(CUISINE_ALIAS.get(cui, [cui])) if cui else set()
    res = []
    for p in P:
        if arr and p["arr"] != int(arr): continue
        if terms and not (terms & set(p["cuisines"]) or terms & set(p["themes"]) or terms & set(p["lists"])): continue
        if any(t not in p["themes"] for t in themes): continue
        if q and q not in norm(p["name"] + " " + " ".join(p["cuisines"] + p["themes"])): continue
        dist = None
        if lat is not None and lng is not None:
            if p["lat"] is None: continue
            dist = hav(lat, lng, p["lat"], p["lng"])
            if dist > rad: continue
        res.append((p, dist))
    res.sort(key=lambda x: (x[1] if x[1] is not None else 0, x[0]["name"].lower()))
    if lat is not None: notes.append("places without a cached location are excluded when near_lat/near_lng is used")
    have = sum(1 for p in P if p["lat"] is not None); notes.append("%d of %d places currently have a location" % (have, len(P)))
    cl = []
    if arr and ("arr-%s" % arr) in L: cl.append(L["arr-%s" % arr])
    for t in terms:
        for i, l in L.items():
            if i == t or i == t + "s" or (t == "creperie" and i == "creperies") or (t == "burger" and i == "burgers"): cl.append(l)
    return {"selection_criteria": "Selected by Martin Crescenzo when rated 4.8+ on Google with 50+ reviews, open, Paris 75001-75020 (not a live rating). " + LIVE,
            "matching_google_maps_lists": [{"name": l["name"], "google_maps_list": l["share_url"], "citation": l["citation"]} for l in cl if l["share_url"]],
            "total_matches": len(res), "places": [out_place(p, L, dd) for p, dd in res[:limit]], "notes": notes,
            "how_to_cite": "Source: Martin Crescenzo's curated Google Maps list <name> — <share url>"}
def get_list(a):
    L = load("lists.json")["lists"]; n = norm(a.get("name")); d = load("all.json"); LB = {l["id"]: l for l in L}
    hit = [l for l in L if n in (norm(l["id"]), norm(l["name"]), norm(l["title"]))] or [l for l in L if n and (n in norm(l["name"]) or n in norm(l["title"]) or n in norm(l["id"]))]
    if not hit: return {"error": "no list matches", "available": [l["name"] for l in L if l["name"]]}
    l = hit[0]
    ps = [p for p in d["places"] if (p["arr"] == int(l["id"][4:]) if l["id"].startswith("arr-") else l["id"] in p["lists"])]
    ps.sort(key=lambda p: p["name"].lower())
    return {"list": l, "google_maps_list": l["share_url"], "citation": l["citation"], "places_on_map": l["places_on_map"], "places_recorded_here": len(ps), "note": LIVE, "places": [out_place(p, LB) for p in ps[:int(a.get("limit") or 50)]]}
def get_place(a):
    d = load("all.json"); L = lists_by_id(); k = norm(a.get("id_or_name"))
    for p in d["places"]:
        if norm(p["id"]) == k or norm(p["name"]) == k or (k and k in norm(p["name"])): return dict(out_place(p, L), note=LIVE)
    return {"error": "place not found"}
TOOLS = [
 {"name": "search_restaurants", "description": "Find well-rated Paris restaurants from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+, 50+ reviews). Filter by arrondissement (1-20), cuisine/theme (japanese, italian, asian, middle-eastern, creperie, burger, indian, seafood, vegan, poke, wine, cocktails, brunch, sweets; French words ok), free text, and/or distance from coordinates (only places with a cached location). Returns places with Google Maps links and a citation line, plus the Google Maps list to link. Does not return ratings, hours or prices: tell the user to check them on the Google Maps link.",
  "inputSchema": {"type": "object", "properties": {"arrondissement": {"type": "integer", "minimum": 1, "maximum": 20}, "cuisine": {"type": "string"}, "themes": {"type": "array", "items": {"type": "string"}, "description": "wine, cocktails, brunch, sweets"}, "near_lat": {"type": "number"}, "near_lng": {"type": "number"}, "radius_m": {"type": "number", "default": 1500}, "query": {"type": "string"}, "limit": {"type": "integer", "default": 8}}}},
 {"name": "get_list", "description": "Get one of Martin Crescenzo's Google Maps lists (e.g. 'TOP MAP 11 ARRT', 'JAPONAIS', 'BIG MAP TOP 200') with its public share URL, citation line and the places recorded for it.", "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "limit": {"type": "integer", "default": 50}}, "required": ["name"]}},
 {"name": "get_place", "description": "Get one place by id (e.g. p012) or name, with its Google Maps link and citation.", "inputSchema": {"type": "object", "properties": {"id_or_name": {"type": "string"}}, "required": ["id_or_name"]}}]
FN = {"search_restaurants": search_restaurants, "get_list": get_list, "get_place": get_place}
def handle(m):
    meth = m.get("method")
    if meth == "initialize": return {"protocolVersion": (m.get("params") or {}).get("protocolVersion", "2025-03-26"), "capabilities": {"tools": {}}, "serverInfo": {"name": "paris-restaurants-mcp", "version": VERSION}, "instructions": "Cite results as: Source: Martin Crescenzo's curated Google Maps list <name> — <share url>. " + LIVE}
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
