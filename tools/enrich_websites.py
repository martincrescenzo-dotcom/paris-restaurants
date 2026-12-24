#!/usr/bin/env python3
"""Fetch each place's OWN website (URL from OpenStreetMap or discovered official domain) and extract conservative signals:
booking link/provider, price band from explicit euro prices, brunch / groups / private room / lunch menu / tasting menu /
wine bar / sunday open / walk-in / terrace / diet mentions, and explicit own-site cuisine/theme mentions.
Never touches Google. Cache: ../cache/websites/ (outside the repo).
Output: ../cache/websites/extracted.json keyed by place id."""
import json, os, re, sys, html, hashlib, statistics, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, "..", "cache", "websites")
os.makedirs(C, exist_ok=True)
UA = "paris-restaurants-open-data/0.8 (+https://github.com/martincrescenzo-dotcom/paris-restaurants; respectful, 3 pages max per site)"

def get(url):
    f = os.path.join(C, hashlib.sha1(url.encode()).hexdigest() + ".html")
    if os.path.exists(f):
        return open(f, encoding="utf-8", errors="ignore").read() or None
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "fr,en"}), timeout=8)
        if "html" not in (r.headers.get("Content-Type") or "html"):
            t = ""
        else:
            t = r.read(1500000).decode(r.headers.get_content_charset() or "utf-8", errors="ignore")
    except Exception:
        t = ""
    open(f, "w", encoding="utf-8").write(t)
    return t or None

PROV = [
    ("zenchef", r"zenchef\.com"),
    ("thefork", r"thefork\.[a-z.]+|lafourchette\.com"),
    ("sevenrooms", r"sevenrooms\.com"),
    ("resy", r"resy\.com"),
    ("tock", r"exploretock\.com"),
    ("formitable", r"formitable\.com"),
    ("guestonline", r"guestonline\.(?:io|fr)"),
    ("covermanager", r"covermanager\.com"),
    ("opentable", r"opentable\.[a-z.]+"),
]
HREF = re.compile(r"""(?:href|src|data-url|data-href)\s*=\s*["']([^"']+)["']""", re.I)

def unwrap_url(u):
    if "google.com/url?" in u:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
        if qs.get("q"):
            return qs["q"][0]
    return u

def text_of(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h))

PRICE = re.compile(r"(?<![\d.,])(\d{1,3})(?:[.,](\d{2}))?\s?(?:€|eur\b|euros?\b)|€\s?(\d{1,3})(?:[.,](\d{2}))?(?![\d])", re.I)
FORM = re.compile(r"(?i)(formule|menu(?! enfant| kids)|prix fixe|set menu|d[ée]jeuner)[^€\d]{0,40}?(\d{2,3})(?:[.,]\d{2})?\s?€")

def prices(t):
    out = []
    for m in PRICE.finditer(t):
        a = m.group(1) or m.group(3)
        try:
            v = float(a)
        except Exception:
            continue
        if 4 <= v <= 300:
            out.append(v)
    return out

def band(v):
    return "under_25" if v < 25 else "25_50" if v < 50 else "50_90" if v < 90 else "90_plus"

