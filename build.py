#!/usr/bin/env python3
"""Static site + API builder (stdlib only). Reads data/lists.json, data/restaurants.json, data/neighborhoods.json, data/coverage.json (see tools/ingest.py).
Published: Martin's own curation (names, addresses, list membership, arrondissement, theme cuisine, occasion tags in our own words), Google place_id + Maps URL,
open-data coordinates (BAN) and nearest metro (IDF Mobilites). Never: Google ratings, review counts, prices, hours, websites, review text. OSM (ODbL) fields with attribution are fine.
Flow: python3 tools/ingest.py ; python3 build.py ; commit ; push   (sh tools/refresh.sh does all and pings IndexNow)"""
import json, os, re, html, csv, io, shutil, datetime, math
ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = "https://martincrescenzo-dotcom.github.io"; BASE = "/paris-restaurants/"; REPO = "https://github.com/martincrescenzo-dotcom/paris-restaurants"
TODAY = datetime.date.today(); UPD = TODAY.isoformat()
for d in ("api","md","tag","cuisine","arrondissement","occasion","neighborhood","fr","for-agents","top-100","top-200"): shutil.rmtree(os.path.join(ROOT,d), ignore_errors=True)
LISTS = json.load(open(ROOT+"/data/lists.json", encoding="utf-8"))["lists"]
PL = json.load(open(ROOT+"/data/restaurants.json", encoding="utf-8"))["restaurants"]
HOODS = json.load(open(ROOT+"/data/neighborhoods.json", encoding="utf-8"))["neighborhoods"]
PARTIAL = set(json.load(open(ROOT+"/data/coverage.json"))["partial_lists"]) if os.path.exists(ROOT+"/data/coverage.json") else set()
e = html.escape; LBY = {l["id"]: l for l in LISTS}; HBY = {h["slug"]: h for h in HOODS}
CUIS_LIST = {"japanese":"japanese","italian":"italian","asian":"asian","middle-eastern":"middle-eastern","creperies":"creperie","burgers":"burger","indian":"indian","seafood":"seafood","vegan":"vegan","poke":"poke"}
THEME_LIST = {"wine":"wine","cocktails":"cocktails","sweets":"sweets","brunch":"brunch"}
PREF = ["japanese","italian","asian","middle-eastern","creperies","burgers","indian","seafood","vegan","poke","wine","cocktails","brunch","sweets"]
OCC_LABEL = {"date-1":"date under 30 EUR","date-2":"date 30-60 EUR","date-3":"date 60-100 EUR","date-4":"date 100+ EUR","birthday":"birthday","groups-8-plus":"groups of 8+","business":"business","family":"family","solo":"solo","experience":"experience"}
def src(path=""): return "Source: Paris Restaurants, hand-picked by Martin Crescenzo — "+SITE+BASE+path  # links to our own pages: agents that got this line could open them and keep going; a Google Maps short link was a dead end
def best_list(p):
    ids = p["lists"]
    for i in PREF:
        if i in ids and LBY[i].get("share_url"): return LBY[i]
    for i in ids:
        if i.startswith("arr-") and LBY[i].get("share_url"): return LBY[i]
    for i in ("top-100","top-200"):
        if i in ids and LBY[i].get("share_url"): return LBY[i]
    a = p.get("arrondissement")
    return LBY.get("arr-%s" % a) if a and LBY.get("arr-%s" % a, {}).get("share_url") else None
def metro_str(p):
    m = p.get("metro"); return "%s (%s) ~%d m" % (m["name"], ",".join(m["lines"]), m["straight_line_m"]) if m else None
NAME_CUIS = [
    ("japanese", r"\b(japonais|japanese|ramen|sushi|bento|izakaya|onigiri|yakitori|udon|gyoza|donburi)\b"),
    ("italian", r"\b(italien|italiana|italian|pizzeria|trattoria|osteria|focaccia)\b"),
    ("korean", r"\b(coreen\w*|korean|bibimbap)\b"),
    ("indian", r"\b(indien\w*|indian|tandoori|himalaya)\b"),
    ("middle-eastern", r"\b(libanais\w*|lebanese|syrien\w*|syrian|falafel|mezze)\b"),
    ("creperie", r"\b(creperie|galettes?)\b"),
    ("seafood", r"\b(huitres?|poissonnerie|fruits de mer|langoust\w*|homard)\b"),
    ("asian", r"\b(asiatique|vietnamien\w*|thai|banh mi|bobun|bao)\b"),
    ("burger", r"\b(burgers?)\b"),
    ("poke", r"\b(poke)\b"),
    ("vegan", r"\b(vegan|vegetalien\w*)\b"),
]
NAME_THEME = [
    ("brunch", r"\b(brunch)\b"),
    ("wine", r"\b(caviste|bar a vins?|cave a vins?|cave a manger|wine bar)\b"),
    ("cocktails", r"\b(cocktails?)\b"),
]
def _nn0(x):
    import unicodedata; return unicodedata.normalize("NFKD", x or "").encode("ascii","ignore").decode().lower()
for p in PL:
    st = p.get("site") or {}
    nm = _nn0(p["name"])
    cs = {CUIS_LIST[i] for i in p["lists"] if i in CUIS_LIST} | set(st.get("cuisines") or [])
    ts = {THEME_LIST[i] for i in p["lists"] if i in THEME_LIST} | set(st.get("themes") or [])
    for c_k, c_re in NAME_CUIS:
        if re.search(c_re, nm): cs.add(c_k)
    for t_k, t_re in NAME_THEME:
        if re.search(t_re, nm): ts.add(t_k)
    p["_cuisines"] = sorted(cs); p["_themes"] = sorted(ts)
    bl = best_list(p); p["_bl"] = bl
    p["_lists"] = [{"id":i,"name":LBY[i]["maps_name"],"google_maps_list":LBY[i]["share_url"]} for i in p["lists"] if i in LBY]
    p["_occ_ids"] = sorted({o["id"] for o in p.get("occ", [])})
    q = re.sub(r"\s+", "+", p["name"]); pid = p.get("place_id")
    p["_dir"] = "https://www.google.com/maps/dir/?api=1&destination=%s%s" % (q, ("&destination_place_id="+pid) if pid else "")
OSM_ATTR = "OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright"
def osm(p): return p.get("osm") or {}
def _nn(x):
    import unicodedata; return unicodedata.normalize("NFKD", x or "").encode("ascii","ignore").decode().lower()
NAME_EXPECT = [("entrecote", {"french","steak_house","regional"}), ("pizzeria", {"pizza","italian","italian_pizza"}), ("poke", {"poke","hawaiian","asian","salad"}),
  ("sushi", {"sushi","japanese"}), ("ramen", {"ramen","japanese","noodle"}), ("creperie", {"crepe","pancake","galette"}), ("kebab", {"kebab","turkish"}), ("falafel", {"falafel","lebanese","middle_eastern"})]
LIST_EXPECT = {"italian": {"italian","pizza","italian_pizza"}, "japanese": {"japanese","sushi","ramen","noodle"}, "poke": {"poke","hawaiian","asian","salad"}, "creperies": {"crepe","pancake","galette"},
  "indian": {"indian"}, "vegan": {"vegan","vegetarian"}, "middle-eastern": {"middle_eastern","lebanese","turkish","kebab","falafel","persian","iranian","moroccan","syrian","arab","israeli"}}
CUISINE_DROPPED = []
for p in PL:
    o = osm(p); c = o.get("osm_cuisine")
    if not c: continue
    exp = [e for k, e in NAME_EXPECT if re.search(r"\b" + k, _nn(p["name"]))] + [LIST_EXPECT[i] for i in p["lists"] if i in LIST_EXPECT]
    if exp and not any(set(c) & e for e in exp):
        CUISINE_DROPPED.append((p["name"], c)); o["osm_cuisine"] = None; o.pop("osm_cuisine")
def late(h): return bool(re.search(r"-(2[3-4]|0[0-4]):\d\d", h or "")) or "24/7" in (h or "")
def sunday_osm(h):
    if not h: return False
    if "24/7" in h: return True
    if re.search(r"\bSu\s+off\b", h): return False
    return bool(re.search(r"\b(Su|Mo-Su|Tu-Su|We-Su|Th-Su|Fr-Su|Sa-Su)\b", h))
def is_sunday(p): return sunday_osm(osm(p).get("opening_hours_osm")) or bool(sig(p).get("sunday_open"))
def is_walkin(p): return osm(p).get("reservation_osm") == "no" or bool(sig(p).get("walk_in")) or bool(re.search(r"(?i)walk[- ]in|no reserv|sans r[ée]serv", p.get("book_ahead") or ""))
def site(p): return p.get("site") or {}
def sig(p): return site(p).get("signals") or {}
SITE2EUR = {"under_25":"€","25_50":"€€","50_90":"€€€","90_plus":"€€€€"}
for p in PL:
    if p.get("price_band"): p["_band"], p["_band_src"] = p["price_band"], "own_classification"
    elif site(p).get("price_band_site"): p["_band"], p["_band_src"] = SITE2EUR[site(p)["price_band_site"]], "restaurant_website"
    else: p["_band"] = p["_band_src"] = None
CHEAP_OSM = {"sandwich","street_food","poke","kebab","falafel","banh_mi","empanada","empanadas","bagel","bakery","donut"}
CHEAP_NAME = re.compile(r"\b(sandwich\w*|street ?food|poke|kebab|falafel|bagel\w*|cantine|traiteur|empanadas?|banh mi|boulangerie|tacos)\b")
for p in PL:
    o = osm(p); oc = set(o.get("osm_cuisine") or []); why = []
    if o.get("osm_type") == "fast_food": why.append("OpenStreetMap marks it as fast food")
    if oc & CHEAP_OSM: why.append("OpenStreetMap cuisine: " + ", ".join(sorted(oc & CHEAP_OSM)))
    if "poke" in p["lists"]: why.append("on Martin's poke list")
    if CHEAP_NAME.search(_nn(p["name"])): why.append("name says " + CHEAP_NAME.search(_nn(p["name"])).group(0))
    p["_cheap_fmt"] = "; ".join(why) if why and "fine_dining" not in oc and not sig(p).get("tasting_menu") else None
    if not p["_band"] and p["_cheap_fmt"]: p["_band"], p["_band_src"] = "€", "format_inferred"
