#!/usr/bin/env python3
"""One pass over every proxy (work/proxy/NNN.mp4) at 2 fps, 360x180, numpy only.

Writes, per clip:
  work/tracks/NNN.tsv     t, subject yaw (deg, ffmpeg v360 convention: centre = 0, left edge = -180), weight
  work/analysis/NNN.tsv   t, motion, scene, colour, sharp, bright, subj, best_yaw
    motion   mean |frame difference| outside the subject (camera/scene movement)
    scene    histogram change vs the previous sample (cuts in content: take-off, new landscape)
    colour   Hasler-Suesstrunk colourfulness of the landscape band
    sharp    mean gradient magnitude of the landscape band (detail; low = haze, blur, sky)
    bright   mean luma 0..1 (exposure check)
    subj     subject pixel weight (0 = not visible)
    best_yaw yaw of the most detailed/colourful 45-degree sector of the landscape, away from the subject
Subject colour thresholds come from project.json profile.subject (default: red/orange vest).
Usage (from the project folder): ar_analyze.py [--fps 2] [--only 069,070]
"""
import argparse, glob, json, math, os, subprocess
import numpy as np

P = os.environ.get("PROJ", os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument("--fps", type=float, default=2.0); ap.add_argument("--only", default="")
a = ap.parse_args()
prof = json.load(open(f"{P}/project.json")).get("profile", {})
sub = prof.get("subject", {})
R0, R1 = sub.get("rows", [0.30, 0.85])
W, H = 360, 180
os.makedirs(f"{P}/work/tracks", exist_ok=True); os.makedirs(f"{P}/work/analysis", exist_ok=True)
yaw_of_col = (np.arange(W) + 0.5) / W * 360 - 180
ang = np.deg2rad(yaw_of_col)
only = {x for x in a.only.split(",") if x}

for src in sorted(g for g in glob.glob(f"{P}/work/proxy/*.mp4") if not g.endswith(".part.mp4")):
    clip = os.path.basename(src)[:-4]
    if only and clip not in only:
        continue
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"fps={a.fps},scale={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255
    tr, an = [], []
    prev, prev_hist = None, None
    for i, f in enumerate(fr):
        t = i / a.fps
        r, g, b = f[..., 0], f[..., 1], f[..., 2]
        mx, mn = f.max(-1), f.min(-1)
        sat = (mx - mn) / (mx + 1e-6)
        mask = (r > sub.get("r_min", 0.28)) & (r > g * sub.get("r_over_g", 1.5)) & \
               (r > b * sub.get("r_over_b", 1.3)) & (sat > sub.get("sat_min", 0.45))
        band = np.zeros_like(mask); band[int(H * R0):int(H * R1)] = True
        mask &= band
        col = mask.sum(0).astype(np.float64); wsum = col.sum()
        if wsum >= sub.get("min_weight", 15):
            yaw = math.degrees(math.atan2((col * np.sin(ang)).sum(), (col * np.cos(ang)).sum()))
            tr.append(f"{t:.2f}\t{yaw:.1f}\t{int(wsum)}")
        else:
            yaw = None; tr.append(f"{t:.2f}\t\t{int(wsum)}")
        # landscape band: just below the horizon, where the ground detail is
        L = f[int(H * 0.5):int(H * 0.8)]
        lum = L @ np.array([0.299, 0.587, 0.114], np.float32)
        excl = np.ones(W, bool)
        if yaw is not None:  # drop +-50 deg around the subject
            d = (yaw_of_col - yaw + 180) % 360 - 180
            excl = np.abs(d) > 50
        rg = L[..., 0] - L[..., 1]; yb = 0.5 * (L[..., 0] + L[..., 1]) - L[..., 2]
        colour = float(np.hypot(rg[:, excl].std(), yb[:, excl].std()) + 0.3 * np.hypot(rg[:, excl].mean(), yb[:, excl].mean()))
        gx = np.abs(np.diff(lum, axis=1))[:, excl[1:]]; gy = np.abs(np.diff(lum, axis=0))[:, excl]
        sharp = float(gx.mean() + gy.mean())
        bright = float((f @ np.array([0.299, 0.587, 0.114], np.float32)).mean())
        # best sector (8 x 45 deg) by detail x colour, away from the subject
        best, best_v = 0, -1
        for k in range(8):
            c0, c1 = k * 45, (k + 1) * 45
            if not excl[c0:c1].all():
                continue
            s = L[:, c0:c1]; sl = lum[:, c0:c1]
            v = (np.abs(np.diff(sl, axis=1)).mean() + np.abs(np.diff(sl, axis=0)).mean()) * (0.2 + np.hypot(
                (s[..., 0] - s[..., 1]).std(), (0.5 * (s[..., 0] + s[..., 1]) - s[..., 2]).std()))
            if v > best_v:
                best, best_v = k, v
        best_yaw = best * 45 + 22.5 - 180
        gray = f @ np.array([0.299, 0.587, 0.114], np.float32)
        motion = float(np.abs(gray - prev)[:, ~mask.any(0)].mean()) if prev is not None else 0.0
        hist = np.histogramdd(f.reshape(-1, 3), bins=(6, 6, 6), range=((0, 1),) * 3)[0].ravel()
        hist /= hist.sum()
        scene = float(0.5 * np.abs(hist - prev_hist).sum()) if prev_hist is not None else 0.0
        prev, prev_hist = gray, hist
        an.append(f"{t:.2f}\t{motion:.4f}\t{scene:.4f}\t{colour:.4f}\t{sharp:.4f}\t{bright:.3f}\t{int(wsum)}\t{best_yaw:.1f}")
    open(f"{P}/work/tracks/{clip}.tsv", "w").write("\n".join(tr) + "\n")
    open(f"{P}/work/analysis/{clip}.tsv", "w").write("t\tmotion\tscene\tcolour\tsharp\tbright\tsubj\tbest_yaw\n" + "\n".join(an) + "\n")
    seen = sum(1 for x in tr if x.split("\t")[1])
    print(f"{clip}: {len(fr)} samples, subject seen in {seen} ({100 * seen // max(1, len(fr))}%)")
