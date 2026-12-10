#!/usr/bin/env python3
"""Extract and bottom-center register a 16-frame (4x4) native-alpha growth sprite sheet."""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
from PIL import Image


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def main() -> None:
    ap = argparse.ArgumentParser(description="Bottom-center register a native-alpha growth sprite sheet.")
    ap.add_argument("input", help="Raw 2K RGBA PNG sprite sheet from Nano Banana 3")
    ap.add_argument("--grid", type=int, default=4, help="Grid dimension N for NxN sheet (default: 4)")
    ap.add_argument("--canvas", type=int, default=320, help="Output square frame size in px (default: 320)")
    ap.add_argument("--anchor-y", type=int, default=306, help="Fixed Y pixel for the bottom of the pot/base")
    ap.add_argument("--base-band", type=int, default=90, help="Height in source px above y_bot used to measure base center X")
    ap.add_argument("--alpha-floor", type=int, default=24, help="Alpha threshold for base detection")
    ap.add_argument("--quality", type=int, default=92, help="WebP quality (default: 92)")
    ap.add_argument("--out-dir", required=True, help="Output directory for frame_01.webp .. frame_16.webp")
    ap.add_argument("--preview", help="Optional contact-sheet preview PNG path")
    ap.add_argument("--preview-bg", default="#FCF9F4", help="Background hex for preview contact sheet")
    args = ap.parse_args()

    sheet = Image.open(args.input).convert("RGBA")
    W, H = sheet.size
    cw, ch = W / float(args.grid), H / float(args.grid)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    preview = Image.new("RGB", (args.grid * args.canvas, args.grid * args.canvas), hex_to_rgb(args.preview_bg)) if args.preview else None

    # Uniform scale across all cells so pot width stays identical in every frame
    scale = (args.canvas - 20) / float(cw)
    anchor_x = args.canvas // 2

    total = args.grid * args.grid
    for idx in range(total):
        r, c = divmod(idx, args.grid)
        cell = sheet.crop((int(round(c * cw)), int(round(r * ch)), int(round((c + 1) * cw)), int(round((r + 1) * ch))))
        arr = np.array(cell)
        ys, xs = np.where(arr[:, :, 3] > args.alpha_floor)
        if len(ys) == 0:
            raise SystemExit(f"Frame {idx + 1} is empty (no pixels with alpha > {args.alpha_floor}).")

        y_bot = int(ys.max())
        base_mask = ys >= (y_bot - args.base_band)
        base_cx = int(round(float(np.mean(xs[base_mask]))))

        nw = max(1, int(round(cell.width * scale)))
        nh = max(1, int(round(cell.height * scale)))
        resized = cell.resize((nw, nh), Image.Resampling.LANCZOS)

        new_cx = int(round(base_cx * scale))
        new_bot = int(round(y_bot * scale))

        frame = Image.new("RGBA", (args.canvas, args.canvas), (0, 0, 0, 0))
        frame.paste(resized, (anchor_x - new_cx, args.anchor_y - new_bot), resized)

        out_path = out_dir / f"frame_{idx + 1:02d}.webp"
        frame.save(out_path, "WEBP", quality=args.quality, method=6)
        if preview is not None:
            preview.paste(frame, (c * args.canvas, r * args.canvas), frame)
        print(f"Saved {out_path.name} (base=({base_cx},{y_bot}), {out_path.stat().st_size / 1024:.1f} KB)")

    if preview is not None and args.preview:
        prev_path = Path(args.preview)
        prev_path.parent.mkdir(parents=True, exist_ok=True)
        preview.save(prev_path)
        print(f"Saved preview contact sheet: {prev_path}")


if __name__ == "__main__":
    main()
