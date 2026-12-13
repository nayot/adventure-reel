#!/bin/bash
# Stitch clips to equirect MP4 with the local Insta360 MediaSDK via ./insta360-stitch (FlowState on;
# CPU mode comes from the launcher on machines without an NVIDIA GPU).
#   ar_stitch.sh proxy            every clip, 1920x960 -> work/proxy/NNN.mp4 + contact sheet (uses .lrv when present)
#   ar_stitch.sh final [SIZE]     only clips used in project.json shots, full res (default 5760x2880) from .insv
#                                 -> work/final/NNN.mp4
# Clip id NNN = last three digits of the file name. Run from the project folder (or set PROJ). Resumable.
set -u
P="${PROJ:-$PWD}"; MODE="${1:-proxy}"; HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$P/work/logs"
if [ "$MODE" = proxy ]; then
  SIZE=1920x960; BR=20000000; OUTD="$P/work/proxy"
  mapfile -t IDS < <(ls "$P"/input/*.lrv "$P"/input/*.insv 2>/dev/null | grep -oE '[0-9]{3}\.(lrv|insv)$' | cut -c1-3 | sort -u)
else
  SIZE="${2:-5760x2880}"; BR=80000000; OUTD="$P/work/final"
  mapfile -t IDS < <(python3 -I -c "import json,sys; print('\n'.join(sorted({s['clip'] for s in json.load(open(sys.argv[1]))['shots']})))" "$P/project.json")
fi
mkdir -p "$OUTD"
pick() {  # pick <id> -> source file for this mode
  local lrv insv
  lrv=$(ls "$P"/input/*_"$1".lrv 2>/dev/null | head -1); insv=$(ls "$P"/input/*_00_"$1".insv 2>/dev/null | head -1)
  [ -z "$insv" ] && insv=$(ls "$P"/input/*_"$1".insv 2>/dev/null | head -1)
  if [ "$MODE" = proxy ] && [ -n "$lrv" ]; then echo "$lrv"; else echo "$insv"; fi
}
for n in "${IDS[@]}"; do
  out="$OUTD/$n.mp4"
  [ -s "$out" ] && { echo "SKIP $n"; continue; }
  src=$(pick "$n"); [ -z "$src" ] && { echo "MISSING $n (no source in input/)"; continue; }
  s=$(date +%s)
  (cd "$P/work/logs" && "$HERE/insta360-stitch" -inputs "$src" -output "$out.part.mp4" \
     -stitch_type optflow -output_size "$SIZE" -bitrate "$BR" --log_level warning \
     > "$P/work/logs/${MODE}_$n.log" 2>&1)
  rc=$?
  if [ $rc -eq 0 ] && [ -s "$out.part.mp4" ]; then
    mv "$out.part.mp4" "$out"; echo "OK $n $(( $(date +%s)-s ))s"
    [ "$MODE" = proxy ] && "$HERE/ar_sheet.sh" "$out"
  else echo "FAIL $n rc=$rc (log work/logs/${MODE}_$n.log)"; fi
done
echo ALLDONE
