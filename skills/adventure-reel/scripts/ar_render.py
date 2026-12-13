#!/usr/bin/env python3
"""Render project.json shots from equirect clips into a reel: reframe, title overlay, music mix.

Usage (from the project folder):
  ar_render.py                       draft: 9:16 at 540x960 from work/proxy
  ar_render.py --final               1080x1920 from work/final (full-res stitch)
  ar_render.py --aspect 16:9         landscape (1920x1080 final, 960x540 draft)
  ar_render.py --only 3,12 --no-concat
Outputs work/shots_<aspect>_<draft|final>/shot_NN.mp4 (+ NN_sheet.jpg) and
output/<name>_<aspect>_<draft|final>.mp4.

Shots: {"id", "clip", "in", "out", "scene", "kf": [[t, ref, yaw, pitch, fov(, dir)], ...], "kf_16x9": optional}
  t      seconds from the shot's in point; values ease (smoothstep) between keyframes
  ref    "abs" (yaw in the stitched frame) or "subject"/"pilot" (yaw relative to the tracked subject)
  fov    horizontal FOV of a 9:16 stereographic view; other aspects keep its vertical FOV (capped at 120 wide)
  dir    optional +1/-1 to force the direction of a 180-degree swing
Title: work/title_<W>x<H>.mov from ar_title.py, overlaid from 0 s if present.
Music: project.json music {file, start, tempo, gain, fade_in}; camera audio kept; master loudnorm -14 LUFS, -1 dBTP.
"""
import argparse, json, math, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np

P = os.environ.get("PROJ", os.getcwd())
ap = argparse.ArgumentParser()
ap.add_argument("--final", action="store_true")
ap.add_argument("--aspect", default="9:16")
ap.add_argument("--size", default="")
ap.add_argument("--only", default="")
ap.add_argument("--no-concat", action="store_true")
ap.add_argument("--jobs", type=int, default=3)
a = ap.parse_args()

aw, ah = map(int, a.aspect.split(":"))
if a.size:
    W, H = map(int, a.size.split("x"))
else:
    short = 1080 if a.final else 540
    W, H = (short, short * ah // aw) if aw < ah else (short * aw // ah, short)
W -= W % 2; H -= H % 2
tag = f"{aw}x{ah}_{'final' if a.final else 'draft'}"
proj = json.load(open(f"{P}/project.json"))
srcdir = f"{P}/work/{'final' if a.final else 'proxy'}"
if not os.path.isdir(srcdir) and os.path.isdir(f"{P}/work/stitched"):
    srcdir = f"{P}/work/stitched"              # projects made before adventure-reel
SD = f"{P}/work/shots_{tag}"
os.makedirs(SD, exist_ok=True); os.makedirs(f"{P}/output", exist_ok=True)


def probe(src):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "csv=p=0", src], capture_output=True, text=True).stdout
    w, h, r = o.strip().split(",")
    n, d = map(int, r.split("/"))
    return int(w), int(h), n / d


def subject_track(clip):
    f = f"{P}/work/tracks/{clip}.tsv"
    if not os.path.exists(f):
        return None
    t, y = [], []
    for line in open(f):
        ts, ys, _ = line.rstrip("\n").split("\t")
        if ys:
            t.append(float(ts)); y.append(float(ys))
    if len(t) < 3:
        return None
    t = np.array(t); y = np.rad2deg(np.unwrap(np.deg2rad(y)))
    k = np.exp(-0.5 * (np.arange(-9, 10) / 3.0) ** 2); k /= k.sum()       # sigma 1.5 s at 2 fps
    return t, np.convolve(np.pad(y, 9, mode="edge"), k, mode="valid")


def vfov_916(h):                      # stereographic: vertical FOV of a 9:16 frame with horizontal FOV h
    return 4 * math.degrees(math.atan(16 / 9 * math.tan(math.radians(h) / 4)))


def to_aspect(h916):                  # keep the 9:16 view's vertical FOV in this frame's aspect
    if (aw, ah) == (9, 16):
        return h916
    v = vfov_916(h916)
    return min(120.0, 4 * math.degrees(math.atan(aw / ah * math.tan(math.radians(v) / 4))))


