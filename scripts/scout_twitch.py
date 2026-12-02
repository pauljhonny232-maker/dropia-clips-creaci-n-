#!/usr/bin/env python3
"""Extrae chat, clips y picos reales de un VOD de Twitch para seleccionar clips virales.

Se ejecuta preferiblemente en GitHub Actions (Twitch bloqueado en algunos entornos).
Salida: scouting/<vod>/picos.json, clips.json, resumen.txt y miniaturas de los picos.
"""
import argparse
import json
import math
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = 10
RISA = re.compile(r"(ja){2,}|(je){2,}|(js){2,}|\bx+d+\b|kekw|lul|lmao|omegalul|😂|🤣|\bclip|pendej|la cag|nmms|wtf", re.I)
VOTO = re.compile(r"^\W*(s+i+|n+o+|\d{1,3})\W*$", re.I)
HYPE = re.compile(r"\b(clip|clipit|clipea|clipazo|niko|wilson|final|best ending|increible|increíble|no puede ser|wtf|madre mia|madre mía|dios|bestia|top|épico|epico|historia|leyenda)\b", re.I)


def peso(texto):
    if RISA.search(texto):
        return 2.0
    if VOTO.match(texto):
        return 0.25
    if HYPE.search(texto):
        return 1.5
    return 1.0


def gql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request("https://gql.twitch.tv/gql", data=body, headers={
        "Client-ID": "kimne78kx3ncx6brgo4mv6wki5h1ko",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0",
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def metadata_y_clips(vod, login):
    meta = {}
    try:
        q = """query($id:ID!){video(id:$id){id title lengthSeconds createdAt viewCount
        game{id displayName} owner{id login displayName} mutedSegments{duration offset}}}"""
        meta = gql(q, {"id": vod}).get("data", {}).get("video") or {}
    except Exception as e:
        print("metadata error", repr(e), file=sys.stderr)
    clips = []
    try:
        q = """query($login:String!){user(login:$login){clips(first:100,criteria:{period:LAST_MONTH,sort:VIEWS_DESC}){
        edges{node{slug title viewCount createdAt durationSeconds videoOffsetSeconds url
        video{id title} game{displayName} thumbnailURL}}}}}"""
        data = gql(q, {"login": login}).get("data", {}).get("user") or {}
        clips = [e["node"] for e in data.get("clips", {}).get("edges", [])]
    except Exception as e:
        print("clips error", repr(e), file=sys.stderr)
    return meta, clips


def descargar_chat(vod, destino):
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    exe = ROOT / "bin" / "TwitchDownloaderCLI"
    if not exe.exists():
        raise SystemExit("Falta TwitchDownloaderCLI en bin/")
    subprocess.run([str(exe), "chatdownload", "--id", str(vod), "-o", str(destino), "--compression", "None"], check=True)
    return destino


def leer_mensajes(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for c in data.get("comments", []):
        try:
            t = float(c["content_offset_seconds"])
            m = c["message"]["body"]
            out.append((t, m))
        except (KeyError, TypeError, ValueError):
            pass
    return out, data


def picos(msgs, top=50, separacion=45, saltar=300, min_score=0):
    bins = {}
    for t, text in msgs:
        if t < saltar:
            continue
        b = int(t // BIN)
        bins.setdefault(b, {"score": 0.0, "count": 0, "msgs": []})
        bins[b]["score"] += peso(text)
        bins[b]["count"] += 1
        bins[b]["msgs"].append((t, text))
    elegidos = []
    for b, d in sorted(bins.items(), key=lambda kv: (-kv[1]["score"], kv[0])):
        if d["score"] < min_score:
            continue
        if all(abs(b - e["bin"]) * BIN >= separacion for e in elegidos):
            elegidos.append({"bin": b, **d})
        if len(elegidos) >= top:
            break
    elegidos.sort(key=lambda e: e["bin"])
    return bins, elegidos


def contexto(msgs, inicio, fin, maximo=40):
    ctx = [(t, m) for t, m in msgs if inicio <= t <= fin]
    # Prioriza mensajes con risas/hype y conserva una muestra cronológica.
    top = sorted(ctx, key=lambda tm: (-peso(tm[1]), tm[0]))[:maximo]
    return [{"t": round(t, 2), "m": m} for t, m in sorted(top)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vod")
    ap.add_argument("--login", default="rubius")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--separacion", type=int, default=45)
    ap.add_argument("--saltar", type=int, default=300)
    ap.add_argument("--salida", default=None)
    a = ap.parse_args()

    outdir = Path(a.salida) if a.salida else ROOT / "scouting" / a.vod
    outdir.mkdir(parents=True, exist_ok=True)
    meta, clips = metadata_y_clips(a.vod, a.login)
    (outdir / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (outdir / "clips.json").write_text(json.dumps(clips, ensure_ascii=False, indent=1), encoding="utf-8")
    chat_path = descargar_chat(a.vod, outdir / "chat.json")
    msgs, raw = leer_mensajes(chat_path)
    print(f"Chat: {len(msgs)} mensajes")
    bins, elegidos = picos(msgs, a.top, a.separacion, a.saltar)

    # Clips de viewers cuyo video de origen es este VOD: señal externa de momentos de impacto.
    clips_vod = []
    for c in clips:
        if str((c.get("video") or {}).get("id") or "").lstrip("v") == str(a.vod):
            clips_vod.append(c)
    clips_vod.sort(key=lambda c: -(c.get("viewCount") or 0))

    candidatos = []
    for i, e in enumerate(elegidos, 1):
        peak = e["bin"] * BIN
        # Ventana generosa para decidir el arco narrativo con transcripción posterior.
        ini, fin = max(0, peak - 75), peak + 105
        cercanos = []
        for c in clips_vod:
            off = c.get("videoOffsetSeconds")
            if off is not None and abs(off - peak) <= 150:
                cercanos.append({"title": c.get("title"), "views": c.get("viewCount"),
                                 "offset": off, "slug": c.get("slug"), "url": c.get("url")})
        candidatos.append({
            "n": i,
            "pico": peak,
            "inicio_analisis": ini,
            "fin_analisis": fin,
            "puntos": round(e["score"], 2),
            "mensajes_10s": e["count"],
            "clips_viewers": cercanos,
            "chat": contexto(msgs, peak - 45, peak + 75),
        })
    (outdir / "picos.json").write_text(json.dumps(candidatos, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [f"VOD {a.vod}: {meta.get('title')}", f"Duración: {meta.get('lengthSeconds')} s | Vistas: {meta.get('viewCount')}",
             f"Mensajes: {len(msgs)} | Clips de viewers del VOD: {len(clips_vod)}", ""]
    lines.append("TOP CLIPS DE VIEWERS:")
    for c in clips_vod[:25]:
        lines.append(f"  {c.get('viewCount'):>8} views | offset {c.get('videoOffsetSeconds')} | {c.get('title')} | {c.get('url')}")
    lines.append("\nPICOS DE CHAT (orden cronológico):")
    for c in candidatos:
        lines.append(f"#{c['n']:02} {c['pico']//3600}:{c['pico']%3600//60:02}:{c['pico']%60:02} "
                     f"puntos={c['puntos']} msgs={c['mensajes_10s']} clips={len(c['clips_viewers'])}")
        for m in c["chat"][:8]:
            lines.append(f"    [{m['t']:.1f}] {m['m']}")
    (outdir / "resumen.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
