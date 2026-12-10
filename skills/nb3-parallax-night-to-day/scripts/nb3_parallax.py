#!/usr/bin/env python3
"""Gemini Nano Banana 3 CLI for 4-layer parallax heroes:
- generate: create master 16:9 hero scene
- decompose: split one master image into 4 full-canvas pixel-registered layers
- relight: edit an existing layer or scene (e.g. monochrome Night -> colorful Day) keeping exact pixel alignment
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"


def call_nb3(payload: dict, timeout: int = 420) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("GEMINI_API_KEY environment variable is required.")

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
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            print(f"[nb3] OK in {time.time() - t0:.1f}s", file=sys.stderr)
            return body
    except urllib.error.HTTPError as e:
        print(f"[nb3] HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:1200]}", file=sys.stderr)
        raise SystemExit(1)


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


def load_b64(path: Path) -> tuple[str, str]:
    mime = "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    return mime, base64.b64encode(path.read_bytes()).decode("utf-8")


def cmd_generate(args: argparse.Namespace) -> None:
    fmt: dict = {"type": "image", "aspect_ratio": args.aspect, "image_size": args.size, "mime_type": "image/png"}
    if args.background:
        fmt["background"] = args.background
    resp = call_nb3({
        "model": "gemini-nano-banana-3",
        "input": args.prompt,
        "generation_config": {"thinking_level": args.thinking},
        "response_format": fmt,
    })
    imgs = extract_images(resp)
    if not imgs:
        raise SystemExit("No image returned.")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(imgs[0])
    print(f"Saved {out} ({len(imgs[0]) / 1024:.1f} KB)")


def cmd_decompose(args: argparse.Namespace) -> None:
    mime, b64 = load_b64(Path(args.input_image))
    resp = call_nb3({
        "model": "gemini-nano-banana-3",
        "input": [
            {"type": "image", "mime_type": mime, "data": b64},
            {"type": "text", "text": args.prompt},
        ],
        "generation_config": {"thinking_level": args.thinking},
        "response_format": {
            "type": "image",
            "aspect_ratio": args.aspect,
            "image_size": args.size,
            "mime_type": "image/png",
        },
    })
    imgs = extract_images(resp)
    if not imgs:
        raise SystemExit("No layer images returned.")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, data in enumerate(imgs):
        p = out_dir / f"{args.prefix}_{i}.png"
        p.write_bytes(data)
        print(f"Saved {p} ({len(data) / 1024:.1f} KB)")


def cmd_relight(args: argparse.Namespace) -> None:
    mime, b64 = load_b64(Path(args.input_image))
    fmt: dict = {"type": "image", "aspect_ratio": args.aspect, "image_size": args.size, "mime_type": "image/png"}
    if args.background:
        fmt["background"] = args.background
    resp = call_nb3({
        "model": "gemini-nano-banana-3",
        "input": [
            {"type": "image", "mime_type": mime, "data": b64},
            {"type": "text", "text": args.prompt},
        ],
        "generation_config": {"thinking_level": args.thinking},
        "response_format": fmt,
    })
    imgs = extract_images(resp)
    if not imgs:
        raise SystemExit("No relit image returned.")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(imgs[0])
    print(f"Saved {out} ({len(imgs[0]) / 1024:.1f} KB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--prompt", required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--aspect", default="16:9")
    g.add_argument("--size", default="2K")
    g.add_argument("--background", default="")
    g.add_argument("--thinking", default="high")
    g.set_defaults(func=cmd_generate)

    d = sub.add_parser("decompose")
    d.add_argument("--input-image", required=True)
    d.add_argument("--prompt", required=True)
    d.add_argument("--out-dir", required=True)
    d.add_argument("--prefix", default="layer")
    d.add_argument("--aspect", default="16:9")
    d.add_argument("--size", default="2K")
    d.add_argument("--thinking", default="high")
    d.set_defaults(func=cmd_decompose)

    r = sub.add_parser("relight")
    r.add_argument("--input-image", required=True)
    r.add_argument("--prompt", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--aspect", default="16:9")
    r.add_argument("--size", default="2K")
    r.add_argument("--background", default="transparent")
    r.add_argument("--thinking", default="high")
    r.set_defaults(func=cmd_relight)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
