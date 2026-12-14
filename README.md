# M6 Crop & Weather Dashboard (private)

Static site in `site/`, served by Cloudflare Workers static assets (Git-connected; `wrangler.jsonc` points at `site/`), URL https://crop-dashboard.chris-da4.workers.dev and locked with Cloudflare Access (email allowlist, one-time PIN).

Tabs: Crop Moisture Watch, Soil Moisture, Daily Weather, Crop Area Maps, Crop Calendars, Climates. Filters by crop, country, date. Filter state is in the URL hash, so links can be shared.

## Updating
`bash scripts/publish.sh` (run in a Crop Maps project thread) rebuilds `site/` from `/mnt/project-files` (logo-stamped maps, soil moisture daily maps, crop watch reports), keeps the last 30 days of daily items (PDFs 7 days), and pushes. Cloudflare redeploys within about a minute.

- `scripts/build_dashboard.py` – converts PNGs to WebP (max 2000 px, plus 520 px thumbnails), writes `site/data/manifest.json` and report HTML. Only changed images are re-encoded (`site/data/cache.json`).
- Daily Weather maps: put each day's PNGs in `/mnt/project-files/dashboard-weather/YYYY-MM-DD/` (name containing precip/pct, tmax or tmin).

## Daily Weather maps (from Chris's PC)
`python scripts/publish_weather.py` runs on Chris's PC (reads `X:\Weather_data\maps`, which cloud sessions can't reach), writes `site/img/weather/` + `site/data/weather.json` (newest 7 dates), and pushes. The cloud build never touches `img/weather`.

## Repo size
Daily images add history. If the repo grows past ~1 GB, squash history to one commit (orphan branch, force-push main); Cloudflare only needs the latest tree.