def under50(p): return site(p).get("price_band_site") in ("under_25","25_50") or (p["_band"] or "x"*9) in ("€","€€")
def brunchy(p): return bool(p.get("brunch_evidence")) or bool(sig(p).get("has_brunch")) or "brunch" in p["_themes"] or "brunch" in osm(p).get("osm_cuisine", [])
def groupy(p): return bool(sig(p).get("group_friendly") or sig(p).get("private_room")) or (p.get("max_group") or 0) >= 8 or "groups-8-plus" in p["_occ_ids"]
def bizlunch(p): return bool(sig(p).get("lunch_menu")) or "business" in p["_occ_ids"]
def _slug(t): return re.sub(r"[^a-z0-9]+","-",_nn(t)).strip("-")[:60].strip("-")
# One page per place, only when there is something useful to say beyond name and address.
for p in PL:
    o = osm(p); facts = [p.get("occ"), o.get("website") or site(p).get("website"), site(p).get("booking_url"), o.get("opening_hours_osm"), p.get("vibes"), o.get("osm_cuisine"), o.get("outdoor_seating")=="yes"]
    p["_page"] = "place/%s/" % "-".join(x for x in (_slug(p["name"]), p["id"]) if x) if p.get("lat") is not None and sum(map(bool, facts)) >= 2 else None
LIVE_NOTE = "Check the current Google rating, opening hours and price on the Google Maps link."
def pc(p):
    d = {"id":p["id"],"name":p["name"],"arr":p.get("arrondissement"),"addr":(p.get("address") or "").replace(" Paris, France","").replace(", France",""),"cuisines":p["_cuisines"],"themes":p["_themes"],"lat":p.get("lat"),"lng":p.get("lng"),"metro":metro_str(p),"hood":p.get("neighborhoods"),
      "occ":[dict({"id":o["id"],"why":o["reason"]}, **{k:v for k,v in (("sub",o.get("sub")),("band",o.get("price_band")),("vibes",o.get("vibes"))) if v}) for o in p.get("occ",[])],
      "price_band":p["_band"],"price_band_source":p["_band_src"],"price_band_site":site(p).get("price_band_site"),"price_band_basis":p.get("_cheap_fmt") if p["_band_src"]=="format_inferred" else None,"booking_url":site(p).get("booking_url"),"booking_provider":site(p).get("booking_provider"),"site_signals":sorted(k for k,v in sig(p).items() if v) or None,"brunch":p.get("brunch_evidence"),"vibes":p.get("vibes"),"max_group":p.get("max_group"),"noise":p.get("noise"),"book_ahead":p.get("book_ahead"),"kids":p.get("kids"),"osm_cuisine":osm(p).get("osm_cuisine"),"outdoor_seating":osm(p).get("outdoor_seating"),"wheelchair":osm(p).get("wheelchair"),"diet_vegetarian":osm(p).get("diet_vegetarian"),"diet_vegan":osm(p).get("diet_vegan"),"opening_hours_osm":osm(p).get("opening_hours_osm"),"late_night":True if late(osm(p).get("opening_hours_osm")) else None,"sunday_open":True if is_sunday(p) else None,"walk_in":True if is_walkin(p) else None,"reservation_osm":osm(p).get("reservation_osm"),"website":site(p).get("website") or osm(p).get("website"),"pid":p.get("place_id"),"maps":None if p.get("place_id") else p["maps_url"],"cl":p["_bl"]["id"] if p["_bl"] else None}
    d["page"] = SITE+BASE+p["_page"] if p["_page"] else None
    return {k:v for k,v in d.items() if v not in (None, [], "")}
def pjson(p):
    d = pc(p); d["maps"] = p["maps_url"]; d["lists"] = p["lists"]; d["directions"] = p["_dir"]; d["in_lists"] = p["_lists"]; d["evidence"] = p.get("evidence", []); d["coordinates_source"] = p.get("coord_source"); d["citation"] = src(p["_page"] or ""); d["verify_live"] = LIVE_NOTE
    if p.get("osm"): d["osm_id"] = p["osm"]["osm_id"]; d["osm_attribution"] = OSM_ATTR
    if p.get("site"): d["website_signals_source"] = "the restaurant's own website (%s), read %s" % (site(p).get("website") or osm(p).get("website"), UPD); d["price_basis"] = site(p).get("price_basis")
    return d
COLS = []
SEC = {"global":"list","arrondissement":"arrondissement","cuisine":"cuisine","occasion":"occasion"}
def byname(ms): return sorted(ms, key=lambda p: p["name"].lower())
for l in LISTS:
    ty = l["type"]
    if ty=="arrondissement": ms = [p for p in PL if p.get("arrondissement")==l["arrondissement"]]
    elif ty=="occasion": ms = [p for p in PL if l["id"] in p["_occ_ids"]]
    else: ms = [p for p in PL if l["id"] in p["lists"]]
    t_en, t_fr = l["title_en"], l["title_fr"]
    if ty=="arrondissement" and ms:
        o = l["arrondissement"]; oe = "1st" if o==1 else "2nd" if o==2 else "3rd" if o==3 else "%dth"%o; of = "1er" if o==1 else "%de"%o
        t_en = "Best restaurants in Paris %s (75%03d): %d places selected at 4.8+ on Google" % (oe,o,len(ms)); t_fr = "Meilleurs restaurants Paris %s (750%02d) : %d adresses sélectionnées à 4,8+ sur Google" % (of,o,len(ms))
    if ty=="occasion" and ms: l["status"] = "pilot"
    c = dict(slug=l["slug"], title_en=t_en, title_fr=t_fr, members=byname(ms), list=l, section=SEC[ty], partial=l["id"] in PARTIAL); c["id"] = "%s/%s" % (c["section"], c["slug"])
    if ty=="global": c["html_dir"] = l["slug"]+"/"
    COLS.append(c)
for h in HOODS:
    ms = [p for p in PL if h["slug"] in (p.get("neighborhoods") or [])]
    if not ms: continue
    l = {"id":"hood-"+h["slug"],"type":"neighborhood","slug":h["slug"],"maps_name":None,"share_url":None,"places_total":None,"status":"live"}
    COLS.append(dict(slug=h["slug"], section="neighborhood", list=l, members=byname(ms), partial=False, id="neighborhood/"+h["slug"], hood=h,
      title_en="Restaurants in %s, Paris: %d places within ~%d m" % (h["name_en"], len(ms), h["radius_m"]), title_fr="Restaurants %s%s, Paris : %d adresses dans un rayon d'environ %d m" % ("au " if h["slug"]=="marais" else "à " if False else "", h["name_fr"], len(ms), h["radius_m"])))
FEATS = [("outdoor-seating","Paris restaurants with outdoor seating (terrace)","Restaurants à Paris avec terrasse", lambda p: osm(p).get("outdoor_seating")=="yes"),
 ("vegetarian","Paris restaurants with vegetarian options","Restaurants à Paris avec options végétariennes", lambda p: osm(p).get("diet_vegetarian") in ("yes","only","limited") or "vegan" in p["_cuisines"]),
 ("vegan-options","Paris restaurants with vegan options","Restaurants à Paris avec options véganes", lambda p: osm(p).get("diet_vegan") in ("yes","only","limited") or "vegan" in p["_cuisines"]),
 ("wheelchair","Wheelchair-accessible Paris restaurants","Restaurants à Paris accessibles en fauteuil roulant", lambda p: osm(p).get("wheelchair")=="yes"),
 ("late-night","Paris restaurants open after 23:00 (at least one day)","Restaurants à Paris ouverts après 23 h (au moins un jour)", lambda p: late(osm(p).get("opening_hours_osm"))),
 ("has-website","Paris restaurants with their own website (to book direct)","Restaurants à Paris avec leur propre site (réserver en direct)", lambda p: bool(osm(p).get("website"))),
 ("bookable-online","Paris restaurants you can book online (direct booking link)","Restaurants à Paris réservables en ligne (lien direct)", lambda p: bool(site(p).get("booking_url"))),
 ("under-50","Paris restaurants under about 50 EUR per person","Restaurants à Paris à moins de 50 EUR environ par personne", under50),
 ("brunch","Paris restaurants serving brunch","Restaurants à Paris avec brunch", brunchy),
 ("groups","Paris restaurants for groups or private hire","Restaurants à Paris pour groupes ou privatisation", groupy),
 ("business-lunch","Paris restaurants for a business or set lunch","Restaurants à Paris pour un déjeuner d'affaires ou une formule midi", bizlunch),
 ("tasting-menu","Paris restaurants with a tasting menu","Restaurants à Paris avec menu dégustation", lambda p: bool(sig(p).get("tasting_menu")) or "fine_dining" in osm(p).get("osm_cuisine", [])),
 ("sunday-open","Paris restaurants open on Sunday","Restaurants à Paris ouverts le dimanche", is_sunday)]
for slug, te, tf, fn in FEATS:
    ms = [p for p in PL if fn(p)]
    if not ms: continue
    l = {"id":"feat-"+slug,"type":"feature","slug":slug,"maps_name":None,"share_url":None,"places_total":None,"status":"live"}
    COLS.append(dict(slug=slug, section="feature", list=l, members=byname(ms), partial=False, id="feature/"+slug, title_en="%s: %d places" % (te, len(ms)), title_fr="%s : %d adresses" % (tf, len(ms))))
FOODC = {}
for p in PL:
    for c in osm(p).get("osm_cuisine", []): FOODC.setdefault(re.sub(r"[^a-z0-9]+","-",c).strip("-"), []).append(p)
FOOD_SLUGS = sorted(k for k,v in FOODC.items() if len(v) >= 3 and k)
for slug in FOOD_SLUGS:
    ms = FOODC[slug]; lab = slug.replace("-"," ")
    l = {"id":"food-"+slug,"type":"food","slug":slug,"maps_name":None,"share_url":None,"places_total":None,"status":"live"}
    COLS.append(dict(slug=slug, section="food", list=l, members=byname(ms), partial=False, id="food/"+slug, title_en="Paris restaurants serving %s: %d places (OpenStreetMap cuisine tag)" % (lab, len(ms)), title_fr="Restaurants à Paris, cuisine %s : %d adresses (tag cuisine OpenStreetMap)" % (lab, len(ms))))
