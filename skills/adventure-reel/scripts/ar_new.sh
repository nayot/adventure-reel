#!/bin/bash
# Create (or adopt) an adventure project: ar_new.sh "<YYYYMMDD-Name>" <activity> [root]
# Makes input/ work/ output/, project.json (from the activity profile) and brief.md. Safe to re-run.
set -euo pipefail
NAME="$1"; ACT="$2"; ROOT="${3:-$HOME/Documents/insta360}"
SK="$(cd "$(dirname "$0")/.." && pwd)"
PROF="$SK/profiles/$ACT.json"
[ -f "$PROF" ] || { echo "no profile $ACT (have: $(ls "$SK/profiles" | sed 's/.json//' | tr '\n' ' '))" >&2; exit 1; }
P="$ROOT/$NAME"
mkdir -p "$P"/{input,work,output}
if [ ! -f "$P/project.json" ]; then
  python3 -I - "$PROF" "$P/project.json" "$NAME" <<'PY'
import json, sys, re
prof = json.load(open(sys.argv[1])); name = sys.argv[3]
m = re.match(r"(\d{4})(\d{2})(\d{2})-(.*)", name)
months = "January February March April May June July August September October November December".split()
date = f"{int(m[3])} {months[int(m[2])-1]} {m[1]}" if m else ""
place = m[4] if m else name
proj = {"name": name, "activity": prof["activity"], "profile": prof,
        "title": {"date": date, "line1": "", "line2": "", "place": place},
        "music": {"file": "", "credit": "", "start": 0.0, "tempo": 1.0, "gain": 1.0, "fade_in": 1.5},
        "formats": ["9:16"], "shots": []}
json.dump(proj, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
PY
fi
[ -f "$P/brief.md" ] || cat > "$P/brief.md" <<EOB
# Brief: $NAME

## Activity
$ACT

## Story and mood

## Must include / avoid

## Length and platforms

## Title text

## Music

## Notes
EOB
echo "$P"
