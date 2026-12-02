#!/usr/bin/env python3
"""Orquesta un clip completo: descarga del tramo, fotogramas con rejilla para elegir los
recortes, transcripción y montaje. Trabaja en trabajo/split/<name>/ (dentro del repo).

Paso 1 (descarga + fotogramas + transcripción; al final imprime el comando de montaje):
  clips.bat hacer --vod 2944331680 --start 8170 --end 8245 --name vegetta_27
Paso 2 (montaje, con los recortes leídos en los fotogramas y los subtítulos revisados):
  clips.bat hacer --vod 2944331680 --start 8170 --end 8245 --name vegetta_27 --steps render \
      --layout split --cam 1400,120,480,480 --game 0,0,1104,1080

Opciones: --src FILE (usar un vídeo ya descargado en vez de bajar; --seg-start S indica en qué
segundo del VOD empieza), --steps download,frames,transcribe,render, --model small|medium,
--fixes fixes.json, --crf 20, --rect x,y,w,h (layout full), --work DIR.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def src_dimensions(path):
    p = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, text=True)
    import re
    m = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", p.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def grid_frames(src, file_t0, dur, work, name, n=4):
    """Fotogramas repartidos por el tramo con rejilla de 100 px y etiquetas cada 500 px."""
    sw, sh = src_dimensions(src)
    if not sw:
        raise SystemExit(f"No se pudo leer {src}")
    ff = ffmpeg_exe()
    fs = max(22, sw // 45)
    font = "fuentes/Anton-Regular.ttf" if os.path.isdir(os.path.join(ROOT, "fuentes")) else None
    labels = []
    if font:
        for x in range(500, sw, 500):
            labels.append(f"drawtext=fontfile={font}:text='{x}':x={x + 4}:y=4:fontsize={fs}:"
                          f"fontcolor=yellow:box=1:boxcolor=black@0.6")
        for y in range(500, sh, 500):
            labels.append(f"drawtext=fontfile={font}:text='{y}':x=4:y={y + 4}:fontsize={fs}:"
                          f"fontcolor=yellow:box=1:boxcolor=black@0.6")
    vf = ("drawgrid=w=100:h=100:t=1:c=white@0.45,drawgrid=w=500:h=500:t=3:c=yellow@0.9,"
          + ",".join(labels)) if labels else "drawgrid=w=100:h=100:t=1:c=white@0.6,drawgrid=w=500:h=500:t=3:c=yellow"
    outs = []
    for i in range(n):
        t = file_t0 + dur * (i + 0.5) / n
        out = os.path.join(work, f"{name}_frame_{i + 1}_{t:07.1f}s.png")
        p = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", src,
                            "-frames:v", "1", "-vf", vf, out], cwd=ROOT, capture_output=True, text=True)
        if p.returncode != 0 and labels:  # sin drawtext disponible: solo rejilla
            vf2 = "drawgrid=w=100:h=100:t=1:c=white@0.6,drawgrid=w=500:h=500:t=3:c=yellow"
            p = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", src,
                                "-frames:v", "1", "-vf", vf2, out], cwd=ROOT, capture_output=True, text=True)
        if p.returncode != 0:
            print(f"Aviso: no se pudo extraer el fotograma de {t:.1f} s: {p.stderr[-300:]}", file=sys.stderr)
            continue
        outs.append(out)
    print(f"Origen {sw}x{sh}. Fotogramas con rejilla (celdas de 100 px, etiquetas cada 500 px):")
    for o in outs:
        print("  " + o)
    return outs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vod")
    ap.add_argument("--start", type=float, required=True, help="segundo del VOD donde empieza el clip")
    ap.add_argument("--end", type=float, help="segundo del VOD donde termina (o --dur)")
    ap.add_argument("--dur", type=float, default=75.0)
    ap.add_argument("--name", required=True)
    ap.add_argument("--src", help="vídeo ya descargado (omite la descarga)")
    ap.add_argument("--seg-start", type=float, default=0.0, help="segundo del VOD donde empieza --src")
    ap.add_argument("--pref", default="best")
    ap.add_argument("--steps", default="", help="download,frames,transcribe,render (por defecto: los que proceden)")
    ap.add_argument("--layout", choices=["split", "full"], default="split")
    ap.add_argument("--cam")
    ap.add_argument("--game")
    ap.add_argument("--game-fit", choices=["cover", "blur"], default="cover")
    ap.add_argument("--rect")
    ap.add_argument("--model", default="small")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--fixes")
    ap.add_argument("--crf", type=int, default=20)
    ap.add_argument("--title")
    ap.add_argument("--work", default=os.path.join(ROOT, "trabajo", "split", "%(name)s"))
    args = ap.parse_args()

    end = args.end if args.end else args.start + args.dur
    dur = end - args.start
    work = (args.work % {"name": args.name}) if "%(name)s" in args.work else args.work
    os.makedirs(work, exist_ok=True)
    src = args.src or os.path.join(work, f"{args.name}_src.mp4")
    words = os.path.join(work, f"{args.name}_words.json")
    out = os.path.join(work, f"{args.name}.mp4")
    meta_path = os.path.splitext(src)[0] + ".json"

    steps = [s for s in args.steps.split(",") if s] or None
    if steps is None:
        steps = ([] if args.src else ["download"]) + ["frames"] + (["transcribe"] if not os.path.exists(words) else []) + ["render"]
    if "render" in steps and args.layout == "split" and not (args.cam and args.game):
        steps.remove("render")

    seg_start = args.seg_start
    if "download" in steps:
        import twitch_segment as ts
        meta = ts.download_segment(args.vod, args.start, end, src, args.pref)
        seg_start = meta["seg_start"]
    elif os.path.exists(meta_path):
        meta = json.load(open(meta_path, encoding="utf-8"))
        seg_start = meta.get("seg_start", seg_start)
    file_t0 = args.start - seg_start
    print(f"\nseg_start = {seg_start:.3f} s  →  el clip empieza en {file_t0:.3f} s del archivo {src}\n")

    if "frames" in steps:
        grid_frames(src, file_t0, dur, work, args.name)

    if "transcribe" in steps:
        cmd = [sys.executable, os.path.join(HERE, "transcribe.py"), src, words, "--model", args.model,
               "--shift", f"{seg_start:.3f}", "--start", f"{file_t0:.3f}", "--dur", f"{dur:.3f}"]
        if args.prompt:
            cmd += ["--prompt", args.prompt]
        print("+", " ".join(cmd), flush=True)
        if subprocess.run(cmd).returncode != 0:
            raise SystemExit("La transcripción falló")

    render_cmd = [sys.executable, os.path.join(HERE, "render_clip.py"), src, out,
                  "--start", f"{file_t0:.3f}", "--dur", f"{dur:.3f}", "--layout", args.layout,
                  "--words", words, "--words-shift", f"{-seg_start:.3f}", "--crf", str(args.crf)]
    if args.layout == "split":
        render_cmd += ["--cam", args.cam or "X,Y,W,H", "--game", args.game or "X,Y,W,H", "--game-fit", args.game_fit]
    elif args.rect:
        render_cmd += ["--rect", args.rect]
    if args.fixes:
        render_cmd += ["--fixes", args.fixes]
    if args.title:
        render_cmd += ["--title", args.title]

    if "render" in steps:
        print("+", " ".join(render_cmd), flush=True)
        if subprocess.run(render_cmd).returncode != 0:
            raise SystemExit("El montaje falló")
        print(f"\nClip listo: {out}\nSúbelo a la carpeta de Drive del streamer y borra la copia local.")
    else:
        print("\nSiguiente paso: revisa los subtítulos en", words.replace(".json", ".txt"),
              "\n(corrigiendo con --fixes fixes.json o editando el .ass tras el primer montaje) y monta con:")
        print("  " + subprocess.list2cmdline(render_cmd))
        print("\nLos recortes son x,y,w,h en píxeles del origen, leídos en los fotogramas con rejilla:")
        print("  --cam  = zona de la cámara centrada en el rostro (arriba, 45 %)")
        print("  --game = zona de gameplay SIN la cámara original (abajo, 55 %)")


if __name__ == "__main__":
    main()
