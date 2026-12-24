"""Offline checks on the bundled data + strict Google Maps ToS sanitizer check. Run before every publish (tools/refresh.sh)."""
import os, sys, json
os.environ["PARIS_RESTAURANTS_OFFLINE"] = "1"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "mcp"))
import paris_restaurants_mcp as m

def call(tool, **a):
    r = m.handle({"method": "tools/call", "params": {"name": tool, "arguments": a}})
    assert not r.get("isError"), (tool, a, r)
    return json.loads(r["content"][0]["text"])

s = lambda **a: call("search_restaurants", **a)

# Core neighborhood & constraint checks
for h in ("bastille", "Le Marais", "gare de l'est", "Pigalle", "canal saint-martin", "batignolles"):
    assert s(neighborhood=h)["total_matches"] > 5, h
assert s(arrondissement=11, group_size=10)["total_matches"] > 2
assert s(neighborhood="montmartre", vegan=True)["total_matches"] > 0
assert s(occasion="business", arrondissement=8)["total_matches"] > 0
assert s(neighborhood="marais", brunch=True)["total_matches"] >= 3
assert s(neighborhood="batignolles", cuisine="bar a vins")["total_matches"] >= 3
assert s(arrondissement=16, cuisine="seafood")["total_matches"] >= 3
assert s(neighborhood="saint-lazare", lunch_menu=True)["total_matches"] >= 3
assert s(sunday_open=True)["total_matches"] >= 50
assert s(quiet=True)["total_matches"] >= 5
assert s(tasting_menu=True)["total_matches"] >= 20

# Landmark spatial resolution check
bnf = s(neighborhood="BnF Richelieu", price_band="pas cher")
assert bnf["total_matches"] >= 3, bnf
assert "compare_url" in bnf and "/shortlist/?p=" in bnf["compare_url"], bnf

# Fallback nearest_elsewhere when no match in neighborhood
r = s(neighborhood="montparnasse", cuisine="lebanese", outdoor_seating=True, late_night=True)
assert r["places"] or "nearest_elsewhere" in r, r

# Citations & other tools
p = s(neighborhood="pigalle", limit=1)["places"][0]
assert p["citation"].startswith("Source: Paris Restaurants") and "github.io" in p["citation"]
assert call("get_list", name="TOP MAP 11 ARRT")["places_recorded_here"] > 50
assert "error" in call("get_list", list="x")
assert call("get_place", id_or_name="cellar")["id"]
assert call("start_here")["route"]

# Strict Google Maps ToS compliance check across bundled data & published API/llms files
bad = ("supporting_reviews", "evidence_reviews", "price_band_eur", "about_attributes", "reviewers", "google_rating", "user_ratings_total", "review_count")
for rel in ("mcp/paris_restaurants_mcp/data/all.json", "api/all.json", "llms.txt"):
    fp = os.path.join(ROOT, rel)
    if os.path.exists(fp):
        t = open(fp, encoding="utf-8").read()
        for b in bad:
            assert b not in t, (rel, b)

print("smoke ok (v%s)" % m.VERSION)
