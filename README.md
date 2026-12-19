# Atlas del fútbol chileno 2026

Interactive map of the 32 clubs in Chile's Liga de Primera and Liga de Ascenso (2026 season), placed at their home stadiums. Hovering a club opens a card with its institutional colours, standings and last five results.

Static site: `public/` holds `index.html` plus three JSON files (`teams.json`, `regions.json`, `rm.json`). No build step.

## Deploy (Cloudflare Workers, static assets)

```bash
npx wrangler login
npx wrangler deploy
```

Or connect this repo in Cloudflare → Workers & Pages → Import a repository (deploy command `npx wrangler deploy`, no build command).

## Local preview

```bash
python3 -m http.server -d public 8000
```

## Data sources (as of 14 Dec 2026)

- Liga de Primera standings and matches: ESPN, cross-checked against es.wikipedia "Liga de Primera 2026" (all 16 rows match).
- Liga de Ascenso: es.wikipedia "Liga de Ascenso de Chile 2026" and its play-offs annex; the table recomputed from the 240 matches matches the published one.
- Stadium coordinates: Wikipedia (es/en); five stadiums without published coordinates use their commune's centre and are flagged in the card.
- Boundaries: [caracena/chile-geojson](https://github.com/caracena/chile-geojson), simplified.
