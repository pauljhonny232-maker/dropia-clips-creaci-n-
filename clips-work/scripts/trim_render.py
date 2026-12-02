#!/usr/bin/env python3
# Edición "viral": elimina silencios/muertos largos del VOD recortado y re-tiempos
# los subtítulos. Uso:
#   plan      <slug>           -> calcula segmentos, escribe clips-work/transcripts/plan_<slug>.json
#   shift     <slug>           -> escribe transcript_trim_<slug>.json (formato simple, tiempos nuevos)
#   pages     <slug>           -> genera pages_<slug>.json + subs_<slug>.ass (imprime resumen)
#   render    <slug> <out.mp4> -> renderiza con trim+concat y cadena de filtros completa
import json, os, re, subprocess, sys
ROOT = "/home/user/dropia-clips-creaci-n-"
SRC  = f"{ROOT}/clips-work/sources"
TR   = f"{ROOT}/clips-work/transcripts"
SUB  = f"{ROOT}/clips-work/subtitles"
FF   = "/usr/local/bin/ffmpeg"
GAP  = 3.0    # cortar donde haya más de 3 s muertos
PRE  = 0.35   # colchón antes de la voz
POST = 0.50   # colchón después de la voz
def words(slug):
    name = [f for f in os.listdir(SRC) if f.startswith(f"vegetta_{slug}")][0]
    d = json.load(open(f"{TR}/transcript_vegetta_{slug}.json"))
    return os.path.join(SRC, name), d["duration_info"], [(w["w"], w["t"][0], w["t"][1]) for w in d["words"]]
def plan(slug):
    src, dur, ws = words(slug)
    segs, cur = [], None
    for w, s, e in ws:
        if cur is None:
            cur = [s, e]; continue
        if s - cur[1] > GAP:
            segs.append(cur); cur = [s, e]
        else:
            cur[1] = max(cur[1], e)
    if cur: segs.append(cur)
    segs = [(max(0.0, a - PRE), min(dur, b + POST)) for a, b in segs]
    # fusionar segmentos que queden a < 0.2 s entre sí
    merged = []
    for s, e in segs:
        if merged and s - merged[-1][1] < 0.2: merged[-1] = (merged[-1][0], e)
        else: merged.append((s, e))
    segs = merged
    json.dump({"src": src, "dur": dur, "segments": segs}, open(f"{TR}/plan_{slug}.json", "w"), indent=1)
    tot = sum(e - s for s, e in segs)
    print(f"{slug}: {len(ws)} palabras | {len(segs)} segmentos | de {dur:.1f}s -> {tot:.1f}s")
    for i, (a, b) in enumerate(segs): print(f"   seg{i}: {a:7.2f} - {b:7.2f}  ({b-a:.1f}s)")
    return segs
def shift(slug):
    plan_d = json.load(open(f"{TR}/plan_{slug}.json"))
    segs = plan_d["segments"]
    src, dur, ws = words(slug)
    cum = []
    acc = 0.0
    for a, b in segs:
        cum.append((a, b, acc)); acc += (b - a)
    out = []
    for w, s, e in ws:
        for a, b, off in cum:
            if a - 0.001 <= s and e <= b + 0.001:
                out.append({"text": w, "start": round(off + s - a, 3), "end": round(off + e - a, 3)})
                break
    json.dump(out, open(f"{TR}/transcript_trim_{slug}.json", "w"), ensure_ascii=False, indent=1)
    print(f"{slug}: {len(out)} palabras desplazadas -> transcript_trim_{slug}.json")
def pages(slug):
    subprocess.run(["python3", f"{ROOT}/clips-work/scripts/build_pages.py", f"{TR}/transcript_trim_{slug}.json", f"{SUB}/pages_{slug}.json"], check=True, cwd=ROOT)
    subprocess.run(["python3", f"{ROOT}/clips-work/scripts/gen_ass.py", f"{SUB}/pages_{slug}.json", f"{SUB}/subs_{slug}.ass"], check=True, cwd=ROOT)
def render(slug, out):
    plan_d = json.load(open(f"{TR}/plan_{slug}.json"))
    segs = plan_d["segments"]; src = plan_d["src"]
    total = sum(e - s for s, e in segs)
    parts = []
    for i, (a, b) in enumerate(segs):
        parts.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[vt{i}]")
        parts.append(f"[0:a]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[at{i}]")
    cat_in = "".join(f"[vt{i}][at{i}]" for i in range(len(segs)))
    parts.append(f"{cat_in}concat=n={len(segs)}:v=1:a=1[catv][cata]")
    parts.append("[catv]crop=1180:935:130:45,scale=1440:1144:flags=lanczos,setsar=1[cam]")
    parts.append("[catv]crop=1363:1320:38:1240,scale=1440:1416:flags=lanczos,setsar=1[game]")
    ass = f"clips-work/subtitles/subs_{slug}.ass"
    parts.append(f"[cam][game]vstack=inputs=2,drawbox=y=0:h=9:w=t/{total:.3f}*1440:color=0xA855F7@0.9:t=fill,drawtext=fontfile=fuentes/Barlow-ExtraBoldItalic.ttf:text='@vegetta777':fontsize=43:fontcolor=0xA855F7:bordercolor=black:borderw=3:x=w-tw-40:y=34,ass={ass}:fontsdir=fuentes[out]")
    parts.append("[cata]afade=t=in:st=0:d=0.25,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[outa]")
    fc = ";\n".join(parts)
    os.chdir(ROOT)
    subprocess.run([FF, "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[out]", "-map", "[outa]",
                    "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out], check=True)
    print("render ->", out)
cmd = sys.argv[1]; slug = sys.argv[2]
if cmd == "plan": plan(slug)
elif cmd == "shift": shift(slug)
elif cmd == "pages": pages(slug)
elif cmd == "render": render(slug, sys.argv[3])
