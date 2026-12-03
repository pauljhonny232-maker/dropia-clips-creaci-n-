# HANDOFF — Clips GTA 6 (Vegetta / TheGrefg) — 2026-12-02
Documento para retomar el trabajo en otro chat sin perder el contexto ni re-analizar.
Ver también `clips-work/README.md` (guía del pipeline) y `clips-work/ESTADO.md` (bitácora viva).

## Objetivo permanente
Clips verticales **9:16** para YouTube Shorts / TikTok / Reels a partir de los directos/VODs de GTA VI.
Idioma de los subtítulos: **español**. Los picos de chat NO se analizan; se analizan los clips
y se recortan los tramos muertos. No reeditar lo ya publicado. Prioridad: **Vegetta primero, TheGrefg después**.

## Estándar de exportación (obligatorio, verificado)
- 1440×2560 (2K QHD vertical) · **60 fps** · H.264 **High** · CRF 18 · yuv420p · BT.709 (primaries/trc/colorspace) · +faststart.
- Audio: AAC 48 kHz, 192 kbps, estéreo.
- Verificación: `ffmpeg -v error -i out.mp4 -f null -` (decode OK) + `ffmpeg -i` para confirmar stream (1440x2560, ~60 fps) + MD5 local vs `md5Checksum` que devuelve Drive tras subir.

## Fuentes
- Estructura de la fuente: vertical 1440×2560 ya montada (webcam del streamer **arriba**, juego **abajo**), con **subtítulos quemados** (blancos con reborde negro, palabra activa en morado) cruzando la división ~y 1010–1300 → se eliminan por crop.
- Los "picos" de Vegetta (18 vídeos, ~810 MB) están git-ignorados en `clips-work/sources/vegetta_<slug>.mp4` y en Drive carpeta Picos `1lHhKVaaAdTy0gW5-jk9Ss_4FonRGjiAV`.
- TheGrefg: **sin metraje en el sandbox ni en Drive** (búsquedas `2946594694`/`Gref`/`TheGrefg` = 0; sin shared drives). Red hacia Twitch/YouTube/CDN bloqueada (curl `000`/exit 35). `fetch_page` lee solo el HTML (metadatos del VOD, no el vídeo). **Hace falta que el usuario suba el directo o los picos a Drive o los adjunte al chat.**

## Crop / composición (filter chain)
- Cámara: `crop=1180:935:130:45` → `scale=1440:1144:flags=lanczos,setsar=1`
- Juego: `crop=1363:1320:38:1240` (estándar) → `scale=1440:1416:flags=lanczos,setsar=1`
  - Variants: clips con purple-box abajo (05 y 08): `crop=1345:1040:47:1240`; clip 07 (escena oscura): crop estándar.
- `vstack=inputs=2` (1144+1416=2560)
- Barra de progreso: `drawbox=y=0:h=9:w=t/<DUR>*1440:color=0xA855F7@0.9:t=fill`
- Marca de agua (esquina sup-dcha): `drawtext=fontfile=fuentes/Barlow-ExtraBoldItalic.ttf:text='@vegetta777':fontsize=43:fontcolor=0xA855F7:bordercolor=black:borderw=3:x=w-tw-40:y=34`
- `ass=<subs>.ass:fontsdir=fuentes` al final.
- Audio: `afade=t=in:st=0:d=0.25,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000`
- **Colores por streamer:** Vegetta = morado **#A855F7**; TheGrefg = **ROJO**. No inventar otros.

## Subtítulos (estilo Vegetta)
- Barlow **Black Italic** 112 px · color base #A855F7 · outline negro 8 · shadow 4 · `PlayRes 1440x2560` · `\pos(720,1144)` (centrado en la división).
- Palabra activa: `#C084FC` al **108%** (override `{\c&H00FC84C0&\fscx108\fscy108}…{\r}`).
- Páginas: ≤6 palabras o ~3,4 s; corte tras puntuación `[.!?…»]`; máx. 2 líneas medidas con Barlow Black Italic 112 px y límite 1180 px; unir huérfanas de 1 palabra; `build_pages.py` con GAP 0,85 s.
- `gen_ass.py`: cada evento = una palabra; `hold_until` hasta la siguiente página (o +0,6 s); YuGlGameMatrix TV.709; Alignment 5.
- Juegos con subtítulos en-game (diálogos NPC) se conservan sin tocar.
- Sin desenfoque inicial, sin título, sin etiqueta "GTA VI — @VEGETTA777" (eliminados 2026-12-02). Solo: barra de progreso + marca + subtítulos.

