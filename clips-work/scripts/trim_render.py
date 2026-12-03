#!/usr/bin/env python3
# Edición "viral": elimina silencios/muertos largos del VOD recortado y re-tiempos
# los subtítulos. Dos pasadas (concat dentro del filtergraph consumía demasiada
# memoria y ffmpeg moría con SIGKILL):
#   prepare <slug>  -> corta segmentos con -ss/-t (crf 16 veryfast) y une con el
#                      demuxer concat -> clips-work/renders/tmp_joined_<slug>.mp4
#   render  <slug> <out.mp4> -> pipeline final sobre el archivo unido
#   plan    <slug>  -> calcula segmentos (plan_<slug>.json)
#   shift   <slug>  -> transcript_trim_<slug>.json
#   pages   <slug>  -> pages_<slug>.json + subs_<slug>.ass
import json, os, subprocess, sys
ROOT = "/home/user/dropia-clips-creaci-n-"
SRC  = f"{ROOT}/clips-work/sources"
TR   = f"{ROOT}/clips-work/transcripts"
SUB  = f"{ROOT}/clips-work/subtitles"
GAP  = 3.0
PRE  = 0.35
POST = 0.50
FF   = "/usr/local/bin/ffmpeg"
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
    merged = []
    for s, e in segs:
        if merged and s - merged[-1][1] < 0.2: merged[-1] = (merged[-1][0], e)
        else: merged.append((s, e))
    segs = merged
    json.dump({"src": src, "dur": dur, "segments": segs}, open(f"{TR}/plan_{slug}.json", "w"), indent=1)
    tot = sum(e - s for s, e in segs)
    print(f"{slug}: {len(ws)} palabras | {len(segs)} segmentos | de {dur:.1f}s -> {tot:.1f}s")
    return segs
def shift(slug):
    plan_d = json.load(open(f"{TR}/plan_{slug}.json"))
    segs = plan_d["segments"]
    src, dur, ws = words(slug)
    cum, acc = [], 0.0
    for a, b in segs:
        cum.append((a, b, acc)); acc += (b - a)
    out = []
    for w, s, e in ws:
        for a, b, off in cum:
            if a - 0.001 <= s and e <= b + 0.001:
                out.append({"text": w, "start": round(off + s - a, 3), "end": round(off + e - a, 3)})
                break
    json.dump(out, open(f"{TR}/transcript_trim_{slug}.json", "w"), ensure_ascii=False, indent=1)
    print(f"{slug}: {len(out)} palabras desplazadas")
def pages(slug):
    subprocess.run(["python3", f"{ROOT}/clips-work/scripts/build_pages.py", f"{TR}/transcript_trim_{slug}.json", f"{SUB}/pages_{slug}.json"], check=True, cwd=ROOT)
    subprocess.run(["python3", f"{ROOT}/clips-work/scripts/gen_ass.py", f"{SUB}/pages_{slug}.json", f"{SUB}/subs_{slug}.ass"], check=True, cwd=ROOT)
def prepare(slug):
    plan_d = json.load(open(f"{TR}/plan_{slug}.json"))
    segs = plan_d["segments"]; src = plan_d["src"]
    os.makedirs(f"{ROOT}/clips-work/renders", exist_ok=True)
    parts = []
    for i, (a, b) in enumerate(segs):
        seg = f"{ROOT}/clips-work/renders/tmp_trim_{slug}_seg{i}.mp4"
        subprocess.run([FF, "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{b-a:.3f}", "-i", src,
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", seg], check=True)
        parts.append(seg)
    joined = f"{ROOT}/clips-work/renders/tmp_joined_{slug}.mp4"
    lst = joined + ".txt"
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{p}'\n")
    subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined], check=True)
    print(f"{slug}: unido -> {joined}")
def render(slug, out):
    plan_d = json.load(open(f"{TR}/plan_{slug}.json"))
    segs = plan_d["segments"]
    total = sum(e - s for s, e in segs)
    joined = f"{ROOT}/clips-work/renders/tmp_joined_{slug}.mp4"
    if not os.path.exists(joined):
        prepare(slug)
    ass = f"clips-work/subtitles/subs_{slug}.ass"
    fc = f"[0:v]crop=1180:935:130:45,scale=1440:1144:flags=lanczos,setsar=1[cam];"
    fc += f"[0:v]crop=1363:1320:38:1240,scale=1440:1416:flags=lanczos,setsar=1[game];"
    fc += f"[cam][game]vstack=inputs=2,drawbox=y=0:h=9:w=t/{total:.3f}*1440:color=0xA855F7@0.9:t=fill,drawtext=fontfile=fuentes/Barlow-ExtraBoldItalic.ttf:text='@vegetta777':fontsize=43:fontcolor=0xA855F7:bordercolor=black:borderw=3:x=w-tw-40:y=34,ass={ass}:fontsdir=fuentes[out]"
    os.chdir(ROOT)
    subprocess.run([FF, "-v", "error", "-y", "-i", joined, "-filter_complex", fc,
                    "-map", "[out]", "-map", "0:a",
                    "-af", "afade=t=in:st=0:d=0.25,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
                    "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out], check=True)
    print("render ->", out)
cmd = sys.argv[1]; slug = sys.argv[2]
if cmd == "plan": plan(slug)
elif cmd == "shift": shift(slug)
elif cmd == "pages": pages(slug)
elif cmd == "prepare": prepare(slug)
elif cmd == "render": render(slug, sys.argv[3])
