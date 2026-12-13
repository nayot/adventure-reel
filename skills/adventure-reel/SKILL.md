---
name: adventure-reel
description: Edit Insta360 360° footage of an adventure (paramotor flight, bike ride, hike, boat or drive) into a short reel - stitch with the local Insta360 MediaSDK, find the best moments, plan reframed shots, add a HyperFrames opening title and music, check it, and export for Reels/Shorts/TikTok/YouTube, with two approval checkpoints. Use when the user asks to cut, edit, make a reel/clip/video from 360 footage, .insv/.lrv files, "today's flight", "the ride", or types /adventure-reel <project or folder> [activity].
---

# Adventure reel from 360° footage

A workflow for Insta360 footage, adapted from editz. It runs on local tools: the Insta360 MediaSDK 3.2.0 via
`insta360-stitch`, ffmpeg, numpy, HyperFrames, and `uv` for librosa. There is no container and no cloud step.
Scripts live in the `scripts/` folder of this skill's base directory (`$S` below). Run every script from the project
folder.

**First run on a machine:** run `$S/ar_setup.sh`. It checks ffmpeg, python3 + numpy, uv, npx and the Insta360
MediaSDK, and says READY or what is missing. The SDK is not in the plugin (Insta360 licenses it per developer): if
it is missing, ask the person for their SDK zip from insta360.com/sdk and run `$S/ar_setup.sh --install <zip>`.
HyperFrames comes from its own plugin (`hyperframes@claude-plugins-official`).

## Project layout (one folder per outing)

```
~/Documents/insta360/YYYYMMDD-<Name>/
  input/           .insv (full res), .lrv (previews), music/ (track + CREDIT.txt)
  project.json     activity profile, title, music, shots (the plan), formats
  brief.md         the person's direction
  work/proxy/      1920x960 equirect stitches      work/final/   full-res stitches (only clips in the plan)
  work/analysis/   per-clip scores                 work/tracks/  subject yaw
  work/candidates/ review pages                    work/shots_<aspect>_<draft|final>/
  opening/         HyperFrames title project (opening-16x9/ for landscape)
  output/          <name>_<aspect>_<draft|final>.mp4, export/
```

Activity profiles are in `profiles/<activity>.json`. Each one sets the subject colour, framing defaults, scoring
weights, pace, story shape, music mood, title style, length and platforms.
- `paramotor` is tested.
- `biking` is a draft. Before the first bike reel, tune it on that footage: set the rider colour, use a faster
  pace, and plan look-ahead framing.

For a new activity, copy the closest profile and edit it.

## Steps

1. **Set up.** Run `$S/ar_new.sh "YYYYMMDD-Name" <activity>`, then move footage into `input/`. Clip id = the
   last three digits of the file name.
   - Previews (`.lrv`) are dual-fisheye and get stitched too.
   - The SDK has no trim option, so a final stitch always covers whole clips.
2. **Proxies.** Run `$S/ar_stitch.sh proxy`, in the background.
   - Speed: about 1.4× real time from `.insv`, faster from `.lrv`. It writes contact sheets to `work/contact/`.
   - The output is heading-locked: the scenery stays put and the subject moves around the frame.
   - Yaw convention: frame centre = 0, left edge = -180.
3. **Look before scoring.** Read the contact sheets. Confirm the activity, the subject's colour (update
   `profile.subject` in `project.json` if it isn't the red vest) and the light. Write what happens in each clip
   to `work/log.md`.
4. **Analyse and shortlist.**
   - `$S/ar_analyze.py`: subject track plus per-second motion, scene, colour, detail, brightness and best
     scenery yaw.
   - `$S/ar_candidates.py [--top 40]`: writes `work/candidates.json`, plus `work/candidates/page_NN.jpg` in time
     order with a suggested scenery yaw.
   - Read the pages. Scores point you at moments; the story is still your call.
5. **Brief.** Ask everything in one batch, with defaults from the profile, unless `brief.md` already answers it:
   - story or mood
   - length
   - platforms and formats
   - title text (offer 3–5 options)
   - music: their own track, a free-licence track they name, or none
   - must-have or must-avoid moments

   Write the answers to `brief.md`.
