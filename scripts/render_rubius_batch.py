#!/usr/bin/env python3
"""Transcribe candidate VOD ranges and render Rubius clips 01–19.

Expected inputs are the 75-second source ranges produced by
scripts/descargar_candidatos_twitch.py (or an equivalent Twitch HLS fetch).
Each final is a 60-second 9:16 split-screen edit with Barlow captions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_clip import render_plan  # noqa: E402
from subtitulos_barlow import generar as generar_ass  # noqa: E402

CUT_START = 7.5
CUT_END = 67.5
CUT_DURATION = CUT_END - CUT_START
NON_SPEECH = re.compile(r"^\s*(\[(m[uú]sica|music|aplausos|silencio|inaudible)[^]]*\]|♪+|\.{3,})\s*$", re.I)


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(x) for x in cmd], check=True, text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def audio_wav(source: Path, wav: Path, ffmpeg: str) -> None:
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", source,
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])


def transcribe(source: Path, wav: Path, transcript_path: Path, model, ffmpeg: str) -> dict:
    audio_wav(source, wav, ffmpeg)
    segments_iter, info = model.transcribe(
        str(wav),
        language="es",
        task="transcribe",
        word_timestamps=True,
        vad_filter=True,
        condition_on_previous_text=False,
        beam_size=5,
        temperature=0.0,
        initial_prompt=(
            "Rubius comenta GTA 6 en español de España durante un directo. "
            "Prioriza la voz del streamer hablando con su chat; no inventes palabras."
        ),
    )
    segments = []
    words = []
    for seg in segments_iter:
        row = {
            "start": round(float(seg.start), 3),
            "end": round(float(seg.end), 3),
            "text": seg.text.strip(),
            "avg_logprob": round(float(seg.avg_logprob), 4),
            "no_speech_prob": round(float(seg.no_speech_prob), 4),
        }
        segments.append(row)
        for w in seg.words or []:
            if w.start is None or w.end is None:
                continue
            word = {
                "start": round(float(w.start), 3),
                "end": round(float(w.end), 3),
                "text": w.word,
                "probability": round(float(w.probability), 4),
                "segment": len(segments) - 1,
            }
            words.append(word)
    data = {
        "language": getattr(info, "language", "es"),
        "language_probability": round(float(getattr(info, "language_probability", 0.0)), 4),
        "segments": segments,
        "words": words,
    }
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    transcript_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def captions_for(data: dict) -> list[dict]:
    """Build word-timed captions for the final in/out, dropping low-confidence ASR noise.

    The input is constrained to Spanish with VAD and a Rubius/GTA prompt. This is
    not speaker diarization; the accompanying transcript is retained for QA so any
    obvious in-game dialogue can be excluded in a later manual pass.
    """
    captions = []
    for i, seg in enumerate(data["segments"]):
        text = seg["text"].strip()
        if NON_SPEECH.match(text):
            continue
        if seg["no_speech_prob"] > 0.55 or seg["avg_logprob"] < -0.75:
            continue
        for w in data["words"]:
            if w["segment"] != i or w["probability"] < 0.38:
                continue
            start = max(float(w["start"]), CUT_START)
            end = min(float(w["end"]), CUT_END)
            if end - start < 0.035:
                continue
            captions.append({
                "text": w["text"],
                "startMs": max(0, int(round((start - CUT_START) * 1000))),
                "endMs": min(int(CUT_DURATION * 1000), int(round((end - CUT_START) * 1000))),
                "timestampMs": int(round(((start + end) / 2 - CUT_START) * 1000)),
                "confidence": w["probability"],
            })
    captions.sort(key=lambda x: (x["startMs"], x["endMs"]))
    return captions


def caption_transcript(data: dict, start: float = CUT_START, end: float = CUT_END) -> str:
    rows = []
    for seg in data["segments"]:
        if seg["end"] <= start or seg["start"] >= end:
            continue
        if NON_SPEECH.match(seg["text"]):
            continue
        rows.append(f"{max(0, seg['start'] - start):05.1f}-{min(end - start, seg['end'] - start):05.1f} {seg['text']}")
    return "\n".join(rows)


def verify_video(path: Path, ffmpeg: str) -> dict:
    info = run([ffmpeg, "-hide_banner", "-i", path, "-f", "null", "-"], capture=True)
    stderr = info.stderr or ""
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    stream_match = re.search(r"Video:.*?,\s*(\d{3,5})x(\d{3,5})", stderr)
    fps_match = re.search(r"(\d+(?:\.\d+)?)\s*fps", stderr)
    duration = None
    if duration_match:
        h, m, s = duration_match.groups()
        duration = int(h) * 3600 + int(m) * 60 + float(s)
    width = int(stream_match.group(1)) if stream_match else None
    height = int(stream_match.group(2)) if stream_match else None
    fps = float(fps_match.group(1)) if fps_match else None
    if duration is None or abs(duration - CUT_DURATION) > 0.75:
        raise RuntimeError(f"duración inesperada para {path.name}: {duration}")
    if (width, height) != (1440, 2560):
        raise RuntimeError(f"resolución inesperada para {path.name}: {width}x{height}")
    if fps is None or abs(fps - 60) > 0.1:
        raise RuntimeError(f"FPS inesperados para {path.name}: {fps}")
    if not re.search(r"Audio:", stderr):
        raise RuntimeError(f"falta el audio AAC en {path.name}")
    if path.stat().st_size >= 95_000_000:
        raise RuntimeError(f"{path.name} supera el límite de subida de Drive (95 MB)")
    return {"duration_s": round(duration, 3), "width": width, "height": height, "fps": fps}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--fuentes", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--transcripciones", required=True, type=Path)
    ap.add_argument("--preset", type=Path, default=ROOT / "presets" / "rubius_gta6.json")
    ap.add_argument("--ffmpeg", required=True)
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--modelo-dir", type=Path, default=Path("/tmp/faster-whisper"))
    a = ap.parse_args()

    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    numbers = sorted(int(item["n"]) for item in plan.get("clips", []))
    if numbers != list(range(1, 20)):
        raise SystemExit(f"el plan debe contener exactamente los clips 01–19; encontré {numbers}")
    preset = json.loads(a.preset.read_text(encoding="utf-8"))
    a.salida.mkdir(parents=True, exist_ok=True)
    a.transcripciones.mkdir(parents=True, exist_ok=True)
    transcript_paths = [a.transcripciones / f"clip_{int(item['n']):02}.json" for item in plan["clips"]]
    model = None
    if not all(path.is_file() for path in transcript_paths):
        from faster_whisper import WhisperModel
        model = WhisperModel(a.modelo, device="cpu", compute_type="int8", download_root=str(a.modelo_dir))
    final_manifest = {
        "vod_id": plan["vod_id"],
        "vod_url": plan["vod_url"],
        "edit": {
            "duration_s": CUT_DURATION,
            "source_trim_s": [CUT_START, CUT_END],
            "resolution": "1440x2560",
            "fps": 60,
            "font": "Barlow Black Italic",
            "subtitle_rgb": "#70D4FF",
            "speaker_note": "ASR filtrada por VAD y confianza; no equivale a diarización humana.",
        },
        "clips": [],
    }

    for item in plan["clips"]:
        n = int(item["n"])
        stem = f"Rubius_Final_Clip{n:02}_1440x2560_60fps"
        source = a.fuentes / item["archivo"]
        if not source.is_file() or source.stat().st_size < 1_000_000:
            raise FileNotFoundError(f"falta la fuente de trabajo: {source}")
        transcript_path = a.transcripciones / f"clip_{n:02}.json"
        wav = a.transcripciones / f"clip_{n:02}.wav"
        if transcript_path.is_file():
            print(f"\n### Clip {n:02}: reutilizar transcripción {transcript_path.name}", flush=True)
            data = json.loads(transcript_path.read_text(encoding="utf-8"))
        else:
            print(f"\n### Clip {n:02}: transcripción", flush=True)
            data = transcribe(source, wav, transcript_path, model, a.ffmpeg)
        captions = captions_for(data)
        captions_path = a.transcripciones / f"clip_{n:02}.captions.json"
        captions_path.write_text(json.dumps(captions, ensure_ascii=False, indent=2), encoding="utf-8")
        transcript_text = caption_transcript(data)
        (a.transcripciones / f"clip_{n:02}.txt").write_text(transcript_text + "\n", encoding="utf-8")
        ass_path = a.transcripciones / f"clip_{n:02}.ass"
        ass_path.write_text(generar_ass(captions, y=1076, pop=True), encoding="utf-8")

        edit_plan = {
            "segmentos": [{"inicio": CUT_START, "fin": CUT_END, "modo": "split", "gameplay_x": 456}],
            "subtitulos": str(ass_path.resolve()),
            "y_subs": 1076,
        }
        edit_plan_path = a.transcripciones / f"clip_{n:02}.plan.json"
        edit_plan_path.write_text(json.dumps(edit_plan, ensure_ascii=False, indent=2), encoding="utf-8")
        output = a.salida / f"{stem}.mp4"
        print(f"### Clip {n:02}: render", flush=True)
        render_plan(source, output, edit_plan, preset, ffmpeg=a.ffmpeg)
        video_info = verify_video(output, a.ffmpeg)
        record = {
            **item,
            "archivo_final": output.name,
            "bytes": output.stat().st_size,
            "sha256": hash_file(output),
            "qa": video_info,
            "caption_words": len(captions),
            "transcript_segments": data["segments"],
            "transcript_text": transcript_text,
        }
        final_manifest["clips"].append(record)
        print(f"Listo #{n:02}: {output.name} ({output.stat().st_size:,} bytes, {len(captions)} palabras)", flush=True)

    (a.salida / "manifest.json").write_text(json.dumps(final_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Renders y QA completados: {a.salida}", flush=True)


if __name__ == "__main__":
    main()
