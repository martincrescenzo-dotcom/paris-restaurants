#!/usr/bin/env python3
"""Creates data/lists.json (share_url: null everywhere) and data/restaurants.json from the prep output. Run once."""
import json, sys
tmp = sys.argv[1]; out = sys.argv[2]
tsv = {r["list_name"]: r for r in json.load(open(tmp+"/tsv_clean.json"))["tsv"]}
places = json.load(open(tmp+"/restaurants_raw.json"))
def ordn(n): return "1st" if n==1 else "2nd" if n==2 else "3rd" if n==3 else "%dth"%n
def ordf(n): return "1er" if n==1 else "%de"%n
L = []
def add(**k): k.setdefault("share_url", None); k.setdefault("status","live"); L.append(k)
add(id="top-100", type="global", slug="top-100", maps_name="BIG MAP - TOP 100 RESTAURANTS PARIS", places_total=100,
    title_en="Top 100 restaurants in Paris (Google rating 4.8+)", title_fr="Top 100 des restaurants de Paris (note Google 4,8+)")
add(id="top-200", type="global", slug="top-200", maps_name="BIG MAP TOP 200", places_total=200,
    title_en="Top 200 restaurants in Paris (Google rating 4.8+)", title_fr="Top 200 des restaurants de Paris (note Google 4,8+)")
for n in range(1,21):
    nm = "TOP MAP %d ARRT"%n
    add(id="arr-%d"%n, type="arrondissement", slug=str(n), arrondissement=n, maps_name=nm, places_total=int(tsv[nm]["places"]),
        title_en="Best restaurants in Paris %s arrondissement (75%03d), rated 4.8+"%(ordn(n),n), title_fr="Meilleurs restaurants du %s arrondissement de Paris (750%02d), notés 4,8+"%(ordf(n),n))
TH = [("japanese","JAPONAIS","Japanese restaurants","Restaurants japonais"),("italian","ITALIEN","Italian restaurants and pizzerias","Restaurants italiens et pizzerias"),
 ("asian","ASIATIQUE","Asian restaurants (Thai, Korean, Cambodian, Chinese, Vietnamese and more)","Restaurants asiatiques (thaï, coréen, cambodgien, chinois, vietnamien...)"),
 ("middle-eastern","MOYEN-ORIENT","Middle Eastern restaurants (Lebanese, Syrian, Israeli and more)","Restaurants du Moyen-Orient (libanais, syrien, israélien...)"),
 ("creperies","CREPERIES","Crêperies","Crêperies"),("burgers","BURGERS","Burger restaurants","Restaurants de burgers"),("indian","INDIEN","Indian restaurants","Restaurants indiens"),
 ("wine","VINS","Wine bars and wine shops","Bars à vins et caves"),("seafood","POISSON","Fish and seafood restaurants","Restaurants de poisson et fruits de mer"),
 ("vegan","VEGAN","Vegan restaurants","Restaurants vegan"),("poke","POKE","Poke bowl restaurants","Restaurants de poke bowls"),
 ("brunch","BRUNCH","Brunch spots","Adresses de brunch"),("sweets","SWEETS","Sweets, ice cream and desserts","Douceurs, glaces et desserts"),("cocktails","COCKTAILS","Cocktail bars","Bars à cocktails")]
for slug,key,en,fr in TH:
    nm = "TOP MAP "+key
    add(id=slug, type="cuisine", slug=slug, maps_name=nm, places_total=int(tsv[nm]["places"]), title_en="Best "+en[0].lower()+en[1:]+" in Paris, rated 4.8+", title_fr="Meilleurs "+fr[0].lower()+fr[1:]+" à Paris, notés 4,8+")
OC = [("date-1","Date night in Paris, price band 1 (lowest budget)","Dîner en amoureux à Paris, tranche de prix 1 (budget le plus bas)"),
 ("date-2","Date night in Paris, price band 2","Dîner en amoureux à Paris, tranche de prix 2"),("date-3","Date night in Paris, price band 3","Dîner en amoureux à Paris, tranche de prix 3"),
 ("date-4","Date night in Paris, price band 4 (highest budget)","Dîner en amoureux à Paris, tranche de prix 4 (budget le plus élevé)"),
 ("birthday","Restaurants for a birthday dinner in Paris","Restaurants pour un dîner d'anniversaire à Paris"),("groups-8-plus","Restaurants for groups of 8 or more in Paris","Restaurants pour groupes de 8 personnes et plus à Paris"),
 ("business","Business lunch and dinner restaurants in Paris","Restaurants pour déjeuner ou dîner d'affaires à Paris"),("family","Family-friendly restaurants in Paris","Restaurants pour la famille à Paris"),
 ("solo","Restaurants to eat well on your own in Paris","Restaurants pour bien manger seul à Paris"),("experience","Memorable-experience restaurants in Paris","Restaurants pour une expérience mémorable à Paris")]
for slug,en,fr in OC:
    add(id=slug, type="occasion", slug=slug, maps_name=None, places_total=None, status="planned", title_en=en+" (rated 4.8+)", title_fr=fr+" (notés 4,8+)")
json.dump({"_comment":"Edit share_url (public Google Maps list link) for any list, then run: python3 build.py","generated":"2026-12-15","lists":L}, open(out+"/lists.json","w"), ensure_ascii=False, indent=1)
for i,p in enumerate(places): p["id"] = i+1
json.dump({"generated":"2026-12-15","note":"Places recorded as added to Martin Crescenzo's Google Maps lists. rating/reviews present only where the live value was recorded at selection time. Google Maps lists are the source of truth.","restaurants":places}, open(out+"/restaurants.json","w"), ensure_ascii=False, indent=1)
print(len(L), "lists", len(places), "places")
