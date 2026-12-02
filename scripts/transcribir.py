#!/usr/bin/env python3
"""Transcripción local palabra por palabra con whisper.cpp (sin depender de Hugging Face).

Uso:
  python3 scripts/transcribir.py clip.mp4 salida.json --modelo /ruta/ggml-small.bin
  python3 scripts/transcribir.py clip.mp4 salida.json --modelo ggml-tiny.bin --inicio 12.4 --fin 95.2
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def extraer_audio(clip, wav, inicio=None, fin=None):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if inicio is not None:
        cmd += ["-ss", f"{inicio:.3f}"]
    cmd += ["-i", str(clip)]
    if fin is not None:
        cmd += ["-t", f"{fin - (inicio or 0):.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
    subprocess.run(cmd, check=True)


def transcribir(wav, modelo, idioma="es"):
    import numpy as np
    from pywhispercpp.model import Model
    m = Model(str(modelo), n_threads=2)
    # PCM16 mono 16 kHz -> float32 normalizado, como espera whisper.cpp.
    audio = np.fromfile(str(wav), dtype=np.int16).astype(np.float32) / 32768.0
    segmentos = m.transcribe(audio, language=idioma, token_timestamps=True, split_on_word=True,
                             max_len=1, extract_probability=True, no_context=True)
    palabras = []
    for s in segmentos:
        texto = s.text.strip()
        if not texto or s.t1 <= s.t0:
            continue
        # t0/t1 de whisper.cpp están en centésimas de segundo.
        ini, fin = int(s.t0 * 10), int(s.t1 * 10)
        if fin <= ini:
            fin = ini + 100
        palabras.append({"text": " " + texto, "startMs": ini, "endMs": fin,
                         "timestampMs": (ini + fin) // 2, "confidence": round(float(s.probability), 3)})
    return palabras


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("salida")
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--idioma", default="es")
    ap.add_argument("--inicio", type=float)
    ap.add_argument("--fin", type=float)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="dropia_asr_") as td:
        wav = Path(td) / "audio.wav"
        extraer_audio(a.clip, wav, a.inicio, a.fin)
        words = transcribir(wav, a.modelo, a.idioma)
    Path(a.salida).write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(words)} palabras -> {a.salida}")


if __name__ == "__main__":
    main()
