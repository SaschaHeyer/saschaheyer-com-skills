# saschaheyer-com-skills

Public AI agent skills from [saschaheyer.com](https://saschaheyer.com/log) for generating, extracting, and shipping animated website visuals with **Gemini Nano Banana 3 (`gemini-nano-banana-3`)**.

These are the exact workflows and Python scripts behind the animations on [Polly (`pollyseo.com`)](https://pollyseo.com) and [OncePitch (`oncepitch.com`)](https://oncepitch.com).

## Install

Install all skills with the Skills CLI:

```bash
npx skills add SaschaHeyer/saschaheyer-com-skills
```

Or clone the repo and copy individual folders from `skills/` into your agent's skills directory (`.claude/skills/`, `~/.claude/skills/`, or your Antigravity skills folder).

## Included Skills

| Skill | What it builds | Live walkthrough |
|---|---|---|
| [`nb3-sprite-sheets`](./skills/nb3-sprite-sheets/SKILL.md) | 3x3 and 4x4 animated sprite sheets and icon packs with native RGBA transparency (`background: "transparent"`), alpha-noise cleanup, uniform scale normalization, WebP compression, and high-DPI `<canvas>` playback. | [Log 02: Creating website assets with Nano Banana 3](https://saschaheyer.com/log/creating-website-assets-with-nano-banana-3) |
| [`nb3-growing-plant-pricing`](./skills/nb3-growing-plant-pricing/SKILL.md) | 16-frame progressive growth animations (like a potted flower plant sprouting across pricing tiers) with native RGBA transparency, bottom-center base registration so grounded objects never jump, tier state machines, and Canvas particle bursts. | [Log 03: Growing flowers for a pricing section](https://saschaheyer.com/log/growing-flowers-for-a-pricing-section) |
| [`nb3-parallax-night-to-day`](./skills/nb3-parallax-night-to-day/SKILL.md) | 4-layer pixel-registered parallax heroes decomposed from one master image with automatic background inpainting, pixel-locked Night-to-Day relighting via image editing, WebP compression, and 60 fps React/CSS cross-fading. | [Log 04: Night-to-Day parallax hero from one image](https://saschaheyer.com/log/night-to-day-parallax-hero-from-one-image) |
| [`nb3-25d-parallax-reel`](./skills/nb3-25d-parallax-reel/SKILL.md) | 60 fps 2.5D parallax vertical reels (or landscape clips) from one flat image using adaptive 3 to 6 layer native RGBA decomposition, automated alpha/composite QA, true 3D pinhole camera projection, per-layer micro-motion, and 3D atmospheric FX in OpenCV + FFmpeg. | [Log 08: Why 2.5D parallax reels beat AI video](https://saschaheyer.com/log/why-25d-parallax-reels-beat-ai-video) |

## Requirements

- `GEMINI_API_KEY` environment variable with access to the Gemini Interactions API (`gemini-nano-banana-3`, `Api-Revision: 2026-05-20`), or Antigravity's built-in Nano Banana 3 image generator
- Python 3.10+ with `Pillow`, `numpy`, and `opencv-python-headless` (for 2.5D reel rendering)
- `cwebp` (`brew install webp` on macOS) for WebP layer compression and `ffmpeg` (`brew install ffmpeg`) for 60 fps MP4 encoding

## Built With These Skills

- [Polly (`pollyseo.com`)](https://pollyseo.com): SEO and AI search visibility copilot (4-layer Night/Day Lighthouse parallax hero + 3x3 flying parrot loader)
- [OncePitch (`oncepitch.com`)](https://oncepitch.com): Personalized lip-sync video outreach (16-frame growing plant pricing meadow, interactive flower garden, footer bloom ridge, and 4-layer Flowerfield hero)
- [saschaheyer.com/log](https://saschaheyer.com/log): Technical writeups with live embedded demos

## License

MIT