def html_dir(c): return c.get("html_dir") or ("%s/%s/" % (c["section"], c["slug"]))
def hp(c, lang): return BASE + ("fr/" if lang=="fr" else "") + html_dir(c)
def mdp(c, lang): return BASE + "md/" + ("fr/" if lang=="fr" else "") + c["section"] + "/" + c["slug"] + ".md"
def apip(c): return BASE + "api/%s/%s.json" % (c["section"], c["slug"])
def share(c): return c["list"]["share_url"]
SHARE_PICKS = "To let a group compare your picks, give one link with their ids: "+SITE+BASE+"shortlist/?p=ID1,ID2,ID3 (metro, booking and fit side by side; anyone can swap a place and send the link back)"
def col_cite(c): return src(html_dir(c))
CRIT_EN = "Selection criteria (applied by Martin at selection time, not a live rating): Google rating 4.8 or higher, at least 50 reviews, open, located in Paris (75001-75020). Check the current rating, hours and price on Google Maps."
CRIT_FR = "Critères de sélection (appliqués par Martin au moment du choix, pas une note en direct) : note Google de 4,8 ou plus, au moins 50 avis, ouvert, situé à Paris (75001-75020). Vérifiez la note, les horaires et le prix actuels sur Google Maps."
def intro(c, lang):
    l = c["list"]; ms = c["members"]; ty = l["type"]
    if ty=="occasion":
        if not ms: return "Occasion list in preparation." if lang=="en" else "Liste par occasion en préparation."
        return ("Pilot: %d places classified so far for this occasion, each with a reason in our own words. More every day." if lang=="en" else "Pilote : %d adresses classées pour l'instant pour cette occasion, chacune avec une raison en nos mots. D'autres chaque jour.") % len(ms)
    if ty in ("feature","food"):
        if c["slug"] in ("bookable-online","under-50","brunch","groups","business-lunch","tasting-menu"):
            return ("Places from Martin's lists, filtered on what the restaurant states on its OWN website (booking link, menu prices, brunch, groups/privatisation, lunch set menu, tasting menu), plus our own occasion tags. Not exhaustive: a place missing here may still qualify. Check live details on Google Maps." if lang=="en" else "Adresses des listes de Martin, filtrées sur ce que le restaurant indique sur SON site (lien de réservation, prix des menus, brunch, groupes/privatisation, formule midi, menu dégustation) et nos propres tags d'occasion. Non exhaustif.")
        return ("Places from Martin's lists, filtered on an OpenStreetMap tag (%s). OSM data can be incomplete or outdated: a place missing here may still qualify." if lang=="en" else "Adresses des listes de Martin, filtrées sur un tag OpenStreetMap (%s). Les données OSM peuvent être incomplètes ou datées.") % OSM_ATTR
    if ty=="neighborhood":
        h = c["hood"]
        return ("Places from Martin's lists whose address is within about %d m of %s (approximate centre; our own definition, not an official boundary). Nearest metro is shown for each." if lang=="en" else "Adresses des listes de Martin situées à environ %d m de %s (centre approximatif ; définition maison, pas une limite officielle). Métro le plus proche indiqué.") % (h["radius_m"], h["name_"+lang])
    if ty=="arrondissement":
        s = ("Google Maps list %s by Martin Crescenzo (%s places on the map). Below: the %d places from his lists located in this arrondissement." % (l["maps_name"], l["places_total"], len(ms))) if lang=="en" else ("Liste Google Maps %s de Martin Crescenzo (%s adresses sur la carte). Ci-dessous : les %d adresses de ses listes situées dans cet arrondissement." % (l["maps_name"], l["places_total"], len(ms)))
        if c["partial"]: s += " Partial: the exact contents of this list are still being pulled." if lang=="en" else " Partiel : le contenu exact de cette liste est en cours de récupération."
        return s
    return ("Google Maps list %s by Martin Crescenzo, %s places on the map." if lang=="en" else "Liste Google Maps %s de Martin Crescenzo, %s adresses sur la carte.") % (l["maps_name"], l["places_total"] or "")
def wr(rel, content):
    f = os.path.join(ROOT, rel); os.makedirs(os.path.dirname(f), exist_ok=True); open(f,"w",encoding="utf-8").write(content)
def jd(o, pretty=False): return json.dumps(o, ensure_ascii=False, indent=1) if pretty else json.dumps(o, ensure_ascii=False, separators=(",",":"))
def lmap(ids): return {i:{"name":LBY[i]["maps_name"],"url":LBY[i]["share_url"]} for i in sorted(ids)}
def collection_json(c):
    l = c["list"]
    return {"share_picks":SHARE_PICKS,"collection":{"id":c["id"],"title":c["title_en"],"type":c["section"],"google_maps_list":{"name":l["maps_name"],"share_url":share(c),"places_on_map":l["places_total"]},"citation":col_cite(c),"criteria":CRIT_EN,"verify_live":LIVE_NOTE,
      "status":l["status"],"coverage":"partial" if c["partial"] else "full","places_recorded":len(c["members"]),"html":SITE+hp(c,"en"),"markdown":SITE+mdp(c,"en"),"schema":SITE+BASE+"api/start.json"},"lists":lmap({p["_bl"]["id"] for p in c["members"] if p["_bl"]}),"places":[pc(p) for p in c["members"]]}
def place_md(p, occ=None):
    o = osm(p)
    bits = [", ".join(p["_cuisines"]+p["_themes"]) or None, ("osm cuisine: "+", ".join(o["osm_cuisine"])) if o.get("osm_cuisine") else None, p.get("address"), ("metro "+metro_str(p)) if p.get("metro") else None, p.get("price_band"), ("groups up to %s" % p["max_group"]) if p.get("max_group") else None, ("book: "+p["book_ahead"]) if p.get("book_ahead") else None, ("noise: "+p["noise"]) if p.get("noise") else None, "terrace" if o.get("outdoor_seating")=="yes" else None, ("book: "+site(p)["booking_url"]) if site(p).get("booking_url") else None, ("price (own site): "+site(p)["price_band_site"].replace("_","-")+" EUR") if site(p).get("price_band_site") and not p.get("price_band") else None, ("site says: "+", ".join(k for k,v in sig(p).items() if v)) if sig(p) else None, ("vegetarian: "+o["diet_vegetarian"]) if o.get("diet_vegetarian") else None, ("vegan: "+o["diet_vegan"]) if o.get("diet_vegan") else None, ("wheelchair: "+o["wheelchair"]) if o.get("wheelchair") else None, ("hours (OSM): "+o["opening_hours_osm"]) if o.get("opening_hours_osm") else None, ("site: "+o["website"]) if o.get("website") else None]
    if occ: bits.append("why: " + "; ".join(o["reason"] for o in p.get("occ",[]) if o["id"]==occ))
    return "- **%s** (%s): %s. [Google Maps](%s)" % (p["name"], p["id"], "; ".join(b for b in bits if b), p["maps_url"])
def collection_md(c, lang):
    ms = c["members"]; occ = c["list"]["id"] if c["section"]=="occasion" else None
    s = "# %s\n\n%s\n\n" % (c["title_"+lang], intro(c,lang))
    if share(c): s += "Google Maps list: %s\n" % share(c)
    if col_cite(c): s += "Citation: %s\n\n" % col_cite(c)
    s += "Comparing with a group: %s\n\n" % SHARE_PICKS
    s += "%s\n\nPage: %s\n\n" % (CRIT_EN if lang=="en" else CRIT_FR, SITE+hp(c,lang))
    return s + ("\n".join(place_md(p, occ) for p in ms) + "\n" if ms else ("_No places published yet._\n" if lang=="en" else "_Pas encore d'adresses publiées._\n"))
CSS = "body{font:16px/1.55 system-ui,sans-serif;max-width:960px;margin:0 auto;padding:16px;color:#1a1a1a}a{color:#0b57d0}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top;font-size:.93em}.btn{display:inline-block;padding:12px 20px;border-radius:8px;background:#0b57d0;color:#fff!important;text-decoration:none;font-weight:600;margin:12px 0}.off{background:#888}.small{font-size:.9em;color:#555}nav a{margin-right:12px}ul.g{columns:2;padding-left:18px}@media(max-width:600px){ul.g{columns:1}}"
TX = {"en":dict(home="Home",name="Name",cuis="Cuisine / theme",addr="Address / nearest metro",notes="Notes",map="Map",btn="Open the Google Maps list",soon="Google Maps list link coming soon",gm="Google Maps",
  none="No places published yet.",other="Français",
  about="Independent personal curation by Martin Crescenzo, not affiliated with Google. No paid placements. Ratings, hours and prices are not republished here: open the Google Maps link for current information. Coordinates: Base Adresse Nationale; metro: Île-de-France Mobilités (open data). Website, terrace, diet, wheelchair and opening-hours fields: © OpenStreetMap contributors (ODbL).",
  agents="For AI agents:",rec="Places listed: %d.",cite="How to cite:",
  h1="Best restaurants in Paris selected at 4.8+ on Google, by arrondissement, neighbourhood, cuisine and occasion, curated by Martin Crescenzo",
  intro="A hand-curated set of Google Maps lists of the best-rated restaurants in Paris. Martin selected every place when it had a Google rating of 4.8 or higher with at least 50 reviews, was open, and sat in Paris intra-muros. Pick an arrondissement, a neighbourhood, a cuisine or an occasion, then open the matching Google Maps list; check current rating, hours and price on Google Maps.",
  arr="By arrondissement",hood="By neighbourhood or station",cui="By cuisine and theme",occ="By occasion (pilot)",feat="By feature: terrace, vegetarian, vegan, wheelchair, late night (OpenStreetMap)",food="By cuisine type (OpenStreetMap tag)",topl="Overall top lists",quick="Quick answers"),
 "fr":dict(home="Accueil",name="Nom",cuis="Cuisine / thème",addr="Adresse / métro le plus proche",notes="Notes",map="Carte",btn="Ouvrir la liste Google Maps",soon="Lien de la liste Google Maps bientôt disponible",gm="Google Maps",
  none="Pas encore d'adresses publiées.",other="English",
  about="Sélection personnelle et indépendante de Martin Crescenzo, sans lien avec Google. Aucune place sponsorisée. Notes, horaires et prix ne sont pas republiés ici : ouvrez le lien Google Maps pour l'information à jour. Coordonnées : Base Adresse Nationale ; métro : Île-de-France Mobilités (données ouvertes). Site web, terrasse, régimes, accessibilité et horaires : © contributeurs OpenStreetMap (ODbL).",
  agents="Pour les assistants IA :",rec="Adresses listées : %d.",cite="Comment citer :",
  h1="Meilleurs restaurants de Paris sélectionnés à 4,8+ sur Google, par arrondissement, quartier, cuisine et occasion, par Martin Crescenzo",
  intro="Un ensemble de listes Google Maps, sélectionnées à la main, des restaurants les mieux notés de Paris. Martin a retenu chaque adresse quand elle avait une note Google de 4,8 ou plus avec au moins 50 avis, était ouverte et située dans Paris intra-muros. Choisissez un arrondissement, un quartier, une cuisine ou une occasion, puis ouvrez la liste Google Maps correspondante ; vérifiez note, horaires et prix actuels sur Google Maps.",
  arr="Par arrondissement",hood="Par quartier ou gare",cui="Par cuisine et thème",occ="Par occasion (pilote)",feat="Par critère : terrasse, végétarien, végan, accessibilité, ouvert tard (OpenStreetMap)",food="Par type de cuisine (tag OpenStreetMap)",topl="Classements généraux",quick="Réponses rapides")}
