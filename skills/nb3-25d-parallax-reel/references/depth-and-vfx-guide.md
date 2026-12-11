# Depth Planning, Prompting, and VFX Reference

Practical rules for splitting flat artwork into clean, zero-morphing 2.5D parallax layers.

## 1. Designing clean depth planes

Good 2.5D parallax comes from clear physical separation between planes, not from inflating the layer count:

- **Far background (`L1`, `Z = 2200–2800`)**: sky, horizon, clouds, distant architecture, studio backdrop. Always an opaque plate with every midground and foreground subject painted out seamlessly.
- **Midground environment (`L2`, `Z = 1300–1750`)**: secondary walls, hills, trees, water surfaces, glowing signage, architectural arches.
- **Hero focal plane (`L3`, `Z = 880–1100`)**: primary character, product, vehicle, or landmark. Keep camera parallax centered near the hero's Z-depth so it feels grounded while background and foreground sweep cleanly around it.
- **Living accents (`L2` or `L4`, `Z = 750–1500`)**: birds, jellyfish, floating books, lanterns, steam, sparks. Isolating small moving subjects lets you apply gentle bobbing, rotation, or glow breathing with zero AI redrawing.
- **Near framing foreground (`LN`, `Z = 540–700`)**: close branches, icicles, balcony rails, desk plants, blurred cup rim. High parallax speed near the edges sells the stereoscopic illusion immediately.

## 2. Common 2.5D VFX pitfalls and fixes

1. **Contact-plane skating (static objects sliding across desks, floors, or roads)**: The #1 realism killer in 2.5D parallax. If a wooden desk, slate counter, stone floor, or asphalt road sits on `L1` (`Z=2400`) while a CRT monitor, keyboard, espresso machine, table, or car sits on `L2`/`L3` (`Z=1000`), perspective shift moves the object faster than its supporting surface, making static items look like they are skating across wood grain or pavement. **Fix:** Couple every grounded object with its supporting surface on the same single layer (`L2` = entire desk + monitor + keyboard + mug, or entire road + drifting car + wet reflections). Separate only planes with genuine air/depth gaps: far backdrop walls/skies behind (`L1`), airborne elements (steam, floating books, floating beans, birds), and detached foreground framing (`LN`).
2. **Baked-in rain or snow**: Painted streaks stay frozen when the camera pans. Tell `L1..LN` prompts to remove static rain/snow streaks, then enable dynamic 3D `rain` or `snow` FX in `scene_config.json`.
3. **Detached light beams or shadows**: If a glowing searchlight beam or cast shadow is isolated on its own layer for `alpha_pulse`, match its Z-depth tightly to the emitting fixture (for example `Z=1030` behind a `Z=1000` lighthouse) and disable `bob_x`/`bob_y` so the beam never detaches from the lantern glass.
4. **Cutout notches in overlapping foregrounds**: Always inspect `qa/layers_sheet.png`. If a branch or arch was extracted with a hole carved around the hero's head, place that layer behind the hero in `scene_config.json` (or regenerate the layer with full inpainted continuity) so parallax never reveals a hard cutout gap.
5. **Exposed dark borders during strong camera moves**: High yaw or horizontal pan pulls layer edges inward. Increase `base_zoom` (1.14 for `medium`, 1.20–1.24 for `high`) so every layer retains overscan bleed throughout the entire loop.
6. **Green-screen halos**: Never ask for green screen (`#00FF00`) or solid-color backgrounds. Request native 32-bit RGBA transparency (`background: "transparent"` in the API, or explicit true alpha PNG instructions in `image-generator`) so soft hair, steam, neon glow, and translucent tentacles preserve clean partial alpha.

## 3. Prompt invariants for Nano Banana 3

Include these two rules in every layer prompt:

- **Pixel lock**: `"Keep the exact original framing, camera angle, lighting, brushwork, scale, and pixel coordinates from the reference image. Do not crop, zoom, pan, re-center, or add borders."`
- **Explicit inpainting (`L1` and occluded midgrounds)**: Name every removed object explicitly and specify the exact continuous texture that replaces it (for example: `"Remove the character, umbrella, and foreground foliage completely, seamlessly inpainting continuous wet asphalt and warm ambient reflections all the way to the bottom edge."`).

## 4. Camera intensity presets

| Preset | `amp_x` | `amp_y` | `dolly_z` | `yaw_deg` | `pitch_deg` | `base_zoom` | `L1 blur_sigma` | Best for |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `low` | `22` | `7` | `34` | `-0.85` | `0.35` | `1.10` | `0.5` | Studio product shots, tight portraits, editorial cards |
| `medium` | `42` | `13` | `64` | `-1.45` | `0.55` | `1.15` | `0.9` | Balanced cinematic 2.5D reels (default) |
| `high` | `64` | `20` | `96` | `-2.10` | `0.75` | `1.22` | `1.4` | Deep landscapes, sci-fi caves, dramatic architectural depth |

## 5. `scene_config.json` schema

```json
{
  "preset": "medium",
  "width": 1080,
  "height": 1920,
  "fps": 60,
  "duration": 6.0,
  "focal_length": 1450.0,
  "vignette": 0.14,
  "output_name": "reel_60fps.mp4",
  "camera": {
    "amp_x": 42.0,
    "amp_y": 13.0,
    "dolly_z": 64.0,
    "yaw_deg": -1.45,
    "pitch_deg": 0.55,
    "base_zoom": 1.15
  },
  "fx": {
    "type": "fireflies",
    "count": 36,
    "seed": 42
  },
  "layers": [
    { "file": "L1.png", "z": 2400, "blur_sigma": 0.9 },
    { "file": "L2.png", "z": 1500, "motion": { "bob_y": 6.0, "bob_y_freq": 1.0 } },
    { "file": "L3.png", "z": 960, "motion": { "bob_y": 4.0, "rot_deg": 0.6, "rot_pivot": [0.5, 0.7] } },
    { "file": "L4.png", "z": 620 }
  ]
}
```
