#!/usr/bin/env python3
"""Initialize a timestamped 2.5D parallax reel workspace and trim solid outer borders."""
from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

CANONICAL_RATIOS: list[tuple[str, float]] = [
    ("9:16", 9 / 16),
    ("2:3", 2 / 3),
    ("3:4", 3 / 4),
    ("1:1", 1.0),
    ("4:3", 4 / 3),
    ("3:2", 3 / 2),
    ("16:9", 16 / 9),
]


def nearest_aspect_ratio(width: int, height: int) -> str:
    target = width / max(height, 1)
    return min(CANONICAL_RATIOS, key=lambda item: abs(item[1] - target))[0]


def trim_uniform_border(img: Image.Image, tolerance: float = 12.0, max_crop_frac: float = 0.12) -> tuple[Image.Image, bool]:
    """Strip solid-color outer letterboxing or frame borders without clipping real artwork."""
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    if h < 64 or w < 64:
        return img, False

    corners = np.stack([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]], axis=0)
    if np.max(np.std(corners, axis=0)) > 14.0:
        return img, False

    border_color = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb - border_color, axis=2)

    row_is_border = np.mean(dist < tolerance, axis=1) > 0.96
    col_is_border = np.mean(dist < tolerance, axis=0) > 0.96

    top = 0
    while top < int(h * max_crop_frac) and row_is_border[top]:
        top += 1
    bottom = h
    while bottom > h - int(h * max_crop_frac) and row_is_border[bottom - 1]:
        bottom -= 1
    left = 0
    while left < int(w * max_crop_frac) and col_is_border[left]:
        left += 1
    right = w
    while right > w - int(w * max_crop_frac) and col_is_border[right - 1]:
        right -= 1

    if top == 0 and bottom == h and left == 0 and right == w:
        return img, False
    if (right - left) < int(w * 0.75) or (bottom - top) < int(h * 0.75):
        return img, False
    return img.crop((left, top, right, bottom)), True


def sanitize_slug(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip().lower()).strip("-")
    return cleaned[:48] if cleaned else "scene"


def main() -> None:
    ap = argparse.ArgumentParser(description="Initialize a 2.5D parallax task directory.")
    ap.add_argument("--image", required=True, help="Input image path")
    ap.add_argument("--base-dir", default="./reels", help="Parent directory for task workspaces")
    ap.add_argument("--slug", default="", help="Optional short scene label appended to timestamp")
    ap.add_argument("--task-dir", default="", help="Optional explicit task directory path")
    ap.add_argument("--no-trim", action="store_true", help="Disable automatic uniform border trimming")
    args = ap.parse_args()

    src = Path(args.image).expanduser().resolve()
    if not src.is_file():
        raise SystemExit(f"Input image not found: {src}")

    if args.task_dir:
        task_dir = Path(args.task_dir).expanduser().resolve()
    else:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{sanitize_slug(args.slug)}" if args.slug else ""
        task_dir = Path(args.base_dir).expanduser().resolve() / f"{stamp}{suffix}"

    for sub in ("layers", "qa", "output"):
        (task_dir / sub).mkdir(parents=True, exist_ok=True)

    raw_dest = task_dir / f"source_raw{src.suffix.lower() or '.png'}"
    if src != raw_dest:
        shutil.copy2(src, raw_dest)

    with Image.open(src) as im:
        normalized = ImageOps.exif_transpose(im).convert("RGBA")
        orig_w, orig_h = normalized.size
        if args.no_trim:
            clean, trimmed = normalized, False
        else:
            clean, trimmed = trim_uniform_border(normalized)
        clean_path = task_dir / "source_clean.png"
        clean.save(clean_path, format="PNG")
        clean_w, clean_h = clean.size

    info = {
        "task_dir": str(task_dir),
        "raw_image": str(raw_dest),
        "clean_image": str(clean_path),
        "original_size": [orig_w, orig_h],
        "clean_size": [clean_w, clean_h],
        "border_trimmed": trimmed,
        "aspect_ratio": nearest_aspect_ratio(clean_w, clean_h),
    }
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
