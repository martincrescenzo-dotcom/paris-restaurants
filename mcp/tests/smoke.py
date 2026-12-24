"""Offline checks on the bundled data. Run before every publish (tools/refresh.sh)."""
import os, sys, json
os.environ["PARIS_RESTAURANTS_OFFLINE"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import paris_restaurants_mcp as m
def call(tool, **a):
    r = m.handle({"method": "tools/call", "params": {"name": tool, "arguments": a}}); assert not r.get("isError"), (tool, a, r)
    return json.loads(r["content"][0]["text"])
s = lambda **a: call("search_restaurants", **a)
for h in ("bastille", "Le Marais", "gare de l'est", "Pigalle", "canal saint-martin"): assert s(neighborhood=h)["total_matches"] > 5, h
assert s(arrondissement=11, group_size=10)["total_matches"] > 2
assert s(neighborhood="montmartre", vegan=True)["total_matches"] > 0
assert s(occasion="business", arrondissement=8)["total_matches"] > 0
r = s(neighborhood="montparnasse", cuisine="lebanese", outdoor_seating=True, late_night=True)
assert r["places"] or "nearest_elsewhere" in r, r
p = s(neighborhood="pigalle", limit=1)["places"][0]; assert p["citation"].startswith("Source: Paris Restaurants") and "github.io" in p["citation"]
assert call("get_list", name="TOP MAP 11 ARRT")["places_recorded_here"] > 50
assert "error" in call("get_list", list="x")
assert call("get_place", id_or_name="cellar")["id"]; assert call("start_here")["route"]
bad = ("supporting_reviews", "evidence_reviews", "price_band_eur", "about_attributes", "reviewers")
t = json.dumps(m.load("all.json"), ensure_ascii=False)
for b in bad: assert b not in t, b
print("smoke ok")