6. **Plan.** Write `project.json` shots, following the profile's story and pace. Open and close on longer
   shots; middle shots stay within the shot range.
   - Each shot: `{"id","clip","in","out","scene","kf":[[t,ref,yaw,pitch,fov(,dir)],...]}`.
   - `ref` is `"subject"`, which follows the track, or `"abs"`.
   - `fov` is the horizontal FOV for 9:16. A reveal swing is two keyframes 3–4 s apart.
   - Use `$S/ar_probe.sh CLIP START END STEP` to read yaws off a gridded strip.
   - Music, if any: put it in `input/music/` with `CREDIT.txt`, set `music.file/credit/start/tempo/gain`, run
     `$S/ar_beats.py`, then `$S/ar_beats.py --snap` to put cuts on beats (±0.35 s).
   - Title: fill `title`, then run `$S/ar_title.py`. It writes `opening/` and renders `work/title_1080x1920.mov`.
     It refuses if `hyperframes check` fails.
7. **Draft.** Run `$S/ar_render.py`: 540x960 from the proxies, with title and music, into
   `output/<name>_9x16_draft.mp4`.
   - Read the shot sheets in `work/shots_9x16_draft/` and fix framing: subject cut off, sky-only frames, wrong
     yaw.
   - Re-render single shots with `--only 3,7 --no-concat`, then once more without `--only`.
8. **★ Checkpoint 1.** Run `$S/ar_review.py --open`. Show the person:
   - the draft video path
   - the shot list
   - title and music
   - the full-res stitch time: about 2.3× the length of the clips used at 5760x2880

   Wait for approval or changes. Never stitch full-res without a yes.
9. **Full res.** Run `$S/ar_stitch.sh final [5760x2880]`, in the background. It only stitches clips used in the
   plan. Proxy and final stitches share the same yaw, so keyframes carry over as they are.
10. **Final and QA.**
    - `$S/ar_render.py --final` (add `--aspect 16:9` per extra format, plus `ar_title.py --aspect 16:9`).
    - `$S/ar_qa.py --final`: black or frozen frames, dark, blown or soft stretches, shot lengths, loudness (-14
      LUFS, -1 dBTP), music coverage and credit, platform length limits.
    - Fix every `[fix]` item; judge each `[note]` by eye.
11. **★ Checkpoint 2.** Run `$S/ar_review.py --final --open`. Show the reel, the QA list and the export plan.
    Wait for approval.
12. **Export.** Run `$S/ar_export.sh [reels shorts tiktok youtube]` to write `output/export/` plus `CREDITS.txt`
    for the post description.

## Rules

- **Never upload, post or send anything.** Export stops at local files.
- **Music:**
  - Use only tracks the person supplies or names, from the artist's or library's own download page.
  - Never rip from YouTube.
  - Record the licence in `input/music/CREDIT.txt` and point out conditions such as "credit required" or
    "permission needed outside YouTube".
- **Downloads** need the person's yes each time: state the file, where it comes from, and its size if known.
- **Keep the camera audio.** Paramotor default: music level with the engine (gain about 2.7 against a -11 LUFS
  engine). The master is normalised to -14 LUFS.
- **Footage untouched:** never edit or delete files in `input/`. Everything generated goes in `work/` or
  `output/`, and is safe to delete and rebuild.
- **Resume:** all steps can be resumed. Stitches skip finished clips; delete a file to redo it.
- **SDK setup:** `$S/ar_setup.sh` installs and checks it; `$S/insta360-stitch` launches it. Machine settings are
  in `~/opt/insta360-sdk/launcher.env`: `CPU_ONLY=1` adds `-disable_cuda -enable_soft_encode -enable_soft_decode
  -image_processing_accel cpu` (no NVIDIA GPU), `PRELOAD` the system libjpeg (Arch).

## Reply style at checkpoints

Short: what's ready (path), the decisions needed, a recommendation. Durations as m:ss, dates as DD.MM.YYYY.
