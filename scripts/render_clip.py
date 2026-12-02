#!/usr/bin/env python3
"""Render QHD 1440x2560 60fps con Regla 1 (split), Regla 2 (full) y subtítulos Barlow.

Entrada: video fuente 1920x1080 y un plan JSON con tramos, tipo de plano y subtítulos.
Salida: H.264 High 5.1, CRF 22, maxrate 5800k, audio AAC 192k -14 LUFS, faststart.

Plan JSON:
{
  "segmentos": [
    {"inicio": 0.0, "fin": 18.5, "modo": "split", "gameplay_x": 456},
    {"inicio": 18.5, "fin": 42.0, "modo": "full", "tipo": "just_chatting"}
  ],
  "subtitulos": "archivo.ass",
  "y_subs": 1076
}
"""
import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 1440, 2560
TOP_H, BOT_H = 1076, 1484
SEP_Y = 1073
FPS = 60


def run(cmd, **kw):
    print("+", " ".join(map(str, cmd))[:700], flush=True)
    subprocess.run(list(map(str, cmd)), check=True, **kw)


def probe(path, ffprobe="ffprobe"):
    out = subprocess.check_output([ffprobe, "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path)])
    return json.loads(out)


def filtro_split(idx, preset, gp_x=456, inicio=0.0, fin=1.0):
    cam = preset["cam"]
    gp = preset.get("gameplay", {"crop": f"1008:1038:{gp_x}:21"})
    gp_crop = gp["crop"]
    if gp_x != 456:
        gp_crop = f"1008:1038:{gp_x}:21"
    return (f"[0:v]trim=start={inicio:.3f}:end={fin:.3f},setpts=PTS-STARTPTS,split=2[a{idx}][b{idx}];"
            f"[a{idx}]crop={cam['crop']},scale=1440:{TOP_H}:flags=lanczos,setsar=1,format=yuv420p[c{idx}];"
            f"[b{idx}]crop={gp_crop},scale=1440:{BOT_H}:flags=lanczos,setsar=1,format=yuv420p[g{idx}];"
            f"[c{idx}][g{idx}]vstack=inputs=2,drawbox=x=0:y={SEP_Y}:w=1440:h=6:color=black@0.85:t=fill,"
            f"unsharp=5:5:0.45:3:3:0.0,setsar=1,format=yuv420p[v{idx}]")


def filtro_full(idx, preset, tipo="just_chatting", inicio=0.0, fin=1.0):
    cam = preset.get(tipo, preset["just_chatting"])
    return (f"[0:v]trim=start={inicio:.3f}:end={fin:.3f},setpts=PTS-STARTPTS,"
            f"crop={cam['crop']},scale=1440:2560:flags=lanczos,"
            f"unsharp=5:5:0.45:3:3:0.0,setsar=1,format=yuv420p[v{idx}]")


def filtro_audio(idx, inicio, fin):
    return f"[0:a]atrim=start={inicio:.3f}:end={fin:.3f},asetpts=PTS-STARTPTS[a{idx}]"


def render_plan(fuente, salida, plan, preset, ffmpeg="ffmpeg"):
    segs = plan["segmentos"]
    partes = []
    for i, s in enumerate(segs):
        if s.get("modo", "split") == "split":
            partes.append(filtro_split(i, preset, int(s.get("gameplay_x", 456)), s["inicio"], s["fin"]))
        else:
            partes.append(filtro_full(i, preset, s.get("tipo", "just_chatting"), s["inicio"], s["fin"]))
        partes.append(filtro_audio(i, s["inicio"], s["fin"]))
    n = len(segs)
    concat_in = "".join(f"[v{i}][a{i}]" for i in range(n))
    partes.append(f"{concat_in}concat=n={n}:v=1:a=1[vcat][acat]")
    subs = plan.get("subtitulos")
    if subs:
        ass = Path(subs).resolve()
        partes.append(f"[vcat]ass=filename={ass}:fontsdir={ROOT / 'fuentes'}[outv]")
    else:
        partes.append("[vcat]null[outv]")
    dur = sum(s["fin"] - s["inicio"] for s in segs)
    af = (f"[acat]loudnorm=I=-14:TP=-1.5:LRA=11,"
          f"afade=t=in:st=0:d=0.05,afade=t=out:st={max(0,dur-0.30):.3f}:d=0.30[outa]")
    partes.append(af)
    graph = ";".join(partes)
    cmd = [ffmpeg, "-v", "warning", "-y", "-i", str(fuente),
           "-filter_complex", graph, "-map", "[outv]", "-map", "[outa]",
           "-r", str(FPS), "-g", "120", "-c:v", "libx264", "-preset", "veryfast",
           "-profile:v", "high", "-level:v", "5.1", "-pix_fmt", "yuv420p", "-crf", "22",
           "-maxrate", "5800k", "-bufsize", "11600k", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-movflags", "+faststart", str(salida)]
    run(cmd, cwd=ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fuente")
    ap.add_argument("salida")
    ap.add_argument("--inicio", type=float)
    ap.add_argument("--fin", type=float)
    ap.add_argument("--plan", help="JSON con segmentos; alternativa a --inicio/--fin")
    ap.add_argument("--preset", default="presets/rubius_gta6.json")
    ap.add_argument("--modo", choices=["split", "full"], default="split")
    ap.add_argument("--subs")
    ap.add_argument("--y-subs", type=int)
    ap.add_argument("--ffmpeg", default="ffmpeg")
    a = ap.parse_args()
    preset = json.loads(Path(a.preset).read_text(encoding="utf-8"))
    if a.plan:
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    else:
        if a.inicio is None or a.fin is None:
            ap.error("usa --plan o --inicio/--fin")
        plan = {"segmentos": [{"inicio": a.inicio, "fin": a.fin, "modo": a.modo}],
                "subtitulos": a.subs, "y_subs": a.y_subs}
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    render_plan(a.fuente, a.salida, plan, preset, a.ffmpeg)
    print("Listo:", a.salida)


if __name__ == "__main__":
    main()