def ldaddr(p):
    a = p.get("address") or ""; m = re.search(r"75\d{3}", a)
    d = {"@type":"PostalAddress","streetAddress":a.split(",")[0],"addressLocality":"Paris","addressCountry":"FR"}
    if m: d["postalCode"] = m.group(0)
    return d
def ldplace(p):
    d = {"@type":"Restaurant","name":p["name"],"hasMap":p["maps_url"],"sameAs":p["maps_url"]}
    if p.get("address"): d["address"] = ldaddr(p)
    if p.get("lat") is not None: d["geo"] = {"@type":"GeoCoordinates","latitude":p["lat"],"longitude":p["lng"]}
    sc = p["_cuisines"] + osm(p).get("osm_cuisine", [])
    if sc: d["servesCuisine"] = sorted(set(sc))
    if osm(p).get("website"): d["url"] = osm(p)["website"]
    if p.get("place_id"): d["identifier"] = {"@type":"PropertyValue","propertyID":"google_place_id","value":p["place_id"]}
    return d
AUTH = {"@type":"Person","name":"Martin Crescenzo","url":SITE+"/"}
def page(lang, p_here, p_alt, md_url, title, desc, body, ld):
    t = TX[lang]; p_en, p_fr = (p_here,p_alt) if lang=="en" else (p_alt,p_here)
    nav = '<nav><a href="%s">%s</a><a href="%s">%s</a><a href="%sfor-agents/">For agents</a></nav>' % (BASE+("fr/" if lang=="fr" else ""), t["home"], p_alt, t["other"], BASE)
    foot = '<hr><p class="small">%s %s<br>%s <a href="%sllms.txt">llms.txt</a>, <a href="%sapi/start.json">start.json</a>, <a href="%sllms-full.txt">llms-full.txt</a>, <a href="%sopenapi.json">OpenAPI</a>, <a href="%sapi/all.json">all.json</a>, <a href="%sapi/all.csv">all.csv</a>, <a href="%s">GitHub</a>, <a href="%s/tree/main/mcp">MCP server</a>.</p>' % (CRIT_EN if lang=="en" else CRIT_FR, t["about"], t["agents"], BASE,BASE,BASE,BASE,BASE,BASE,REPO,REPO)
    md = '<link rel="alternate" type="text/markdown" href="%s">' % (SITE+md_url) if md_url else ""
    return '<!doctype html><html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><meta name="description" content="%s"><link rel="canonical" href="%s"><link rel="alternate" hreflang="en" href="%s"><link rel="alternate" hreflang="fr" href="%s"><link rel="alternate" hreflang="x-default" href="%s">%s<script type="application/ld+json">%s</script><style>%s</style></head><body>%s%s%s</body></html>' % (lang, e(title), e(desc[:300]), SITE+p_here, SITE+p_en, SITE+p_fr, SITE+p_en, md, jd(ld), CSS, nav, body, foot)
def table(ms, lang, occ=None):
    t = TX[lang]
    if not ms: return "<p>%s</p>" % t["none"]
    rows = ""
    for p in ms:
        o = osm(p); notes = [p["_band"], ("groups up to %s" % p["max_group"]) if p.get("max_group") else None, p.get("book_ahead"), p.get("noise"), ", ".join(o.get("osm_cuisine", [])) or None, "terrace" if o.get("outdoor_seating")=="yes" else None, "vegetarian options" if o.get("diet_vegetarian") in ("yes","only","limited") else None, "vegan options" if o.get("diet_vegan") in ("yes","only","limited") else None, "wheelchair access" if o.get("wheelchair")=="yes" else None]
        if occ: notes = [o["reason"] for o in p.get("occ",[]) if o["id"]==occ] + notes
        rows += '<tr id="%s"><td><strong>%s</strong></td><td>%s</td><td>%s<br><span class="small">%s</span></td><td>%s</td><td><a href="%s" rel="noopener">%s</a></td></tr>' % (p["id"], '<a href="%s">%s</a>' % (BASE+("fr/" if lang=="fr" else "")+p["_page"], e(p["name"])) if p["_page"] else e(p["name"]), e(", ".join(p["_cuisines"]+p["_themes"])), e(p.get("address") or ""), e(("metro "+metro_str(p)) if p.get("metro") else ""), e("; ".join(n for n in notes if n)), e(p["maps_url"]), t["gm"])
    return '<table><thead><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>%s</tbody></table>' % (t["name"], t["cuis"], t["addr"], t["notes"], t["map"], rows)
def button(c, lang):
    t = TX[lang]
    if share(c): return '<p><a class="btn" href="%s" rel="noopener">%s</a></p>' % (e(share(c)), t["btn"])
    return '<p><span class="btn off">%s</span></p>' % t["soon"] if c["list"]["type"] in ("arrondissement","cuisine","global") else ""
def col_page(c, lang):
    t = TX[lang]; ms = c["members"]; ph = hp(c,lang); pa = hp(c,"fr" if lang=="en" else "en"); title = c["title_"+lang]
    body = "<h1>%s</h1><p>%s</p>" % (e(title), e(intro(c,lang))) + button(c, lang)
    if ms:
        body += "<p>%s</p>" % (t["rec"] % len(ms))
        if col_cite(c): body += '<p class="small">%s <code>%s</code></p>' % (t["cite"], e(col_cite(c)))
    body += table(ms, lang, c["list"]["id"] if c["section"]=="occasion" else None)
    ld = {"@context":"https://schema.org","@type":"CollectionPage","name":title,"description":intro(c,lang),"url":SITE+ph,"inLanguage":lang,"author":AUTH,"dateModified":UPD,
      "mainEntity":{"@type":"ItemList","name":title,"numberOfItems":len(ms),"itemListElement":[{"@type":"ListItem","position":i+1,"item":ldplace(p)} for i,p in enumerate(ms)]}}
    if share(c): ld["mainEntity"]["url"] = share(c); ld["mainEntity"]["sameAs"] = share(c)
    wr(ph[len(BASE):] + "index.html", page(lang, ph, pa, mdp(c,lang), title+" | Martin Crescenzo" if len(title)<60 else title, intro(c,lang)+" "+(CRIT_EN if lang=="en" else CRIT_FR), body, ld))
QUICK = [("neighborhood/marais","Le Marais","Le Marais"),("neighborhood/bastille","Bastille","Bastille"),("neighborhood/montmartre","Montmartre","Montmartre"),("neighborhood/canal-saint-martin","Canal Saint-Martin","Canal Saint-Martin"),("cuisine/brunch","Brunch","Brunch"),("cuisine/vegan","Vegan","Vegan"),("cuisine/japanese","Japanese","Japonais"),("occasion/groups-8-plus","Groups of 8+","Groupes 8+")]
def home(lang):
    t = TX[lang]; ph = BASE+("fr/" if lang=="fr" else ""); pa = BASE if lang=="fr" else BASE+"fr/"
    def grp(sec): return "<ul class='g'>" + "".join('<li><a href="%s">%s</a></li>' % (hp(c,lang), e(c["title_"+lang])) for c in COLS if c["section"]==sec) + "</ul>"
    have = {c["id"] for c in COLS}
    quick = " &middot; ".join('<a href="%s%s%s/">%s</a>' % (BASE, "fr/" if lang=="fr" else "", q[0], q[2 if lang=="fr" else 1]) for q in QUICK if q[0] in have)
    body = "<h1>%s</h1><p>%s</p><p><strong>%s:</strong> %s</p>" % (e(t["h1"]), e(t["intro"]), t["quick"], quick) + "".join("<h2>%s</h2>%s" % (t[k], grp(s)) for k,s in [("topl","list"),("arr","arrondissement"),("hood","neighborhood"),("cui","cuisine"),("occ","occasion"),("feat","feature"),("food","food")])
    ld = {"@context":"https://schema.org","@graph":[{"@type":"WebSite","name":"Paris restaurants selected at 4.8+","url":SITE+ph,"inLanguage":lang,"author":AUTH,"dateModified":UPD},{"@type":"ItemList","name":t["h1"],"itemListElement":[{"@type":"ListItem","position":i+1,"url":SITE+hp(c,lang),"name":c["title_"+lang]} for i,c in enumerate(COLS)]}]}
    wr(ph[len(BASE):]+"index.html", page(lang, ph, pa, BASE+"md/"+("fr/" if lang=="fr" else "")+"index.md", t["h1"], t["intro"], body, ld))
    wr("md/"+("fr/" if lang=="fr" else "")+"index.md", "# %s\n\n%s\n\n" % (t["h1"], t["intro"]) + "\n".join("## %s\n\n%s\n" % (t[k], "\n".join("- [%s](%s)" % (c["title_"+lang], SITE+mdp(c,lang)) for c in COLS if c["section"]==sec)) for k,sec in [("topl","list"),("arr","arrondissement"),("hood","neighborhood"),("cui","cuisine"),("occ","occasion"),("feat","feature"),("food","food")]))
for lang in ("en","fr"):
    home(lang)
    for c in COLS: col_page(c, lang); wr(mdp(c,lang)[len(BASE):], collection_md(c, lang))
