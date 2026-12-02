#!/usr/bin/env python3
"""Create compact contact sheets from rendered Rubius finals for visual QA."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TIMES = (8, 30, 52)
TILE_W, TILE_H, LABEL_H = 320, 569, 30


def run(cmd):
    subprocess.run([str(x) for x in cmd], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def load_font(size=15):
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def frame(ffmpeg: str, video: Path, second: int, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", str(second), "-i", video,
         "-frames:v", "1", "-vf", f"scale={TILE_W}:{TILE_H}:flags=lanczos", "-q:v", "4", "-y", path])


def sheet(records, output: Path, label: str) -> None:
    columns = len(TIMES)
    row_h = TILE_H + LABEL_H
    image = Image.new("RGB", (columns * TILE_W, 42 + len(records) * row_h), (20, 22, 28))
    draw = ImageDraw.Draw(image)
    draw.text((10, 8), label, fill=(245, 248, 255), font=load_font(18))
    for row, (number, frames) in enumerate(records):
        y = 42 + row * row_h
        for col, (second, file) in enumerate(frames):
            x = col * TILE_W
            image.paste(Image.open(file).convert("RGB"), (x, y))
            draw.rectangle((x, y + TILE_H, x + TILE_W, y + row_h), fill=(20, 22, 28))
            draw.text((x + 8, y + TILE_H + 6), f"Final {number:02} · {second}s",
                      fill=(230, 238, 250), font=load_font())
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, quality=88, optimize=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--videos", required=True, type=Path)
    parser.add_argument("--salida", required=True, type=Path)
    parser.add_argument("--ffmpeg", required=True)
    args = parser.parse_args()

    paths = sorted(args.videos.glob("Rubius_Final_Clip*_1440x2560_60fps.mp4"))
    numbers = []
    for path in paths:
        match = re.fullmatch(r"Rubius_Final_Clip(\d{2})_1440x2560_60fps\.mp4", path.name)
        if match:
            numbers.append((int(match.group(1)), path))
    if [n for n, _ in numbers] != list(range(1, 20)):
        raise SystemExit(f"se esperaban los finales 01–19; encontré {[n for n, _ in numbers]}")

    records = []
    frame_dir = args.salida / "frames"
    for number, video in numbers:
        row = []
        for second in TIMES:
            target = frame_dir / f"clip_{number:02}_{second}.jpg"
            frame(args.ffmpeg, video, second, target)
            row.append((second, target))
        records.append((number, row))
    for index in range(0, len(records), 5):
        chunk = records[index:index + 5]
        first, last = chunk[0][0], chunk[-1][0]
        output = args.salida / f"rubius_01_19_final_preview_{first:02}_{last:02}.jpg"
        sheet(chunk, output, f"Rubius GTA 6 · finales {first:02}–{last:02} · 8 / 30 / 52 s")
        print(output, flush=True)


if __name__ == "__main__":
    main()
