#!/usr/bin/env python3
"""Descarga comentarios de un VOD por bloques usando GraphQL inline de Twitch.

Evita la descarga completa del chat y permite muestrear picos de actividad con pocas peticiones.
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

QUERY = """query($id:ID!,$offset:Int!){video(id:$id){comments(contentOffsetSeconds:$offset){
edges{node{id contentOffsetSeconds commenter{login displayName}
message{fragments{text} userColor}}}}}}"""


def gql(vod, offset, reintentos=6):
    body = json.dumps({"query": QUERY, "variables": {"id": str(vod), "offset": int(offset)}}).encode()
    req = urllib.request.Request("https://gql.twitch.tv/gql", data=body, headers={
        "Client-ID": "kimne78kx3ncx6brgo4mv6wki5h1ko", "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0"})
    for intento in range(reintentos):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                data = json.load(r)
            if data.get("errors"):
                raise RuntimeError(str(data["errors"])[:500])
            return data
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(min(30, 2 ** intento))
                continue
            raise
        except Exception:
            if intento == reintentos - 1:
                raise
            time.sleep(min(30, 2 ** intento))
    raise RuntimeError("GraphQL sin respuesta")


def texto_mensaje(node):
    frags = ((node.get("message") or {}).get("fragments") or [])
    return "".join(f.get("text") or "" for f in frags)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vod")
    ap.add_argument("salida")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--hasta", type=int, default=30000)
    ap.add_argument("--paso", type=int, default=60)
    ap.add_argument("--pausa", type=float, default=0.15)
    a = ap.parse_args()
    out = Path(a.salida)
    out.parent.mkdir(parents=True, exist_ok=True)
    vistos = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            try:
                vistos.add(json.loads(line)["id"])
            except Exception:
                pass
        print(f"Reanudando: {len(vistos)} mensajes ya guardados")
    with out.open("a", encoding="utf-8") as f:
        for offset in range(a.desde, a.hasta, a.paso):
            data = gql(a.vod, offset)
            edges = (((data.get("data") or {}).get("video") or {}).get("comments") or {}).get("edges") or []
            nuevos = 0
            for e in edges:
                n = e.get("node") or {}
                if n.get("id") in vistos:
                    continue
                vistos.add(n.get("id"))
                rec = {"id": n.get("id"), "t": n.get("contentOffsetSeconds"),
                       "user": (n.get("commenter") or {}).get("displayName"),
                       "text": texto_mensaje(n)}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                nuevos += 1
            f.flush()
            if offset % 600 == 0:
                print(f"offset {offset}: {len(edges)} recibidos, {nuevos} nuevos, total {len(vistos)}", flush=True)
            time.sleep(a.pausa)
    print(f"Listo: {len(vistos)} mensajes en {out}")


if __name__ == "__main__":
    main()
