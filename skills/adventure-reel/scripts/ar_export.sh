#!/bin/bash
# Platform files from the approved final reel(s) -> output/export/
#   ar_export.sh [platforms...]   default: the profile's platforms (reels shorts tiktok) + youtube if a 16:9 final exists
# 9:16 platforms share one H.264 file (1080x1920, -14 LUFS, faststart); each gets its own copy and name.
# YouTube gets the 16:9 final. Writes export/CREDITS.txt (music credit for the post description).
set -euo pipefail
P="${PROJ:-$PWD}"; cd "$P"
NAME=$(python3 -I -c "import json; print(json.load(open('project.json'))['name'])")
PLAT=("$@")
[ ${#PLAT[@]} -eq 0 ] && mapfile -t PLAT < <(python3 -I -c "import json; print('\n'.join(json.load(open('project.json'))['profile'].get('platforms', ['reels'])))")
V="output/${NAME}_9x16_final.mp4"; L="output/${NAME}_16x9_final.mp4"
mkdir -p output/export
for p in "${PLAT[@]}"; do
  case "$p" in
    reels|shorts|tiktok) [ -f "$V" ] || { echo "no $V"; exit 1; }
      ffmpeg -v error -y -i "$V" -c:v libx264 -preset slow -crf 18 -maxrate 16M -bufsize 32M -pix_fmt yuv420p \
        -c:a aac -b:a 256k -ar 48000 -movflags +faststart "output/export/${NAME}_${p}.mp4"; echo "output/export/${NAME}_${p}.mp4" ;;
    youtube) [ -f "$L" ] || { echo "no $L (render --aspect 16:9 --final first)"; continue; }
      ffmpeg -v error -y -i "$L" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 320k -ar 48000 \
        -movflags +faststart "output/export/${NAME}_youtube.mp4"; echo "output/export/${NAME}_youtube.mp4" ;;
    *) echo "unknown platform $p" ;;
  esac
done
C=$(python3 -I -c "import json; print(json.load(open('project.json')).get('music', {}).get('credit', ''))")
[ -n "$C" ] && [ -f "$C" ] && cp "$C" output/export/CREDITS.txt && echo "output/export/CREDITS.txt (paste into the post description)"
