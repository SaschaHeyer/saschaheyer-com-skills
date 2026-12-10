#!/usr/bin/env python3
"""Generate a native-alpha RGBA sprite sheet with Gemini Nano Banana 3."""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"


def encode_reference_png(path: Path, max_side: int = 1024) -> str:
    im = Image.open(path).convert("RGBA")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def extract_images(resp: dict) -> list[bytes]:
    out: list[bytes] = []
    for step in resp.get("steps") or []:
        if step.get("type") == "model_output":
            for item in step.get("content") or []:
                if item.get("type") == "image" and item.get("data"):
                    out.append(base64.b64decode(item["data"]))
    if not out:
        for item in resp.get("outputs") or []:
            if item.get("type") == "image" and item.get("data"):
                out.append(base64.b64decode(item["data"]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a transparent RGBA sprite sheet with Nano Banana 3.")
    ap.add_argument("--ref", help="Optional reference image path to lock art style and character proportions")
    ap.add_argument("--prompt", help="Prompt text")
    ap.add_argument("--prompt-file", help="Read prompt text from a file")
    ap.add_argument("--out", required=True, help="Output RGBA PNG path")
    ap.add_argument("--aspect", default="1:1", help="Aspect ratio (default: 1:1)")
    ap.add_argument("--size", default="1K", choices=["1K", "2K"], help="Output resolution (default: 1K)")
    ap.add_argument("--thinking", default="high", choices=["low", "medium", "high"], help="Thinking level")
    args = ap.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY environment variable is required.")

    prompt = Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file else (args.prompt or "")
    if not prompt.strip():
        raise SystemExit("Provide --prompt or --prompt-file.")

    inputs: list[dict] = []
    if args.ref:
        inputs.append({"type": "image", "mime_type": "image/png", "data": encode_reference_png(Path(args.ref))})
    inputs.append({"type": "text", "text": prompt})

    payload = {
        "model": "gemini-nano-banana-3",
        "input": inputs,
        "generation_config": {"thinking_level": args.thinking},
        "response_format": {
            "type": "image",
            "aspect_ratio": args.aspect,
            "image_size": args.size,
            "mime_type": "image/png",
            "background": "transparent",
        },
    }

    t0 = time.time()
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": API_REVISION,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=360) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:1200]}", file=sys.stderr)
        raise SystemExit(1)

    imgs = extract_images(body)
    if not imgs:
        raise SystemExit("No image returned: " + json.dumps(body)[:1200])

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(imgs[0])
    im = Image.open(out_path)
    print(f"Saved {out_path} ({im.size[0]}x{im.size[1]} {im.mode}, {out_path.stat().st_size / 1024:.1f} KB) in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
