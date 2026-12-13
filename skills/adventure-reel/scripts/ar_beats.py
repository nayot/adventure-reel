#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["librosa>=0.10", "numpy"]
# ///
"""Beat grid of the project's music, and optional snapping of cuts onto beats.

  ar_beats.py                 -> work/beats.json (tempo, beat times in the track)
  ar_beats.py --snap [0.35]   -> moves each shot's out point so the cut lands on the nearest beat
                                 (only if within the limit), writes project.json (backup project.json.bak)
Cut times in the reel map to track time as (reel_t - music.start) * music.tempo.
Runs with uv (librosa in an isolated environment; system Python untouched).
"""
import json, os, shutil, sys
import numpy as np
import librosa

P = os.environ.get("PROJ", os.getcwd())
proj = json.load(open(f"{P}/project.json"))
m = proj["music"]
if not m.get("file"):
    sys.exit("project.json music.file is empty")
y, sr = librosa.load(f"{P}/{m['file']}", sr=22050, mono=True)
tempo, frames = librosa.beat.beat_track(y=y, sr=sr)
beats = librosa.frames_to_time(frames, sr=sr)
onset = librosa.onset.onset_strength(y=y, sr=sr)
strength = onset[np.clip(frames, 0, len(onset) - 1)]
json.dump({"tempo_bpm": float(np.atleast_1d(tempo)[0]), "beats": [round(float(b), 3) for b in beats],
           "strength": [round(float(s), 2) for s in strength], "duration": round(len(y) / sr, 2)},
          open(f"{P}/work/beats.json", "w"))
print(f"tempo {float(np.atleast_1d(tempo)[0]):.1f} BPM, {len(beats)} beats -> work/beats.json")

if "--snap" in sys.argv:
    i = sys.argv.index("--snap")
    lim = float(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 0.35
    reel_beats = m["start"] + beats / m.get("tempo", 1.0)       # beat times on the reel timeline
    shutil.copy(f"{P}/project.json", f"{P}/project.json.bak")
    t = 0.0; moved = 0
    for s in proj["shots"][:-1]:                                 # the last cut is the end of the reel
        cut = t + (s["out"] - s["in"])
        if cut > m["start"]:
            j = int(np.argmin(np.abs(reel_beats - cut))); d = reel_beats[j] - cut
            if abs(d) <= lim:
                s["out"] = round(s["out"] + d, 3); cut += d; moved += 1
        t = cut
    json.dump(proj, open(f"{P}/project.json", "w"), indent=1, ensure_ascii=False)
    print(f"snapped {moved} of {len(proj['shots']) - 1} cuts within {lim}s (backup project.json.bak)")
