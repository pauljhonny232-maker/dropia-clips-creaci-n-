#!/usr/bin/env python3
"""Fetch high-scoring candidate ranges, skipping Twitch-muted audio windows."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

VOD = "https://www.twitch.tv/videos/2946312362"
VIDEO_SUFFIXES = {".mp4", ".mkv", ".mov"}


def run(cmd):
    return subprocess.run([str(x) for x in cmd], capture_output=True, text=True)


def mean_volume(text: str):
    match = re.search(r"mean_volume:\s*(-?inf|[-\d.]+)\s*dB", text, re.I)
    if not match or match.group(1).lower() == "-inf":
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--formato", default="1080p60")
    ap.add_argument("--url", default=VOD)
    ap.add_argument("--objetivo", type=int, default=19, help="cantidad final de fuentes con audio verificable")
    ap.add_argument("--descargas-por-candidato", type=int, default=2, help="intentos ante errores técnicos")
    a = ap.parse_args()

    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    candidates = plan.get("clips", [])
    if len(candidates) < a.objetivo:
        raise SystemExit(f"el plan tiene {len(candidates)} candidatos; se necesitan al menos {a.objetivo}")
    if a.objetivo != 19:
        raise SystemExit("este lote está configurado para producir exactamente 19 clips")
    a.salida.mkdir(parents=True, exist_ok=True)
    candidate_plan_path = a.plan.with_name("plan_candidatos.json")
    candidate_plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    accepted = []
    discarded = []
    for item in candidates:
        if len(accepted) >= a.objetivo:
            break
        rank = int(item["n"])
        stem = f"candidato_{rank:02}"
        template = a.salida / f"{stem}.%(ext)s"
        download_log = a.salida / f"{stem}.download.log"
        volume_log = a.salida / f"{stem}.volume.log"
        candidate_paths = [p for p in a.salida.glob(f"{stem}.*") if p.suffix.lower() in VIDEO_SUFFIXES]
        for stale in candidate_paths:
            stale.unlink(missing_ok=True)

        chosen_source = None
        level = None
        reason = "fallo de descarga"
        attempts = max(1, a.descargas_por_candidato)
        for attempt in range(1, attempts + 1):
            cmd = [
                "yt-dlp", "--ffmpeg-location", a.ffmpeg, "--no-warnings", "--no-progress",
                "--retries", "5", "--fragment-retries", "5", "--file-access-retries", "3",
                "-f", a.formato,
                "--download-sections", f"*{item['inicio']}-{item['fin']}",
                "--force-keyframes-at-cuts", "--merge-output-format", "mp4", "--remux-video", "mp4",
                "-o", template, a.url,
            ]
            print(f"\n### Candidato rank {rank:02}: {item['inicio_hms']}–{item['fin_hms']} "
                  f"(intento {attempt}/{attempts})", flush=True)
            result = run(cmd)
            with download_log.open("a", encoding="utf-8") as log:
                log.write(f"\n===== intento {attempt} (exit {result.returncode}) =====\n")
                log.write(result.stdout or "")
                log.write(result.stderr or "")
            if result.returncode != 0:
                reason = f"yt-dlp exit {result.returncode}"
                if attempt < attempts:
                    time.sleep(2)
                    continue
                break

            found = sorted(p for p in a.salida.glob(f"{stem}.*") if p.suffix.lower() in VIDEO_SUFFIXES)
            if not found:
                reason = "yt-dlp no produjo un MP4"
                if attempt < attempts:
                    time.sleep(2)
                    continue
                break
            source = found[-1]
            if source.stat().st_size < 1_000_000:
                reason = f"archivo demasiado pequeño ({source.stat().st_size} bytes)"
                source.unlink(missing_ok=True)
                if attempt < attempts:
                    time.sleep(2)
                    continue
                break

            audio = run([a.ffmpeg, "-hide_banner", "-i", source, "-map", "0:a:0",
                         "-af", "volumedetect", "-f", "null", "-"])
            audio_text = (audio.stdout or "") + (audio.stderr or "")
            volume_log.write_text(audio_text, encoding="utf-8")
            if audio.returncode != 0:
                reason = f"ffmpeg audio QA exit {audio.returncode}"
                source.unlink(missing_ok=True)
                if attempt < attempts:
                    time.sleep(2)
                    continue
                break
            level = mean_volume(audio_text)
            if level is None or level <= -90:
                reason = f"VOD silenciado/sin audio (mean_volume={level})"
                source.unlink(missing_ok=True)
                print(f"DESCARTADO rank {rank:02}: {reason}", flush=True)
                break  # Twitch VOD mute is deterministic; retries cannot restore the track.
            chosen_source = source
            break

        if chosen_source is None:
            discarded.append({
                "candidato_n": rank,
                "pico": item.get("pico"),
                "pico_hms": item.get("pico_hms"),
                "puntos_chat": item.get("puntos_chat"),
                "motivo": reason,
            })
            if "silenciado" not in reason:
                print(f"ERROR rank {rank:02}: {reason}; log: {download_log}", file=sys.stderr, flush=True)
            continue

        accepted.append({"candidate": item, "source": chosen_source, "mean_volume_db": round(level, 2)})
        print(f"ACEPTADO rank {rank:02}: {chosen_source.stat().st_size:,} bytes, "
              f"mean_volume {level:.1f} dB ({len(accepted)}/{a.objetivo})", flush=True)

    if len(accepted) < a.objetivo:
        failure_path = a.salida / "candidatos_descartados.json"
        failure_path.write_text(json.dumps(discarded, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(
            f"solo encontré {len(accepted)} de {a.objetivo} fuentes con audio verificable "
            f"entre {len(candidates)} candidatos; descartes en {failure_path}"
        )

    accepted.sort(key=lambda entry: int(entry["candidate"]["pico"]))
    for final_n, entry in enumerate(accepted, 1):
        tmp = a.salida / f".validado_{final_n:02}.mp4"
        entry["source"].replace(tmp)
        entry["staged"] = tmp
    final_clips = []
    for final_n, entry in enumerate(accepted, 1):
        item = dict(entry["candidate"])
        final_name = f"fuente_{final_n:02}.mp4"
        final_path = a.salida / final_name
        entry["staged"].replace(final_path)
        candidate_n = int(item["n"])
        item.update({
            "candidato_n": candidate_n,
            "n": final_n,
            "archivo": final_name,
            "estado": "descargado_audio_ok",
            "bytes": final_path.stat().st_size,
            "mean_volume_db": entry["mean_volume_db"],
        })
        final_clips.append(item)
        print(f"Final {final_n:02} <- rank {candidate_n:02} ({item['pico_hms']})", flush=True)

    plan["candidatos_planeados"] = len(candidates)
    plan["candidatos_evaluados"] = len(accepted) + len(discarded)
    plan["candidatos_descartados"] = discarded
    plan["criterio"] = (
        f"Top {len(candidates)} picos de chat, ordenados por puntuación; "
        f"se escogieron los primeros {a.objetivo} con audio no silencioso y se ordenaron cronológicamente"
    )
    plan["clips"] = final_clips
    a.plan.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fuentes verificadas: {len(final_clips)} clips; descartados: {len(discarded)}. "
          f"Plan final: {a.plan}", flush=True)


if __name__ == "__main__":
    main()