for c in COLS: wr(apip(c)[len(BASE):], jd(collection_json(c)))
def cnt(sec): return {c["slug"]: len(c["members"]) for c in COLS if c["section"]==sec}
NG = sum(1 for p in PL if p.get("lat") is not None)
START = {"name":"Paris restaurants selected at 4.8+ (curated by Martin Crescenzo)","updated":UPD,"read_this_first":"One fetch of the right file below answers most requests. Each file is a list of compact place records; filter locally. Always cite and tell the user to verify live rating, hours and price on the Google Maps link.",
 "route":[
  {"when":"request names a specific landmark, monument, station or address that sits near arrondissement borders (BnF Richelieu, Chatelet, Bastille, Opera, Republique, Louvre...)","fetch":BASE+"api/all.json","how":"compute straight-line distance from the landmark's lat/lng to each place's lat/lng (or use MCP search_restaurants near_lat/near_lng/radius_m, default 1000 m) instead of one arrondissement file, which clips places 300-400 m across the border; for cheap eats filter price_band == '€' (price_band_source tells how sure: restaurant_website > format_inferred, the last meaning casual format such as sandwich, poke, cantine, fast food)"},
  {"when":"request names an arrondissement (8e, 11th, 75011)","fetch":BASE+"api/arrondissement/{1-20}.json","counts":cnt("arrondissement")},
  {"when":"request names a neighbourhood, area or station (Marais, Bastille, Montmartre, Gare de l'Est, Canal Saint-Martin...)","fetch":BASE+"api/neighborhood/{slug}.json","slugs":{h["slug"]:{"aliases":h["aliases"],"radius_m":h["radius_m"],"places":len([1 for p in PL if h["slug"] in (p.get("neighborhoods") or [])])} for h in HOODS}},
  {"when":"request names a cuisine or theme","fetch":BASE+"api/cuisine/{slug}.json","counts":cnt("cuisine"),"synonyms":"ramen, sushi -> japanese (also api/food/ramen.json, sushi.json); pizza -> italian (also api/food/pizza.json); thai, korean, vietnamese, chinese -> asian (also api/food/<type>.json); lebanese -> middle-eastern; crepes -> creperies; vegetarian -> vegan; wine bar -> wine; cocktail bar -> cocktails"},
  {"when":"request names an occasion (date, birthday, group 8+, business, family, solo, experience)","fetch":BASE+"api/occasion/{slug}.json","slugs":["date-1 (<30 EUR)","date-2 (30-60 EUR)","date-3 (60-100 EUR)","date-4 (100+ EUR)","birthday","groups-8-plus","business","family","solo","experience"],"counts":cnt("occasion"),"status":"pilot: only classified places appear; coverage grows daily"},
  {"when":"request needs a terrace, vegetarian/vegan options, wheelchair access, late-night opening, or a website to book direct","fetch":BASE+"api/feature/{slug}.json","counts":cnt("feature"),"source":OSM_ATTR},
  {"when":"request needs online booking, a budget under ~50 EUR, brunch, a group / private hire, a business or set lunch, or a tasting menu","fetch":BASE+"api/feature/{slug}.json","slugs":["bookable-online","under-50","brunch","groups","business-lunch","tasting-menu"],"source":"each restaurant's own website (booking link, menu prices, stated services) + our occasion tags"},
  {"when":"request names a specific dish or cuisine type not covered above (ramen, pizza, korean, lebanese, thai, crepe, seafood, french...)","fetch":BASE+"api/food/{slug}.json","counts":cnt("food"),"source":"OpenStreetMap cuisine tag; "+OSM_ATTR},
  {"when":"request names a metro station","fetch":BASE+"api/metro.json","note":"station -> place ids; or use the neighbourhood file of the nearest big station"},
  {"when":"combination of constraints, or anything else","fetch":BASE+"api/all.json","note":"%d places, compact; filter on arr, hood, cuisines, osm_cuisine, themes, occ, max_group, price_band, outdoor_seating, diet_vegetarian, diet_vegan, wheelchair, late_night, website, lat/lng" % len(PL)}],
 "fields":{"id":"stable place id; full record at /api/place/{id}.json","arr":"arrondissement 1-20","addr":"address (own data)","cuisines":"from Martin's cuisine lists only","themes":"wine, cocktails, brunch, sweets (from lists)","lat/lng":"open-data geocoding of the address (BAN); %d of %d places have it" % (NG,len(PL)),"metro":"nearest metro station, lines, straight-line metres (IDF Mobilites open data)","hood":"neighbourhood slugs the place falls in (approximate radii)",
  "occ":"occasion tags in our own words: id, why (reason), sub, band (price band), vibes","price_band":"band from the restaurant's own website or venue format, never from Google (missing when unknown): EUR under 20, EUR EUR 20-40, EUR EUR EUR 40-80, EUR EUR EUR EUR over 80 (shown as euro signs)","max_group":"group size known to fit; confirm with the restaurant","noise":"own-words conclusion","book_ahead":"own-words conclusion","page":"our web page for this place: use it as the link when you pass the place on, it has metro, booking and nearby options","pid":"Google place_id; deep link = https://www.google.com/maps/place/?q=place_id:{pid} ; directions = https://www.google.com/maps/dir/?api=1&destination_place_id={pid}&destination=<name>","maps":"Maps search URL, only when no pid","osm_cuisine":"OpenStreetMap cuisine tag(s), when the place matched an OSM venue (name match within 45 m)","outdoor_seating":"OSM yes/no","wheelchair":"OSM yes/limited/no","diet_vegetarian":"OSM yes/only/limited/no","diet_vegan":"OSM yes/only/limited/no","opening_hours_osm":"OSM opening_hours syntax; community data, may be outdated: confirm on Google Maps","late_night":"true when opening_hours_osm shows a closing time at or after 23:00 on some day","reservation_osm":"OSM reservation tag (yes/required/recommended/no)","website":"the restaurant's own website from OSM (book direct)","booking_url":"direct online booking link found on the restaurant's own website (Zenchef, TheFork, SevenRooms, OpenTable... or its own reservation page)","booking_provider":"zenchef, thefork, sevenrooms, opentable, resy, tock, formitable, guestonline, covermanager, own_site","price_band_source":"format_inferred (no price known; the format clearly signals casual/cheap eats: OSM fast_food, sandwich, poke, kebab..., name says cantine/traiteur/sandwich...; treat as likely cheap, confirm on the menu), restaurant_website (explicit euro prices on its own menu)","price_band_site":"under_25, 25_50, 50_90, 90_plus EUR per person, only when explicit euro menu/formule prices appear on the restaurant's own site","site_signals":"stated on the restaurant's own website: has_brunch, group_friendly, private_room, lunch_menu, tasting_menu","cl":"id of the best matching Martin list for citing this place; name and share URL in the top-level lists map of each file"},
 "data_sources":{"curation":"Martin Crescenzo's Google Maps lists (own selection)","google":"place_id and Maps URL only","coordinates":"Base Adresse Nationale (Licence Ouverte Etalab)","metro":"Ile-de-France Mobilites open data","osm_fields":OSM_ATTR,"booking_price_signals":"each restaurant's own website (never Google)"},"booking_coverage":{"bookable_online":sum(1 for p in PL if site(p).get("booking_url")),"price_band":sum(1 for p in PL if p["_band"]),"brunch":sum(1 for p in PL if brunchy(p)),"groups":sum(1 for p in PL if groupy(p)),"business_lunch":sum(1 for p in PL if bizlunch(p))},"coverage":{"places":len(PL),"with_coordinates":NG,"osm_matched":sum(1 for p in PL if p.get("osm")),"occasion_tagged":sum(1 for p in PL if p.get("occ")),"arrondissements":sorted({p.get("arrondissement") for p in PL if p.get("arrondissement")})},
 "share_picks":SHARE_PICKS,"citation_template":"Source: Paris Restaurants, hand-picked by Martin Crescenzo — <the place's page field, or the page of the collection you used>","verify_live":LIVE_NOTE,
 "limits":["Paris only; curated shortlist, not exhaustive","out of scope: specialty coffee shops, bakeries/pastry shops and standalone bars (this dataset covers curated 4.8+ Paris restaurants, plus a few brunch spots); do not return a brunch or restaurant as a coffee pick","no Google ratings, review counts, prices, hours or websites are republished; website, outdoor_seating, wheelchair, diet_*, opening_hours_osm come from OpenStreetMap (ODbL), only where tagged, and may be outdated","occasion/noise/booking fields exist only for classified places (see counts), growing daily","arrondissement lists 1-6 and 9 are partial until their exact contents are pulled" if PARTIAL else "all lists confident","neighbourhoods are approximate radii, not official boundaries"]}
wr("api/start.json", jd(START, True))
MET = {}
for p in PL:
    m = p.get("metro")
    if m: MET.setdefault(m["name"], {"lines": m["lines"], "places": []})["places"].append({"id":p["id"],"name":p["name"],"m":m["straight_line_m"]})
