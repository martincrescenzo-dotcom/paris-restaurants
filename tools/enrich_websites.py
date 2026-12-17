#!/usr/bin/env python3
"""Fetch each place's OWN website (URL from OpenStreetMap) and extract conservative signals: booking link/provider, price band from explicit euro prices,
brunch / groups / private room / lunch menu / tasting menu mentions. Never touches Google. Cache: ../cache/websites/ (outside the repo).
Output: ../cache/websites/extracted.json keyed by place id."""
import json, os, re, sys, html, hashlib, statistics, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, "..", "cache", "websites"); os.makedirs(C, exist_ok=True)
UA = "paris-restaurants-open-data/0.6 (+https://github.com/martincrescenzo-dotcom/paris-restaurants; respectful, 2 pages max per site)"
def get(url):
    f = os.path.join(C, hashlib.sha1(url.encode()).hexdigest() + ".html")
    if os.path.exists(f): return open(f, encoding="utf-8", errors="ignore").read() or None
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr,en"}), timeout=6)
        if "html" not in (r.headers.get("Content-Type") or "html"): t = ""
        else: t = r.read(1500000).decode(r.headers.get_content_charset() or "utf-8", errors="ignore")
    except Exception: t = ""
    open(f, "w", encoding="utf-8").write(t); return t or None
PROV = [("zenchef", r"zenchef\.com"), ("thefork", r"thefork\.[a-z.]+|lafourchette\.com"), ("sevenrooms", r"sevenrooms\.com"), ("resy", r"resy\.com"), ("tock", r"exploretock\.com"),
        ("formitable", r"formitable\.com"), ("guestonline", r"guestonline\.(?:io|fr)"), ("covermanager", r"covermanager\.com"), ("opentable", r"opentable\.[a-z.]+"), ("ubereats_none", r"$^")]
