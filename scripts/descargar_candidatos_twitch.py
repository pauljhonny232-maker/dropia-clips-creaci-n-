#!/usr/bin/env python3
"""Descarga ventanas candidatas de un VOD de Twitch en un PC con acceso a Twitch.

Usa los picos de chat ya guardados en scouting/<vod>/picos_gql.json y baja solo esos
tramos (no el VOD completo). En el sandbox de Arena no puede descargar Twitch; ejecútalo
en Windows con yt-dlp, ffmpeg y acceso al VOD.

Ejemplo:
  python scripts/descargar_candidatos_twitch.py https://www.twitch.tv/videos/2946312362
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from chat_clips import tramo_twitch, vid_id  # noqa: E402

DEFAULT_VOD = "https://www.twitch.tv/videos/2946312362"
DEFAULT_PICOS = ROOT / "scouting" / "2946312362" / "picos_gql.json"
FMT = "1080p60/best"


def elegir(picos, top=19, separacion=120, saltar=300):
    """Elige picos por puntuación y separa las ventanas para evitar solapes."""
    candidatos = sorted(
        (p for p in picos if int(p.get("pico", 0)) >= saltar),
        key=lambda p: (-float(p.get("puntos", 0)), int(p.get("pico", 0))),
    )
    elegidos = []
    for p in candidatos:
        t = int(p["pico"])
        if all(abs(t - int(x["pico"])) >= separacion for x in elegidos):
            elegidos.append(p)
            if len(elegidos) >= top:
                break
    return sorted(elegidos, key=lambda p: int(p["pico"]))


def formato_tiempo(segundos):
    s = max(0, int(segundos))
    return f"{s // 3600:02}:{s % 3600 // 60:02}:{s % 60:02}"


def construir_plan(picos, dur, antes, top, separacion, saltar):
    plan = []
    for n, p in enumerate(elegir(picos, top, separacion, saltar), 1):
        pico = int(p["pico"])
        inicio = max(0, pico - antes)
        fin = inicio + dur
        plan.append({
            "n": n,
            "pico": pico,
            "pico_hms": formato_tiempo(pico),
            "inicio": inicio,
            "fin": fin,
            "inicio_hms": formato_tiempo(inicio),
            "fin_hms": formato_tiempo(fin),
            "duracion": dur,
            "puntos_chat": float(p.get("puntos", 0)),
            "mensajes_ejemplo": [x.get("m", "") for x in p.get("chat", [])[:5]],
            "archivo": f"fuente_{n:02}.mp4",
            "estado": "pendiente",
        })
    return plan


def main():
    ap = argparse.ArgumentParser(description="Extrae segmentos candidatos de un VOD de Twitch.")
    ap.add_argument("url", nargs="?", default=DEFAULT_VOD)
    ap.add_argument("--picos", type=Path, default=DEFAULT_PICOS)
    ap.add_argument("--salida", type=Path, default=ROOT / "trabajo" / "2946312362_fuentes")
    ap.add_argument("--top", type=int, default=19)
    ap.add_argument("--score-order", action="store_true",
                    help="numera candidatos por puntuación (útil para encontrar reemplazos si hay audio silenciado)")
    ap.add_argument("--dur", type=int, default=75)
    ap.add_argument("--antes", type=int, default=45)
    ap.add_argument("--separacion", type=int, default=None,
                    help="separación mínima entre picos; por defecto duracion + antes")
    ap.add_argument("--saltar", type=int, default=300, help="ignorar saludos al inicio del VOD")
    ap.add_argument("--dry-run", action="store_true", help="imprime el plan sin conectarse a Twitch")
    ap.add_argument("--forzar", action="store_true", help="volver a descargar aunque el archivo ya exista")
    a = ap.parse_args()

    if a.dur < 60:
        ap.error("la duración mínima pedida para estos clips es 60 segundos")
    if not a.picos.is_file():
        ap.error(f"no encuentro el archivo de picos: {a.picos}")
    try:
        picos = json.loads(a.picos.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        ap.error(f"no pude leer el archivo de picos: {e}")

    vod_id = vid_id(a.url)
    separation = a.separacion if a.separacion is not None else a.dur + a.antes
    plan = construir_plan(picos, a.dur, a.antes, a.top, separation, a.saltar)
    if a.score_order:
        plan.sort(key=lambda p: (-p["puntos_chat"], p["pico"]))
        for n, p in enumerate(plan, 1):
            p["n"] = n
            p["archivo"] = f"fuente_{n:02}.mp4"
    if len(plan) < a.top:
        ap.error(f"solo hay {len(plan)} picos suficientemente separados; se pidieron {a.top}")

    a.salida.mkdir(parents=True, exist_ok=True)
    manifiesto = {
        "vod_id": vod_id,
        "vod_url": a.url,
        "fuente_picos": str(a.picos),
        "criterio": f"top {a.top} picos de chat, separación mínima {separation}s",
        "duracion_segmento_s": a.dur,
        "clips": plan,
    }
    manifiesto_path = a.salida / "plan_segmentos.json"
    manifiesto_path.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"VOD {vod_id} — {len(plan)} segmentos candidatos de {a.dur}s")
    for p in plan:
        print(f"{p['n']:02} | {p['inicio_hms']}–{p['fin_hms']} | pico {p['pico_hms']} | "
              f"{p['puntos_chat']:.2f} pts | {' / '.join(p['mensajes_ejemplo'][:2])}")
    print("Plan:", manifiesto_path)
    if a.dry_run:
        return

    fallos = []
    for p in plan:
        destino = a.salida / p["archivo"]
        if destino.exists() and destino.stat().st_size > 0 and not a.forzar:
            p["estado"] = "ya_existia"
            print("Omitido (ya existe):", destino)
            continue
        temporal = a.salida / f".tmp_{p['n']:02}.mp4"
        temporal.unlink(missing_ok=True)
        try:
            print(f"Descargando #{p['n']:02}: {p['inicio_hms']}–{p['fin_hms']}", flush=True)
            tramo_twitch(a.url, FMT, p["inicio"], p["fin"], temporal)
            if not temporal.is_file() or temporal.stat().st_size == 0:
                raise RuntimeError("Twitch/yt-dlp no produjo un MP4")
            temporal.replace(destino)
            p["estado"] = "descargado"
            p["bytes"] = destino.stat().st_size
            print("Listo:", destino, flush=True)
        except Exception as e:
            temporal.unlink(missing_ok=True)
            p["estado"] = "error"
            p["error"] = str(e)
            fallos.append(p["n"])
            print(f"Error en #{p['n']:02}: {e}", file=sys.stderr, flush=True)
        finally:
            manifiesto_path.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8")

    if fallos:
        raise SystemExit(f"Fallaron los segmentos: {', '.join(f'{n:02}' for n in fallos)}. Revisa {manifiesto_path}")
    print(f"Extracción completa: {a.salida}")


if __name__ == "__main__":
    main()
