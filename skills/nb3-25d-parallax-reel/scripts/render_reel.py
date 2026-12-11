#!/usr/bin/env python3
"""Render a 60fps true-perspective 2.5D parallax MP4 reel from RGBA depth layers."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

PRESETS: dict[str, dict[str, float]] = {
    "low": {
        "amp_x": 22.0,
        "amp_y": 7.0,
        "dolly_z": 34.0,
        "yaw_deg": -0.85,
        "pitch_deg": 0.35,
        "base_zoom": 1.10,
    },
    "medium": {
        "amp_x": 42.0,
        "amp_y": 13.0,
        "dolly_z": 64.0,
        "yaw_deg": -1.45,
        "pitch_deg": 0.55,
        "base_zoom": 1.15,
    },
    "high": {
        "amp_x": 64.0,
        "amp_y": 20.0,
        "dolly_z": 96.0,
        "yaw_deg": -2.10,
        "pitch_deg": 0.75,
        "base_zoom": 1.22,
    },
}


def build_rotation_matrix(yaw_rad: float, pitch_rad: float) -> np.ndarray:
    cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
    cp, sp = math.cos(pitch_rad), math.sin(pitch_rad)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float64)
    return rx @ ry


def compute_layer_homography(
    out_w: int,
    out_h: int,
    focal: float,
    z_plane: float,
    cam_x: float,
    cam_y: float,
    cam_z: float,
    yaw_deg: float,
    pitch_deg: float,
    base_zoom: float,
    bob_x: float,
    bob_y: float,
    rot_deg: float,
    rot_pivot: tuple[float, float],
) -> np.ndarray:
    """Compute a 3x3 pinhole perspective homography mapping source plane pixels to output pixels."""
    cx, cy = out_w * 0.5, out_h * 0.5
    z_eff = max(120.0, z_plane - cam_z)
    scale = (z_plane / z_eff) * base_zoom

    # Pre-transform in layer plane: local micro-rotation + bob around pivot
    px, py = rot_pivot[0] * out_w, rot_pivot[1] * out_h
    theta = math.radians(rot_deg)
    ct, st = math.cos(theta), math.sin(theta)
    m_local = np.array(
        [
            [ct, -st, px - ct * px + st * py + bob_x],
            [st, ct, py - st * px - ct * py + bob_y],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )

    # Parallax shift inversely proportional to plane depth Z
    shift_x = -cam_x * (focal / z_eff)
    shift_y = -cam_y * (focal / z_eff)

    # Scale + translate around image center
    m_proj = np.array(
        [
            [scale, 0.0, cx * (1.0 - scale) + shift_x],
            [0.0, scale, cy * (1.0 - scale) + shift_y],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )

    # Pure camera rotation homography K * R * K^-1
    k = np.array([[focal, 0.0, cx], [0.0, focal, cy], [0.0, 0.0, 1.0]], dtype=np.float64)
    k_inv = np.linalg.inv(k)
    r = build_rotation_matrix(math.radians(yaw_deg), math.radians(pitch_deg))
    h_rot = k @ r @ k_inv

    h_total = h_rot @ m_proj @ m_local
    return h_total / h_total[2, 2]


def make_vignette_mask(w: int, h: int, strength: float) -> np.ndarray:
    if strength <= 0.0:
        return np.ones((h, w, 1), dtype=np.float32)
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = np.clip(xx * xx + yy * yy, 0.0, 2.0)
    mask = np.clip(1.0 - strength * (r2 * 0.55), 0.55, 1.0)
    return mask[..., None]


class ParticleField:
    """Seamless-loop 3D atmospheric particle overlay rendered per frame."""

    def __init__(self, fx_cfg: dict, w: int, h: int) -> None:
        self.kind = str(fx_cfg.get("type", "none")).lower()
        self.count = int(fx_cfg.get("count", 36))
        self.w = w
        self.h = h
        if self.kind in ("none", "") or self.count <= 0:
            self.active = False
            return
        self.active = True
        rng = np.random.default_rng(int(fx_cfg.get("seed", 42)))
        self.x0 = rng.uniform(0.0, w, self.count)
        self.y0 = rng.uniform(0.0, h, self.count)
        self.depth = rng.uniform(0.35, 1.0, self.count)
        self.phase = rng.uniform(0.0, 2.0 * math.pi, self.count)
        self.size = rng.uniform(1.5, 4.5, self.count) * self.depth
        self.cycles_y = rng.integers(1, 3, self.count).astype(np.float64)
        self.cycles_x = rng.choice([-1.0, 1.0], self.count)

    def draw(self, frame_bgr: np.ndarray, progress: float, cam_x: float) -> np.ndarray:
        if not self.active:
            return frame_bgr
        overlay = frame_bgr.copy()
        tau = 2.0 * math.pi * progress
        h, w = self.h, self.w

        if self.kind == "rain":
            for i in range(self.count):
                d = self.depth[i]
                px = (self.x0[i] - progress * w * 0.14 * self.cycles_y[i] - cam_x * d * 0.9) % w
                py = (self.y0[i] + progress * h * (2.0 + self.cycles_y[i])) % h
                length = int(18 + 26 * d)
                dx = int(-length * 0.14)
                color = (235, 228, 220)
                cv2.line(overlay, (int(px), int(py)), (int(px + dx), int(py + length)), color, 1, cv2.LINE_AA)
            return cv2.addWeighted(overlay, 0.34, frame_bgr, 0.66, 0.0)

        if self.kind in ("embers", "fireflies", "fairy_motes", "stars", "stardust", "snow", "bubbles"):
            glow = np.zeros_like(frame_bgr, dtype=np.uint8)
            for i in range(self.count):
                d = self.depth[i]
                if self.kind == "snow":
                    px = (self.x0[i] + math.sin(tau + self.phase[i]) * 28.0 * d - cam_x * d * 0.7) % w
                    py = (self.y0[i] + progress * h * self.cycles_y[i]) % h
                    color = (248, 245, 240)
                    rad = max(1, int(self.size[i] * 1.05))
                elif self.kind == "embers":
                    px = (self.x0[i] + math.sin(tau + self.phase[i]) * 24.0 * d - cam_x * d * 0.6) % w
                    py = (self.y0[i] - progress * h * 0.5 * self.cycles_y[i]) % h
                    color = (90, 175, 255)
                    rad = max(1, int(self.size[i] * 0.95))
                elif self.kind == "bubbles":
                    px = (self.x0[i] + math.sin(tau * 2.0 + self.phase[i]) * 18.0 * d - cam_x * d * 0.7) % w
                    py = (self.y0[i] - progress * h * 0.5 * self.cycles_y[i]) % h
                    color = (255, 235, 195)
                    rad = max(2, int(self.size[i] * 1.1))
                elif self.kind in ("stars", "stardust"):
                    px = (self.x0[i] + math.sin(tau + self.phase[i]) * 14.0 * d - cam_x * d * 0.75) % w
                    py = (self.y0[i] + math.cos(tau + self.phase[i]) * 14.0 * d) % h
                    color = (255, 238, 200)
                    rad = max(1, int(self.size[i] * 0.85))
                else:  # fireflies / fairy_motes
                    px = (self.x0[i] + math.sin(tau + self.phase[i]) * 30.0 * d - cam_x * d * 0.7) % w
                    py = (self.y0[i] + math.cos(tau + self.phase[i]) * 22.0 * d) % h
                    color = (150, 235, 255)
                    rad = max(2, int(self.size[i] * 1.0))

                twinkle = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(tau * 2.0 + self.phase[i]))
                c = tuple(int(v * twinkle) for v in color)
                cv2.circle(glow, (int(px), int(py)), rad, c, -1, cv2.LINE_AA)

            blurred = cv2.GaussianBlur(glow, (0, 0), sigmaX=3.0)
            out = cv2.add(frame_bgr, blurred)
            out = cv2.add(out, (glow * 0.65).astype(np.uint8))
            return out

        return frame_bgr


def load_layer_rgba(path: Path, out_w: int, out_h: int, blur_sigma: float) -> tuple[np.ndarray, np.ndarray]:
    """Load RGBA layer resized cleanly to cover (out_w, out_h) and return (bgr_float, alpha_float)."""
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        # Scale with aspect-preserving cover fit so target dimensions are filled cleanly
        sw, sh = rgba.size
        scale = max(out_w / sw, out_h / sh)
        nw, nh = int(round(sw * scale)), int(round(sh * scale))
        resized = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - out_w) // 2
        top = (nh - out_h) // 2
        cropped = resized.crop((left, top, left + out_w, top + out_h))
        arr = np.asarray(cropped, dtype=np.uint8)

    bgr = cv2.cvtColor(arr[..., :3], cv2.COLOR_RGB2BGR).astype(np.float32)
    alpha = (arr[..., 3].astype(np.float32) / 255.0)[..., None]

    # Clean tiny stray alpha dust on transparent layers
    if np.mean(alpha < 0.05) > 0.05:
        alpha = np.where(alpha < 0.03, 0.0, alpha)

    if blur_sigma > 0.0:
        bgr = cv2.GaussianBlur(bgr, (0, 0), sigmaX=blur_sigma, sigmaY=blur_sigma)
        if np.mean(alpha < 0.99) > 0.01:
            alpha = cv2.GaussianBlur(alpha, (0, 0), sigmaX=blur_sigma, sigmaY=blur_sigma)[..., None]

    return bgr, alpha


def save_keyframes_sheet(frames_rgb: list[tuple[str, np.ndarray]], out_path: Path) -> None:
    if not frames_rgb:
        return
    tile_w = 340
    h0, w0 = frames_rgb[0][1].shape[:2]
    tile_h = int(round(tile_w * h0 / w0))
    header_h = 34
    pad = 14
    total_w = len(frames_rgb) * tile_w + (len(frames_rgb) + 1) * pad
    total_h = tile_h + header_h + 2 * pad
    sheet = Image.new("RGB", (total_w, total_h), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, rgb) in enumerate(frames_rgb):
        x = pad + idx * (tile_w + pad)
        y = pad
        draw.rectangle([x, y, x + tile_w - 1, y + header_h - 1], fill=(242, 242, 238))
        draw.text((x + 10, y + 9), label, fill=(17, 17, 17))
        thumb = Image.fromarray(rgb).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x, y + header_h))
        draw.rectangle([x, y, x + tile_w - 1, y + header_h + tile_h - 1], outline=(210, 210, 206), width=1)

    sheet.save(out_path, format="PNG")


def main() -> None:
    ap = argparse.ArgumentParser(description="Render 60fps 2.5D parallax reel from scene_config.json.")
    ap.add_argument("--config", required=True, help="Path to scene_config.json")
    ap.add_argument("--web-copy", action="store_true", help="Also write a compressed web-friendly MP4 copy")
    ap.add_argument("--web-height", type=int, default=960, help="Height of optional web copy (default: 960)")
    args = ap.parse_args()

    cfg_path = Path(args.config).expanduser().resolve()
    task_dir = cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    preset_name = str(cfg.get("preset", "medium")).lower()
    cam_defaults = dict(PRESETS.get(preset_name, PRESETS["medium"]))
    cam_cfg = {**cam_defaults, **(cfg.get("camera") or {})}

    out_w = int(cfg.get("width", 1080))
    out_h = int(cfg.get("height", 1920))
    fps = int(cfg.get("fps", 60))
    duration = float(cfg.get("duration", 6.0))
    focal = float(cfg.get("focal_length", 1450.0))
    base_zoom = float(cfg.get("base_zoom", cam_cfg.get("base_zoom", 1.15)))
    vignette_strength = float(cfg.get("vignette", 0.14))
    total_frames = max(1, int(round(fps * duration)))

    layers_dir = task_dir / "layers"
    qa_dir = task_dir / "qa"
    out_dir = task_dir / "output"
    qa_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / str(cfg.get("output_name", "reel_60fps.mp4"))

    ffmpeg_bin = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not Path(ffmpeg_bin).exists():
        raise SystemExit("ffmpeg not found on PATH or /opt/homebrew/bin/ffmpeg")

    loaded_layers: list[dict] = []
    for lcfg in cfg.get("layers") or []:
        lpath = layers_dir / str(lcfg["file"])
        if not lpath.is_file():
            raise SystemExit(f"Missing layer image: {lpath}")
        bgr, alpha = load_layer_rgba(lpath, out_w, out_h, float(lcfg.get("blur_sigma", 0.0)))
        loaded_layers.append({
            "bgr": bgr,
            "alpha": alpha,
            "z": float(lcfg.get("z", 1200.0)),
            "motion": dict(lcfg.get("motion") or {}),
            "is_base": len(loaded_layers) == 0,
        })

    if not loaded_layers:
        raise SystemExit("scene_config.json defines zero layers.")

    vignette = make_vignette_mask(out_w, out_h, vignette_strength)
    particles = ParticleField(cfg.get("fx") or {}, out_w, out_h)

    keyframe_indices = {
        int(round(total_frames * frac)) % total_frames
        for frac in (0.0, 0.25, 0.50, 0.75)
    }
    captured_keyframes: list[tuple[str, np.ndarray]] = []

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{out_w}x{out_h}",
        "-r", str(fps),
        "-i", "-",
        "-an",
        "-vcodec", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "19",
        "-movflags", "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    amp_x = float(cam_cfg["amp_x"])
    amp_y = float(cam_cfg["amp_y"])
    dolly_z = float(cam_cfg["dolly_z"])
    yaw_max = float(cam_cfg["yaw_deg"])
    pitch_max = float(cam_cfg["pitch_deg"])

    # Guard against foreground edge pull-in: ensure base_zoom covers worst-case closest-layer parallax + rotation
    min_z = min(l["z"] for l in loaded_layers)
    worst_shift_x = abs(amp_x) * (focal / max(120.0, min_z))
    worst_shift_y = abs(amp_y) * (focal / max(120.0, min_z))
    rot_pad_x = abs(math.tan(math.radians(yaw_max))) * focal
    min_safe_zoom = 1.0 + 2.0 * max((worst_shift_x + rot_pad_x) / out_w, worst_shift_y / out_h)
    if base_zoom < min_safe_zoom and cfg.get("auto_overscan", True):
        print(
            f"[overscan] Raising base_zoom from {base_zoom:.2f} to {min_safe_zoom:.2f} "
            f"to prevent closest layer (Z={min_z:.0f}) edge pull-in.",
            file=sys.stderr,
        )
        base_zoom = round(min_safe_zoom + 0.02, 3)

    try:
        for f_idx in range(total_frames):
            progress = f_idx / total_frames
            tau = 2.0 * math.pi * progress

            # Smooth seamless-loop figure-8 camera orbit + gentle breathing dolly
            cam_x = amp_x * math.sin(tau)
            cam_y = amp_y * math.sin(2.0 * tau)
            cam_z = dolly_z * (0.5 - 0.5 * math.cos(tau))
            yaw_deg = yaw_max * math.sin(tau)
            pitch_deg = pitch_max * math.sin(2.0 * tau)

            canvas = np.zeros((out_h, out_w, 3), dtype=np.float32)

            for layer in loaded_layers:
                mot = layer["motion"]
                bx = float(mot.get("bob_x", 0.0)) * math.sin(tau * float(mot.get("bob_x_freq", 1.0)) + float(mot.get("phase", 0.0)))
                by = float(mot.get("bob_y", 0.0)) * math.sin(tau * float(mot.get("bob_y_freq", 1.0)) + float(mot.get("phase", 0.0)))
                rdeg = float(mot.get("rot_deg", 0.0)) * math.sin(tau * float(mot.get("rot_freq", 1.0)) + float(mot.get("phase", 0.0)))
                piv = mot.get("rot_pivot", [0.5, 0.5])
                apulse = float(mot.get("alpha_pulse", 0.0))
                alpha_mult = 1.0 + apulse * math.sin(tau * float(mot.get("pulse_freq", 2.0)) + float(mot.get("phase", 0.0)))

                h_mat = compute_layer_homography(
                    out_w=out_w,
                    out_h=out_h,
                    focal=focal,
                    z_plane=layer["z"],
                    cam_x=cam_x,
                    cam_y=cam_y,
                    cam_z=cam_z,
                    yaw_deg=yaw_deg,
                    pitch_deg=pitch_deg,
                    base_zoom=base_zoom,
                    bob_x=bx,
                    bob_y=by,
                    rot_deg=rdeg,
                    rot_pivot=(float(piv[0]), float(piv[1])),
                )

                border_mode = cv2.BORDER_REPLICATE if layer["is_base"] else cv2.BORDER_CONSTANT
                warped_bgr = cv2.warpPerspective(
                    layer["bgr"],
                    h_mat,
                    (out_w, out_h),
                    flags=cv2.INTER_LINEAR,
                    borderMode=border_mode,
                    borderValue=(0.0, 0.0, 0.0),
                )
                if layer["is_base"]:
                    canvas = warped_bgr
                else:
                    warped_a = cv2.warpPerspective(
                        layer["alpha"],
                        h_mat,
                        (out_w, out_h),
                        flags=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT,
                        borderValue=0.0,
                    )
                    if warped_a.ndim == 2:
                        warped_a = warped_a[..., None]
                    if apulse != 0.0:
                        warped_a = np.clip(warped_a * alpha_mult, 0.0, 1.0)
                    canvas = warped_bgr * warped_a + canvas * (1.0 - warped_a)

            canvas *= vignette
            frame_u8 = np.clip(canvas, 0.0, 255.0).astype(np.uint8)
            frame_u8 = particles.draw(frame_u8, progress, cam_x)

            if f_idx in keyframe_indices:
                rgb = cv2.cvtColor(frame_u8, cv2.COLOR_BGR2RGB)
                captured_keyframes.append((f"{f_idx / fps:.1f}s (frame {f_idx})", rgb))

            proc.stdin.write(frame_u8.tobytes())
    finally:
        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            print(stderr_out, file=sys.stderr)
            raise SystemExit(f"ffmpeg exited with code {ret}")

    qa_path = qa_dir / "keyframes_sheet.png"
    save_keyframes_sheet(captured_keyframes, qa_path)

    result = {
        "output_mp4": str(out_mp4),
        "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
        "frames": total_frames,
        "fps": fps,
        "keyframes_sheet": str(qa_path),
    }

    if args.web_copy:
        web_mp4 = out_dir / "reel_web.mp4"
        web_h = args.web_height
        web_w = int(round(web_h * out_w / out_h))
        if web_w % 2 == 1:
            web_w += 1
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i", str(out_mp4),
                "-vf", f"scale={web_w}:{web_h}:flags=lanczos",
                "-r", "30",
                "-vcodec", "libx264",
                "-pix_fmt", "yuv420p",
                "-preset", "slow",
                "-crf", "24",
                "-movflags", "+faststart",
                "-an",
                str(web_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        result["web_mp4"] = str(web_mp4)
        result["web_size_kb"] = round(web_mp4.stat().st_size / 1024, 1)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