smooth = lambda u: u * u * (3 - 2 * u)
wrap = lambda d: (d + 180) % 360 - 180


def params(s, fps):
    dur = s["out"] - s["in"]
    kf = s.get(f"kf_{aw}x{ah}") or s["kf"]
    trk = subject_track(s["clip"]) if any(k[1] in ("subject", "pilot") for k in kf) else None
    if trk is None and any(k[1] in ("subject", "pilot") for k in kf):
        raise SystemExit(f"shot {s['id']}: keyframes follow the subject but work/tracks/{s['clip']}.tsv has none")
    out = []
    for i in range(int(round(dur * fps)) + 1):
        tr = i / fps
        sy = float(np.interp(s["in"] + tr, *trk)) if trk is not None else 0.0
        val = lambda k: ((sy if k[1] in ("subject", "pilot") else 0.0) + k[2], k[3], k[4])
        if tr <= kf[0][0] or len(kf) == 1:
            y, p, f = val(kf[0])
        elif tr >= kf[-1][0]:
            y, p, f = val(kf[-1])
        else:
            j = max(n for n in range(len(kf)) if kf[n][0] <= tr)
            k0, k1 = kf[j], kf[j + 1]
            u = smooth((tr - k0[0]) / (k1[0] - k0[0]))
            y0, p0, f0 = val(k0); y1, p1, f1 = val(k1)
            dy = wrap(y1 - y0)
            if abs(abs(dy) - 180) < 1e-6 and len(k1) > 5:
                dy = 180 * k1[5]
            y, p, f = y0 + dy * u, p0 + (p1 - p0) * u, f0 + (f1 - f0) * u
        out.append((wrap(y), p, to_aspect(f)))
    return dur, out


_rays = {}
def rays(fov):
    key = round(fov, 2)
    if key not in _rays:
        vf = 4 * math.degrees(math.atan(H / W * math.tan(math.radians(fov) / 4)))
        u = (np.arange(W, dtype=np.float32) + 0.5) / W * 2 - 1
        v = (np.arange(H, dtype=np.float32) + 0.5) / H * 2 - 1
        X = u[None, :] * 2 * math.tan(math.radians(fov) / 4)
        Y = v[:, None] * 2 * math.tan(math.radians(vf) / 4)
        rho = np.sqrt(X * X + Y * Y) + 1e-9
        th = 2 * np.arctan(rho / 2); st = np.sin(th) / rho
        if len(_rays) > 64:
            _rays.clear()
        _rays[key] = (X * st, Y * st, np.cos(th) * np.ones_like(X))
    return _rays[key]


def sample(frame, yaw, pitch, fov):
    EH, EW = frame.shape[:2]
    x, y, z = rays(fov)
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    y2 = y * cp - z * sp; z2 = y * sp + z * cp                # positive pitch = look up
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    x3 = x * cy + z2 * sy; z3 = -x * sy + z2 * cy
    lon = np.arctan2(x3, z3); lat = np.arcsin(np.clip(-y2, -1, 1))
    fx = (lon / math.pi + 1) * 0.5 * EW - 0.5; fy = (0.5 - lat / math.pi) * EH - 0.5
    x0 = np.floor(fx).astype(np.int32); y0 = np.floor(fy).astype(np.int32)
    ax = (fx - x0)[..., None]; ay = (fy - y0)[..., None]
    x0m = x0 % EW; x1m = (x0 + 1) % EW
    y0c = np.clip(y0, 0, EH - 1); y1c = np.clip(y0 + 1, 0, EH - 1)
    f = frame                                                  # uint8: gather first, convert only what is used
    g = lambda yy, xx: f[yy, xx].astype(np.float32)
    top = g(y0c, x0m) * (1 - ax) + g(y0c, x1m) * ax
    bot = g(y1c, x0m) * (1 - ax) + g(y1c, x1m) * ax
    return (top * (1 - ay) + bot * ay).clip(0, 255).astype(np.uint8)


