#!/usr/bin/env python3
"""Despachador: clips.py <hacer|segment|transcribe|render> ...  → ejecuta el script correspondiente."""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = {"hacer": "hacer_clip.py", "segment": "twitch_segment.py",
           "transcribe": "transcribe.py", "render": "render_clip.py"}

if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help") or sys.argv[1] not in SCRIPTS:
    print("Uso: clips.py <hacer|segment|transcribe|render> [opciones...]\n"
          "  hacer       orquesta descarga + fotogramas + transcripción + montaje (hacer_clip.py)\n"
          "  segment     baja un tramo de un VOD de Twitch (twitch_segment.py)\n"
          "  transcribe  transcribe con faster-whisper (transcribe.py)\n"
          "  render      monta el clip vertical (render_clip.py)\n\n"
          "Ayuda de cada uno: clips.py <hacer|segment|transcribe|render> --help")
    sys.exit(0 if len(sys.argv) >= 2 else 1)

script = SCRIPTS[sys.argv[1]]
sys.argv = [script] + sys.argv[2:]
runpy.run_path(os.path.join(HERE, script), run_name="__main__")
