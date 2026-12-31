"""Convert a SkillCorner Open Data v1 match (2020 release) into the replay viewer format.

Output: <out>/meta.json (teams, players, events, per-player stats) and
<out>/track.bin.gz (every frame, compact binary, see FORMAT below).

Speeds are computed only inside continuous observations of one object:
same track_id, consecutive frames, no step longer than MAX_STEP. Nothing is
interpolated across frames where the object was off camera.
"""
import gzip, json, math, struct, sys
from collections import defaultdict

src, out = sys.argv[1], sys.argv[2]
m = json.load(open(f"{src}/match_data.json", encoding="utf8"))
raw = json.load(open(f"{src}/structured_data.json", encoding="utf8"))

FPS = 10
MAX_STEP = 1.2      # m per frame (43 km/h): longer jumps are identity swaps, split there
BALL_MAX_STEP = 5.0  # m per frame (180 km/h)
BALL_LOW = 1.5      # m: ball height below which its speed is measured
SPRINT, HSR = 25.2, 19.8  # km/h, common thresholds for sprint and high-speed running

DISPLAY = {12397: "Vinícius Jr.", 6472: "Modrić", 6383: "Lucas Vázquez", 11251: "Mariano",
           3862: "Piqué", 4560: "Rakitić", 6689: "Ter Stegen", 24800: "Ansu Fati",
           9775: "Sergio Ramos", 5336: "Jordi Alba", 21: "de Jong", 12524: "De Jong"}

home_id, away_id = m["home_team"]["id"], m["away_team"]["id"]
players = [p for p in m["players"] if p["start_time"] is not None]
players.sort(key=lambda p: (p["team_id"] != home_id, p["start_time"] != "00:00:00", p["number"]))
pidx = {p["trackable_object"]: i for i, p in enumerate(players)}
ball_obj = m["ball"]["trackable_object"]
ref_objs = {r["trackable_object"] for r in m["referees"]}
ANON = {"home team": 250, "home goalkeeper": 250, "away team": 251, "away goalkeeper": 251, "referee": 252}

def clock_ds(t):
    a, b = t.split(":")
    return round((int(a) * 60 + float(b)) * 10)

frames = [f for f in raw if f.get("period")]
NF = len(frames)

# ---- collect observations
pobs = defaultdict(list)   # player idx -> [(fi, track, x, y)]
bobs = []                  # [(fi, track, x, y, z)]
for fi, f in enumerate(frames):
    for o in f["data"]:
        to = o.get("trackable_object")
        if to == ball_obj:
            bobs.append((fi, o.get("track_id"), o["x"], o["y"], o.get("z") or 0.0))
        elif to in pidx:
            pobs[pidx[to]].append((fi, o.get("track_id"), o["x"], o["y"]))

def segments(obs, max_step):
    seg = []
    for o in obs:
        if seg:
            p = seg[-1]
            if o[0] != p[0] + 1 or o[1] != p[1] or math.hypot(o[2] - p[2], o[3] - p[3]) > max_step:
                yield seg; seg = []
        seg.append(o)
    if seg: yield seg

def smooth(seg, w):
    h = w // 2; xs = []
    for i in range(len(seg)):
        a, b = max(0, i - h), min(len(seg), i + h + 1)
        xs.append((sum(s[2] for s in seg[a:b]) / (b - a), sum(s[3] for s in seg[a:b]) / (b - a)))
    return xs

def speeds(xs):
    n = len(xs); v = []
    for i in range(n):
        a, b = max(0, i - 1), min(n - 1, i + 1)
        v.append(math.hypot(xs[b][0] - xs[a][0], xs[b][1] - xs[a][1]) / ((b - a) / FPS) * 3.6)
    return v

