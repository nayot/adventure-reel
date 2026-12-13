#!/usr/bin/env python3
"""Score windows from work/analysis/*.tsv and pick the best moments to review.

Each window is `--len` seconds (default: middle of the profile's shot length), sliding by 1 s.
Score = profile.scoring weights x project-wide z-scores of:
  motion  mean motion            scene   largest content change inside the window
  look    colour + detail, minus an exposure penalty (too dark < 0.12, too bright > 0.85)
  subject share of samples with the subject visible
Then non-overlapping picks (2 s gap) per clip, capped per clip so every part of the day shows up.
Writes work/candidates.json (ranked, with a suggested scenery yaw) and work/candidates/page_NN.jpg
(rows of three proxy frames: start, middle, end; labels '#rank clip in-out score yaw').
Usage: ar_candidates.py [--top 40] [--len 6]
"""
import argparse, glob, json, math, os, subprocess
import numpy as np

P = os.environ.get("PROJ", os.getcwd())
prof = json.load(open(f"{P}/project.json")).get("profile", {})
pace = prof.get("pace", {})
ap = argparse.ArgumentParser()
ap.add_argument("--top", type=int, default=40)
ap.add_argument("--len", type=float, default=(pace.get("shot_min_s", 4) + pace.get("shot_max_s", 8)) / 2)
a = ap.parse_args()
wt = prof.get("scoring", {"motion": 0.25, "scene": 0.25, "look": 0.25, "subject": 0.25})

clips = {}
for f in sorted(glob.glob(f"{P}/work/analysis/*.tsv")):
    rows = [l.rstrip("\n").split("\t") for l in open(f)][1:]
    clips[os.path.basename(f)[:-4]] = np.array([[float(x) for x in r] for r in rows])
if not clips:
    raise SystemExit("no work/analysis/*.tsv: run ar_analyze.py first")
allv = np.concatenate(list(clips.values()))
mu, sd = allv.mean(0), allv.std(0) + 1e-9
z = lambda col, v: (v - mu[col]) / sd[col]

wins = []
for clip, A in clips.items():
    t = A[:, 0]
    if len(t) < 2:
        continue
    dt = t[1] - t[0]; n = max(1, int(round(a.len / dt)))
    for s in range(0, max(1, len(t) - n + 1), max(1, int(round(1 / dt)))):
        W = A[s:s + n]
        bright = W[:, 5].mean()
        expo = max(0.0, 0.12 - bright) * 20 + max(0.0, bright - 0.85) * 20
        look = 0.5 * (z(3, W[:, 3].mean()) + z(4, W[:, 4].mean())) - expo
        subj = (W[:, 6] >= prof.get("subject", {}).get("min_weight", 15)).mean()
        parts = {"motion": float(z(1, W[:, 1].mean())), "scene": float(z(2, W[1:, 2].max() if len(W) > 1 else 0)),
                 "look": float(look), "subject": float((subj - 0.5) * 2)}
        score = sum(wt.get(k, 0) * v for k, v in parts.items())
        ys = W[:, 7]; yaw = math.degrees(math.atan2(np.sin(np.deg2rad(ys)).mean(), np.cos(np.deg2rad(ys)).mean()))
        wins.append({"clip": clip, "in": round(float(t[s]), 1), "out": round(float(t[s]) + a.len, 1),
                     "score": round(score, 3), "parts": {k: round(v, 2) for k, v in parts.items()},
                     "subject_visible": round(float(subj), 2), "bright": round(float(bright), 2),
                     "scenery_yaw": round(yaw / 22.5) * 22.5})

cap = max(3, math.ceil(2 * a.top / len(clips)))
picked, per = [], {}
for w in sorted(wins, key=lambda w: -w["score"]):
    if per.get(w["clip"], 0) >= cap:
        continue
    if any(p["clip"] == w["clip"] and w["in"] < p["out"] + 2 and p["in"] < w["out"] + 2 for p in picked):
        continue
    picked.append(w); per[w["clip"]] = per.get(w["clip"], 0) + 1
    if len(picked) >= a.top:
        break
for i, w in enumerate(picked, 1):
    w["rank"] = i
json.dump({"len": a.len, "weights": wt, "candidates": picked}, open(f"{P}/work/candidates.json", "w"), indent=1)

# review pages: 10 candidates per page, in time order so the story reads top to bottom
od = f"{P}/work/candidates"; os.makedirs(od, exist_ok=True)
for old in glob.glob(f"{od}/*.jpg"):
    os.remove(old)
chron = sorted(picked, key=lambda w: (w["clip"], w["in"]))
for pg in range(0, len(chron), 10):
    part = chron[pg:pg + 10]; tiles = []
    for w in part:
        for k, tt in enumerate((w["in"], (w["in"] + w["out"]) / 2, w["out"] - 0.2)):
            png = f"{od}/_{w['rank']}_{k}.png"
            lab = f"#{w['rank']} {w['clip']} {w['in']:.0f}-{w['out']:.0f}s  {w['score']:+.2f}  yaw {w['scenery_yaw']:.0f}" if k == 0 else f"{tt:.0f}s"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(tt), "-i", f"{P}/work/proxy/{w['clip']}.mp4",
                            "-frames:v", "1", "-vf", f"scale=480:240,drawtext=text='{lab}':x=6:y=6:fontsize=17:"
                            "fontcolor=white:box=1:boxcolor=black@0.65", png], check=True)
            tiles.append(png)
    out = f"{od}/page_{pg // 10 + 1:02d}.jpg"
    args = sum((["-i", p] for p in tiles), [])
    rows = len(part)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex",
                    "".join(f"[{i}:v]" for i in range(len(tiles))) + f"xstack=inputs={len(tiles)}:layout=" +
                    "|".join(f"{c * 480}_{r * 240}" for r in range(rows) for c in range(3)) + ":fill=black",
                    "-frames:v", "1", "-q:v", "3", out], check=True)
    for p in tiles:
        os.remove(p)
    print(out)
print(f"{len(picked)} candidates from {len(wins)} windows across {len(clips)} clips -> work/candidates.json")