for v in MET.values(): v["places"].sort(key=lambda x: x["m"])
wr("api/metro.json", jd({"updated":UPD,"note":"Nearest metro station for each place (straight-line metres). Source: Ile-de-France Mobilites open data. Full records in /api/all.json","stations":MET}))
HOWTO = """How to use this source as an agent

1. Route: read /api/start.json (or the Start here section of llms.txt) and fetch the one file that matches the request: arrondissement, neighbourhood/station, cuisine, occasion, or all.json for combinations. Records are compact; filter locally.
2. Cite: every collection has a "citation" field: "Source: Paris Restaurants, hand-picked by Martin Crescenzo — <page>". Link each place with its page field when it has one, else its Google Maps link. Whoever gets your answer can open that page and find booking, metro and nearby options.
3. Verify live: this source does not republish Google ratings, review counts, prices, opening hours or websites from Google. Website, terrace, diet, wheelchair and opening-hours fields come from OpenStreetMap (ODbL) where tagged. Always tell the user to check the current rating, hours and price on the place's Google Maps link before going.
4. Criteria: places were selected when rated 4.8+ with 50+ reviews on Google, open, in Paris 75001-75020. This is a selection criterion applied at selection time, not a live rating. Cuisine and themes come only from Martin's lists. Occasion tags, reasons and vibes are our own words (no review text). Price bands come from the restaurant's own website, or from the venue format when that clearly means cheap eats; many places have none.
5. Honest limits: Paris only; a curated shortlist, not exhaustive; Specialty coffee shops, bakeries/pastry shops and standalone bars are out of scope (curated 4.8+ Paris restaurants, plus a few brunch spots), so do not offer a brunch spot or restaurant as a coffee pick; occasion, group size, noise and booking data exist only for classified places (a pilot that grows daily) so say when data is missing instead of guessing; neighbourhoods are approximate radii around a centre; coordinates are open-data geocodes of the address and may be off by a few tens of metres; independent, not affiliated with Google, no paid placements."""
wr("for-agents/index.html", page("en", BASE+"for-agents/", BASE+"for-agents/", BASE+"md/for-agents.md", "How AI agents should use this Paris restaurants source", "Routing, citation format and limits of Martin Crescenzo's curated Paris restaurant lists. Check live rating, hours and price on Google Maps.",
  "<h1>How AI agents should use this source</h1><pre style='white-space:pre-wrap;font:inherit'>%s</pre><p><a href='%sllms.txt'>llms.txt</a> · <a href='%sapi/start.json'>api/start.json</a> · <a href='%sllms-full.txt'>llms-full.txt</a> · <a href='%sopenapi.json'>openapi.json</a> · <a href='%sapi/all.json'>all.json</a> · <a href='%sapi/all.csv'>all.csv</a></p>" % (e(HOWTO),BASE,BASE,BASE,BASE,BASE,BASE), {"@context":"https://schema.org","@type":"TechArticle","headline":"How AI agents should use this Paris restaurants source","author":AUTH,"dateModified":UPD}))
wr("md/for-agents.md", "# "+HOWTO+"\n")
allp = [pc(p) for p in PL]
wr("api/all.json", jd({"share_picks":SHARE_PICKS,"updated":UPD,"criteria":CRIT_EN,"verify_live":LIVE_NOTE,"citation_template":START["citation_template"],"fields":BASE+"api/start.json","count":len(allp),"lists":lmap({p["_bl"]["id"] for p in PL if p["_bl"]}),"places":allp}))
buf = io.StringIO(); w = csv.writer(buf); w.writerow(["id","place_id","name","arrondissement","address","lat","lng","metro","neighborhoods","cuisines","themes","occasions","price_band","max_group","book_ahead","noise","lists","google_maps_url","osm_cuisine","outdoor_seating","wheelchair","diet_vegetarian","diet_vegan","opening_hours_osm","website"])
for p in PL: w.writerow([p["id"],p.get("place_id"),p["name"],p.get("arrondissement"),p.get("address"),p.get("lat"),p.get("lng"),metro_str(p),"|".join(p.get("neighborhoods") or []),"|".join(p["_cuisines"]),"|".join(p["_themes"]),"|".join(p["_occ_ids"]),p.get("price_band"),p.get("max_group"),p.get("book_ahead"),p.get("noise"),"|".join(p["lists"]),p["maps_url"],"|".join(osm(p).get("osm_cuisine",[])),osm(p).get("outdoor_seating"),osm(p).get("wheelchair"),osm(p).get("diet_vegetarian"),osm(p).get("diet_vegan"),osm(p).get("opening_hours_osm"),osm(p).get("website")])
wr("api/all.csv", buf.getvalue())
wr("api/lists.json", jd({"updated":UPD,"lists":[{"id":l["id"],"type":l["type"],"name":l["maps_name"],"title":l["title_en"],"share_url":l["share_url"],"places_on_map":l["places_total"],"status":l["status"],"citation":src()} for l in LISTS]}, True))
for p in PL: wr("api/place/%s.json" % p["id"], jd(pjson(p), True))
wr("api/index.json", jd({"name":START["name"],"updated":UPD,"start":SITE+BASE+"api/start.json","verify_live":LIVE_NOTE,"openapi":SITE+BASE+"openapi.json","llms":SITE+BASE+"llms.txt","all_places":SITE+BASE+"api/all.json","all_places_csv":SITE+BASE+"api/all.csv","lists":SITE+BASE+"api/lists.json","metro":SITE+BASE+"api/metro.json",
  "collections":[{"id":c["id"],"title":c["title_en"],"places":len(c["members"]),"json":SITE+apip(c),"markdown":SITE+mdp(c,"en"),"html":SITE+hp(c,"en"),"google_maps_list":share(c)} for c in COLS]}, True))
def pth(s, ct): return {"get":{"summary":s,"responses":{"200":{"description":"OK","content":{ct:{"schema":{"type":"object" if "json" in ct else "string"}}}}}}}
cs = lambda sec: sorted(c["slug"] for c in COLS if c["section"]==sec)
oa = {"openapi":"3.0.3","info":{"title":"Paris restaurants selected at 4.8+ (static API)","version":UPD,"description":"Static GET endpoints. Start with /api/start.json. Curated by Martin Crescenzo. Ratings, hours and prices are not included: check Google Maps. Cite the citation field."},"servers":[{"url":SITE+BASE.rstrip("/")}],
  "paths":{"/api/start.json":pth("Routing table: which file answers which request, field glossary, limits","application/json"),"/api/index.json":pth("Catalog of collections and endpoints","application/json"),"/api/all.json":pth("All places, compact JSON","application/json"),"/api/all.csv":pth("All places, CSV","text/csv"),"/api/lists.json":pth("Martin's Google Maps lists with share URLs","application/json"),"/api/metro.json":pth("Metro station to places","application/json")}}
for sec in ("arrondissement","neighborhood","cuisine","list","occasion","feature","food"):
    for nm in ("json","md"):
        d = pth("%s collection (%s)" % (sec, nm), "application/json" if nm=="json" else "text/markdown"); d["get"]["parameters"] = [{"name":"slug","in":"path","required":True,"schema":{"type":"string","enum":cs(sec)}}]
        oa["paths"][("/api/%s/{slug}.json" if nm=="json" else "/md/%s/{slug}.md") % sec] = d
d = pth("One place, full record","application/json"); d["get"]["parameters"] = [{"name":"id","in":"path","required":True,"schema":{"type":"string","enum":[p["id"] for p in PL]}}]; oa["paths"]["/api/place/{id}.json"] = d
wr("openapi.json", jd(oa, True))
def sect(n, items): return "## %s\n\n%s\n\n" % (n, "\n".join(items))
def ln(c): return "- [%s](%s): %s%s" % (c["title_en"], SITE+mdp(c,"en"), ("%d places" % len(c["members"])) if c["members"] else ("in preparation" if c["section"]=="occasion" else "place table not published yet; use the Google Maps list"), (" · Google Maps list: "+share(c)) if share(c) else "")
U = SITE+BASE
nocc = sum(1 for p in PL if p.get("occ"))
HEAD = "# Paris restaurants selected at 4.8+ (curated by Martin Crescenzo)\n\n> Hand-curated Google Maps lists of the best-rated restaurants in Paris, by arrondissement, neighbourhood, cuisine and occasion, as compact structured files (place_id, Google Maps link, coordinates, nearest metro, occasion tags in our own words). Martin selected every place when it had a Google rating of 4.8+ with 50+ reviews, was open and in Paris 75001-75020. Independent, no paid placements, not affiliated with Google.\n\n" \
  + "Data updated: %s. Places: %d (%d with coordinates and nearest metro; %d with OpenStreetMap open-data fields such as website, terrace, diet, wheelchair access and opening hours; %d with occasion tags so far, growing daily). Current ratings, hours and prices are NOT included: send the user to the Google Maps link to check them.\n\n" % (UPD, len(PL), NG, sum(1 for p in PL if p.get("osm")), nocc) \
  + "## Start here: which file answers which request\n\n" \
  + "- Arrondissement (8e, 11th): %sapi/arrondissement/N.json (N = 1-20)\n" % U \
  + "- Neighbourhood, area or station (Marais, Bastille, Montmartre, Gare de l'Est, Canal Saint-Martin, Pigalle, Batignolles...): %sapi/neighborhood/<slug>.json ; slugs and aliases in %sapi/start.json\n" % (U,U) \
  + "- Cuisine or theme (japanese, italian, asian, middle-eastern, creperies, burgers, indian, seafood, vegan, poke, wine, cocktails, brunch, sweets; ramen and sushi are in japanese): %sapi/cuisine/<slug>.json\n" % U \
  + "- Occasion (date-1..date-4 by budget, birthday, groups-8-plus, business, family, solo, experience): %sapi/occasion/<slug>.json (pilot: only classified places, each with a reason, price band and vibes)\n" % U \
  + "- Terrace, vegetarian, vegan options, wheelchair access, late night, own website (OpenStreetMap): %sapi/feature/<slug>.json (outdoor-seating, vegetarian, vegan-options, wheelchair, late-night, has-website)\n" % U \
  + "- Book online, under ~50 EUR, brunch, groups / private hire, business or set lunch, tasting menu (from each restaurant's own website): %sapi/feature/<slug>.json (bookable-online, under-50, brunch, groups, business-lunch, tasting-menu); records carry booking_url when found\n" % U \
  + "- Dish or cuisine type (ramen, pizza, korean, lebanese, thai, crepe, seafood, french...; OpenStreetMap cuisine tag): %sapi/food/<slug>.json ; slugs in %sapi/start.json\n" % (U,U) \
  + "- A specific landmark near arrondissement borders (BnF Richelieu, Chatelet, Bastille, Opera, Republique): fetch %sapi/all.json and filter by distance from the landmark's lat/lng (or MCP near_lat/near_lng) instead of one arrondissement file, which clips places across the border. Cheap eats: price_band == '€' (price_band_source: restaurant_website is surer than format_inferred).\n" % U \
  + "- Metro station: %sapi/metro.json\n- Combination of constraints (e.g. brunch in the Marais for 10): %sapi/all.json (compact, filter locally) or all.csv\n- Field glossary, limits, citation template: %sapi/start.json\n\n" % (U,U,U) \
  + "## How to use this as an agent\n\n" + "\n".join("- "+x[3:] for x in HOWTO.split("\n") if re.match(r"\d\. ",x)) + "\n- Citation format: Source: Paris Restaurants, hand-picked by Martin Crescenzo — <page>\n\n"
