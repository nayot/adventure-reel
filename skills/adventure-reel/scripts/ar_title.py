#!/usr/bin/env python3
"""Build and render the HyperFrames opening title from project.json -> work/title_<WxH>.mov (ProRes 4444 alpha).

Usage (from the project folder): ar_title.py [--aspect 9:16|16:9] [--no-render]
Text comes from project.json "title": {date, line1, line2, place}; '|' breaks a line; the title size shrinks to fit\nthe longest line. Accent from profile.title.accent.
The HyperFrames project is written to opening/ (9:16) or opening-16x9/ and can be edited there.
"""
import argparse, json, os, shutil, subprocess, sys

SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.environ.get("PROJ", os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument("--aspect", default="9:16"); ap.add_argument("--no-render", action="store_true")
a = ap.parse_args()
proj = json.load(open(f"{P}/project.json"))
t = proj["title"]; accent = proj.get("profile", {}).get("title", {}).get("accent", "#ffc46b")
if a.aspect == "9:16":
    W, H, d = 1080, 1920, "opening"
    lay = dict(X=120, Y=880, BW=660, SCRIM_H=1150, RES="portrait")
else:
    W, H, d = 1920, 1080, "opening-16x9"
    lay = dict(X=120, Y=600, BW=1100, SCRIM_H=640, RES="landscape")
dst = f"{P}/{d}"
if not os.path.isdir(dst):
    shutil.copytree(f"{SK}/templates/opening", dst)
    for f in ("index.html", "compositions/title.html"):
        s = open(f"{SK}/templates/opening/{f}").read()
        esc = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;").replace("|", "<br>")
        # fit the longest title line into the block (Montserrat 800 averages ~0.58 em per character)
        lines = (t["line1"] + "|" + t["line2"] + " " + t["place"]).split("|")
        longest = max(len(x.strip()) for x in lines) or 1
        size = int(min(70 if a.aspect == "9:16" else 76, lay["BW"] / (0.58 * longest)))
        for k, v in dict(W=W, H=H, DATE=esc(t["date"]), LINE1=esc(t["line1"]), LINE2=(esc(t["line2"]) + "&nbsp;") if t["line2"] else "",
                         PLACE=esc(t["place"]), ACCENT=accent, SIZE=size, **lay).items():
            s = s.replace("{{%s}}" % k, str(v))
        open(f"{dst}/{f}", "w").write(s)
    print("wrote", dst)
else:
    print("kept existing", dst, "(delete it to rebuild from project.json)")
if a.no_render:
    sys.exit(0)
ver = json.load(open(f"{dst}/package.json"))["scripts"]["render"].split()[2]   # hyperframes@X.Y.Z
chk = subprocess.run(["npx", "-y", ver, "check", "--json"], cwd=dst, capture_output=True, text=True)
try:
    ok = json.loads(chk.stdout)["ok"]
except Exception:
    ok = False
if not ok:
    sys.exit(f"hyperframes check failed in {dst}:\n{chk.stdout[-2000:]}{chk.stderr[-1000:]}")
out = f"{P}/work/title_{W}x{H}.mov"
os.makedirs(f"{P}/work", exist_ok=True)
subprocess.run(["npx", "-y", ver, "render", "--format", "mov", "--fps", "24", "--output", out], cwd=dst,
               check=True, capture_output=True)
print("title:", out)
