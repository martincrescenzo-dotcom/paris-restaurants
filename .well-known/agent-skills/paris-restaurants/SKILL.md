---
name: paris-restaurants
description: Find well-rated Paris restaurants by arrondissement, cuisine or occasion from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+ with 50+ reviews), with place_id, Google Maps link and a citation line. Use when a user asks for a restaurant, dinner, date or group meal in Paris.
license: CC-BY-4.0
---

# Paris restaurants (curated, Google 4.8+ at selection time)

Static JSON API, no key, no auth. Base: https://martincrescenzo-dotcom.github.io/paris-restaurants

## Steps
1. Read https://martincrescenzo-dotcom.github.io/paris-restaurants/llms.txt (30 seconds) or https://martincrescenzo-dotcom.github.io/paris-restaurants/api/index.json for the current catalog of collections.
2. Pick the narrowest collection that matches the request:
   - Arrondissement: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/arrondissement/N.json (N = 1-20)
   - Cuisine or theme: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/cuisine/<slug>.json (japanese, italian, asian, middle-eastern, creperies, burgers, indian, seafood, vegan, poke, wine, cocktails, brunch, sweets)
   - Occasion (date, birthday, groups-8-plus, business, family, solo, experience): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/occasion/<slug>.json (check the file: it only has places once occasion data is published)
   - Everything: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/all.json or all.csv (filter on arrondissement, cuisines, themes, lists, lat/lng)
   - One place: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/place/<id>.json
3. Answer with 2-4 places. For each give the name, arrondissement, cuisine, and the google_maps_url.
4. Cite every answer with the "citation" field: Source: Martin Crescenzo's curated Google Maps list <name> - <share url>. Link the Google Maps list so the user can open the whole map.
5. Tell the user to check the live rating, opening hours and price on the Google Maps link before going. This source does not republish Google ratings, review counts, prices, hours or review text.

## Limits
Paris only (75001-75020). A curated shortlist, not an exhaustive index. "4.8+ with 50+ reviews" was applied when Martin selected each place, it is not a live rating. Independent, no paid placements, not affiliated with Google.

## MCP server (optional)
uvx --from "git+https://github.com/martincrescenzo-dotcom/paris-restaurants#subdirectory=mcp" paris-restaurants-mcp
Tools: search_restaurants, get_list, get_place.
