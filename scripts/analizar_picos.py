#!/usr/bin/env python3
"""Lee comentarios JSONL y genera picos de chat para selección de clips."""
import argparse
import json
import re
from pathlib import Path

BIN = 10
RISA = re.compile(r"(ja){2,}|(je){2,}|(js){2,}|\bx+d+\b|kekw|lul|lmao|omegalul|😂|🤣|\bclip|pendej|la cag|nmms|wtf", re.I)
VOTO = re.compile(r"^\W*(s+i+|n+o+|\d{1,3})\W*$", re.I)
HYPE = re.compile(r"\b(clip|clipit|clipea|clipazo|niko|wilson|final|best ending|increible|increíble|no puede ser|wtf|madre mia|madre mía|dios|bestia|top|épico|epico|historia|leyenda|cojones|hostia|joder|ostia|ostias)\b", re.I)


def peso(texto):
    if RISA.search(texto):
        return 2.0
    if VOTO.match(texto):
        return 0.25
    if HYPE.search(texto):
        return 1.5
    return 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("salida")
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--separacion", type=int, default=45)
    ap.add_argument("--saltar", type=int, default=300)
    a = ap.parse_args()
    msgs = []
    with open(a.jsonl, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("t") is not None and r.get("text"):
                    msgs.append((float(r["t"]), r["text"]))
            except Exception:
                pass
    bins = {}
    for t, text in msgs:
        if t < a.saltar:
            continue
        b = int(t // BIN)
        d = bins.setdefault(b, {"score": 0.0, "count": 0, "msgs": []})
        d["score"] += peso(text)
        d["count"] += 1
        d["msgs"].append((t, text))
    elegidos = []
    for b, d in sorted(bins.items(), key=lambda kv: (-kv[1]["score"], kv[0])):
        if all(abs(b - e["bin"]) * BIN >= a.separacion for e in elegidos):
            elegidos.append({"bin": b, **d})
        if len(elegidos) >= a.top:
            break
    elegidos.sort(key=lambda e: e["bin"])
    candidatos = []
    for i, e in enumerate(elegidos, 1):
        pico = e["bin"] * BIN
        ctx = [(t, m) for t, m in msgs if pico - 45 <= t <= pico + 75]
        ctx = sorted(ctx, key=lambda tm: (-peso(tm[1]), tm[0]))[:40]
        candidatos.append({"n": i, "pico": pico, "inicio_analisis": max(0, pico - 75),
                           "fin_analisis": pico + 105, "puntos": round(e["score"], 2),
                           "mensajes_10s": e["count"],
                           "chat": [{"t": round(t, 2), "m": m} for t, m in sorted(ctx)]})
    Path(a.salida).write_text(json.dumps(candidatos, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"Mensajes: {len(msgs)} | Picos: {len(candidatos)}"]
    for c in sorted(candidatos, key=lambda c: -c["puntos"]):
        lines.append(f"#{c['n']:02} {c['pico']//3600}:{c['pico']%3600//60:02}:{c['pico']%60:02} "
                     f"puntos={c['puntos']} msgs={c['mensajes_10s']} | " +
                     " / ".join(m["m"] for m in c["chat"][:5]))
    Path(a.salida).with_name("resumen_picos.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:60]))


if __name__ == "__main__":
    main()
