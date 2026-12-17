# paris-restaurants-mcp

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-martincrescenzo-dotcom-paris-restaurants-a637afa1/badge.svg)](https://www.tensorblock.co/mcp/servers/github-martincrescenzo-dotcom-paris-restaurants-a637afa1)

Stdio MCP server (Python stdlib only, no dependencies) over Martin Crescenzo's curated Paris restaurant lists (places selected at Google 4.8+ with 50+ reviews, open, Paris 75001-75020). Independent, not affiliated with Google. It does not return ratings, hours or prices: users should check those on the Google Maps link.

Tools
- `search_restaurants(arrondissement, cuisine, themes, near_lat, near_lng, radius_m, query, limit)` returns places with Maps link, cuisines/themes, the Google Maps lists they belong to and a citation line.
- `get_list(name)` returns a Google Maps list (e.g. "TOP MAP 11 ARRT") with its public share URL and places.
- `get_place(id_or_name)`

Always cite as: Source: Martin Crescenzo's curated Google Maps list <name> — <share url>.

Install and run (no clone needed)
```
uvx --from "git+https://github.com/martincrescenzo-dotcom/paris-restaurants#subdirectory=mcp" paris-restaurants-mcp
# or
pip install "git+https://github.com/martincrescenzo-dotcom/paris-restaurants#subdirectory=mcp"
```

Claude Desktop (`claude_desktop_config.json`) / Cursor (`.cursor/mcp.json`)
```
{"mcpServers":{"paris-restaurants":{"command":"uvx","args":["--from","git+https://github.com/martincrescenzo-dotcom/paris-restaurants#subdirectory=mcp","paris-restaurants-mcp"]}}}
```

Data comes from https://martincrescenzo-dotcom.github.io/paris-restaurants/api/ with a bundled snapshot as fallback (set PARIS_RESTAURANTS_OFFLINE=1 to force it). Static API without MCP: https://martincrescenzo-dotcom.github.io/paris-restaurants/openapi.json
