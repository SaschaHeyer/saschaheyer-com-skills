#!/usr/bin/env bash
# Compress raw 2K parallax PNG layers into 1920px-wide WebP assets.
# Usage: ./compress_layers.sh <src_dir> <out_dir> [prefix] [quality]
set -euo pipefail

SRC_DIR="${1:?Usage: compress_layers.sh <src_dir> <out_dir> [prefix] [quality]}"
OUT_DIR="${2:?Usage: compress_layers.sh <src_dir> <out_dir> [prefix] [quality]}"
PREFIX="${3:-layer}"
QUALITY="${4:-84}"

mkdir -p "$OUT_DIR"
for i in 0 1 2 3; do
  IN_FILE="${SRC_DIR}/${PREFIX}_${i}.png"
  OUT_FILE="${OUT_DIR}/layer_${i}.webp"
  if [ ! -f "$IN_FILE" ]; then
    echo "Missing ${IN_FILE}" >&2
    exit 1
  fi
  cwebp -quiet -q "$QUALITY" -resize 1920 0 "$IN_FILE" -o "$OUT_FILE"
  ls -lh "$OUT_FILE"
done