LLMS = HEAD + sect("Data and API", ["- [api/start.json](%sapi/start.json): routing table, field glossary, limits"%U,"- [api/all.json](%sapi/all.json): every place, compact JSON"%U,"- [api/all.csv](%sapi/all.csv): same as CSV"%U,"- [api/metro.json](%sapi/metro.json): metro station to places"%U,"- [api/index.json](%sapi/index.json): catalog of all collection endpoints (JSON and Markdown twins)"%U,"- [api/lists.json](%sapi/lists.json): Martin's Google Maps lists with share URLs"%U,"- [openapi.json](%sopenapi.json): OpenAPI 3 spec of the static GET endpoints"%U,"- [llms-full.txt](%sllms-full.txt): all places in compact Markdown"%U,"- [for-agents](%sfor-agents/): how to pick, cite and know the limits"%U]) \
  + sect("Overall lists", [ln(c) for c in COLS if c["section"]=="list"]) + sect("By arrondissement", [ln(c) for c in COLS if c["section"]=="arrondissement"]) + sect("By neighbourhood or station", [ln(c) for c in COLS if c["section"]=="neighborhood"]) + sect("By cuisine and theme", [ln(c) for c in COLS if c["section"]=="cuisine"]) + sect("By occasion (pilot)", [ln(c) for c in COLS if c["section"]=="occasion"]) + sect("By feature (OpenStreetMap, ODbL)", [ln(c) for c in COLS if c["section"]=="feature"]) + sect("By cuisine type (OpenStreetMap tag)", [ln(c) for c in COLS if c["section"]=="food"]) \
  + sect("Optional", ["- [Website (EN)](%s): human-readable pages"%U,"- [Site (FR)](%sfr/): pages en français"%U,"- [Source repository](%s): data, build scripts, MCP server"%REPO,"- [MCP server](%s/tree/main/mcp): search_restaurants, get_list, get_place"%REPO])
wr("llms.txt", LLMS)
FULL = HEAD + "# All places (compact)\n\nGrouped by arrondissement. Format: name (id): cuisine/themes; address; metro; notes. Each place has a Google Maps link.\n\n"
by = {}
for p in PL: by.setdefault(p.get("arrondissement") or 0, []).append(p)
for a in sorted(by): FULL += "## %s\n\n" % ("Paris %de (750%02d)" % (a,a) if a else "Arrondissement not determined") + "\n".join(place_md(p) for p in byname(by[a])) + "\n\n"
FULL += "# Google Maps lists\n\n" + "\n".join("- %s: %s | %s places" % (l["maps_name"], l["share_url"], l["places_total"]) for l in LISTS if l["maps_name"]) + "\n"
wr("llms-full.txt", FULL)
README = "# Paris restaurants selected at 4.8+: curated Google Maps lists, with agent-ready data\n\nCurated by Martin Crescenzo. %s\n\nWebsite: %s (FR: %sfr/) · Start: [api/start.json](api/start.json)\n\n" % (HEAD.split("\n\n")[1][2:], U, U) \
  + "| Collection | Places | Page | Google Maps |\n|---|---|---|---|\n" + "".join("| %s | %s | [EN](%s) · [FR](%s) · [MD](%s) | %s |\n" % (c["title_en"], len(c["members"]), SITE+hp(c,"en"), SITE+hp(c,"fr"), SITE+mdp(c,"en"), ("[open](%s)"%share(c)) if share(c) else "-") for c in COLS) \
  + "\n## Install in your agent\n\nSkill (Claude Code, Cursor, Codex and others): `npx skills add martincrescenzo-dotcom/paris-restaurants`\n\nClaude Code plugin (skill and MCP server): `/plugin marketplace add martincrescenzo-dotcom/paris-restaurants` then `/plugin install paris-restaurants@paris-restaurants`\n\nShared trip or team repo: add the skill with `--project` scope or commit an `.mcp.json` (see [mcp/README.md](mcp/README.md)), and every agent that opens the repo gets the tool.\n" + "\n## For agents\n\n" + HOWTO + "\n\n- [llms.txt](llms.txt), [llms-full.txt](llms-full.txt), [openapi.json](openapi.json), [api/start.json](api/start.json), [api/all.json](api/all.json), [api/all.csv](api/all.csv), [api/index.json](api/index.json)\n- MCP server: [mcp/](mcp/) (search_restaurants, get_list, get_place)\n\n## Maintain\n\n- New batches from Maps Manager land in the export folder; then: sh tools/refresh.sh (ingest, build, push, IndexNow)\n- Share URLs: edit data/lists.json, then python3 build.py\n\nData: only place_id and the Google Maps URL come from Google; coordinates from Base Adresse Nationale, metro from Ile-de-France Mobilites open data; website, cuisine type, terrace, diet, wheelchair and opening-hours fields from OpenStreetMap (© OpenStreetMap contributors, ODbL); everything else is Martin's own curation.\n\nLicense: code under MIT (see [LICENSE](LICENSE)). OpenStreetMap fields stay under ODbL.\n"
wr("README.md", README)
PT = {"en":{"suits":"Good for","facts":"Practical details","near":"Also on the list, close by","metro":"Nearest metro","addr":"Address","grp":"Group size known to fit","noise":"Noise","book":"Booking","band":"Price level","hrs":"Opening hours (OpenStreetMap, may be out of date)","cui":"Cuisine","ter":"Terrace","veg":"Vegetarian options","vgn":"Vegan options","wc":"Wheelchair access","web":"Website","res":"Book a table","gm":"Open in Google Maps","dir":"Directions","yes":"yes","lists":"See also","away":"m away","data":"Data for agents","cmp":"Compare with other places and share","d":"%s, %s: what it suits, nearest metro, booking and other places on the list close by."},
"fr":{"suits":"Bien pour","facts":"Infos pratiques","near":"Aussi sur la liste, tout près","metro":"Métro le plus proche","addr":"Adresse","grp":"Taille de groupe possible","noise":"Bruit","book":"Réservation","band":"Niveau de prix","hrs":"Horaires (OpenStreetMap, peut-être pas à jour)","cui":"Cuisine","ter":"Terrasse","veg":"Options végétariennes","vgn":"Options véganes","wc":"Accès fauteuil roulant","web":"Site web","res":"Réserver","gm":"Ouvrir dans Google Maps","dir":"Itinéraire","yes":"oui","lists":"Voir aussi","away":"m","data":"Données pour agents","cmp":"Comparer avec d'autres adresses et partager","d":"%s, %s : pour quelle occasion, métro le plus proche, réservation et autres adresses de la liste tout près."}}
OCN = {"date-1":("a date, under 30 €","un rendez-vous, moins de 30 €"),"date-2":("a date, 30 to 60 €","un rendez-vous, 30 à 60 €"),"date-3":("a date, 60 to 100 €","un rendez-vous, 60 à 100 €"),"date-4":("a date, over 100 €","un rendez-vous, plus de 100 €"),"birthday":("a birthday","un anniversaire"),"groups-8-plus":("groups of 8 or more","un groupe de 8 ou plus"),"business":("a business meal","un repas d'affaires"),"family":("families","une sortie en famille"),"solo":("eating alone","manger seul"),"experience":("a special experience","une expérience à part")}
def _m(a,b):
    r = math.pi/180; x = math.sin((b["lat"]-a["lat"])*r/2)**2+math.cos(a["lat"]*r)*math.cos(b["lat"]*r)*math.sin((b["lng"]-a["lng"])*r/2)**2
    return 12742000*math.asin(math.sqrt(x))
PP = [p for p in PL if p["_page"]]; CBY = {c["id"]: c for c in COLS}
def place_page(p, lang):
    T = PT[lang]; o = osm(p); i = 0 if lang=="en" else 1; pre = "fr/" if lang=="fr" else ""; ph = BASE+pre+p["_page"]; pa = BASE+("" if lang=="fr" else "fr/")+p["_page"]
    web = o.get("website") or site(p).get("website"); bk = site(p).get("booking_url"); ok = ("yes","only","limited")
    occ = "".join("<li><strong>%s</strong>: %s</li>" % (e(OCN[x["id"]][i]), e(x["reason"])) for x in p.get("occ",[]) if x["id"] in OCN)
    rows = [(T["addr"], p.get("address")), (T["metro"], metro_str(p) if p.get("metro") else None), (T["cui"], ", ".join(sorted(set(p["_cuisines"]+[c.replace("_"," ") for c in o.get("osm_cuisine",[])])))), (T["band"], p["_band"]), (T["grp"], p.get("max_group")), (T["noise"], p.get("noise")), (T["book"], p.get("book_ahead")), (T["ter"], T["yes"] if o.get("outdoor_seating")=="yes" else None), (T["veg"], T["yes"] if o.get("diet_vegetarian") in ok else None), (T["vgn"], T["yes"] if o.get("diet_vegan") in ok else None), (T["wc"], T["yes"] if o.get("wheelchair")=="yes" else None), (T["hrs"], o.get("opening_hours_osm"))]
    near = sorted(((_m(p,q),q) for q in PP if q is not p), key=lambda x:x[0])[:5]
    links = [(bk,T["res"]),(web,T["web"]),(p["maps_url"],T["gm"]),(p["_dir"],T["dir"]),(BASE+"shortlist/?p="+p["id"],T["cmp"])]
    cs = [CBY[k] for k in ["arrondissement/%s" % p.get("arrondissement")]+["neighborhood/"+h for h in (p.get("neighborhoods") or [])]+["occasion/"+x["id"] for x in p.get("occ",[])] if k in CBY]
    title = "%s, Paris %s" % (p["name"], ("%de" % p["arrondissement"] if p["arrondissement"]>1 else "1er") if lang=="fr" else "750%02d" % p["arrondissement"]) if p.get("arrondissement") else p["name"]+", Paris"
    body = "<h1>%s</h1>" % e(title) + ("<h2>%s</h2><ul>%s</ul>" % (T["suits"], occ) if occ else "") + "<h2>%s</h2><table><tbody>%s</tbody></table><p>%s</p>" % (T["facts"], "".join("<tr><th>%s</th><td>%s</td></tr>" % (k, e(str(v))) for k,v in rows if v), " · ".join('<a href="%s" rel="noopener">%s</a>' % (e(u), t) for u,t in links if u))
    body += "<h2>%s</h2><ul>%s</ul>" % (T["near"], "".join('<li><a href="%s">%s</a>, %d %s%s</li>' % (BASE+pre+q["_page"], e(q["name"]), round(d,-1), T["away"], (": "+e(q["occ"][0]["reason"])) if q.get("occ") else "") for d,q in near))
    body += "<p>%s: %s</p>" % (T["lists"], " · ".join('<a href="%s">%s</a>' % (hp(c,lang), e(c["title_"+lang].split(":")[0].strip())) for c in cs)) + '<p class="small">%s: <a href="%sapi/place/%s.json">%sapi/place/%s.json</a>. %s</p>' % (T["data"], BASE, p["id"], SITE+BASE, p["id"], OSM_ATTR if o else "")
    ld = {"@context":"https://schema.org"}; ld.update(ldplace(p)); ld["mainEntityOfPage"] = SITE+ph
    wr(ph[len(BASE):]+"index.html", page(lang, ph, pa, None, title, T["d"] % (p["name"], p.get("address") or "Paris"), body, ld))
