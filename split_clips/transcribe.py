#!/usr/bin/env python3
"""Transcribe audio/vídeo con faster-whisper (CPU, int8) guardando palabras con tiempos.

Extrae PCM mono de 16 kHz con ffmpeg y pasa un numpy.ndarray a `transcribe` (evita el
fallo de PyAV de algunas versiones de faster-whisper).

Uso:
  transcribe.py SRC OUT.json [--model small] [--lang es] [--threads 2] [--beam 1]
                 [--prompt "Vegetta777, GTA VI, ..."] [--start S --dur D] [--shift X]

Los tiempos del JSON son los del archivo SRC (o SRC + --shift si se indica, útil para
expresarlos en tiempo del VOD). También imprime la transcripción por segmentos para revisar.
"""
import argparse
import json
import subprocess
import sys


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def load_pcm(path, start=None, dur=None):
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-i", path, "-vn", "-f", "s16le", "-ac", "1", "-ar", "16000", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    import numpy as np
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def fmt(t):
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m):02d}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--model", default="small", help="tiny/base/small/medium (medium puede agotar la RAM)")
    ap.add_argument("--lang", default="es")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--prompt", default="")
    ap.add_argument("--start", type=float)
    ap.add_argument("--dur", type=float)
    ap.add_argument("--shift", type=float, default=0.0, help="segundos a sumar a todos los tiempos")
    args = ap.parse_args()

    audio = load_pcm(args.src, args.start, args.dur)
    print(f"PCM: {len(audio) / 16000:.2f} s", flush=True)

    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="cpu", compute_type="int8", cpu_threads=args.threads)
    segments, info = model.transcribe(
        audio, language=args.lang, beam_size=args.beam, word_timestamps=True,
        vad_filter=True, vad_parameters=dict(min_silence_duration_ms=300),
        condition_on_previous_text=False, temperature=0.0,
        initial_prompt=(args.prompt or None) or None,
    )
    out = {"language": info.language, "language_probability": info.language_probability,
           "duration": len(audio) / 16000, "model": args.model, "segments": []}
    lines = []
    for s in segments:
        words = []
        for w in (s.words or []):
            words.append({"w": w.word.strip(), "s": round(w.start + args.shift, 3),
                          "e": round(w.end + args.shift, 3), "p": round(w.probability, 3)})
        out["segments"].append({"start": round(s.start + args.shift, 3), "end": round(s.end + args.shift, 3),
                                "text": s.text.strip(), "words": words})
        lines.append(f"[{fmt(s.start + args.shift)} - {fmt(s.end + args.shift)}] {s.text.strip()}")
        print(lines[-1], flush=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(args.out.rsplit(".", 1)[0] + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\n{len(out['segments'])} segmentos, {sum(len(s['words']) for s in out['segments'])} palabras -> {args.out}")


if __name__ == "__main__":
    main()
