#!/usr/bin/env python3
"""Render QHD 1440x2560 60fps con Regla 1 (split), Regla 2 (full) y subtítulos Barlow.

Entrada: video fuente 1920x1080 y un plan JSON con tramos, tipo de plano y subtítulos.
Salida: H.264 High 5.1, CRF 22, maxrate 5800k, audio AAC 192k -14 LUFS, faststart.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 1440, 2560
TOP_H, BOT_H = 1076, 1484
SEP_Y = 1073
FPS = 60


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd))[:500], flush=True)
    subprocess.run(list(map(str, cmd)), check=True, **kw)


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path)])
    return json.loads(out)


def filtro_split(preset, gp_x=456):
    cam = preset["cam"]
    gp = preset.get("gameplay", {"crop": f"1008:1038:{gp_x}:21"})
    return (f"[0:v]split=2[a][b];"
            f"[a]crop={cam['crop']},scale=1440:{TOP_H}:flags=lanczos,setsar=1,format=yuv420p[c];"
            f"[b]crop={gp['crop']},scale=1440:{BOT_H}:flags=lanczos,setsar=1,format=yuv420p[g];"
            f"[c][g]vstack=inputs=2,drawbox=x=0:y={SEP_Y}:w=1440:h=6:color=black@0.85:t=fill,"
            f"unsharp=5:5:0.45:3:3:0.0,setsar=1,format=yuv420p[v]")


def filtro_full(preset, tipo="just_chatting"):
    cam = preset[tipo]
    return (f"[0:v]crop={cam['crop']},scale=1440:2560:flags=lanczos,"
            f"unsharp=5:5:0.45:3:3:0.0,setsar=1,format=yuv420p[v]")


def render_simple(fuente, salida, inicio, fin, preset, modo="split", subs=None, y_subs=None):
    dur = fin - inicio
    if modo == "split":
        graph = filtro_split(preset)
        y = y_subs if y_subs is not None else 1076
    else:
        graph = filtro_full(preset, "just_chatting" if modo == "full" else modo)
        y = y_subs if y_subs is not None else 1880
    if subs:
        ass = Path(subs).resolve()
        graph += f";[v]ass=filename={ass}:fontsdir={ROOT / 'fuentes'}[out]"
    else:
        graph += ";[v]null[out]"
    # loudnorm en una pasada + fades; 60fps constantes y GOP 120.
    af = f"loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.05,afade=t=out:st={max(0,dur-0.30):.3f}:d=0.30"
    cmd = ["ffmpeg", "-v", "warning", "-y", "-ss", f"{inicio:.3f}", "-i", str(fuente),
           "-t", f"{dur:.3f}", "-filter_complex", graph, "-map", "[out]", "-map", "0:a?",
           "-r", str(FPS), "-g", "120", "-c:v", "libx264", "-preset", "veryfast",
           "-profile:v", "high", "-level:v", "5.1", "-pix_fmt", "yuv420p", "-crf", "22",
           "-maxrate", "5800k", "-bufsize", "11600k", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-af", af, "-movflags", "+faststart", str(salida)]
    run(cmd, cwd=ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fuente")
    ap.add_argument("salida")
    ap.add_argument("--inicio", type=float, required=True)
    ap.add_argument("--fin", type=float, required=True)
    ap.add_argument("--preset", default="presets/rubius_gta6.json")
    ap.add_argument("--modo", choices=["split", "full"], default="split")
    ap.add_argument("--subs")
    ap.add_argument("--y-subs", type=int)
    a = ap.parse_args()
    preset = json.loads(Path(a.preset).read_text(encoding="utf-8"))
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    render_simple(a.fuente, a.salida, a.inicio, a.fin, preset, a.modo, a.subs, a.y_subs)
    print("Listo:", a.salida)


if __name__ == "__main__":
    main()
