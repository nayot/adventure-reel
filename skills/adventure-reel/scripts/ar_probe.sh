#!/bin/bash
# ar_probe.sh CLIP START END STEP -> work/probe/CLIP_START-END.jpg
# Proxy frames with yaw gridlines every 45 deg (labels = yaw to use in keyframes) and a horizon line.
set -eu
P="${PROJ:-$PWD}"; c=$1; s=$2; e=$3; st=$4
in=$P/work/proxy/$c.mp4; mkdir -p "$P/work/probe"; out=$P/work/probe/${c}_${s}-${e}.jpg
n=$(( (e-s)/st + 1 )); rows=$(( (n+3)/4 )); grid=""
for k in 0 1 2 3 4 5 6 7 8; do x=$(( k*60 )); yaw=$(( k*45-180 )); grid="$grid,drawbox=x=$x:y=0:w=1:h=240:color=yellow@0.7:t=fill,drawtext=text='$yaw':x=$x+3:y=222:fontsize=14:fontcolor=yellow"; done
ffmpeg -v error -y -ss $s -t $((e-s+1)) -i "$in" -vf "fps=1/$st,scale=480:240,drawbox=x=0:y=119:w=480:h=1:color=cyan@0.6:t=fill$grid,drawtext=text='$c %{eif\:t+$s\:d}s':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.6,tile=4x$rows:padding=3" -frames:v 1 -q:v 3 "$out"
echo "$out"
