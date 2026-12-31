# Atlas del fútbol chileno 2026

Interactive map of the 32 clubs in Chile's Liga de Primera and Liga de Ascenso (2026 season), placed at their home stadiums. Hovering a club opens a card with its institutional colours, standings and last five results.

Static site: `public/` holds `index.html` plus three JSON files (`teams.json`, `regions.json`, `rm.json`). No build step.

## Replay demo

`public/replay.html` replays a full match from tracking data: Real Madrid 2-0 FC Barcelona (LaLiga, 1 March 2020), match 3442 of the [2020 SkillCorner Open Data release](https://github.com/SkillCorner/opendata/tree/1b99d40) (MIT). It shows every frame at 10 fps, with player speed, running distance, sprints, a heat map, ball speed and physical stats tables. Viewer inspired by [pitch-replay](https://github.com/Sujar-Henry/pitch-replay) (MIT). It is a demo: there is no open tracking data for Chilean football.

- `public/replays/clasico-2020/meta.json`: teams, players, events and per-player stats.
- `public/replays/clasico-2020/track.bin.gz`: every frame in a compact binary format (3 MB). The format is documented in `scripts/mkmatch.py`.
- `scripts/mkmatch.py`: converts a SkillCorner v1 match (`match_data.json` + `structured_data.json`) into those two files:

  ```bash
  python3 scripts/mkmatch.py <dir with the two SkillCorner files> public/replays/<id>
  ```

Speeds are computed only inside continuous observations of one object (same `track_id`, consecutive frames). Nothing is filled in off camera, so distances count only the time a player was on screen. Ball speed is measured only below 1.5 m, because single-camera height estimates are unreliable for lofted balls.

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
