#!/usr/bin/env python3
# Construye pages.json a partir de la transcripción whisper palabra a palabra.
# Reglas: páginas cortas (estilo Vegetta), parten en puntuación [.!?…], máx. 6 palabras
# o bloque ~3.4 s, anidadas a 2 líneas medidas con Barlow Black Italic 112 px.
import json, re, sys
from PIL import ImageFont
FONT = ImageFont.truetype("fuentes/Barlow-BlackItalic.ttf", 112)
MAXW = 1180  # ancho útil líneatura (1440)
def wpx(t): return FONT.getlength(t)
def two_lines_ok(words):
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if cur and wpx(trial) > MAXW:
            lines.append(cur); cur = w
        else:
            cur = trial
    if cur: lines.append(cur)
    return len(lines) <= 2
def wrap(words):
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if cur and wpx(trial) > MAXW:
            lines.append(cur); cur = w
        else:
            cur = trial
    if cur: lines.append(cur)
    return "|".join(lines)
src, out = sys.argv[1], sys.argv[2]
words = json.load(open(src))
words = [w for w in words if w["text"].strip()]
pages, cur = [], []
GAP = 0.85
for i, w in enumerate(words):
    if cur:
        gap = w["start"] - cur[-1]["end"]
        span = w["end"] - cur[0]["start"]
        joined = cur + [w]
        too_many = len(joined) > 6
        too_long = span > 3.4
        if gap > GAP or too_many or too_long or not two_lines_ok([x["text"] for x in joined]):
            pages.append(cur); cur = []
    cur.append(w)
    if re.search(r'[.!?…\u00bb]$', w["text"]) and len(cur) >= 2:
        # respetar pausas naturales tras un final de frase
        nxt = words[i+1] if i+1 < len(words) else None
        if nxt is None or (nxt["start"] - w["end"] > 0.25) or len(cur) >= 4:
            pages.append(cur); cur = []
if cur: pages.append(cur)
# fusionar páginas huérfanas de 1 palabra con la siguiente si cabe en 2 líneas
merged = []
i = 0
while i < len(pages):
    p = pages[i]
    if len(p) == 1 and i + 1 < len(pages):
        q = pages[i+1]
        j = p + q
        if len(j) <= 7 and two_lines_ok([x["text"] for x in j]):
            merged.append(j); i += 2; continue
    if len(p) == 1 and merged:
        q = merged[-1]
        j = q + p
        if len(j) <= 7 and two_lines_ok([x["text"] for x in j]):
            merged[-1] = j; i += 1; continue
    merged.append(p); i += 1
pages = merged
pj = []
for p in pages:
    pj.append({"words": [{"t": [round(x["start"],3), round(x["end"],3)], "w": x["text"]} for x in p]})
json.dump({"pages": pj}, open(out, "w"), ensure_ascii=False, indent=1)
n = 0
for p in pj:
    n += len(p["words"])
    print(f"[{p['words'][0]['t'][0]:6.2f}] {' '.join(x['w'] for x in p['words'])}")
print(f"paginas={len(pj)} palabras={n} -> {out}")
