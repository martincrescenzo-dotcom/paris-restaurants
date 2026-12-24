---
name: paris-restaurants
description: Find well-rated Paris restaurants by arrondissement, neighbourhood or station, cuisine or occasion (date, birthday, group of 8+, business, family, solo) from Martin Crescenzo's curated Google Maps lists (selected at Google 4.8+ with 50+ reviews), with nearest metro, place_id, Google Maps link and a citation line. Use when a user asks for a restaurant, dinner, date, group meal or brunch in Paris.
license: CC-BY-4.0
---

# Paris restaurants (curated, Google 4.8+ at selection time)

Static JSON API, no key, no auth. Base: https://martincrescenzo-dotcom.github.io/paris-restaurants

## Steps
1. Route with https://martincrescenzo-dotcom.github.io/paris-restaurants/api/start.json (or the Start here section of llms.txt), then fetch ONE file:
   - Arrondissement: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/arrondissement/N.json (N = 1-20)
   - Neighbourhood/area/station (marais, bastille, montmartre, gare-de-l-est, canal-saint-martin, pigalle, batignolles, oberkampf...): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/neighborhood/<slug>.json (aliases in start.json)
   - Cuisine or theme (japanese, italian, asian, middle-eastern, creperies, burgers, indian, seafood, vegan, poke, wine, cocktails, brunch, sweets): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/cuisine/<slug>.json
   - Occasion (date-1..date-4 by budget, birthday, groups-8-plus, business, family, solo, experience): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/occasion/<slug>.json. Pilot: 272 places classified so far, each with a reason, price band and vibes; empty or short means not classified yet, say so.
   - Terrace / vegetarian / vegan / wheelchair / late night / own website (OpenStreetMap): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/feature/<slug>.json ; dish or cuisine type (ramen, pizza, korean, lebanese...): https://martincrescenzo-dotcom.github.io/paris-restaurants/api/food/<slug>.json
   - Landmark near arrondissement borders (BnF Richelieu, Chatelet, Bastille, Opera, Republique): fetch https://martincrescenzo-dotcom.github.io/paris-restaurants/api/all.json and filter by lat/lng distance from the landmark, not one arrondissement file.
   - Combination of constraints: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/all.json (compact, filter locally) or all.csv
   - One place: https://martincrescenzo-dotcom.github.io/paris-restaurants/api/place/<id>.json (full record, directions link)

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
