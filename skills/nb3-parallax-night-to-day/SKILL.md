---
name: nb3-parallax-night-to-day
description: Build a 4-layer pixel-registered parallax website hero from one master illustration using Gemini Nano Banana 3 (gemini-nano-banana-3) layer decomposition and pixel-locked Night-to-Day image editing, then compress layers to WebP and animate them at 60 fps with smooth dark/light cross-fades. Use whenever the user asks for a multi-layer parallax hero, decomposing one image into transparent depth layers, turning a dark-mode hero into a matching colorful light-mode hero, or building an animated theme-switching hero header.
---

# Nano Banana 3 4-Layer Night-to-Day Parallax Hero

Turn one master 16:9 illustration into a 4-layer parallax hero that cross-fades cleanly between monochrome Night and colorful Day without shifting a single pixel.

## Core workflow

### 1. Compose one master 16:9 scene around your headline

Generate the master Night (or primary) scene at `16:9` / `2K` with `thinking_level: "high"` using `scripts/nb3_parallax.py generate`. Reserve clean negative space in the upper 60% of the frame (for example pure `#000000` night sky or pale morning sky) so headline typography reads directly over the artwork without heavy dark scrim boxes.

### 2. Decompose into 4 full-canvas pixel-registered layers

Pass the master composite into `scripts/nb3_parallax.py decompose`. Always include this exact registration rule in the prompt:

> "Decompose this image into 4 separate full-canvas registered layers, keeping every element at its EXACT original pixel coordinates and scale (do not re-center, enlarge, or crop any layer)."

Recommended 4-plane depth split:
- **Layer 0 (Background):** Clean sky, distant horizon, and fully inpainted backdrop with midground/foreground objects removed.
- **Layer 1 (Midground):** Primary landmark or architectural focal point isolated on transparent background.
- **Layer 2 (Light & Mascot):** Glowing lamp/beam or hero character isolated on transparent background (lets you animate a subtle brightness breathing effect on Layer 2 alone).
- **Layer 3 (Foreground):** Closest framing foliage or rocks at the bottom edges on transparent background.

### 3. Relight the exact same layers from Night to colorful Day

Never generate Day mode from scratch: fresh generations shift landmarks by 30 to 60 pixels and ruin theme transitions. Instead, feed each Night layer (or the Night composite) into `scripts/nb3_parallax.py relight`, instructing `gemini-nano-banana-3` to keep every ink outline and silhouette at its exact pixel coordinates while repainting the lighting and palette into colorful daylight watercolor (keeping `background: "transparent"` on Layers 1, 2, and 3).

### 4. Compress raw 2K PNGs to WebP

Raw 2K PNG layers are 4 to 8 MB each. Run `scripts/compress_layers.sh` (`cwebp -q 84 -resize 1920 0`) to bring all four layers down to ~750 to 900 KB per theme while keeping full RGBA transparency on Layers 1, 2, and 3.

### 5. Stack both themes in shared overscan parallax wrappers

Mount both the Night `<img>` and Day `<img>` inside the **same** `.p-wrap` container so mousemove and scroll transforms move them in lockstep even mid-transition:

- **Overscan bleed:** `left: -3%; width: 106%; bottom: -2%; height: 104%;` inside `overflow: hidden` so foreground Layer 3 can travel 38 px horizontally and 22 px vertically without exposing empty edges.
- **Depth speeds:** `mx: 5 / 15 / 23 / 38`, `my: 3 / 9 / 13 / 22`, `sy: 0.03 / 0.10 / 0.15 / 0.25` with exponential smoothing (`cx += (tx - cx) * 0.07`) written via GPU `translate3d` directly to DOM refs (zero React re-renders).
- **Cross-fade:** Toggle `body.day-mode` and transition `opacity` over `0.65s cubic-bezier(0.22, 1, 0.36, 1)`.
- **Lamp breath:** Apply a subtle 6.5s `filter: brightness(1) -> brightness(1.07)` pulse strictly on Layer 2 in Night mode (`animation: none` in Day mode).

## Notes

- Remember to persist the user's `auto` / `night` / `day` choice in both `localStorage` and a cookie, and inject a tiny inline pre-hydration script in `<Layout>` so returning visitors never see a wrong-theme flash on reload.
- Full walkthrough and live demos (Polly Lighthouse + OncePitch Flowerfield): https://saschaheyer.com/log/night-to-day-parallax-hero-from-one-image
