#!/bin/bash
# Contact sheet for one equirect clip: a frame every STEP s (default 10), 4 columns, timecode burned in
# -> work/contact/NNN_sheet.jpg. Thumb centre = yaw 0 (camera forward); left/right edges = yaw +-180.
set -eu
in=$1; STEP=${STEP:-10}; n=$(basename "$in" .mp4); P="${PROJ:-$PWD}"
mkdir -p "$P/work/contact"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in")
cnt=$(awk -v d="$dur" -v s="$STEP" 'BEGIN{c=int(d/s); print (c<1?1:c)}'); rows=$(( (cnt+3)/4 ))
ffmpeg -v error -y -i "$in" -vf "fps=1/$STEP,scale=480:240,drawtext=text='$n  %{pts\:hms}':x=6:y=6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6,tile=4x$rows:padding=4:margin=4" -frames:v 1 -q:v 3 "$P/work/contact/${n}_sheet.jpg"
