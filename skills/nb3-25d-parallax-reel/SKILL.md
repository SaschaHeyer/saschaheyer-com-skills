---
name: nb3-25d-parallax-reel
description: Turn a single flat illustration or photo into a 60fps 2.5D parallax vertical reel (or landscape video) using Gemini Nano Banana 3 (gemini-nano-banana-3) native RGBA layer decomposition, automated alpha/composite QA, and true 3D perspective camera projection with OpenCV and FFmpeg. Use whenever the user asks to turn an image into a 2.5D parallax video or reel, decompose artwork into transparent depth layers for motion, or animate a still image with real 3D camera depth and zero AI morphing.
---

# Nano Banana 3 2.5D Parallax Reel

Turn one flat image into a seamless-loop **60fps 2.5D parallax MP4** using native RGBA layer decomposition with **Gemini Nano Banana 3 (`gemini-nano-banana-3`)** and a true pinhole-camera 3D renderer. Every pixel stays locked to the source artwork with zero face drift, zero warped logos, and zero chroma-key halos.

## When to use this workflow

- Vertical 9:16 social reels (X, LinkedIn, YouTube Shorts) from illustrations, concept art, or photos
- Commercial product motion clips where text, labels, and geometry must never morph
- Turning web hero illustrations (like a 4-layer parallax header) into 60fps video loops

## Task workspace layout

Every run writes into a clean timestamped folder (`./reels/<YYYYMMDD_HHMMSS_slug>/`):

```text
<task_dir>/
├── source_raw.<ext>        # Unmodified input image
├── source_clean.png        # EXIF-normalized, border-trimmed artwork
├── prompts.md              # Human-readable depth plan and layer prompts
├── prompts.json            # Machine-readable layer manifest
├── scene_config.json       # Camera preset, Z-depths, micro-motion, and 3D FX
├── layers/                 # L1.png (opaque plate) + L2.png..LN.png (native RGBA)
├── qa/                     # layers_sheet.png + keyframes_sheet.png
└── output/                 # reel_60fps.mp4 (+ optional web copy)
```

## Core workflow

### 1. Initialize workspace and trim borders

Run `scripts/prepare_scene.py` on the input image:

```bash
python3 scripts/prepare_scene.py \
  --image path/to/artwork.png \
  --base-dir ./reels \
  --slug neon-alley
```

It normalizes EXIF orientation, strips uniform solid outer margins if present, writes `source_clean.png`, and prints JSON with `task_dir`, `clean_image`, `width`, `height`, and canonical `aspect_ratio` (`9:16`, `16:9`, `3:4`, `4:3`, `2:3`, `3:2`, or `1:1`).

### 2. Plan adaptive depth planes (3 to 6 layers) and archive prompts

Read `references/depth-and-vfx-guide.md` before planning scenes with water reflections, baked-in rain, transparent materials, or overlapping foreground frames.

Choose layer count dynamically from the real physical depth planes in the artwork:
- **3 layers**: tight product shots or portraits (background wall/sky, grounded hero + supporting surface, floating or foreground framing accents).
- **4 layers**: standard depth scenes (sky/far backdrop, midground structure or grounded desk/road plane, airborne/detached hero or micro-accents, near foreground framing).
- **5 to 6 layers**: deep landscapes with independent animated accents (birds, lanterns, floating books, foliage, foreground framing).

**Contact-Plane Coupling Rule (never split grounded subjects from the surface they rest on):**
- Never put a street, floor, tabletop, slate counter, or road on `L1` (`Z=2400`) while placing a standing person, monitor, keyboard, coffee mug, espresso machine, reading table, or car on a closer layer (`Z=1000`). Different Z-depths move at different speeds, which makes feet, tires, or furniture visibly skate across the ground or tabletop beneath them.
- Keep grounded subjects **coupled with their supporting surface on the same layer** (for example: desk surface + monitor + keyboard + mug together on `L2`, alley street + standing traveler together on `L2`, or wet road + car together on `L2`). Separate only planes with genuine physical air/depth gaps: distant skies/skylines/walls behind (`L1`), airborne elements (hanging lanterns, rising steam, floating books, floating beans, birds), and detached close foreground framing (`LN`).

