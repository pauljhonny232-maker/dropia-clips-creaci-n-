#!/usr/bin/env python3
"""Generador de subtítulos virales Barlow con reborde negro (estilo referencia).

- Barlow Black, mayúsculas, azul Rubius aproximado de la referencia (#8050F0).
- Contorno negro grueso + sombra, centrado.
- Pop de entrada por microfrase y resaltado de la palabra hablada.
- Posición configurable: 1076 split-screen / 1880 pantalla completa (PlayRes 1440x2560).
"""
import argparse
import json
import re
from pathlib import Path

W, H = 1440, 2560
AZUL = "&H00F05080"       # ASS &HAABBGGRR -> RGB #8050F0 (azul/violeta de referencia)
BLANCO = "&H00FFFFFF"
NEGRO = "&H00000000"
FONT = "Barlow Black"
TAM = 114
OUTLINE = 16
SHADOW = 6


def t_ass(ms):
    cs = max(0, int(round(ms / 10)))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def limpio(txt):
    txt = re.sub(r"\[.*?\]", "", txt)
    txt = txt.replace("\\", "").replace("{", "(").replace("}", ")")
    txt = re.sub(r"\s+", " ", txt).strip().upper()
    return txt


def paginas(caps, juntar=900, max_chars=34, max_palabras=7):
    """Microfrases legibles, cortadas por pausas y longitud."""
    pags = []
    for c in caps:
        texto = limpio(c["text"])
        if not texto:
            continue
        c = {**c, "word": texto}
        if not pags:
            pags.append([c])
            continue
        actual = pags[-1]
        chars = sum(len(x["word"]) + 1 for x in actual)
        pausa = c["startMs"] - actual[-1]["endMs"]
        desde_inicio = c["startMs"] - actual[0]["startMs"]
        if (pausa > 420 or desde_inicio > 2600 or len(actual) >= max_palabras
                or chars + len(texto) > max_chars):
            pags.append([c])
        else:
            actual.append(c)
    return pags


def generar(caps, y=1076, titulo=None, pop=True):
    estilo = (f"Style: Sub,{FONT},{TAM},{AZUL},{AZUL},{NEGRO},&H99000000,"
              f"-1,0,0,0,100,100,0,0,1,{OUTLINE},{SHADOW},5,70,70,0,1")
    lineas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        estilo, "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if titulo:
        # Etiqueta superior opcional para contexto, sin tapar subtítulos.
        lineas.append(f"Dialogue: 1,{t_ass(0)},{t_ass(3500)},Sub,,0,0,0,,{{\\fad(150,250)\\pos(720,250)}}{limpio(titulo)}")
    pags = paginas(caps)
    for i, pag in enumerate(pags):
        fin_pag = pags[i + 1][0]["startMs"] if i + 1 < len(pags) else pag[-1]["endMs"] + 250
        for j, w in enumerate(pag):
            ini = pag[0]["startMs"] if j == 0 else w["startMs"]
            fin = pag[j + 1]["startMs"] if j + 1 < len(pag) else fin_pag
            if fin <= ini:
                continue
            partes = []
            for k, x in enumerate(pag):
                if k == j:
                    partes.append(f"{{\\c{BLANCO}}}{x['word']}{{\\c{AZUL}}}")
                else:
                    partes.append(x["word"])
            texto = " ".join(partes)
            anim = "{\\fscx88\\fscy88\\t(0,90,\\fscx100\\fscy100)}" if pop else ""
            lineas.append(f"Dialogue: 0,{t_ass(ini)},{t_ass(fin)},Sub,,0,0,0,,"
                          f"{{\\pos(720,{y})\\fad(40,80)}}{anim}{texto}")
    return "\n".join(lineas) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("captions")
    ap.add_argument("salida")
    ap.add_argument("--y", type=int, default=1076)
    ap.add_argument("--titulo")
    ap.add_argument("--sin-pop", action="store_true")
    a = ap.parse_args()
    caps = json.loads(Path(a.captions).read_text(encoding="utf-8"))
    Path(a.salida).write_text(generar(caps, a.y, a.titulo, not a.sin_pop), encoding="utf-8")
    print("Subtítulos ->", a.salida)


if __name__ == "__main__":
    main()
