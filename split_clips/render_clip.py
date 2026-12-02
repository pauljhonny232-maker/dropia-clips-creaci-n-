#!/usr/bin/env python3
"""Monta un clip vertical 1440x2560 @ 60 fps (75 s por defecto) con subtítulos quemados
que aparecen palabra por palabra.

Layouts
  split : cámara arriba (45 % = 1152 px, recorte --cam centrado en el rostro) y gameplay
          abajo (55 % = 1408 px, recorte --game que NO debe incluir la cámara original).
          Subtítulos centrados en la frontera (y = 1152).
  full  : un solo recorte a pantalla completa (--rect) para conversación sin gameplay.
          Subtítulos en y = 1980.

Subtítulos: a partir de --words (JSON de transcribe.py, con tiempos por palabra) se generan
líneas de <= 4 palabras; cada palabra se muestra en el instante en que se pronuncia. Con
--subs se usa un .ass ya corregido (tiempos en tiempo del clip) y se ignora --words.

Uso:
  render_clip.py SRC OUT.mp4 --start 8170 --dur 75 --layout split \
      --cam 1400,120,480,480 --game 0,0,1104,1080 --words words.json [--words-shift -8168.4]
  render_clip.py SRC OUT.mp4 --start 3970 --dur 75 --layout full --rect 560,0,800,1080 --words w.json
  render_clip.py SRC OUT.mp4 --start 8170 --dur 75 --layout split --cam ... --game ... --subs corregido.ass
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FONTS_DIR = os.path.join(REPO, "fuentes")
FONTS_REL = "fuentes"
W, H = 1440, 2560
CAM_H = int(H * 0.45)   # 1152
GAME_H = H - CAM_H      # 1408
SUB_Y = {"split": CAM_H, "full": 1980}


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def ass_time(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t - h * 3600 - m * 60
    return f"{h}:{m:02d}:{s:05.2f}"


def clean_word(w):
    w = w.replace("{", "").replace("}", "").strip()
    return w


def load_words(path, shift, upper):
    data = json.load(open(path, encoding="utf-8"))
    words = []
    for seg in data.get("segments", []):
        for w in seg.get("words", []):
            t = clean_word(w.get("w", ""))
            if not t:
                continue
            words.append({"w": t.upper() if upper else t, "s": float(w["s"]) + shift, "e": float(w["e"]) + shift})
    words.sort(key=lambda x: x["s"])
    # tiempos monótonos (whisper a veces solapa palabras)
    for i in range(1, len(words)):
        if words[i]["s"] < words[i - 1]["s"]:
            words[i]["s"] = words[i - 1]["s"]
        if words[i]["e"] < words[i]["s"]:
            words[i]["e"] = words[i]["s"] + 0.05
    return words


def apply_fixes(words, fixes_path):
    fixes = json.load(open(fixes_path, encoding="utf-8"))
    # reglas: [["mal", "bien"], ...] sobre tokens consecutivos (sin distinguir mayúsculas)
    for bad, good in fixes:
        bt = [t for t in re.split(r"\s+", bad.strip()) if t]
        i = 0
        while i < len(words):
            if i + len(bt) <= len(words) and all(words[i + k]["w"].lower().strip(".,!?…¡¿\"'") == bt[k].lower().strip(".,!?…¡¿\"'") for k in range(len(bt))):
                span_s, span_e = words[i]["s"], words[i + len(bt) - 1]["e"]
                gt = [clean_word(t) for t in good.strip().split() if clean_word(t)]
                if not gt:
                    del words[i:i + len(bt)]
                    continue
                step = (span_e - span_s) / len(gt)
                new = [{"w": t, "s": span_s + k * step, "e": span_s + (k + 1) * step} for k, t in enumerate(gt)]
                words[i:i + len(bt)] = new
                i += len(new)
            else:
                i += 1
    return words


def group_lines(words, max_words, max_chars, max_gap):
    lines, cur = [], []
    for w in words:
        if cur:
            gap = w["s"] - cur[-1]["e"]
            text_len = len(" ".join(x["w"] for x in cur)) + 1 + len(w["w"])
            ends = cur[-1]["w"].rstrip()[-1:] in ".!?…"
            if len(cur) >= max_words or text_len > max_chars or gap > max_gap or ends:
                lines.append(cur)
                cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def build_events(words, dur, max_words, max_chars, max_gap):
    lines = group_lines(words, max_words, max_chars, max_gap)
    # Mostrar cada línea un poco antes de su primera palabra; la anterior termina justo ahí.
    show_start = [max(0.0, ln[0]["s"] - 0.04) for ln in lines]
    events = []
    for i, line in enumerate(lines):
        t_last_end = line[-1]["e"]
        if i + 1 < len(lines) and show_start[i + 1] - t_last_end < 1.2:
            line_end = show_start[i + 1]
        else:
            line_end = t_last_end + 0.6
        for j, w in enumerate(line):
            ev_start = show_start[i] if j == 0 else max(w["s"], show_start[i])
            ev_end = line[j + 1]["s"] if j + 1 < len(line) else line_end
            ev_end = max(ev_end, ev_start + 0.05)
            if ev_start >= dur:
                break
            visible = " ".join(x["w"] for x in line[:j + 1])
            hidden = " ".join(x["w"] for x in line[j + 1:])
            text = visible + (" {\\alpha&HFF&}" + hidden if hidden else "")
            events.append((ev_start, min(ev_end, dur), text))
    return lines, events


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,{outline},{shadow},5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def write_ass(path, events, sub_y, font, size, outline, shadow, title=None, title_dur=0.0):
    with open(path, "w", encoding="utf-8") as f:
        f.write(ASS_HEADER.format(W=W, H=H, font=font, size=size, outline=outline, shadow=shadow))
        if title:
            f.write(f"Dialogue: 0,{ass_time(0)},{ass_time(title_dur)},Sub,,0,0,0,,{{\\pos({W // 2},{int(H * 0.06)})\\an8}}{title}\n")
        for s, e, text in events:
            f.write(f"Dialogue: 1,{ass_time(s)},{ass_time(e)},Sub,,0,0,0,,{{\\pos({W // 2},{sub_y})}}{text}\n")


def parse_rect(s):
    if not s:
        return None
    x, y, w, h = (int(float(v)) for v in s.split(","))
    return x, y, w, h


def cover_filter(rect, bw, bh):
    """Recorta rect (en píxeles del origen) y lo escala para cubrir bw x bh exactamente."""
    x, y, w, h = rect
    return (f"crop={w}:{h}:{x}:{y},"
            f"scale={bw}:{bh}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={bw}:{bh},setsar=1")


def fit_blur_filter(rect, bw, bh):
    x, y, w, h = rect
    return (f"crop={w}:{h}:{x}:{y},split[f1][f2];"
            f"[f2]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},gblur=sigma=40,eq=brightness=-0.12[bg];"
            f"[f1]scale={bw}:{bh}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")


def default_center_rect(sw, sh, bw, bh):
    """Recorte central con la proporción de la caja (para --layout full sin --rect)."""
    box_ar = bw / bh
    if sw / sh > box_ar:
        w = int(round(sh * box_ar))
        return (sw - w) // 2, 0, w, sh
    h = int(round(sw / box_ar))
    return 0, (sh - h) // 2, sw, h


def probe_src(path):
    ff = ffmpeg_exe()
    p = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True)
    m = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", p.stderr)
    if not m:
        raise SystemExit("No se pudo leer el vídeo de origen:\n" + p.stderr[-1500:])
    return int(m.group(1)), int(m.group(2))


def build_filter(args, sw, sh, ass_path):
    # Rutas relativas al repo (ffmpeg se ejecuta con cwd=ROOT): evitan los ':' de Windows en el grafo.
    ass_rel = os.path.relpath(ass_path, REPO).replace(os.sep, "/")
    ass = f"ass=filename='{ass_rel}'" + (f":fontsdir='{FONTS_REL}'" if os.path.isdir(FONTS_DIR) else "")
    if args.layout == "split":
        if not args.cam or not args.game:
            raise SystemExit("--layout split requiere --cam y --game (x,y,w,h en píxeles del origen)")
        game_f = cover_filter(args.game, W, GAME_H) if args.game_fit == "cover" else fit_blur_filter(args.game, W, GAME_H)
        return (f"[0:v]fps={args.fps},split=2[vc][vg];"
                f"[vc]{cover_filter(args.cam, W, CAM_H)}[cam];"
                f"[vg]{game_f}[game];"
                f"[cam][game]vstack=inputs=2[st];"
                f"[st]{ass}[v]")
    rect = args.rect or default_center_rect(sw, sh, W, H)
    return f"[0:v]fps={args.fps},{cover_filter(rect, W, H)},{ass}[v]"


def verify(path, args):
    ff = ffmpeg_exe()
    p = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, text=True)
    err = p.stderr
    ok = True
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", err)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
    m = re.search(r"Video: (\w+).*?, (\d{2,5})x(\d{2,5}).*?, ([\d.]+) fps", err)
    vcodec, w, h, fps = (m.group(1), int(m.group(2)), int(m.group(3)), float(m.group(4))) if m else (None, None, None, None)
    has_audio = "Audio:" in err
    print(f"Verificación: {vcodec} {w}x{h} @ {fps} fps, duración {dur}s, audio={has_audio}")
    if (w, h) != (args.w, args.h) or abs(fps - args.fps) > 0.01 or not has_audio:
        ok = False
    if dur is None or abs(dur - args.dur) > 0.3:
        print(f"AVISO: la duración {dur} difiere de {args.dur} (puede ser por el final del origen)", file=sys.stderr)
    p = subprocess.run([ff, "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"max_volume: (-?[\d.]+) dB", p.stderr)
    mx = float(m.group(1)) if m else None
    print(f"Audio: max {mx} dB")
    if mx is not None and mx < -40:
        print("AVISO: audio prácticamente silencioso", file=sys.stderr)
    return ok


def main():
    global W, H, CAM_H, GAME_H
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0, help="segundo del origen donde empieza el clip")
    ap.add_argument("--dur", type=float, default=75.0)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--w", type=int, default=W)
    ap.add_argument("--h", type=int, default=H)
    ap.add_argument("--layout", choices=["split", "full"], default="split")
    ap.add_argument("--cam", help="x,y,w,h de la cámara (origen)")
    ap.add_argument("--game", help="x,y,w,h del gameplay sin la cámara (origen)")
    ap.add_argument("--game-fit", choices=["cover", "blur"], default="cover")
    ap.add_argument("--rect", help="x,y,w,h del hablante para --layout full (opcional)")
    ap.add_argument("--words", help="JSON de transcribe.py")
    ap.add_argument("--words-shift", type=float, default=0.0, help="segundos a sumar a los tiempos de --words")
    ap.add_argument("--subs", help=".ass ya corregido (tiempos en tiempo del clip); ignora --words")
    ap.add_argument("--fixes", help="JSON [[mal, bien], ...] aplicado a los tokens antes de agrupar")
    ap.add_argument("--max-words", type=int, default=4)
    ap.add_argument("--max-chars", type=int, default=20)
    ap.add_argument("--max-gap", type=float, default=0.5)
    ap.add_argument("--font", default="Anton")
    ap.add_argument("--font-size", type=int, default=240)
    ap.add_argument("--outline", type=int, default=12)
    ap.add_argument("--shadow", type=int, default=4)
    ap.add_argument("--no-upper", action="store_true")
    ap.add_argument("--title", help="texto opcional arriba al principio")
    ap.add_argument("--title-dur", type=float, default=4.0)
    ap.add_argument("--crf", type=int, default=20)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--dry-run", action="store_true", help="solo genera el .ass y muestra el comando")
    args = ap.parse_args()

    W, H = args.w, args.h
    CAM_H = int(H * 0.45)
    GAME_H = H - CAM_H

    sw, sh = probe_src(args.src)
    print(f"Origen: {sw}x{sh}; clip {args.start:.3f}s +{args.dur}s -> {W}x{H} @ {args.fps}")
    args.cam, args.game, args.rect = parse_rect(args.cam), parse_rect(args.game), parse_rect(args.rect)

    base = os.path.splitext(args.out)[0]
    ass_path = args.subs or base + ".ass"
    if not args.subs:
        if not args.words:
            raise SystemExit("Hace falta --words o --subs")
        words = load_words(args.words, args.words_shift, not args.no_upper)
        if args.fixes:
            words = apply_fixes(words, args.fixes)
        words = [w for w in words if w["s"] < args.dur and w["e"] > 0]
        lines, events = build_events(words, args.dur, args.max_words, args.max_chars, args.max_gap)
        write_ass(ass_path, events, SUB_Y[args.layout], args.font, args.font_size, args.outline, args.shadow,
                  title=args.title, title_dur=args.title_dur)
        with open(base + ".lineas.txt", "w", encoding="utf-8") as f:
            for ln in lines:
                f.write(f"[{ass_time(ln[0]['s'])} - {ass_time(ln[-1]['e'])}] " + " ".join(x["w"] for x in ln) + "\n")
        print(f"Subtítulos: {len(words)} palabras -> {len(lines)} líneas, {len(events)} eventos ({ass_path})")

    graph = build_filter(args, sw, sh, os.path.abspath(ass_path))
    args.src, args.out, ass_path = os.path.abspath(args.src), os.path.abspath(args.out), os.path.abspath(ass_path)
    tmp = args.out + ".part.mp4"
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-stats", "-y",
           "-ss", f"{args.start:.3f}", "-t", f"{args.dur:.3f}", "-i", args.src,
           "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
           "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf), "-pix_fmt", "yuv420p",
           "-r", str(args.fps), "-g", str(args.fps * 2), "-bf", "2",
           "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
           "-t", f"{args.dur:.3f}", "-movflags", "+faststart", tmp]
    if args.dry_run:
        print(" ".join(cmd))
        return
    print("Renderizando...", flush=True)
    p = subprocess.run(cmd, cwd=REPO)
    if p.returncode != 0:
        raise SystemExit(f"ffmpeg falló ({p.returncode})")
    os.replace(tmp, args.out)
    ok = verify(args.out, args)
    size = os.path.getsize(args.out) / 1e6
    print(f"Listo: {args.out} ({size:.1f} MB)")
    if size > 95:
        print("AVISO: supera los 95 MB (límite de la subida directa a Drive); sube --crf", file=sys.stderr)
    if not ok:
        raise SystemExit("La verificación encontró problemas")


if __name__ == "__main__":
    main()
