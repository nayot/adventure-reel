#!/usr/bin/env python3
"""Review page for a checkpoint -> work/review_<tag>.html (open in a browser; all paths are local).

  ar_review.py            checkpoint 1: draft reel, plan (shots, framing, title, music), shot sheets
  ar_review.py --final    checkpoint 2: final reel, QA list, export plan
Usage from the project folder. Add --open to open it with xdg-open.
"""
import argparse, html, json, os, subprocess, sys

P = os.environ.get("PROJ", os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument("--final", action="store_true"); ap.add_argument("--aspect", default="9:16")
ap.add_argument("--open", action="store_true")
a = ap.parse_args()
aw, ah = map(int, a.aspect.split(":"))
tag = f"{aw}x{ah}_{'final' if a.final else 'draft'}"
proj = json.load(open(f"{P}/project.json"))
reel = f"{P}/output/{proj.get('name', 'reel')}_{tag}.mp4"
e = lambda s: html.escape(str(s))
rows, t = [], 0.0
for s in proj["shots"]:
    d = s["out"] - s["in"]
    kf = "; ".join(f"{k[0]}s {k[1]} yaw {k[2]} pitch {k[3]} fov {k[4]}" for k in s["kf"])
    sheet = f"{P}/work/shots_{tag}/{s['id']:02d}_sheet.jpg"
    rows.append(f"<tr><td>{s['id']}</td><td>{int(t // 60)}:{t % 60:04.1f}</td><td>{e(s['clip'])}</td>"
                f"<td>{s['in']}-{s['out']}</td><td>{d:.1f}s</td><td>{e(s.get('scene', ''))}</td><td class=k>{e(kf)}</td>"
                f"<td>{f'<img src=\"file://{e(sheet)}\">' if os.path.exists(sheet) else ''}</td></tr>")
    t += d
ti, mu = proj.get("title", {}), proj.get("music", {})
qa = ""
qf = f"{P}/work/qa_{tag}.json"
if os.path.exists(qf):
    q = json.load(open(qf))["issues"]
    qa = "<h2>QA</h2><ul>" + ("".join(f"<li class={x['severity']}>[{x['severity']}] {x.get('at', '')} {e(x['issue'])}</li>" for x in q)
                              or "<li>No issues</li>") + "</ul>"
cp = "Checkpoint 2: final reel" if a.final else "Checkpoint 1: plan and draft"
ask = ("Approve for export, or say what to change." if a.final else
       "Approve the plan (then the full-resolution stitch runs), or say what to change: shots, order, framing, title, music.")
page = f"""<!doctype html><meta charset=utf-8><title>{e(proj.get('name'))} · {cp}</title>
<style>body{{font:15px/1.45 system-ui,sans-serif;margin:24px;max-width:1500px;color:#222}}
video{{height:640px;background:#000;float:right;margin:0 0 16px 24px}} table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:6px;vertical-align:top;text-align:left}} td.k{{font-size:12px;color:#555;max-width:260px}}
img{{max-width:720px}} .fix{{color:#b00020}} .note{{color:#8a5a00}} .ask{{background:#fff7d6;padding:10px 14px;border-radius:6px}}</style>
<h1>{e(proj.get('name'))}</h1><p><b>{cp}</b> · {e(proj.get('activity'))} · {len(proj['shots'])} shots · {int(t // 60)}:{t % 60:04.1f}</p>
<video src="file://{e(reel)}" controls></video>
<p class=ask>{ask}</p>
<h2>Title</h2><p>{e(ti.get('date'))} / <b>{e(ti.get('line1'))} {e(ti.get('line2'))} <span style="color:#c98a1b">{e(ti.get('place'))}</span></b></p>
<h2>Music</h2><p>{e(mu.get('file') or 'none')} · starts {mu.get('start', 0)}s · tempo ×{mu.get('tempo', 1)} · gain ×{mu.get('gain', 1)}<br>
<small>{e(open(f"{P}/{mu['credit']}").read().splitlines()[0]) if mu.get('credit') and os.path.exists(f"{P}/{mu['credit']}") else ''}</small></p>
{qa}<h2>Shots</h2><table><tr><th>#</th><th>at</th><th>clip</th><th>in-out</th><th>len</th><th>scene</th><th>framing</th><th>frames (1/s)</th></tr>
{''.join(rows)}</table>"""
out = f"{P}/work/review_{tag}.html"
open(out, "w").write(page)
print(out)
if a.open:
    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
