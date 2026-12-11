#!/usr/bin/env python3
"""Audit RGBA layer alpha channels and build a visual composite QA contact sheet."""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def make_checkerboard(w: int, h: int, tile: int = 16) -> Image.Image:
    yy, xx = np.indices((h, w))
    grid = ((xx // tile) + (yy // tile)) % 2
    arr = np.where(grid[..., None] == 0, 232, 206).astype(np.uint8)
    rgb = np.repeat(arr, 3, axis=2)
    return Image.fromarray(rgb, mode="RGB")


def layer_sort_key(path: Path) -> tuple[int, str]:
    m = re.search(r"(\d+)", path.stem)
    return (int(m.group(1)) if m else 999, path.name)


def fit_tile(im: Image.Image, tile_w: int, tile_h: int, label: str, sub: str) -> Image.Image:
    header_h = 44
    canvas = Image.new("RGB", (tile_w, tile_h + header_h), (248, 248, 246))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, tile_w - 1, header_h - 1], fill=(242, 242, 238))
    draw.text((10, 6), label, fill=(17, 17, 17))
    draw.text((10, 23), sub, fill=(92, 92, 92))

    body = im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
    if body.mode == "RGBA":
        bg = make_checkerboard(tile_w, tile_h)
        bg.paste(body, (0, 0), body)
        body = bg
    else:
        body = body.convert("RGB")
    canvas.paste(body, (0, header_h))
    draw.rectangle([0, 0, tile_w - 1, tile_h + header_h - 1], outline=(210, 210, 206), width=1)
    return canvas


def main() -> None:
    ap = argparse.ArgumentParser(description="Verify RGBA transparency and build QA composite sheet.")
    ap.add_argument("--task-dir", required=True, help="Task workspace containing source_clean.png and layers/")
    ap.add_argument("--tile-width", type=int, default=360, help="Width of each QA tile in pixels")
    args = ap.parse_args()

    task_dir = Path(args.task_dir).expanduser().resolve()
    clean_path = task_dir / "source_clean.png"
    layers_dir = task_dir / "layers"
    qa_dir = task_dir / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)

    layer_files = sorted(layers_dir.glob("L*.png"), key=layer_sort_key)
    if not layer_files:
        raise SystemExit(f"No L*.png files found in {layers_dir}")

    src = Image.open(clean_path).convert("RGBA")
    src_w, src_h = src.size
    tile_w = args.tile_width
    tile_h = max(120, int(round(tile_w * src_h / src_w)))

    composite = Image.new("RGBA", (src_w, src_h), (0, 0, 0, 255))
    report: list[dict] = []
    tiles: list[Image.Image] = [
        fit_tile(src.convert("RGB"), tile_w, tile_h, "SOURCE", f"{src_w}x{src_h}")
    ]

    layer_tiles: list[Image.Image] = []
    for idx, lf in enumerate(layer_files):
        raw = Image.open(lf)
        orig_mode = raw.mode
        orig_size = raw.size
        rgba = raw.convert("RGBA")
        if rgba.size != (src_w, src_h):
            rgba = rgba.resize((src_w, src_h), Image.Resampling.LANCZOS)

        alpha = np.asarray(rgba.getchannel("A"), dtype=np.uint8)
        trans_pct = float(np.mean(alpha < 10) * 100.0)
        semi_pct = float(np.mean((alpha >= 10) & (alpha <= 245)) * 100.0)
        opaque_pct = float(np.mean(alpha > 245) * 100.0)

        if idx == 0:
            composite = Image.alpha_composite(composite, rgba)
            status = "OK (base plate)"
        else:
            composite = Image.alpha_composite(composite, rgba)
            status = "OK" if (orig_mode == "RGBA" and trans_pct >= 5.0) else "CHECK ALPHA"

        report.append({
            "file": lf.name,
            "mode": orig_mode,
            "size": list(orig_size),
            "transparent_pct": round(trans_pct, 1),
            "semi_alpha_pct": round(semi_pct, 1),
            "opaque_pct": round(opaque_pct, 1),
            "status": status,
        })
        layer_tiles.append(
            fit_tile(
                rgba,
                tile_w,
                tile_h,
                f"{lf.stem} ({orig_mode})",
                f"alpha0: {trans_pct:.1f}% | {status}",
            )
        )

    src_arr = np.asarray(src.convert("RGB"), dtype=np.float32)
    comp_arr = np.asarray(composite.convert("RGB"), dtype=np.float32)
    mae = float(np.mean(np.abs(src_arr - comp_arr)))

    tiles.append(
        fit_tile(composite.convert("RGB"), tile_w, tile_h, "RE-COMPOSITED", f"MAE vs source: {mae:.1f}")
    )
    tiles.extend(layer_tiles)

    cols = min(4, len(tiles))
    rows = math.ceil(len(tiles) / cols)
    pad = 16
    cell_h = tiles[0].height
    sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad), (255, 255, 255))
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(tile, (pad + c * (tile_w + pad), pad + r * (cell_h + pad)))

    sheet_path = qa_dir / "layers_sheet.png"
    sheet.save(sheet_path, format="PNG")

    summary = {
        "source_size": [src_w, src_h],
        "composite_mae": round(mae, 2),
        "qa_sheet": str(sheet_path),
        "layers": report,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