## Pipeline paso a paso
1. (Si hay que re-transcribir) `clips-work/scripts/transcribe.py audio.wav out.json` — faster-whisper, modelo **CT2 int8 local** (`clips-work/tmp_model/`, gitignored; fuente: npm `@tabatajahoda/clapia-whisper-small-p0..p3` p0–p3 concatenadas + sha256). **HF bloqueado.** Params: `language="es"`, word_timestamps, beam 5, temp 0, `no_speech_threshold=0.6`, `vad_filter=True`, `hallucination_silence_threshold=2.0`, `condition_on_previous_text=False`. Whisper alucina en silencios → **verificar siempre contra frames** (±0,5 s).
2. `clips-work/scripts/build_pages.py transcript.json pages.json` → **revisar/corregir a mano** (ortografía, timing, páginas huérfanas).
   ⚠ Las `pages_0{5,6,7,8,9}_*` y `pages_1?_…` de los clips 05–10 llevan **correcciones manuales**; `trim_render.py pages` regenera desde whisper crudo y las pierde — no re-generar sin reaplicarlas.
3. `clips-work/scripts/gen_ass.py pages.json subs.ass`
4. Render en **dos pasadas** (obligatorio; una pasada con concat en filter_complex → SIGKILL por memoria):
   - `python3 clips-work/scripts/trim_render.py plan <slug>` (segmentos: silencio >3,0 s fuera; PRE 0,35 s / POST 0,50 s; une <0,2 s; `plan_<slug>.json`)
   - `... shift <slug>` → transcript desplazado; `... pages` → pages+subs
   - `... prepare <slug>` (corte `-ss/-t` → segmentos CRF 16 veryfast → concat demuxer → `tmp_joined_<slug>.mp4`)
   - `... render <slug> <out.mp4>` (filter chain estándar + loudnorm; `-preset medium -crf 18`)
   - `/tmp/render_all2.sh` es el batch de referencia (6 clips).
5. Verificar: decode + fps + 1440×2560 + MD5. Subir a Drive destino; re-comparar MD5 vs `md5Checksum`.

## Estado actual (2026-12-02, tarde)
- **01** «Le dijo que no» (clip original, blur+título, aprobado): Drive `1hx4h7bhe1jlVAGHDh9IjbBkMHfgjlPHw`
- **02** Momento: `1YEAqALjvBQSiLhxfWBCII2nxOwYy5jNF` · **03** Costa Rica: `1UkMTp9fhXLB-pJWDyR8Xm7gQ2KhEFZ-_` · **04** Romántico: `17klerH6e4dWV5FuVMhPF2YYBX1QJm542` (06–10 publicados sin etiqueta, marca morada)
- **05 Hi_Baby** (22_4820s, 55,9 s): `1jvJw3DBjI8cPf8PaznUyJm8Pkyzlwl0L`
- **06 Atropellito_Travieso** (17_1543s, 54,4 s): `1L1BxQlV8D0NJf_b7XorFl0k-lil_gXwO`
- **07 El_Osito** (15_4750s, 50,2 s): `1n1Re9VZ4t6pP7lMLY2cKsPiU50M48rkc`
- **08 Capitulo_4** (09_5095s, 69,9 s): `1MyI74otqEwJPJMwQ2-BCFpDA_-ryxAsn`
- **09 Mata_al_Guardia** (14_2470s, 62,7 s): `1ED_Kyju7Dx39QdDAtEWab0UCT23mozPW`
- **10 Ferrari_911** (12_10860s, 45,2 s): `10nMJAcoogw_5BHfjfm4pIEh7R68gdr20`
- Carpeta destino Vegetta: `Clips_Vegetta_GTA6_Final_1080x1920` id `1IeSr-37y7hQHL7duIfJDQwztoCaQb7_0` (nombre dice 1080×1920 pero todo es 1440×2560; no renombrada).
- Los 6 finales: MD5 local == md5 server (verificado). Renders locales en `clips-work/renders/` (gitignored).
- Repo: rama `arena/b86b7a6c-dropia-clips-creaci-n` · PR #1 → https://github.com/pauljhonny232-maker/dropia-clips-creaci-n-/pull/1 · HEAD `bc0e8c2` (pusheado). Regla: **push tras cada commit**.