Save **both** `prompts.md` and `prompts.json` inside `<task_dir>` before calling Nano Banana 3:
- **`L1` (Opaque background plate)**: far sky/backdrop with all foreground subjects, watermarks, static rain streaks, and distracting ground reflections cleanly removed and inpainted.
- **`L2..LN` (Native RGBA layers)**: ordered back-to-front by physical Z-depth, each isolated on a true transparent alpha background.

### 3. Extract pixel-locked native RGBA layers (max 3 concurrent)

Never use green-screen or solid-color fallbacks. Keep concurrency capped at **3 simultaneous calls** so API quotas stay healthy.

**Option A: Gemini Interactions API CLI (`GEMINI_API_KEY`)**

```bash
export GEMINI_API_KEY="your-key"
python3 scripts/extract_layers_api.py --task-dir "<task_dir>" --size 2K --workers 3
```

`extract_layers_api.py` sends `source_clean.png` with `gemini-nano-banana-3` (`Api-Revision: 2026-05-20`, `thinking_level: "high"`), setting `response_format.background = "transparent"` automatically for `L2..LN`.

**Option B: Built-in Nano Banana 3 `image-generator` subagent**

Invoke up to 3 `image-generator` calls per batch, waiting for each batch to finish before launching the next. Pass `source_clean.png` as reference, lock the exact `aspect_ratio`, and include both invariants in every `L2..LN` prompt:
1. `"Output a true 32-bit RGBA PNG with a 100% transparent background (no solid fill, no white, no black, no checkerboard)."`
2. `"Keep the exact original framing, perspective, lighting, scale, and pixel coordinates from the reference image without cropping, zooming, shifting, or re-centering."`

### 4. Audit alpha channels and verify re-compositing

Run `scripts/qa_layers.py` once `layers/L1.png..LN.png` are saved:

```bash
python3 scripts/qa_layers.py --task-dir "<task_dir>"
```

Inspect `<task_dir>/qa/layers_sheet.png`:
- Confirm `L2..LN` report genuine RGBA transparency (`transparent_pct > 5%`).
- Confirm the `Re-Composited` tile aligns cleanly with `source_clean.png`.
- Check painter's order: if a framing layer has a cutout notch around the hero subject, place that layer **behind** the hero in `scene_config.json` so camera parallax never exposes a hard seam.

### 5. Write `scene_config.json` and render 60fps 2.5D MP4

Choose one of three built-in depth intensity presets (`low`, `medium`, `high`; default `medium`) in `scene_config.json`, assign Z-depths (larger Z = farther away, slower parallax), optional per-layer micro-motion (`bob_x`, `bob_y`, `rot_deg`, `rot_pivot`, `alpha_pulse`), and optional 3D depth-sorted atmospheric particles (`rain`, `embers`, `fireflies`, `snow`, `stardust`, `bubbles`, `none`).

```bash
python3 scripts/render_reel.py --config "<task_dir>/scene_config.json"
```

Pass `--web-copy` to also export a lightweight `540x960` web-friendly MP4 alongside the full `1080x1920` 60fps master.

### 6. Inspect keyframes and deliver

Visually inspect `<task_dir>/qa/keyframes_sheet.png` (4 timestamps across the seamless loop) to verify zero black border exposure, clean depth separation, and smooth particle/layer motion before shipping `output/reel_60fps.mp4`.

## Requirements

- Python 3.10+ with `pillow`, `numpy`, and `opencv-python-headless` (or `opencv-python`)
- `ffmpeg` on `PATH` (for 60fps H.264 MP4 encoding)
- `GEMINI_API_KEY` (for `extract_layers_api.py`) or Antigravity's built-in `image-generator`

## Notes

- Full technical walkthrough and 10-reel showcase: https://saschaheyer.com/log/why-25d-parallax-reels-beat-ai-video
