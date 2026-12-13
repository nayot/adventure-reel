#!/usr/bin/env python3
"""Automatic checks on a rendered reel before checkpoint 2 -> work/qa_<tag>.json and a printed list.

Usage (from the project folder): ar_qa.py [--final] [--aspect 9:16]
Checks
  picture  black frames, frozen frames, dark/blown or soft (low-detail) stretches, per second
  shots    length against the profile's pace; very short shots
  sound    integrated loudness (target -14 LUFS), true peak (<= -1 dBTP), music ending well before the reel
  length   against each platform's limit (Reels 180 s, Shorts 180 s, TikTok 600 s)
  credit   music credit present when music is used
Severity: "fix" (should change before export) or "note" (check by eye).
"""
import argparse, json, os, re, subprocess
import numpy as np

P = os.environ.get("PROJ", os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument("--final", action="store_true"); ap.add_argument("--aspect", default="9:16")
a = ap.parse_args()
aw, ah = map(int, a.aspect.split(":"))
tag = f"{aw}x{ah}_{'final' if a.final else 'draft'}"
proj = json.load(open(f"{P}/project.json"))
reel = f"{P}/output/{proj.get('name', 'reel')}_{tag}.mp4"
if not os.path.exists(reel):
    raise SystemExit(f"no {reel}: run ar_render.py first")
issues = []
add = lambda sev, what, t=None: issues.append({"severity": sev, "issue": what, **({"at": t} if t is not None else {})})

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", reel],
                           capture_output=True, text=True).stdout)
log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", reel, "-vf",
                      "blackdetect=d=0.25:pix_th=0.08,freezedetect=n=0.002:d=1.5", "-af", "ebur128=peak=true",
                      "-f", "null", "-"], capture_output=True, text=True).stderr
for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+)", log):
    add("fix", f"black frames {float(m[2]) - float(m[1]):.2f}s", round(float(m[1]), 2))
for m in re.finditer(r"freeze_start: ([\d.]+)", log):
    add("note", "frozen picture (stitch or decode stall?)", round(float(m[1]), 2))
I = re.findall(r"I:\s+(-?[\d.]+) LUFS", log); TP = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
if I and abs(float(I[-1]) + 14) > 1.5:
    add("fix", f"loudness {I[-1]} LUFS (target -14)")
if TP and float(TP[-1]) > -0.5:
    add("fix", f"true peak {TP[-1]} dBTP (limit -1)")

# per-second picture stats at 64 px wide
W = 64; Hh = W * ah // aw
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", reel, "-vf", f"fps=1,scale={W}:{Hh}", "-f", "rawvideo",
                      "-pix_fmt", "gray", "-"], capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, Hh, W).astype(np.float32) / 255
det = np.array([np.abs(np.diff(f, axis=1)).mean() + np.abs(np.diff(f, axis=0)).mean() for f in fr])
ref = np.median(det)
for t, f in enumerate(fr):
    m = f.mean()
    if m < 0.08:
        add("fix", f"very dark ({m:.2f})", t)
    elif m > 0.9:
        add("fix", f"blown out ({m:.2f})", t)
    if det[t] < 0.35 * ref:
        add("note", "little detail: soft, hazy or mostly sky", t)

pace = proj.get("profile", {}).get("pace", {})
lo, hi = pace.get("shot_min_s", 0), pace.get("shot_max_s", 1e9)
oc = pace.get("open_close_s", [hi, hi])[1]
t = 0.0
for i, s in enumerate(proj["shots"]):
    d = s["out"] - s["in"]; lim = oc if i in (0, len(proj["shots"]) - 1) else hi * 1.5
    if d < max(1.5, lo * 0.6):
        add("fix", f"shot {s['id']} only {d:.1f}s", round(t, 1))
    elif d > lim + 2:
        add("note", f"shot {s['id']} is {d:.1f}s (pace {lo}-{hi}s)", round(t, 1))
    t += d

m = proj.get("music", {})
if m.get("file"):
    mlen = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 f"{P}/{m['file']}"], capture_output=True, text=True).stdout)
    end = m.get("start", 0) + mlen / m.get("tempo", 1.0)
    if end < dur - 5:
        add("note", f"music ends at {end:.0f}s, {dur - end:.0f}s before the end (camera sound only after)")
    if not m.get("credit"):
        add("fix", "music has no credit recorded (project.json music.credit)")
limits = {"reels": 180, "shorts": 180, "tiktok": 600}
for p in proj.get("profile", {}).get("platforms", []):
    if p in limits and dur > limits[p]:
        add("fix", f"{dur:.0f}s is over the {p} limit ({limits[p]}s)")

json.dump({"reel": reel, "duration": round(dur, 2), "issues": issues}, open(f"{P}/work/qa_{tag}.json", "w"), indent=1)
print(f"QA {os.path.basename(reel)}: {dur:.1f}s, loudness {I[-1] if I else '?'} LUFS, true peak {TP[-1] if TP else '?'} dBTP")
for x in issues:
    print(f"  [{x['severity']}] {x.get('at', ''):>6} {x['issue']}")
print("no issues" if not issues else f"{len(issues)} issue(s) -> work/qa_{tag}.json")
