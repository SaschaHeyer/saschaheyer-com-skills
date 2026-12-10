---
name: nb3-growing-plant-pricing
description: Build scroll- and hover-reactive progressive growth animations for pricing sections, onboarding meters, or interactive landing pages using Gemini Nano Banana 3 (gemini-nano-banana-3) native RGBA sprite sheets, bottom-center base registration so grounded objects never jump vertically, and HTML5 Canvas particle bursts. Use whenever the user asks for an animated growing plant, sprouting flowers, tier-reactive pricing illustrations, bottom-anchored sprite sequences, or interactive flower gardens on a website.
---

# Nano Banana 3 Growing Plant & Tier-Reactive Pricing Animation

Turn one 2K 4x4 native-alpha Nano Banana 3 sprite sheet into a 16-frame grounded growth animation (like a potted flower plant sprouting from seed to full bouquet as users switch pricing tiers or add seats), without video files or Lottie runtimes.

## Core workflow

### 1. Generate a 16-frame progressive sequence with native RGBA transparency

Call `gemini-nano-banana-3` via the Interactions API (`Api-Revision: 2026-05-20`) with:

- `aspect_ratio: "1:1"`, `image_size: "2K"`, `background: "transparent"`, `thinking_level: "high"`
- An existing hero or brand illustration as PNG reference input so ink line weight and pastel colors match the page
- All 16 growth stages numbered explicitly (Frame 1 soil mound through Frame 16 overflowing bouquet)
- Explicit rule keeping the pot/base at the exact same bottom-center position and scale across every cell, with at least 14% empty transparent padding on all four sides

Use `scripts/generate_growth_sheet.py` (or `../nb3-sprite-sheets/scripts/generate_sprite_sheet.py` with `--size 2K`).

### 2. Bottom-center base registration (do NOT vertically center)

Standard sprite centering breaks growth animations: Frame 1 is just a short pot while Frame 16 is a tall bouquet, so vertical centering makes the pot sink through the floor as flowers grow taller.

Instead, run `scripts/extract_bottom_registered.py` on the native RGBA sheet:

1. Slice the 4x4 sheet into 16 cells.
2. Measure `y_bot` (the bottom-most opaque pixel with `alpha > 24`).
3. Measure `pot_cx` using **only the bottom 90 opaque pixels** (`ys >= y_bot - 90`) so lopsided left/right flowers in Frames 11 to 16 never shift the pot sideways.
4. Apply one uniform scale across all 16 cells and paste every frame so `(pot_cx, y_bot)` lands on the exact same pixel `(160, 306)` inside a `320x320` RGBA canvas.
5. Save as WebP (`frame_01.webp` .. `frame_16.webp`, ~10 to 30 KB each) and generate a 4x4 preview contact sheet on the target background color.

```bash
python3 scripts/extract_bottom_registered.py raw-plant-alpha.png \
  --grid 4 --canvas 320 --anchor-y 306 --base-band 90 \
  --out-dir public/assets/plant --preview plant-preview.png
```

### 3. Wire scroll growth, tier hover, and Canvas bloom bursts

Preload all 16 WebP frames on mount so swaps never blink, then step `curFrame` forward or backward every `62 ms` (~16 fps):

- **Scroll into view:** Use `IntersectionObserver` (`threshold: 0.25`) to sprout Frame 1 -> Frame 10 once when the visitor reaches `#pricing`.
- **Plan hover / click:** Map each tier to a target frame (`solo: 5`, `growth: 10`, `team: 14`).
- **Seat stepper (`+` / `-`):** Push Team from Frame 14 up to Frame 16 (`Math.min(16, 14 + Math.max(0, seats - 5))`) and fire an 8-particle Canvas burst (`vy += 0.06` gravity, spin, alpha decay) using individual transparent flower sprites.
- **Reduced motion:** When `prefers-reduced-motion: reduce` is active, jump directly to the target frame and disable particle bursts.

### 4. Bonus reuse: interactive flower garden and footer bloom ridge

Once you extract a companion 4x4 pack of 16 individual flower heads (`nb3-sprite-sheets --mode individual`), reuse the same 16 sprites for:

- **Cursor-reactive flower bed:** Seed 70+ blooms along a sine crest, sway with `Math.sin(t * speed + phase)`, push away from `pointermove` within 120 px with `0.92` spring damping, and morph species in an expanding circular wave on `pointerdown`.
- **Click-to-plant footer ridge:** Overlap a full-width `<canvas>` across the top edge of a dark footer (`z-index: 6`) and push a new bloom (`scale: 0.15 -> 1.0`) wherever the user clicks.

## Notes

- If you ever have to use an older opaque RGB image model without native transparency, never put a green plant on green screen (`#00FF00`); use hot magenta (`#FF00FF`) with `--no-despill` and tint only semi-transparent border pixels (`0 < alpha < 235`) to the ink outline hex. With `gemini-nano-banana-3` (`background: "transparent"`), you skip chroma-keying completely.
- Full walkthrough and live demos: https://saschaheyer.com/log/growing-flowers-for-a-pricing-section