HREF = re.compile(r"""(?:href|src|data-url|data-href)\s*=\s*["']([^"']+)["']""", re.I)
def text_of(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h); h = re.sub(r"(?s)<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h))
PRICE = re.compile(r"(?<![\d.,])(\d{1,3})(?:[.,](\d{2}))?\s?(?:€|eur\b|euros?\b)|€\s?(\d{1,3})(?:[.,](\d{2}))?(?![\d])", re.I)
FORM = re.compile(r"(?i)(formule|menu(?! enfant| kids)|prix fixe|set menu|d[ée]jeuner)[^€\d]{0,40}?(\d{2,3})(?:[.,]\d{2})?\s?€")
def prices(t):
    out = []
    for m in PRICE.finditer(t):
        a = m.group(1) or m.group(3)
        try: v = float(a)
        except Exception: continue
        if 4 <= v <= 300: out.append(v)
    return out
def band(v): return "under_25" if v < 25 else "25_50" if v < 50 else "50_90" if v < 90 else "90_plus"
def analyse(pid, url):
    pages = []; h = get(url)
    if not h: return pid, {"fetched": False}
    pages.append((url, h)); host = urllib.parse.urlparse(url).netloc.replace("www.", "")
    links = [urllib.parse.urljoin(url, x) for x in HREF.findall(h)]
    sub = [l for l in links if urllib.parse.urlparse(l).netloc.replace("www.", "") == host and re.search(r"(?i)/(menus?|carte|la-carte|nos-menus|reserv|booking|book)", urllib.parse.urlparse(l).path) and not re.search(r"\.(pdf|jpe?g|png|webp)$", l, re.I)]
    if sub:
        h2 = get(sub[0])
        if h2: pages.append((sub[0], h2)); links += [urllib.parse.urljoin(sub[0], x) for x in HREF.findall(h2)]
    raw = " ".join(x[1] for x in pages); t = " ".join(text_of(x[1]) for x in pages); tl = t.lower()
    d = {"fetched": True, "pages": [x[0] for x in pages]}
    BAD = re.compile(r"(?i)\.(css|js|ico|pdf|png|jpe?g|svg|webp|gif|woff2?)(\?|$)|/wp-content/|/_nuxt/|//sdk\.|//ugc\.|widget-reviews|favicon|\\\\/")
    for name, rx in PROV:
        if not re.search(rx, raw, re.I): continue
        hit = [html.unescape(l) for l in links if re.search(rx, l, re.I) and not BAD.search(l)]
        hit += [html.unescape(m.group(0)) for m in re.finditer(r"https?://[^\s\"'<>]*(?:%s)[^\s\"'<>]*" % rx, raw, re.I) if not BAD.search(m.group(0))]
        if not hit and name == "zenchef":
            m = re.search(r"(?:data-restaurant-id|restaurantId|rid)[\"'=:\s]+(\d{5,7})", raw)
            if m: hit = ["https://bookings.zenchef.com/results?rid=" + m.group(1)]
        if hit: d["booking_provider"], d["booking_url"] = name, hit[0]; break
    if "booking_url" not in d:
        rs = [l for l in links if urllib.parse.urlparse(l).netloc.replace("www.", "") == host and re.search(r"(?i)/(reserv|reservation|booking|book-a-table|reserver)", urllib.parse.urlparse(l).path)]
        rs = [l for l in rs if not re.search(r"(?i)\.(css|js|png|jpe?g|svg|ico|pdf)(\?|$)|/wp-content/|/_nuxt/", l)]
        if rs: d["booking_provider"], d["booking_url"] = "own_site", rs[0]
    fm = [float(m.group(2)) for m in FORM.finditer(t) if 12 <= float(m.group(2)) <= 300]
    ps = [v for v in prices(t) if v >= 8]
    if len(fm) >= 1:
        v = statistics.median(fm); d["price_band_site"] = band(v); d["price_basis"] = "median set-menu/formule price on the restaurant's own website: %d EUR" % round(v)
    elif len(ps) >= 8:
        v = statistics.median(ps) * 1.7; d["price_band_site"] = band(v); d["price_basis"] = "median of %d euro prices on the restaurant's own website x1.7 (starter+main estimate): ~%d EUR" % (len(ps), round(v))
    s = {}
    if re.search(r"\bbrunch", tl): s["has_brunch"] = True
    if re.search(r"privatis|salle privative|salon priv|private (room|dining|events?)|privative", tl): s["private_room"] = True
    if re.search(r"\bgroupes?\b|\bgroups?\b|grandes? tablées?|banquets?|séminaires?|team ?building", tl): s["group_friendly"] = True
    if re.search(r"formule (du )?midi|menu (du )?d[ée]jeuner|menu du midi|formule d[ée]jeuner|lunch menu|business lunch|menu midi|le midi", tl): s["lunch_menu"] = True
    if re.search(r"menu d[ée]gustation|tasting menu|menu en \d+ temps|omakase|carte blanche", tl): s["tasting_menu"] = True
    if s: d["site_signals"] = s
    return pid, d
if __name__ == "__main__":
    P = json.load(open(os.path.join(ROOT, "data", "restaurants.json"), encoding="utf-8"))["restaurants"]
    todo = [(p["id"], p["osm"]["website"]) for p in P if (p.get("osm") or {}).get("website")]
    disc_f = os.path.join(C, "discovered.json"); DISC = json.load(open(disc_f)) if os.path.exists(disc_f) else {}
    have = {t[0] for t in todo}; todo += [(k, v) for k, v in DISC.items() if k not in have]  # official sites found by web search (restaurant's own domain only)
    with ThreadPoolExecutor(max_workers=12) as ex: res = dict(ex.map(lambda a: analyse(*a), todo))
    json.dump(res, open(os.path.join(C, "extracted.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("sites", len(todo), "fetched", sum(1 for v in res.values() if v["fetched"]), "booking", Counter(v.get("booking_provider") for v in res.values() if v.get("booking_provider")),
          "price", Counter(v.get("price_band_site") for v in res.values() if v.get("price_band_site")), "signals", Counter(k for v in res.values() for k in v.get("site_signals", {})))