## LO QUE FALTA (bloqueantes y decisiones) — actualizado 2026-12-02 (noche)
1. **TheGrefg — falta el metraje** (único bloqueo real). VOD: https://www.twitch.tv/videos/2946594694 («LLEGÓ EL DÍA 🤑 EL GRAN ATRACO 🤑 EL MEJOR JUGADOR DE GTA 6 🤑», 8:49:15, ~249 k vistas, Just Chatting → Grand Theft Auto VI, TheGrefg 12,3 M followers). NO descargable desde el sandbox (Twitch/YouTube/CDN bloqueados; verificado varias veces). La ficha pública sí se lee con fetch_page (solo metadatos). **Pedido al usuario, cualquiera vale:** (a) subir VOD o picos a Drive y decir la carpeta; (b) adjuntar el archivo al chat; (c) URL del archivo en un host permitido (github.com / codeload.github.com / api.github.com / pypi.org / files.pythonhosted.org / registry.npmjs.org). Al recibirlo: crear carpeta destino `Clips_TheGrefg_GTA6_QHD_60fps` (aún NO existe) y aplicar el MISMO flujo con **subtítulos/marca ROJOS** y marca `@thegrefg`.
2. **Títulos/hashtags** para publicar 02–10 (no dados aún).
3. **¿Rehacer clip 01** al formato nuevo (2K60, marca morada, sin blur/título)? Pendiente de decisión.
4. **Papelera de Drive** (carpeta `Clips_Vegetta_GTA6_Final_1080x1920`): 9 archivos en papelera (6 borradores de Clip01 + v1 antiguas de 02/03/04). Preguntar al usuario si vaciarla. Carpeta activa: 10 archivos únicos, sin repetidos. El nombre de la carpeta dice `1080x1920` pero todo su contenido es 1440×2560 — ofrecido renombrarla (pendiente de confirmación).
5. Colores para futuros streamers (Vegetta #A855F7 morado · TheGrefg rojo).

## Pendientes
1. **TheGrefg**: falta el metraje (VOD https://www.twitch.tv/videos/2946594694 «LLEGÓ EL DÍA 🤑 EL GRAN ATRACO 🤑…», 8:49:15, ~249 k vistas, Just Chatting → GTA VI, TheGrefg 12,3 M followers). Bloqueado por red (Twitch/YouTube/CDN no alcanzan) y por ausencia en Drive. Pedir al usuario: subir VOD/picos a Drive o adjuntar archivo o URL en host permitido (github.com / codeload.github.com / pypi.org / registry.npmjs.org). Al recibirlos: crear carpeta destino `Clips_TheGrefg_GTA6_QHD_60fps` y aplicar el MISMO flujo con **subtítulos/marca ROJOS** (handle `@thegrefg`).
2. Títulos/hashtags para publicar 02–10 (el usuario no los ha pedido/dado aún).
3. ¿Rehacer clip 01 al nuevo formato? (no pedido).
4. Colores para otros streamers futuros (Vegetta #A855F7 morado · TheGrefg rojo).

## Entorno y trampas
- Sandbox efímero: `fuentes/` (fuentes TTF), `clips-work/scripts/`, `ESTADO.md`, `README.md`, `HANDOFF.md` están en git; `sources/`, `renders/`, `frames/`, `tmp_model/` git-ignorados (re-descargar/re-transcribir tras reset).
- `ffmpeg` no viene instalado: `pip install imageio-ffmpeg` → copiar binario a `/usr/local/bin/ffmpeg`.
- whisper no instalado tras reset; reconstruir modelo CT2 desde npm si hace falta (ver arriba).
- git: credential helper `!gh auth git-credential`, `GIT_TERMINAL_PROMPT=0`. **Push tras cada commit o se pierde todo en el próximo reset.**
- Google Drive vía connector (`google_drive`): `upload_file` (≤100 MB), `list_files`, `search_files`, `download_file` (inline base64, solo ≤100 MB). MD5: usar el `md5Checksum` de la respuesta de upload para comparar.
- Drive destinos: verificado que NO hay metraje de TheGrefg (2 comprobaciones el 2026-12-02).
- **Nunca** borrar definitivo de Drive: usar papelera (`trash_file`). El root del repo ni `.git` se tocan.
- `ESTADO.md`: anotar cada sesión (qué se hizo, IDs, incidencias) y push.