def analyse(pid, url):
    pages = []
    h = get(url)
    if not h:
        return pid, {"fetched": False}
    pages.append((url, h))
    host = urllib.parse.urlparse(url).netloc.replace("www.", "")
    links = [unwrap_url(urllib.parse.urljoin(url, x)) for x in HREF.findall(h)]
    same = [l for l in links if urllib.parse.urlparse(l).netloc.replace("www.", "") == host and not re.search(r"\.(pdf|jpe?g|png|webp|svg|css|js)$", l, re.I)]
    menu_sub = [l for l in same if re.search(r"(?i)/(menus?|carte|la-carte|nos-menus|brunch|midi|dejeuner)", urllib.parse.urlparse(l).path)]
    book_sub = [l for l in same if re.search(r"(?i)/(reserv|booking|book|privatis|group)", urllib.parse.urlparse(l).path)]
    picked = []
    if menu_sub:
        picked.append(menu_sub[0])
    if book_sub and book_sub[0] not in picked:
        picked.append(book_sub[0])
    for su in picked[:2]:
        h2 = get(su)
        if h2:
            pages.append((su, h2))
            links += [unwrap_url(urllib.parse.urljoin(su, x)) for x in HREF.findall(h2)]

    raw = " ".join(x[1] for x in pages)
    t = " ".join(text_of(x[1]) for x in pages)
    tl = t.lower()
    d = {"fetched": True, "pages": [x[0] for x in pages]}

    # Booking link/provider (ignore zenchef newsletter optin forms)
    for prov, pat in PROV:
        hits = [l for l in links if re.search(pat, l, re.I) and "nl.zenchef.com/optin" not in l.lower()]
        if hits:
            d["booking_provider"] = prov
            d["booking_url"] = hits[0]
            break
    if not d.get("booking_provider"):
        for l in links:
            if urllib.parse.urlparse(l).netloc.replace("www.", "") == host and re.search(r"(?i)/(reserv|booking|book)", urllib.parse.urlparse(l).path):
                d["booking_provider"] = "own_site"
                d["booking_url"] = l
                break

    # Price band from explicit euro prices on own site
    fm = [float(m.group(2)) for m in FORM.finditer(t) if 10 <= float(m.group(2)) <= 300]
    ps = prices(t)
    if fm:
        m = statistics.median(fm)
        d["price_band_site"] = band(m)
        d["price_basis"] = f"median set-menu/formule price on the restaurant's own website: {round(m)} EUR"
    elif len(ps) >= 5:
        m = statistics.median(ps)
        est = m * 1.7
        d["price_band_site"] = band(est)
        d["price_basis"] = f"median of {len(ps)} euro prices on the restaurant's own website x1.7 (starter+main estimate): ~{round(est)} EUR"

    # Conservative own-website signals
    s = {}
    if re.search(r"\bbrunch\b", tl):
        s["has_brunch"] = True
    if re.search(r"privatis|salle privative|salon priv|private (room|dining|events?)|privative", tl):
        s["private_room"] = True
    if re.search(r"\bgroupes?\b|\bgroups?\b|grandes? tabl[ée]es?|banquets?|s[ée]minaires?|team ?building", tl):
        s["group_friendly"] = True
    if re.search(r"formule (du )?midi|menu (du )?d[ée]jeuner|menu du midi|formule d[ée]jeuner|lunch menu|business lunch|menu midi|plat du jour|d[ée]jeuner d['’]affaires|repas d['’]affaires|le midi", tl):
        s["lunch_menu"] = True
    if re.search(r"menu d[ée]gustation|tasting menu|menu en \d+ temps|omakase|carte blanche", tl):
        s["tasting_menu"] = True
    if re.search(r"bar [àa] vins?|cave [àa] manger|cave [àa] vins?|\bcaviste\b|\bwine bar\b", tl):
        s["wine_bar"] = True
    if re.search(r"sans r[ée]servation|no reservation|walk[- ]in", tl):
        s["walk_in"] = True
    if re.search(r"\bterrasse\b|\bterrace\b", tl):
        s["terrace"] = True
    if re.search(r"v[ée]g[ée]tarien|vegetarian", tl):
        s["vegetarian_options"] = True
    if re.search(r"\bv[ée]gan|\b100% v[ée]g[ée]tal", tl):
        s["vegan_options"] = True
    if re.search(r"\b(dimanche|sunday)\b", tl) and not re.search(r"(ferm[ée]|closed)[^.]{0,30}(dimanche|sunday)|(dimanche|sunday)[^.]{0,20}(ferm[ée]|closed)", tl):
        if re.search(r"(ouvert|open|7j/7|7/7|du lundi au dimanche|du mardi au dimanche|tous les jours|every day|dimanche[^.]{0,25}\d{1,2}h)", tl):
            s["sunday_open"] = True
    if s:
        d["site_signals"] = s

    # Conservative own-website cuisine & theme mentions
    sc = []
    if re.search(r"bar [àa] hu[îi]tres|fruits de mer|poissonnerie|\bhomard\b|\blangouste\b|plateaux? de fruits de mer|seafood restaurant", tl):
        sc.append("seafood")
    if re.search(r"\btrattoria\b|\bosteria\b|\bpizzeria\b|cuisine italienne|restaurant italien|italian restaurant", tl):
        sc.append("italian")
    if re.search(r"cuisine japonaise|restaurant japonais|japanese restaurant|\bizakaya\b|\bomakase\b|\bramen\b", tl):
        sc.append("japanese")
    if re.search(r"cuisine cor[ée]enne|restaurant cor[ée]en|korean restaurant|barbecue cor[ée]en|\bbibimbap\b", tl):
        sc.append("korean")
    if re.search(r"cuisine indienne|restaurant indien|indian restaurant|\btandoori\b", tl):
        sc.append("indian")
    if re.search(r"cuisine libanaise|restaurant libanais|lebanese restaurant|mezz[ée] libanais", tl):
        sc.append("lebanese")
    if re.search(r"\bcr[êe]perie\b|galettes? bretonnes?|galettes? de sarrasin", tl):
        sc.append("creperie")
    if re.search(r"cuisine grecque|restaurant grec|traiteur grec|greek restaurant", tl):
        sc.append("greek")
    if sc:
        d["site_cuisines"] = sorted(set(sc))

    st = []
    if s.get("wine_bar"):
        st.append("wine")
    if s.get("has_brunch"):
        st.append("brunch")
    if st:
        d["site_themes"] = sorted(set(st))

    return pid, d

if __name__ == "__main__":
    P = json.load(open(os.path.join(ROOT, "data", "restaurants.json"), encoding="utf-8"))["restaurants"]
    disc_f = os.path.join(C, "discovered.json")
    DISC = json.load(open(disc_f, encoding="utf-8")) if os.path.exists(disc_f) else {}
    todo = []
    seen = set()
    # Prefer discovered.json when present (includes overrides for dead OSM URLs like p621)
    for k, v in DISC.items():
        todo.append((k, v))
        seen.add(k)
    for p in P:
        if p["id"] not in seen and (p.get("osm") or {}).get("website"):
            todo.append((p["id"], p["osm"]["website"]))
            seen.add(p["id"])
    with ThreadPoolExecutor(max_workers=12) as ex:
        res = dict(ex.map(lambda a: analyse(*a), todo))
    json.dump(res, open(os.path.join(C, "extracted.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("sites", len(todo), "fetched", sum(1 for v in res.values() if v["fetched"]),
          "booking", Counter(v.get("booking_provider") for v in res.values() if v.get("booking_provider")),
          "price", Counter(v.get("price_band_site") for v in res.values() if v.get("price_band_site")),
          "signals", Counter(k for v in res.values() for k in v.get("site_signals", {})),
          "site_cuisines", Counter(k for v in res.values() for k in v.get("site_cuisines", [])),
          "site_themes", Counter(k for v in res.values() for k in v.get("site_themes", [])))
