#!/usr/bin/env python3
# Genera un .ass (PlayRes 1440x2560) a partir de pages.json: subtítulo Barlow Black
# Italic 112 px morado #A855F7 con reborde negro, palabra activa #C084FC al 108%,
# centrado en y=1144 (la división cam/juego). Sin título ni etiqueta inicial
# (ambos retirados a petición del usuario, 2026-12-02).
import json, sys
from PIL import ImageFont
ROOT="/home/user/dropia-clips-creaci-n-"
FONT=ImageFont.truetype(ROOT+"/fuentes/Barlow-BlackItalic.ttf",112)
LIM=1180
def wpx(t): return FONT.getlength(t)
def wrap(words):
    lines,cur=[],""
    for w in words:
        t=(cur+" "+w).strip()
        if cur and wpx(t)>LIM: lines.append(cur); cur=w
        else: cur=t
    if cur: lines.append(cur)
    return lines
def ts(t):
    h=int(t//3600); m=int((t%3600)//60); s=t%60
    return f"{h}:{m:02d}:{s:05.2f}"
src,out=sys.argv[1],sys.argv[2]
d=json.load(open(src))
pages=d["pages"]
events=[]
for i,p in enumerate(pages):
    ws=p["words"]
    texts=[x["w"] for x in ws]
    lines=wrap(texts)
    # índice global de palabra -> (línea, posición en línea)
    nxt=pages[i+1]["words"][0]["t"][0] if i+1<len(pages) else None
    page_end=p.get("hold_until") or (nxt if nxt else ws[-1]["t"][1]+0.6)
    for j,w in enumerate(ws):
        ev_start=max(w["t"][0],0)
        ev_end=ws[j+1]["t"][0] if j+1<len(ws) else page_end
        parts=[]; k=0
        for li,line in enumerate(lines):
            toks=line.split(" ")
            row=[]
            for tok in toks:
                if k==j:
                    row.append("{\\c&H00FC84C0&\\fscx108\\fscy108}"+tok+"{\\r}")
                else:
                    row.append(tok)
                k+=1
            parts.append(" ".join(row))
        txt="\\N".join(parts)
        events.append((ts(ev_start),ts(ev_end),"Sub",r"{\pos(720,1144)}"+txt))
events.sort(key=lambda e:e[0])
ass=f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1440
PlayResY: 2560
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Barlow Black Italic,112,&H00F755A8,&H00F755A8,&H00000000,&H64000000,-1,-1,0,0,100,100,0,0,1,8,4,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, Effect, Text
"""
for s,e,st,t in events:
    ass+=f"Dialogue: 0,{s},{e},{st},,0,0,0,{t}\n"
open(out,"w").write(ass)
print("OK ->",out,len(events),"eventos")