# ---- players
pspeed = {}   # (pi, fi) -> km/h
stats = []
for pi, p in enumerate(players):
    dist = hsr = tobs = 0.0; top = 0.0; top_fi = None; sprints = 0
    sum_x = defaultdict(float); cnt = defaultdict(int)
    for seg in segments(pobs[pi], MAX_STEP):
        if len(seg) < 3: continue
        xs = smooth(seg, 5); v = speeds(xs)
        tobs += len(seg) / FPS
        # distance = sum of per-frame speed x frame time: the viewer computes the same sum live
        for s in v:
            q = round(s * 4) / 4 / 3.6 / FPS; dist += q
            if s > HSR: hsr += q
        for i, s in enumerate(v): pspeed[(pi, seg[i][0])] = s
        if len(v) >= FPS:
            for i in range(len(v) - FPS + 1):
                r = sum(v[i:i + FPS]) / FPS
                if r > top: top, top_fi = r, seg[i + FPS // 2][0]
        run = 0
        for s in v + [0]:
            if s > SPRINT: run += 1
            else:
                if run >= FPS: sprints += 1
                run = 0
        for o in seg:
            per = frames[o[0]]["period"]; sum_x[per] += o[2]; cnt[per] += 1
    def mins(t): h, mm, ss = map(int, t.split(":")); return h * 60 + mm + ss / 60
    on = mins(p["start_time"]); off = mins(p["end_time"]) if p["end_time"] else None
    stats.append({"dist": round(dist), "hsr": round(hsr), "obs": round(tobs), "top": round(top, 1),
                  "top_f": top_fi, "spr": sprints, "on": round(on, 1), "off": round(off, 1) if off else None,
                  "mx": {k: round(sum_x[k] / cnt[k], 1) for k in cnt}})

# ---- ball
bspeed = {}
for seg in segments(bobs, BALL_MAX_STEP):
    if len(seg) < 3: continue
    v = speeds(smooth(seg, 3))
    for i, s in enumerate(v):
        # Single-camera tracking projects a lofted ball badly: only trust it below BALL_LOW m.
        if seg[i][4] < BALL_LOW and s <= 140: bspeed[seg[i][0]] = s
# A peak must hold for 3 consecutive low-ball frames: its value is the smallest of the three.
held = {fi: min(bspeed[fi - 1], bspeed[fi], bspeed[fi + 1]) for fi in bspeed if fi - 1 in bspeed and fi + 1 in bspeed}
peaks = []
for fi, s in sorted(held.items(), key=lambda kv: -kv[1]):
    if all(abs(fi - q) > 5 * FPS for q, _ in peaks): peaks.append((fi, s))
    if len(peaks) == 8: break

# ---- binary
# FORMAT (little-endian): b"TRK1", u32 nframes, then per frame:
#   u8 period, u16 clock (deciseconds), u8 poss (0 none, 1 home, 2 away), u8 owner (player idx, 255 none),
#   i16 ball_x, i16 ball_y (dm, y up as provided; -32768 = ball not seen), u8 ball_z (dm), u8 ball_kmh (255 unknown),
#   u8 n, n x (u8 id, i16 x dm, i16 y dm, u8 kmh*4 (255 unknown))
#   id: player index, 250 unidentified home, 251 unidentified away, 252 referee
buf = bytearray(b"TRK1" + struct.pack("<I", NF))
owners = {}
for fi, f in enumerate(frames):
    pg = (f.get("possession") or {}).get("group")
    poss = 1 if pg == "home team" else 2 if pg == "away team" else 0
    ow = pidx.get((f.get("possession") or {}).get("trackable_object"), 255)
    ball = None; ents = []
    for o in f["data"]:
        to = o.get("trackable_object")
        if to == ball_obj: ball = o; continue
        if to in pidx: i = pidx[to]
        elif to in ref_objs: i = 252
        elif to is None and o.get("group_name") in ANON: i = ANON[o["group_name"]]
        else: continue
        s = pspeed.get((i, fi)) if i < 250 else None
        ents.append((i, round(o["x"] * 10), round(o["y"] * 10), 255 if s is None else min(254, round(s * 4))))
    if ball:
        bx, by, bz = round(ball["x"] * 10), round(ball["y"] * 10), max(0, min(255, round((ball.get("z") or 0) * 10)))
        bv = bspeed.get(fi); bv = 255 if bv is None else min(254, round(bv))
    else: bx = by = -32768; bz = 0; bv = 255
    buf += struct.pack("<BHBBhhBBB", f["period"], clock_ds(f["time"]), poss, ow, bx, by, bz, bv, len(ents))
    for e in ents: buf += struct.pack("<BhhB", *e)
open(f"{out}/track.bin.gz", "wb").write(gzip.compress(bytes(buf), 9, mtime=0))

def at(per, ds):  # first frame at or after a clock time in a period
    return next(i for i, f in enumerate(frames) if f["period"] == per and clock_ds(f["time"]) >= ds)

ROLE = {"GK": "POR", "RWB": "LD", "LWB": "LI", "RCB": "DFC", "LCB": "DFC", "CM": "MC", "RM": "MD", "LM": "MI",
        "RW": "ED", "LW": "EI", "CF": "DC"}
def kit(k): return {"col": k["jersey_color"], "num": k["number_color"]}
meta = {
    "id": "clasico-2020", "fps": FPS, "frames": NF, "pitch": [m["pitch_length"], m["pitch_width"]],
    "comp": "LaLiga 2019/20 · fecha 26", "date": "2020-03-01", "stadium": f'{m["stadium"]["name"]}, {m["stadium"]["city"]}',
    "referee": "Antonio Mateu Lahoz",
    "home": {"name": m["home_team"]["name"], "short": m["home_team"]["short_name"], **kit(m["home_team_kit"])},
    "away": {"name": m["away_team"]["name"], "short": m["away_team"]["short_name"], **kit(m["away_team_kit"])},
    "score": [m["home_team_score"], m["away_team_score"]],
    "periods": {str(p): [next(i for i, f in enumerate(frames) if f["period"] == p),
                          max(i for i, f in enumerate(frames) if f["period"] == p)] for p in (1, 2)},
    "players": [{"t": "h" if p["team_id"] == home_id else "a", "n": p["number"],
                 "name": DISPLAY.get(p["trackable_object"], p["last_name"]),
                 "full": f'{p["first_name"]} {p["last_name"]}'.strip(),
                 "pos": ROLE.get(p["player_role"]["acronym"], p["player_role"]["acronym"]),
                 "yc": p["yellow_card"], "goal": p["goal"], **stats[i]} for i, p in enumerate(players)],
    "events": [
        {"f": at(2, clock_ds("70:33.30")), "k": "goal", "t": "h", "label": "Gol de Vinícius Jr. · 1-0", "min": "71'"},
        {"f": at(2, clock_ds("91:37.30")), "k": "goal", "t": "h", "label": "Gol de Mariano · 2-0", "min": "90+2'"},
    ],
    "ball_peaks": [{"f": fi, "v": round(s)} for fi, s in peaks],
}
for p in players:
    if p["start_time"] != "00:00:00":
        h, mm, ss = map(int, p["start_time"].split(":")); ds = (h * 3600 + mm * 60 + ss) * 10
        meta["events"].append({"f": at(2, ds), "k": "sub", "t": "h" if p["team_id"] == home_id else "a",
                               "label": f'Entra {DISPLAY.get(p["trackable_object"], p["last_name"])}', "min": f"{h*60+mm+1}'"})
meta["events"].sort(key=lambda e: e["f"])
json.dump(meta, open(f"{out}/meta.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
print("frames", NF, "bin", len(buf), "gz", len(gzip.compress(bytes(buf), 9)))
for i, p in enumerate(meta["players"]):
    print(f'{p["t"]} {p["n"]:>2} {p["name"]:<14} {p["pos"]:<4} dist {p["dist"]:>5} obs {p["obs"]:>5}s  m/min {p["dist"]/(p["obs"]/60) if p["obs"] else 0:6.1f}  top {p["top"]:5.1f} spr {p["spr"]:>2} mx {p["mx"]}')
print("ball peaks", [(frames[q["f"]]["time"], q["v"]) for q in meta["ball_peaks"]])
print("ball frames with speed", len(bspeed), "player frames with speed", len(pspeed))
