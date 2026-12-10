---
name: nb3-sprite-sheets
description: Generate consistent 3x3 or 4x4 website animation sprite sheets and transparent sprite packs using Gemini Nano Banana 3 (gemini-nano-banana-3) with native RGBA transparency, then clean, normalize, and compress them into jitter-free WebP assets rendered on high-DPI HTML5 Canvas. Use whenever the user asks to create animated website mascots, custom loaders, sprite sheets, transparent cutout packs, floating particle sprites, or WebP sprite animations with Nano Banana 3.
---

# Nano Banana 3 Sprite Sheets

Build jitter-free website animations and matching transparent cutout packs from a single Nano Banana 3 (`gemini-nano-banana-3`) call.

## When to use this workflow

- Custom animated loaders (flying mascots, walking icons, pulsing creatures)
- Matching sets of 9 or 16 transparent illustrated icons or floating Canvas particles
- Dual Day / Night theme sprite sheets anchored to existing mascot reference art

## Core workflow

### 1. Anchor to a reference image and generate with native RGBA transparency

Never generate animation frames one by one: separate calls drift in line weight, proportions, and shading. Generate all 9 (3x3) or 16 (4x4) frames in a single call to `gemini-nano-banana-3` via the Gemini Interactions API (`Api-Revision: 2026-05-20`) with:

- `response_format.background = "transparent"` for true 32-bit RGBA PNG output (zero chroma-key spill)
- `generation_config.thinking_level = "high"` so the model plans continuous motion across cells
- An existing mascot or hero style image passed as PNG base64 input so the sprite sheet matches the site's ink outlines and palette

Run `scripts/generate_sprite_sheet.py`:

```bash
export GEMINI_API_KEY="your-key"
python3 scripts/generate_sprite_sheet.py \
  --ref path/to/mascot-reference.webp \
  --out raw-sprite-sheet.png \
  --size 1K \
  --prompt-file prompt.txt
```

### 2. Follow the four prompt rules that keep cells clean

Include all four rules in your sprite prompt:

1. **Number every frame explicitly** (Frame 1 through Frame 9 or Frame 16) describing the exact pose and body height so loops connect seamlessly back into Frame 1.
2. **Require at least 15% empty transparent padding** on all four sides of every cell so wingtips, petals, or tails never cross cell boundaries.
3. **Ban grid artifacts explicitly**: zero grid lines, zero cell borders, zero frame numbers, zero text, zero ground shadows, zero motion swooshes.
4. **Lock camera angle, scale, and facing direction** across all cells.

### 3. Clean alpha noise, normalize scale, and compress to WebP

Raw AI sprite sheets still contain stray low-alpha pixels (`alpha < 12`) and 10 to 25 px horizontal drift between cells. Always run `scripts/extract_sprite_sheet.py` before shipping:

- For **animated loops (`--mode sheet`)**: slices the NxN grid, strips alpha `< 12`, computes one uniform scale factor from the largest bounding box across all frames (so the sprite never shrinks/swells mid-loop), centers every frame horizontally inside a 256x256 cell, preserves a clamped vertical bob (`-8px` to `+8px`), and saves a compact WebP sheet (typically ~80 to 95 KB for a 768x768 3x3 sheet).
- For **individual floating sprites (`--mode individual`)**: trims each cell to `alpha > 16`, fits cleanly inside centered `256x256` RGBA WebP files (`01.webp` .. `16.webp`), and writes a contact-sheet preview on your target background color to verify edges.

```bash
# Animated 3x3 loop -> normalized 768x768 WebP sprite sheet
python3 scripts/extract_sprite_sheet.py raw-sprite-sheet.png \
  --mode sheet --grid 3 --cell-size 256 --out public/assets/mascot-fly.webp

# 4x4 pack of 16 distinct transparent icons -> individual 256x256 WebP files
python3 scripts/extract_sprite_sheet.py raw-flowers-sheet.png \
  --mode individual --grid 4 --cell-size 256 --out-dir public/assets/flowers
```

### 4. Render on high-DPI HTML5 Canvas

Prefer `<canvas>` (`drawImage` sub-rect slicing at `Math.min(window.devicePixelRatio || 1, 2)`) over CSS `steps()` for 2D grids. It avoids background-size rounding seams on Retina screens, runs smoothly at 10 to 12 fps, and lets you swap Day and Night sprite sheets dynamically via a `MutationObserver` on `document.body`.

```tsx
const cellW = img.naturalWidth / cols;
const cellH = img.naturalHeight / rows;
const col = frame % cols;
const row = Math.floor(frame / cols);
ctx.clearRect(0, 0, size, size);
ctx.imageSmoothingEnabled = true;
ctx.imageSmoothingQuality = "high";
ctx.drawImage(img, col * cellW, row * cellH, cellW, cellH, 0, 0, size, size);
frame = (frame + 1) % (cols * rows);
```

## Notes

- Convert WebP reference images to PNG bytes before sending them in the API payload (`scripts/generate_sprite_sheet.py` handles this automatically).
- Respect `prefers-reduced-motion: reduce` by rendering a static frame instead of looping.
- Full walkthrough and live demos: https://saschaheyer.com/log/creating-website-assets-with-nano-banana-3
