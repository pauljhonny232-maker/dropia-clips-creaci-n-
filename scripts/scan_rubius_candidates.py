#!/usr/bin/env python3
"""Transcribe and create visual review sheets for 19 candidate Twitch ranges."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CUT_FRAMES = (8, 37.5, 67)
TILE_W, TILE_H, LABEL_H = 320, 180, 30


def run(cmd):
    return subprocess.run([str(x) for x in cmd], check=True, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def extract_frame(ffmpeg: str, source: Path, sec: float, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", f"{sec:.3f}", "-i", source,
         "-frames:v", "1", "-vf", f"scale={TILE_W}:{TILE_H}:flags=lanczos", "-q:v", "4", "-y", output])


def font(size=14):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def make_sheet(records, out: Path, title: str) -> None:
    cols = 3
    rows = len(records)
    cell_h = TILE_H + LABEL_H
    sheet = Image.new("RGB", (cols * TILE_W, rows * cell_h + 42), (20, 22, 28))
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 8), title, fill=(245, 248, 255), font=font(18))
    for row, (clip_no, frames) in enumerate(records):
        y = 42 + row * cell_h
        for col, (sec, frame_path) in enumerate(frames):
            x = col * TILE_W
            image = Image.open(frame_path).convert("RGB")
            sheet.paste(image, (x, y))
            draw.rectangle((x, y + TILE_H, x + TILE_W, y + cell_h), fill=(20, 22, 28))
            draw.text((x + 8, y + TILE_H + 6), f"Clip {clip_no:02} · fuente +{sec:g}s",
                      fill=(230, 238, 250), font=font())
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--fuentes", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path, help="carpeta de resultados")
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--modelo-dir", type=Path, default=Path("/tmp/faster-whisper"))
    a = ap.parse_args()

    from faster_whisper import WhisperModel
    from render_rubius_batch import transcribe, caption_transcript

    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    numbers = sorted(int(item["n"]) for item in plan.get("clips", []))
    if numbers != list(range(1, 20)):
        raise SystemExit(f"el plan debe contener exactamente los clips 01–19; encontré {numbers}")
    frames_dir = a.salida / "frames"
    transcripts_dir = a.salida / "transcripts"
    frames_dir.mkdir(parents=True, exist_ok=True)
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    model = WhisperModel(a.modelo, device="cpu", compute_type="int8", download_root=str(a.modelo_dir))
    records = []
    combined = {
        "vod_id": plan["vod_id"],
        "vod_url": plan["vod_url"],
        "model": f"faster-whisper {a.modelo}",
        "source_duration_s": plan["duracion_segmento_s"],
        "clips": [],
    }
    for item in plan["clips"]:
        n = int(item["n"])
        source = a.fuentes / item["archivo"]
        if not source.is_file():
            raise FileNotFoundError(source)
        print(f"### Clip {n:02}: ASR y frames", flush=True)
        transcript = transcripts_dir / f"clip_{n:02}.json"
        wav = transcripts_dir / f"clip_{n:02}.wav"
        data = transcribe(source, wav, transcript, model, a.ffmpeg)
        text = caption_transcript(data, start=0, end=75)
        (transcripts_dir / f"clip_{n:02}.txt").write_text(text + "\n", encoding="utf-8")
        frame_rows = []
        for sec in CUT_FRAMES:
            frame = frames_dir / f"clip_{n:02}_{str(sec).replace('.', '_')}.jpg"
            extract_frame(a.ffmpeg, source, sec, frame)
            frame_rows.append({"source_second": sec, "file": str(frame.relative_to(a.salida))})
        record = {
            **item,
            "source_file": item["archivo"],
            "source_bytes": source.stat().st_size,
            "transcript": data,
            "transcript_text": text,
            "frames": frame_rows,
        }
        combined["clips"].append(record)
        records.append((n, [(sec, frames_dir / f"clip_{n:02}_{str(sec).replace('.', '_')}.jpg") for sec in CUT_FRAMES]))
    combined_path = a.salida / "rubius_01_19_scan.json"
    combined_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    for i, subset in enumerate((records[:7], records[7:14], records[14:]), 1):
        first = subset[0][0]
        last = subset[-1][0]
        make_sheet(subset, a.salida / f"rubius_01_19_preview_{i}.jpg",
                   f"Rubius VOD 2946312362 · revisión clips {first:02}–{last:02}")
    print(f"Revisión lista: {combined_path}", flush=True)


if __name__ == "__main__":
    main()
