#!/bin/bash
# Check or install what the adventure-reel workflow needs on this machine.
#   ar_setup.sh                      check only (tools, SDK, launcher); changes nothing
#   ar_setup.sh --install <SDK zip>  unpack the Insta360 MediaSDK from your own SDK download
#                                    (e.g. Linux_CameraSDK-2.2.4_MediaSDK-3.2.0.zip from insta360.com/sdk)
#                                    into $INSTA360_SDK_HOME (default ~/opt/insta360-sdk), then check
# The SDK is licensed per developer by Insta360 and is never stored in this plugin.
set -u
H="${INSTA360_SDK_HOME:-$HOME/opt/insta360-sdk}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ok=1
say() { printf '%-10s %s\n' "$1" "$2"; }

if [ "$(uname -s)" != Linux ]; then
  say NOTE "$(uname -s): the Insta360 MediaSDK path here is Linux-only and untested on this OS."
fi

if [ "${1:-}" = --install ]; then
  ZIP="${2:-}"; [ -f "$ZIP" ] || { echo "usage: ar_setup.sh --install <SDK zip>" >&2; exit 2; }
  for t in unzip tar ar; do command -v $t >/dev/null || { echo "need $t (binutils for ar)" >&2; exit 1; }; done
  if ls -d "$H"/root/opt/MediaSDK-*/bin/MediaSDKTest >/dev/null 2>&1; then
    echo "SDK already in $H/root. Move that folder away first to reinstall." >&2; exit 1
  fi
  MEM=$(unzip -Z1 "$ZIP" | grep -v '__MACOSX' | grep -E '/MediaSDK-[^/]*linux64[^/]*\.gz$' | head -1)
  [ -n "$MEM" ] || { echo "no MediaSDK-*linux64*.gz inside $ZIP" >&2; exit 1; }
  T="$H/.unpack"; mkdir -p "$T" "$H/root"
  echo "unpacking $MEM (about 2 GB) ..."
  unzip -p "$ZIP" "$MEM" | tar xz -C "$T" || { echo "unpack failed" >&2; exit 1; }
  DEB=$(find "$T" -name 'MediaSDK-*.deb' | head -1)
  [ -n "$DEB" ] || { echo "no .deb inside the MediaSDK archive" >&2; exit 1; }
  (cd "$T" && ar x "$DEB" && tar xf "$(ls data.tar.* | head -1)" -C "$H/root") || { echo "deb unpack failed" >&2; exit 1; }
  # keep the README, headers and examples beside the install; drop the archives
  SRC=$(dirname "$DEB"); mkdir -p "$H/MediaSDK"; mv "$SRC"/README* "$SRC"/include "$SRC"/example "$H/MediaSDK/" 2>/dev/null
  rm -rf "$T"
  echo "installed to $H/root"
fi

# --- tools ---
for t in ffmpeg ffprobe python3 uv npx; do
  if command -v $t >/dev/null; then say OK "$t"; else say MISSING "$t"; ok=0; fi
done
python3 -I -c 'import numpy' 2>/dev/null && say OK "python3 numpy" || { say MISSING "python3 numpy (pacman -S python-numpy / apt install python3-numpy)"; ok=0; }

# --- SDK ---
BIN=$(ls -d "$H"/root/opt/MediaSDK-*/bin/MediaSDKTest 2>/dev/null | sort -V | tail -1)
if [ -z "$BIN" ]; then
  say MISSING "Insta360 MediaSDK in $H (run: ar_setup.sh --install <SDK zip>)"; ok=0
elif [ "$(uname -s)" = Linux ]; then
  LIB="$(dirname "$(dirname "$BIN")")/lib"
  # Library gaps outside Ubuntu: link what the system has under another soname into compat/.
  miss=$(LD_LIBRARY_PATH="$LIB${H:+:$H/compat}" ldd "$BIN" "$LIB"/libMediaSDK.so 2>/dev/null | awk '/not found/{print $1}' | sort -u)
  for m in $miss; do
    base=${m%%.so*}; alt=$(ls /usr/lib/$base.so.* /usr/lib/x86_64-linux-gnu/$base.so.* 2>/dev/null | sort -V | tail -1)
    if [ -n "$alt" ]; then mkdir -p "$H/compat"; ln -sfn "$alt" "$H/compat/$m"; say FIXED "$m -> $alt"
    else say MISSING "library $m (no system version found)"; ok=0; fi
  done
  # launcher.env: libjpeg preload (the bundled libjpeg lacks jpeg12 symbols that system libtiff wants on
  # rolling distros) and CPU mode when there is no NVIDIA GPU. Written once; edit by hand if needed.
  if [ ! -f "$H/launcher.env" ]; then
    . /etc/os-release 2>/dev/null
    pre=""; case "${ID:-}${ID_LIKE:-}" in *ubuntu*|*debian*) ;; *) [ -f /usr/lib/libjpeg.so.8 ] && pre=/usr/lib/libjpeg.so.8;; esac
    cpu=1; command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1 && cpu=0
    printf 'PRELOAD=%s\nCPU_ONLY=%s\n' "$pre" "$cpu" > "$H/launcher.env"
    say WROTE "$H/launcher.env (PRELOAD=${pre:-none}, CPU_ONLY=$cpu)"
  fi
  v=$("$HERE/insta360-stitch" -h 2>&1 | grep -m1 'SDK version')
  if [ -n "$v" ]; then say OK "Insta360 MediaSDK, ${v#SDK }"
  else say FAIL "launcher did not start MediaSDKTest (try: $HERE/insta360-stitch -h)"; ok=0; fi
fi

[ $ok = 1 ] && echo "READY" || { echo "NOT READY: fix the lines above"; exit 1; }
