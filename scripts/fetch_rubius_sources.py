#!/usr/bin/env python3
"""Download and audio-check the 19 bounded candidate ranges from the Rubius VOD."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VOD = "https://www.twitch.tv/videos/2946312362"


def run(cmd, *, text=True):
    return subprocess.run([str(x) for x in cmd], capture_output=True, text=text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--formato", default="1080p60")
    ap.add_argument("--url", default=VOD)
    a = ap.parse_args()
    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    a.salida.mkdir(parents=True, exist_ok=True)
    failures = []
    for item in plan["clips"]:
        n = int(item["n"])
        template = a.salida / f"fuente_{n:02}.%(ext)s"
        log_path = a.salida / f"fuente_{n:02}.download.log"
        cmd = [
            "yt-dlp", "--ffmpeg-location", a.ffmpeg, "--no-warnings", "--no-progress",
            "--retries", "5", "--fragment-retries", "5", "--file-access-retries", "3",
            "-f", a.formato,
            "--download-sections", f"*{item['inicio']}-{item['fin']}",
            "--force-keyframes-at-cuts", "--merge-output-format", "mp4",
            "-o", template, a.url,
        ]
        print(f"\n### Bajando #{n:02}: {item['inicio_hms']}–{item['fin_hms']}", flush=True)
        result = run(cmd)
        log_path.write_text((result.stdout or "") + (result.stderr or ""), encoding="utf-8")
        if result.returncode != 0:
            failures.append(n)
            print(f"ERROR descarga #{n:02}; log: {log_path}", file=sys.stderr, flush=True)
            print((result.stderr or result.stdout or "")[-2500:], file=sys.stderr, flush=True)
            continue
        candidates = sorted(a.salida.glob(f"fuente_{n:02}.*"))
        candidates = [p for p in candidates if p.suffix.lower() in {".mp4", ".mkv", ".mov"}]
        if not candidates:
            failures.append(n)
            print(f"ERROR: yt-dlp no produjo video para #{n:02}", file=sys.stderr, flush=True)
            continue
        source = candidates[-1]
        if source.stat().st_size < 1_000_000:
            failures.append(n)
            print(f"ERROR: archivo demasiado pequeño para #{n:02}: {source.stat().st_size}", file=sys.stderr, flush=True)
            continue
        audio_log = a.salida / f"fuente_{n:02}.volume.log"
        audio = run([a.ffmpeg, "-hide_banner", "-i", source, "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-"])
        audio_log.write_text((audio.stdout or "") + (audio.stderr or ""), encoding="utf-8")
        if audio.returncode != 0:
            failures.append(n)
            print(f"ERROR validando audio #{n:02}; log: {audio_log}", file=sys.stderr, flush=True)
            continue
        loudness = re.search(r"mean_volume:\s*(-?inf|[-\d.]+)\s*dB", audio_log.read_text(encoding="utf-8"), re.I)
        if not loudness or loudness.group(1).lower() == "-inf" or float(loudness.group(1)) <= -90:
            failures.append(n)
            print(f"ERROR: audio silencioso en #{n:02}; log: {audio_log}", file=sys.stderr, flush=True)
            continue
        print(f"OK #{n:02}: {source.stat().st_size:,} bytes, mean_volume {loudness.group(1)} dB", flush=True)
    if failures:
        raise SystemExit("Fallaron segmentos: " + ", ".join(f"{n:02}" for n in failures))
    print(f"Fuentes verificadas: {len(plan['clips'])} segmentos en {a.salida}", flush=True)


if __name__ == "__main__":
    main()
