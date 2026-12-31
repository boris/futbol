# Atlas del fútbol chileno 2026

Interactive map of the 32 clubs in Chile's Liga de Primera and Liga de Ascenso (2026 season), placed at their home stadiums. Hovering a club opens a card with its institutional colours, standings and last five results.

Static site: `public/` holds `index.html` plus three JSON files (`teams.json`, `regions.json`, `rm.json`). No build step.

## Replay demo

`public/replay.html` is a browser replay viewer for football tracking data, inspired by [pitch-replay](https://github.com/Sujar-Henry/pitch-replay) (MIT). It plays a 39-second clip around the only goal of SkillCorner Open Data match 1925299 (Brisbane Roar 0-1 Perth Glory, A-League 2024/25), stored in `public/replay-clip.json`. It is a demo: there is no open tracking data for Chilean football.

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