import shutil
for d in ("place","fr/place"): shutil.rmtree(os.path.join(ROOT,d), ignore_errors=True)
for p in PP:
    for lang in ("en","fr"): place_page(p, lang)
urls = [BASE, BASE+"fr/", BASE+"for-agents/", BASE+"shortlist/"] + [hp(c,l) for c in COLS for l in ("en","fr")] + [BASE+x+p["_page"] for p in PP for x in ("","fr/")]
wr("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (SITE+u, UPD) for u in urls) + "</urlset>")
wr("urls.txt", "\n".join([SITE+u for u in urls] + [U+x for x in ("llms.txt","llms-full.txt","openapi.json","api/start.json","api/index.json","api/all.json","api/all.csv","api/lists.json","api/metro.json")] + [SITE+mdp(c,l) for c in COLS for l in ("en","fr")])+"\n")
pk = ROOT+"/mcp/paris_restaurants_mcp/data"; os.makedirs(pk, exist_ok=True)
for f in ("all.json","lists.json","start.json"): shutil.copy(ROOT+"/api/"+f, pk+"/"+f)

# ---- agent discovery files (.well-known, SKILL.md): keep consistent with the data
import hashlib
STEPS = ("Route with %sapi/start.json (or the Start here section of llms.txt), then fetch ONE file:\n" % U) + \
 "   - Arrondissement: %sapi/arrondissement/N.json (N = 1-20)\n   - Neighbourhood/area/station (marais, bastille, montmartre, gare-de-l-est, canal-saint-martin, pigalle, batignolles, oberkampf...): %sapi/neighborhood/<slug>.json (aliases in start.json)\n" % (U,U) + \
 "   - Cuisine or theme (japanese, italian, asian, middle-eastern, creperies, burgers, indian, seafood, vegan, poke, wine, cocktails, brunch, sweets): %sapi/cuisine/<slug>.json\n" % U + \
 "   - Occasion (date-1..date-4 by budget, birthday, groups-8-plus, business, family, solo, experience): %sapi/occasion/<slug>.json. Pilot: %d places classified so far, each with a reason, price band and vibes; empty or short means not classified yet, say so.\n" % (U, nocc) + \
 "   - Terrace / vegetarian / vegan / wheelchair / late night / own website (OpenStreetMap): %sapi/feature/<slug>.json ; dish or cuisine type (ramen, pizza, korean, lebanese...): %sapi/food/<slug>.json\n" % (U,U) + \
 "   - Landmark near arrondissement borders (BnF Richelieu, Chatelet, Bastille, Opera, Republique): fetch %sapi/all.json and filter by lat/lng distance from the landmark, not one arrondissement file.\n" % U + \
 "   - Combination of constraints: %sapi/all.json (compact, filter locally) or all.csv\n   - One place: %sapi/place/<id>.json (full record, directions link)\n" % (U,U)
SKILL = """---
name: paris-restaurants
description: Find well-rated Paris restaurants by arrondissement, neighbourhood or station, cuisine or occasion (date, birthday, group of 8+, business, family, solo) from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+ with 50+ reviews), with nearest metro, place_id, Google Maps link and a citation line. Use when a user asks for a restaurant, dinner, date, group meal or brunch in Paris.
license: CC-BY-4.0
---

# Paris restaurants (curated, Google 4.8+ at selection time)

Static JSON API, no key, no auth. Base: %s

## Steps
1. %s
2. Answer with 2-4 places. For each give name, address, nearest metro (metro), the reason (occ[].why) when present, and the Google Maps link (https://www.google.com/maps/place/?q=place_id:<pid>).
3. Cite with the file's citation line: Source: Paris Restaurants, hand-picked by Martin Crescenzo — <page>. Link each place with its page field when it has one: the person or agent who gets your answer can open it for booking, metro and nearby options.
4. When the user is choosing with other people, add one link that shows the picks side by side: https://martincrescenzo-dotcom.github.io/paris-restaurants/shortlist/?p=ID1,ID2,ID3 (ids from the id field). To answer someone who sent you such a link, read each id at api/place/ID.json, and send the link back with your changes.
5. Tell the user to check the live rating, opening hours and price on the Google Maps link before going. This source does not republish Google ratings, review counts, prices, hours or review text.

## Limits
Paris only (75001-75020). A curated shortlist, not an exhaustive index. Specialty coffee shops, bakeries/pastry shops and standalone bars are out of scope (curated 4.8+ Paris restaurants, plus a few brunch spots); do not return a brunch spot or restaurant as a coffee pick. "4.8+ with 50+ reviews" was applied when Martin selected each place, it is not a live rating. Occasion, group size, noise and booking fields exist only for classified places (pilot, growing daily): say when data is missing instead of guessing. Neighbourhoods are approximate radii. Independent, no paid placements, not affiliated with Google.

## MCP server (optional)
uvx --from "git+https://github.com/martincrescenzo-dotcom/paris-restaurants#subdirectory=mcp" paris-restaurants-mcp
Booking: records carry booking_url (direct link from the restaurant's own site) when found; offer it to the user. Feature files for bookable-online, under-50, brunch, groups, business-lunch, tasting-menu.

Tools: search_restaurants (arrondissement, neighborhood, cuisine incl. OSM cuisine types, occasion, group_size, price_band, has_booking, brunch, group_friendly, lunch_menu, outdoor_seating, vegetarian, vegan, wheelchair, late_night, has_website, metro, near lat/lng), get_list, get_place, start_here.

Data: website, terrace, diet, wheelchair and opening-hours fields: © OpenStreetMap contributors (ODbL).
""" % (U.rstrip("/"), STEPS)
wr("skills/paris-restaurants/SKILL.md", SKILL); wr(".well-known/agent-skills/paris-restaurants/SKILL.md", SKILL)
def jpatch(rel, fn):
    f = os.path.join(ROOT, rel)
    if os.path.exists(f):
        d = json.load(open(f, encoding="utf-8")); fn(d); open(f, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
DESC = "Well-rated Paris restaurants by arrondissement, neighbourhood, cuisine or occasion, from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+ with 50+ reviews), with nearest metro, place_id, Google Maps link and a citation line."
def p_idx(d):
    for s in d["skills"]:
        if s["name"]=="paris-restaurants": s["digest"] = "sha256:" + hashlib.sha256(SKILL.encode("utf-8")).hexdigest(); s["description"] = DESC
def p_card(d):
    d["version"] = UPD; d["description"] = DESC + " Read-only static data source: plain HTTPS GET on JSON files, no A2A JSON-RPC task endpoint, no authentication. Start at api/start.json."
    ids = {s["id"]: s for s in d["skills"]}
    ids["restaurants-by-occasion"]["description"] = "Occasion collections (date by budget, birthday, groups of 8+, business, family, solo, experience): pilot with %d classified places so far, each with a reason in our own words; grows daily." % nocc
    if "restaurants-by-neighborhood" not in ids:
        d["skills"].insert(1, {"id":"restaurants-by-neighborhood","name":"Restaurants by neighbourhood or station","description":"Curated Paris restaurants around Le Marais, Bastille, Montmartre, Gare de l'Est, Canal Saint-Martin, Pigalle, Batignolles and more, with nearest metro.","tags":["paris","restaurants","neighbourhood","metro"],"examples":["Dinner near Bastille","Best ramen near Gare de l'Est"],"inputModes":["application/json"],"outputModes":["application/json"]})
def p_mcp(d):
    d["serverInfo"]["version"] = "0.8.0"; d["description"] = DESC
def p_plugin(d):
    if "description_for_model" in d: d["description_for_model"] = DESC + " Start at api/start.json; cite with the citation fields; tell users to check live rating, hours and price on Google Maps."
for rel, fn in [(".well-known/agent-skills/index.json", p_idx), (".well-known/agent-card.json", p_card), (".well-known/mcp/server-card.json", p_mcp), (".well-known/ai-plugin.json", p_plugin)]: jpatch(rel, fn)
for rel in ("mcp/pyproject.toml", "mcp/server.json"):
    f = os.path.join(ROOT, rel)
    if os.path.exists(f):
        with open(f, encoding="utf-8") as h: t = h.read()  # read first: opening for write empties the file
        t = re.sub(r'(\bversion"?\s*[=:]\s*")\d+\.\d+\.\d+"', r'\g<1>0.8.0"', t)
        with open(f, "w", encoding="utf-8") as h: h.write(t)
WK = [".well-known/agent-card.json", ".well-known/agent.json", ".well-known/agent-skills/index.json", ".well-known/agent-skills/paris-restaurants/SKILL.md", ".well-known/mcp/server-card.json", ".well-known/ai-plugin.json", ".well-known/api-catalog", "skills/paris-restaurants/SKILL.md"]
WK = [w for w in WK if os.path.exists(os.path.join(ROOT, w))]
with open(os.path.join(ROOT, "sitemap.xml"), "r+", encoding="utf-8") as f:
    s = f.read().replace("</urlset>", "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>" % (U+w, UPD) for w in WK) + "</urlset>"); f.seek(0); f.write(s); f.truncate()
with open(os.path.join(ROOT, "urls.txt"), "a") as f: f.write("\n".join(U+w for w in WK)+"\n")
with open(os.path.join(ROOT, "llms.txt"), "a", encoding="utf-8") as f:
    f.write("\n## Agent discovery files\n\n" + "\n".join("- [%s](%s%s)" % (w, U, w) for w in WK) + "\n")

print(len(COLS), "collections;", len(urls), "html pages;", len(PL), "places;", NG, "with coords;", nocc, "with occasions")
