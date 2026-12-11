#!/usr/bin/env python3
"""Extract pixel-locked native RGBA depth layers using Gemini Nano Banana 3 Interactions API."""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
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


def encode_png_b64(path: Path) -> str:
    with Image.open(path) as im:
        buf = io.BytesIO()
        im.convert("RGBA").save(buf, format="PNG")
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


def call_nb3(api_key: str, payload: dict, timeout: int = 420) -> dict:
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
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_single_layer(
    api_key: str,
    ref_b64: str,
    layer: dict,
    aspect_ratio: str,
    image_size: str,
    thinking_level: str,
    out_dir: Path,
) -> tuple[str, str]:
    layer_id = str(layer["id"])
    transparent = bool(layer.get("transparent", layer_id.upper() != "L1"))
    fmt: dict = {
        "type": "image",
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
        "mime_type": "image/png",
    }
    if transparent:
        fmt["background"] = "transparent"

    payload = {
        "model": "gemini-nano-banana-3",
        "input": [
            {"type": "image", "mime_type": "image/png", "data": ref_b64},
            {"type": "text", "text": str(layer["prompt"])},
        ],
        "generation_config": {"thinking_level": thinking_level},
        "response_format": fmt,
    }
    t0 = time.time()
    body = call_nb3(api_key, payload)
    imgs = extract_images(body)
    if not imgs:
        raise RuntimeError(f"No image returned for {layer_id}")

    out_path = out_dir / f"{layer_id}.png"
    out_path.write_bytes(imgs[0])
    with Image.open(out_path) as im:
        summary = f"{im.size[0]}x{im.size[1]} {im.mode} ({out_path.stat().st_size / 1024:.1f} KB, {time.time() - t0:.1f}s)"
    return layer_id, summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Run batched Nano Banana 3 RGBA layer extraction from prompts.json.")
    ap.add_argument("--task-dir", required=True, help="Task workspace containing source_clean.png and prompts.json")
    ap.add_argument("--size", default="2K", choices=["1K", "2K"], help="Output resolution tier")
    ap.add_argument("--thinking", default="high", choices=["low", "medium", "high"], help="Thinking level")
    ap.add_argument("--workers", type=int, default=3, help="Max concurrent requests (capped at 3)")
    ap.add_argument("--only", default="", help="Optional comma-separated layer IDs to regenerate, e.g. L2,L4")
    args = ap.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY environment variable is required.")

    task_dir = Path(args.task_dir).expanduser().resolve()
    manifest_path = task_dir / "prompts.json"
    clean_path = task_dir / "source_clean.png"
    layers_dir = task_dir / "layers"
    layers_dir.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    aspect_ratio = str(manifest.get("aspect_ratio", "9:16"))
    layers = list(manifest.get("layers") or [])
    if args.only.strip():
        wanted = {x.strip().upper() for x in args.only.split(",") if x.strip()}
        layers = [l for l in layers if str(l["id"]).upper() in wanted]

    if not layers:
        raise SystemExit("No layers selected in prompts.json.")

    max_workers = max(1, min(3, args.workers))
    ref_b64 = encode_png_b64(clean_path)

    for start in range(0, len(layers), max_workers):
        batch = layers[start : start + max_workers]
        batch_ids = [l["id"] for l in batch]
        print(f"Batch {batch_ids} (max {max_workers} concurrent)...", file=sys.stderr)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(batch)) as pool:
            futs = {
                pool.submit(
                    generate_single_layer,
                    api_key,
                    ref_b64,
                    layer,
                    aspect_ratio,
                    args.size,
                    args.thinking,
                    layers_dir,
                ): layer["id"]
                for layer in batch
            }
            for fut in concurrent.futures.as_completed(futs):
                lid = futs[fut]
                try:
                    _, info = fut.result()
                    print(f"  [OK] {lid}: {info}")
                except urllib.error.HTTPError as e:
                    msg = e.read().decode("utf-8", errors="replace")[:400]
                    print(f"  [HTTP {e.code}] {lid}: {msg}", file=sys.stderr)
                    if e.code in (429, 503):
                        raise SystemExit(f"Rate/capacity limit hit on {lid}. Stopping early.")
                    raise
                except Exception as e:
                    print(f"  [ERR] {lid}: {e}", file=sys.stderr)
                    raise


if __name__ == "__main__":
    main()
