#!/usr/bin/env python3
"""Slice, clean, normalize, and compress a native-alpha NxN sprite sheet to WebP."""
from __future__ import annotations

import argparse
from pathlib import Path
from PIL import Image


def extract_normalized_sheet(
    src: Path,
    grid: int,
    cell_size: int,
    out_path: Path,
    alpha_floor: int,
    quality: int,
) -> None:
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    cw, ch = w / float(grid), h / float(grid)

    cells: list[Image.Image] = []
    bboxes: list[tuple[int, int, int, int] | None] = []
    for r in range(grid):
        for c in range(grid):
            cell = im.crop((int(round(c * cw)), int(round(r * ch)), int(round((c + 1) * cw)), int(round((r + 1) * ch))))
            clean_alpha = cell.getchannel("A").point(lambda p: p if p >= alpha_floor else 0)
            cells.append(cell)
            bboxes.append(clean_alpha.getbbox())

    valid = [b for b in bboxes if b]
    if not valid:
        raise SystemExit("All cells are empty after alpha thresholding.")

    max_dim = max(max(b[2] - b[0], b[3] - b[1]) for b in valid)
    scale = int(cell_size * 0.86) / float(max_dim)
    avg_cy = sum((b[1] + b[3]) / 2.0 for b in valid) / len(valid)

    sheet = Image.new("RGBA", (cell_size * grid, cell_size * grid), (0, 0, 0, 0))
    for idx, (cell, bbox) in enumerate(zip(cells, bboxes)):
        if not bbox:
            continue
        r, c = divmod(idx, grid)
        cropped = cell.crop(bbox)
        nw = max(1, int(round(cropped.width * scale)))
        nh = max(1, int(round(cropped.height * scale)))
        resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

        orig_cy = (bbox[1] + bbox[3]) / 2.0
        dy = max(-8, min(8, int(round((orig_cy - avg_cy) * scale * 0.45))))

        px = c * cell_size + (cell_size - nw) // 2
        py = r * cell_size + (cell_size - nh) // 2 + dy
        px = max(c * cell_size + 2, min((c + 1) * cell_size - nw - 2, px))
        py = max(r * cell_size + 2, min((r + 1) * cell_size - nh - 2, py))
        sheet.paste(resized, (px, py), resized)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "WEBP", quality=quality, method=6)
    print(f"Saved {out_path} ({sheet.width}x{sheet.height}, {out_path.stat().st_size / 1024:.1f} KB)")


def extract_individual(
    src: Path,
    grid: int,
    cell_size: int,
    out_dir: Path,
    alpha_floor: int,
    quality: int,
) -> None:
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    cw, ch = w / float(grid), h / float(grid)
    out_dir.mkdir(parents=True, exist_ok=True)

    pad = 4
    inner = cell_size - 12
    for idx in range(grid * grid):
        r, c = divmod(idx, grid)
        cell = im.crop((int(round(c * cw)), int(round(r * ch)), int(round((c + 1) * cw)), int(round((r + 1) * ch))))
        clean_alpha = cell.getchannel("A").point(lambda p: p if p >= alpha_floor else 0)
        bbox = clean_alpha.getbbox()
        if not bbox:
            continue
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(cell.width, bbox[2] + pad)
        y1 = min(cell.height, bbox[3] + pad)
        cropped = cell.crop((x0, y0, x1, y1))
        cropped.thumbnail((inner, inner), Image.Resampling.LANCZOS)

        canvas = Image.new("RGBA", (cell_size, cell_size), (0, 0, 0, 0))
        canvas.paste(cropped, ((cell_size - cropped.width) // 2, (cell_size - cropped.height) // 2), cropped)
        out_file = out_dir / f"{idx + 1:02d}.webp"
        canvas.save(out_file, "WEBP", quality=quality, method=6)
        print(f"Saved {out_file} ({out_file.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract and normalize a Nano Banana 3 transparent sprite sheet.")
    ap.add_argument("input", help="Raw RGBA PNG sprite sheet")
    ap.add_argument("--mode", choices=["sheet", "individual"], default="sheet")
    ap.add_argument("--grid", type=int, default=3, help="Grid size N for NxN sheet (3 or 4)")
    ap.add_argument("--cell-size", type=int, default=256, help="Output cell size in px (default: 256)")
    ap.add_argument("--alpha-floor", type=int, default=12, help="Alpha threshold for bounding-box cleanup")
    ap.add_argument("--quality", type=int, default=92, help="WebP quality (default: 92)")
    ap.add_argument("--out", help="Output WebP path for --mode sheet")
    ap.add_argument("--out-dir", help="Output directory for --mode individual")
    args = ap.parse_args()

    src = Path(args.input)
    if args.mode == "sheet":
        if not args.out:
            raise SystemExit("--out is required for --mode sheet")
        extract_normalized_sheet(src, args.grid, args.cell_size, Path(args.out), args.alpha_floor, args.quality)
    else:
        if not args.out_dir:
            raise SystemExit("--out-dir is required for --mode individual")
        extract_individual(src, args.grid, args.cell_size, Path(args.out_dir), args.alpha_floor, args.quality)


if __name__ == "__main__":
    main()