def render(s):
    nn = f"{s['id']:02d}"; out = f"{SD}/shot_{nn}.mp4"
    src = f"{srcdir}/{s['clip']}.mp4"
    if not os.path.exists(src):
        raise SystemExit(f"missing {src}")
    EW, EH, fps = probe(src)
    dur, prm = params(s, fps)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(s["in"]), "-t", str(dur), "-i", src,
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-", "-ss", str(s["in"]), "-t", str(dur), "-i", src,
        "-map", "0:v", "-map", "1:a?", "-af", f"aresample=48000,afade=t=in:d=0.04,afade=t=out:st={dur - 0.04:.3f}:d=0.04",
        "-c:v", "libx264", "-preset", "fast" if not a.final else "medium", "-crf", "20" if not a.final else "16",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest", out], stdin=subprocess.PIPE)
    fsz = EW * EH * 3; i = 0
    while True:
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz:
            break
        y, p, f = prm[min(i, len(prm) - 1)]
        enc.stdin.write(sample(np.frombuffer(buf, np.uint8).reshape(EH, EW, 3), y, p, f).tobytes())
        i += 1
    enc.stdin.close(); enc.wait(); dec.wait()
    cols = 8; rows = max(1, math.ceil(dur / cols)); tw = 180 if aw < ah else 320
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf",
                    f"fps=1,scale={tw}:-2,drawtext=text='{nn} %{{eif\\:t\\:d}}s':x=4:y=4:fontsize=16:"
                    f"fontcolor=white:box=1:boxcolor=black@0.6,tile={cols}x{rows}:padding=2",
                    "-frames:v", "1", "-q:v", "3", f"{SD}/{nn}_sheet.jpg"], check=True)
    return f"shot {nn} {s['clip']} {s['in']}-{s['out']} ({dur:.1f}s) {s.get('scene', '')}  frames={i}"


only = {int(x) for x in a.only.split(",") if x}
todo = [s for s in proj["shots"] if not only or s["id"] in only]
with ThreadPoolExecutor(max_workers=a.jobs) as ex:          # numpy releases the GIL in the heavy parts
    for line in ex.map(render, todo):
        print(line, flush=True)

if not a.no_concat:
    outs = [f"{SD}/shot_{s['id']:02d}.mp4" for s in proj["shots"]]
    lst = f"{SD}/concat.txt"
    open(lst, "w").write("".join(f"file '{o}'\n" for o in outs if os.path.exists(o)))
    total = sum(s["out"] - s["in"] for s in proj["shots"])
    inputs = ["-f", "concat", "-safe", "0", "-i", lst]; fc = []; vmap = "0:v"; n = 1
    title = f"{P}/work/title_{1080 if aw < ah else 1920}x{1920 if aw < ah else 1080}.mov"
    if os.path.exists(title):
        inputs += ["-i", title]
        fc.append(f"[{n}:v]scale={W}:{H}[t];[0:v][t]overlay=0:0:eof_action=pass,format=yuv420p[v]"); vmap = "[v]"; n += 1
    m = proj.get("music", {})
    if m.get("file"):
        inputs += ["-i", f"{P}/{m['file']}"]
        st = float(m.get("start", 0)); ms = int(st * 1000)
        fc.append(f"[{n}:a]atempo={m.get('tempo', 1.0)},volume={m.get('gain', 1.0)},"
                  f"afade=t=in:st=0:d={m.get('fade_in', 1.5)},adelay={ms}|{ms},apad,"
                  f"afade=t=out:st={max(0, total - 2.5):.2f}:d=2.5[m]")
        fc.append("[0:a]aformat=sample_rates=48000:channel_layouts=stereo[c];[m]aresample=48000[m2];"
                  "[c][m2]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89,loudnorm=I=-14:TP=-1:LRA=11[a]")
    else:
        fc.append("[0:a]loudnorm=I=-14:TP=-1:LRA=11[a]")
    out = f"{P}/output/{proj.get('name', 'reel')}_{tag}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
                    "-map", vmap, "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18" if a.final else "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out],
                   check=True)
    print("reel:", out)
