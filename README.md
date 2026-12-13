# adventure-reel

Claude Code plugin: the `/adventure-reel` workflow that turns Insta360 360° footage into a short reel.

## Install on a machine

1. Prerequisites: `ffmpeg`, `python3` with numpy, `uv`, Node (`npx`).
   Arch: `pacman -S ffmpeg python-numpy uv nodejs npm`. Mac: `brew install ffmpeg numpy uv node`.
2. Plugins, in Claude Code:
   ```
   /plugin marketplace add nayot/adventure-reel
   /plugin install adventure-reel@nayot-media
   /plugin install hyperframes@claude-plugins-official
   ```
3. Insta360 MediaSDK (not in this repo; licensed per developer by Insta360). Copy your SDK zip to the machine and run
   the setup script from the installed skill (`scripts/ar_setup.sh`):
   ```
   ar_setup.sh --install ~/Downloads/Linux_CameraSDK-2.2.4_MediaSDK-3.2.0.zip
   ```
   It unpacks to `~/opt/insta360-sdk` (override with `INSTA360_SDK_HOME`), links missing libraries on non-Ubuntu
   distros, and writes `launcher.env` (libjpeg preload on Arch; CPU mode without an NVIDIA GPU).
   Run `ar_setup.sh` with no arguments any time to check; it prints READY or what is missing.

Linux only for the SDK so far; the Mac SDK is untested.

## The Insta360 SDK is not included

The stitching uses the Insta360 MediaSDK, which Insta360 provides to approved developers. Apply at
<https://www.insta360.com/sdk/record>, download the Linux SDK zip, and install it with `ar_setup.sh --install`.
Nothing from the SDK is stored in this repository. This project is not affiliated with or endorsed by Insta360.

## Contents

- `skills/adventure-reel/SKILL.md`: the workflow (brief, proxies, analysis, plan, checkpoint 1, full-res stitch,
  render, QA, checkpoint 2, export).
- `skills/adventure-reel/scripts/`: `ar_*` scripts, `insta360-stitch` launcher, `ar_setup.sh`.
- `skills/adventure-reel/profiles/`: activity profiles (`paramotor` tested, `biking` draft).
- `skills/adventure-reel/templates/opening/`: HyperFrames title template.
