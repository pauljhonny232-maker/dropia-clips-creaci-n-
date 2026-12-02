#!/usr/bin/env python3
"""Descarga un tramo [inicio, fin) de un VOD de Twitch sin recorrer el VOD entero.

Obtiene el token de reproducción por GQL, pide el manifiesto HLS (usher), elige la
variante de calidad, lee la playlist de medios, calcula los tiempos acumulados de los
segmentos (sin suponer que duren 10 s) y escribe una playlist local solo con los
segmentos que cubren el intervalo (conservando EXT-X-MAP si es fMP4). ffmpeg la lee con
protocol_whitelist y copia el stream a MP4.

Uso:
  twitch_segment.py VOD_ID INICIO FIN SALIDA.mp4 [--pref best|1080p60|720p60|720p|worst]

Deja SALIDA.mp4 (empieza en el inicio del primer segmento que cubre INICIO) y
SALIDA.json con {"seg_start": <segundo del VOD donde empieza el mp4>, "start": ..., "end": ...,
"start_time": <pts inicial del mp4>, "audio_max_db": ..., "audio_mean_db": ...}.
El tiempo de un instante t del mp4 en el VOD es: seg_start + (t - start_time).
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request

CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"
GQL = "https://gql.twitch.tv/gql"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def http_get(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def gql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(
        GQL, data=body,
        headers={"Client-ID": CLIENT_ID, "Content-Type": "application/json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def vod_info(vod_id):
    q = ("query($id:ID!){ video(id:$id){ id title lengthSeconds createdAt publishedAt } }")
    return gql(q, {"id": vod_id})["data"]["video"]


def access_token(vod_id):
    q = ('mutation($id:ID!){ playbackAccessToken(namespace:"vod", id:$id, '
         'params:{platform:"web", playerBackend:"html5", playerType:"site"}) { value signature } }')
    data = gql(q, {"id": vod_id})["data"]["playbackAccessToken"]
    return data["value"], data["signature"]


def parse_master(text, base_url):
    lines = text.splitlines()
    variants = []
    for i, line in enumerate(lines):
        if line.startswith("#EXT-X-STREAM-INF:"):
            attrs = {}
            for kv in line[len("#EXT-X-STREAM-INF:"):].split(","):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    attrs[k.strip().upper()] = v.strip().strip('"')
            for j in range(i + 1, len(lines)):
                if lines[j].strip() and not lines[j].startswith("#"):
                    variants.append((attrs, urllib.parse.urljoin(base_url, lines[j].strip())))
                    break
    return variants


def variant_score(v):
    attrs, _ = v
    w, h = (int(x) for x in attrs.get("RESOLUTION", "0x0").lower().split("x"))
    fr = float(attrs.get("FRAME-RATE", "30").rstrip(","))
    br = int(attrs.get("BANDWIDTH", "0"))
    return (br, h, fr, w)


def choose_variant(variants, pref):
    if not variants:
        raise SystemExit("El manifiesto no tiene variantes")
    if pref == "best":
        return max(variants, key=variant_score), None
    if pref == "worst":
        return min(variants, key=variant_score), None
    m = re.match(r"(\d+)p(\d+)?$", pref)
    if not m:
        raise SystemExit(f"--pref no válido: {pref}")
    want_h = int(m.group(1))
    want_fr = int(m.group(2)) if m.group(2) else None
    cands = [v for v in variants if variant_score(v)[1] == want_h
             and (want_fr is None or abs(variant_score(v)[2] - want_fr) < 0.1)]
    if not cands:
        cands = [v for v in variants if variant_score(v)[1] == want_h]
    if not cands:
        print(f"Aviso: no hay variante {pref}; se usa la mejor", file=sys.stderr)
        return max(variants, key=variant_score), None
    return max(cands, key=variant_score), pref


def parse_media(text, base_url):
    segs, init_uri = [], None
    target, version, media_seq = 10, 3, 0
    cur, seq = None, 0
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXT-X-TARGETDURATION:"):
            target = int(float(line.split(":", 1)[1]))
        elif line.startswith("#EXT-X-VERSION:"):
            version = int(line.split(":", 1)[1])
        elif line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            media_seq = int(line.split(":", 1)[1])
            seq = media_seq
        elif line.startswith("#EXT-X-MAP:"):
            m = re.search(r'URI="([^"]+)"', line)
            init_uri = urllib.parse.urljoin(base_url, m.group(1))
        elif line.startswith("#EXTINF:"):
            cur = {"duration": float(line[len("#EXTINF:"):].split(",")[0]), "uri": None, "seq": seq}
        elif line and not line.startswith("#"):
            if cur is not None:
                cur["uri"] = urllib.parse.urljoin(base_url, line)
                segs.append(cur)
                cur = None
                seq += 1
    return segs, init_uri, target, version, media_seq


def select_segments(segs, start, end):
    t, first, last, seg_start = 0.0, None, None, 0.0
    for i, s in enumerate(segs):
        s_start, s_end = t, t + s["duration"]
        if first is None and s_end > start:
            first, seg_start = i, s_start
        if s_start < end:
            last = i
        t = s_end
    if first is None or last is None or last < first:
        raise SystemExit(f"El intervalo {start}-{end} queda fuera del VOD (dura {t:.1f} s)")
    return first, last, seg_start, t


def write_local_playlist(path, segs, first, last, init_uri, target, version):
    chosen = segs[first:last + 1]
    with open(path, "w") as f:
        f.write("#EXTM3U\n")
        f.write(f"#EXT-X-VERSION:{max(version, 6) if init_uri else version}\n")
        f.write(f"#EXT-X-TARGETDURATION:{max(target, math.ceil(max(s['duration'] for s in chosen)))}\n")
        f.write(f"#EXT-X-MEDIA-SEQUENCE:{segs[first]['seq']}\n")
        f.write("#EXT-X-PLAYLIST-TYPE:VOD\n")
        if init_uri:
            f.write(f'#EXT-X-MAP:URI="{init_uri}"\n')
        for s in chosen:
            f.write(f"#EXTINF:{s['duration']:.5f},\n{s['uri']}\n")
        f.write("#EXT-X-ENDLIST\n")
    return chosen


def run(cmd):
    print("+", " ".join(c if " " not in c else repr(c) for c in cmd[:6]), "...", flush=True)
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(path):
    ff = ffmpeg_exe()
    p = run([ff, "-hide_banner", "-i", path])
    err = p.stderr
    info = {}
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+), start: (-?[\d.]+)", err)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        info["start_time"] = float(m.group(4))
    m = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", err)
    if m:
        info["width"], info["height"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"Video: .*? ([\d.]+) fps", err)
    if m:
        info["fps"] = float(m.group(1))
    info["has_audio"] = "Audio:" in err
    return info


def audio_levels(path):
    ff = ffmpeg_exe()
    p = run([ff, "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    out = {}
    m = re.search(r"mean_volume: (-?[\d.]+) dB", p.stderr)
    if m:
        out["mean_db"] = float(m.group(1))
    m = re.search(r"max_volume: (-?[\d.]+) dB", p.stderr)
    if m:
        out["max_db"] = float(m.group(1))
    return out


def download_segment(vod_id, start, end, out, pref="best", keep_playlist=False):
    """Descarga [start, end) del VOD a `out` y devuelve el diccionario del sidecar."""
    if end <= start:
        raise SystemExit("FIN debe ser mayor que INICIO")
    info = vod_info(vod_id)
    print(f"VOD {info['id']}: «{info['title']}» ({info['lengthSeconds']} s)", flush=True)
    if end > info["lengthSeconds"] + 1:
        raise SystemExit("El intervalo pedido sobrepasa la duración del VOD")

    token, sig = access_token(vod_id)
    qs = urllib.parse.urlencode({
        "nauth": token, "nauthsig": sig,
        "allow_audio_only": "true", "allow_source": "true", "p": "1200000", "player": "twitchweb",
    })
    master_url = f"https://usher.ttvnw.net/vod/{vod_id}.m3u8?{qs}"
    master = http_get(master_url).decode("utf-8", "replace")
    if not master.lstrip().startswith("#EXTM3U"):
        raise SystemExit("usher no devolvió un manifiesto:\n" + master[:300])
    variants = parse_master(master, master_url)
    if not variants:  # manifiesto de una sola variante
        variants = [({}, master_url)]
    (attrs, media_url), _ = choose_variant(variants, pref)
    print(f"Variante: {attrs.get('RESOLUTION', '?')} @ {attrs.get('FRAME-RATE', '?')} "
          f"{int(attrs.get('BANDWIDTH', '0')) // 1000} kbps", flush=True)

    media = http_get(media_url).decode("utf-8", "replace")
    segs, init_uri, target, version, _ = parse_media(media, media_url)
    first, last, seg_start, total = select_segments(segs, start, end)
    chosen = write_local_playlist(out + ".m3u8", segs, first, last, init_uri, target, version)
    print(f"VOD {total:.1f} s en {len(segs)} segmentos; se usan {len(chosen)} "
          f"(índices {first}-{last}), empiezan en {seg_start:.3f} s", flush=True)

    ff = ffmpeg_exe()
    tmp = out + ".part.mp4"
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-stats", "-y",
           "-protocol_whitelist", "file,http,https,tcp,tls,crypto", "-allowed_extensions", "ALL",
           "-i", out + ".m3u8", "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
           "-movflags", "+faststart", tmp]
    p = run(cmd)
    if p.returncode != 0:
        print(p.stderr[-3000:], file=sys.stderr)
        raise SystemExit("ffmpeg falló al descargar el tramo")
    os.replace(tmp, out)

    meta = probe(out)
    levels = audio_levels(out)
    sidecar = {
        "vod_id": vod_id, "title": info["title"], "requested": [start, end],
        "seg_start": seg_start, "segments": [first, last], "start_time": meta.get("start_time", 0.0),
        "file_duration": meta.get("duration"), "width": meta.get("width"), "height": meta.get("height"),
        "fps": meta.get("fps"), "has_audio": meta.get("has_audio"), "audio": levels,
    }
    with open(os.path.splitext(out)[0] + ".json", "w") as f:
        json.dump(sidecar, f, ensure_ascii=False, indent=1)
    if not keep_playlist:
        os.remove(out + ".m3u8")
    print(json.dumps(sidecar, ensure_ascii=False, indent=1))
    if not meta.get("has_audio"):
        print("AVISO: el tramo no tiene pista de audio", file=sys.stderr)
    elif levels.get("max_db", 0) < -40:
        print(f"AVISO: audio prácticamente silencioso (max {levels.get('max_db')} dB): "
              "segmento silenciado por Twitch", file=sys.stderr)
    return sidecar


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vod_id")
    ap.add_argument("start", type=float)
    ap.add_argument("end", type=float)
    ap.add_argument("out")
    ap.add_argument("--pref", default="best")
    ap.add_argument("--keep-playlist", action="store_true")
    args = ap.parse_args()
    download_segment(args.vod_id, args.start, args.end, args.out, args.pref, args.keep_playlist)


if __name__ == "__main__":
    main()
