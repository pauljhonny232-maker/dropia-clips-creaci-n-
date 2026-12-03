# RESUMEN para nuevo chat — Clips GTA VI 9:16 (Vegetta → TheGrefg) · 2026-12-02
(Tambien en el repo: `clips-work/HANDOFF.md` con el detalle completo · lo esencial aqui)

## Proyecto
Clips verticales 9:16 de GTA VI para YouTube Shorts / TikTok / Reels.
Repo: `pauljhonny232-maker/dropia-clips-creaci-n-` · rama `arena/b86b7a6c-dropia-clips-creaci-n` · PR #1
Docs: `clips-work/README.md` (guia) · `clips-work/ESTADO.md` (bitacora) · `clips-work/HANDOFF.md` (detalle).
Regla de oro: **push tras cada commit** o el trabajo se pierde en el siguiente reset.

## Export obligatorio (ya verificado en los 10 clips)
1440x2560 (2K QHD vertical) @ 60 fps · H.264 **High** · CRF 18 · yuv420p · BT.709 ·
AAC 48 kHz 192 kbps · +faststart. Verificar con `ffmpeg -v error -i out.mp4 -f null -`
y comparar MD5 local con el `md5Checksum` que devuelve Drive tras subir.

## Montaje / edicion
- Fuente: vertical 1440x2560 pre-montada (webcam del streamer **arriba**, juego **abajo**),
  con **subtitulos quemados** (blancos, reborde negro) que cruzan la division y=1010-1300
  -> se eliminan por crop.
- **Camara:** `crop=1180:935:130:45` -> `scale=1440:1144:flags=lanczos,setsar=1`
- **Juego:** `crop=1363:1320:38:1240` (clipses con purple-box abajo, ej. 05/08: `crop=1345:1040:47:1240`)
  -> `scale=1440:1416:flags=lanczos,setsar=1`
- `vstack` 1144+1416 = 2560.
- **Barra de progreso:** `drawbox=y=0:h=9:w=t/<DUR>*1440:color=0xA855F7@0.9:t=fill`
- **Marca de agua** (esquina sup-dcha): fuente `Barlow-ExtraBoldItalic.ttf` 43 px #A855F7,
  borde negro 3, `x=w-tw-40 y=34`.
- **Sin blur inicial, sin titulo, sin etiqueta** (retirados 2026-12-02).

## Subtitulos (espanol, estilo Vegetta)
- Barlow **Black Italic** 112 px · color **#A855F7** · outline negro 8 · sombra 4 ·
  `PlayRes 1440x2560` · `\pos(720,1144)` (sobre la division).
- Palabra activa **#C084FC al 108 %** (override `{\c&H00FC84C0&\fscx108\fscy108}...{\r}`).
- Paginas: ≤6 palabras o ~3,4 s; corte tras puntuacion `[.!?…]`; maximo 2 lineas
  medidas (Barlow Black Italic 112, limite 1180 px).

## Colores por streamer
- **Vegetta = morado #A855F7** · **TheGrefg = ROJO** (handle `@thegrefg`). No inventar otros.

## Pipeline (scripts en `clips-work/scripts/`)
1. `transcribe.py` — faster-whisper, espanol, faster-whisper CT2 int8 **local** en `clips-work/tmp_model/`
   (fuente: npm `@tabatajahoda/clapia-whisper-small-p0..p3`; HF bloqueado). beam 5, temp 0,
   `no_speech_threshold=0.6`, `vad_filter=True`, `hallucination_silence_threshold=2.0`.
   Whisper alucina en silencios: **verificar siempre contra frames**.
2. `build_pages.py` — arma paginas (reglas de arriba).
3. **Correccion manual** de ortografia/timing. ⚠ Los `pages_*.json` de los clips 05-10 llevan
   correcciones a mano; NO re-generar con `trim_render.py pages` sin reaplicarlas.
4. `gen_ass.py` — genera el .ass (PlayRes 1440x2560).
5. `trim_render.py` — `plan` (silencio >3,0 s fuera; PRE 0,35 s / POST 0,50 s; une <0,2 s) →
   `shift` (re-time transcript) → `pages` → **`prepare`** (corte `-ss/-t` → segmentos
   CRF 16 veryfast → concat demuxer → intermedio) → **`render`** (chain estandar + loudnorm).
   **Dos pasadas obligatorias**: en una sola pasada ffmpeg moria por SIGKILL (~3,3 GB RSS).
6. Verificar: decode + fps + 1440x2560 + MD5. Subir a Drive. MD5 final = `md5Checksum` de Drive.

## Drive (connector `google_drive`)
- Uploads de <=100 MB, `md5Checksum` de respuesta = verificacion.
- Carpeta destino Vegetta: `Clips_Vegetta_GTA6_Final_1080x1920` — id `1IeSr-37y7hQHL7duIfJDQwztoCaQb7_0`
  (el nombre dice 1080x1920 pero el contenido es 1440x2560; pendiente renombrar si el usuario quiere).

## Estado de entregas (todos verificados, MD5 == Drive)
- 01 «Le dijo que no» (blur+titulo, aprobado): Drive `1hx4h7bhe1jlVAGHDh9IjbBkMHfgjlPHw`
- 02 «Momento» v2: `1YEAqALjvBQSiLhxfWBCII2nxOwYy5jNF`
- 03 «Costa Rica» v2: `1UkMTp9fhXLB-pJWDyR8Xm7gQ2KhEFZ-_`
- 04 «Romantico» v2: `17klerH6e4dWV5FuVMhPF2YYBX1QJm542`
- 05 «Hi_Baby» 55,9 s: `1jvJw3DBjI8cPf8PaznUyJm8Pkyzlwl0L`
- 06 «Atropellito_Travieso» 54,4 s: `1L1BxQlV8D0NJf_b7XorFl0k-lil_gXwO`
- 07 «El_Osito» 50,2 s: `1n1Re9VZ4t6pP7lMLY2cKsPiU50M48rkc`
- 08 «Capitulo_4» 69,9 s: `1MyI74otqEwJPJMwQ2-BCFpDA_-ryxAsn`
- 09 «Mata_al_Guardia» 62,7 s: `1ED_Kyju7Dx39QdDAtEWab0UCT23mozPW`
- 10 «Ferrari_911» 45,2 s: `10nMJAcoogw_5BHfjfm4pIEh7R68gdr20`
- Carpeta activa: 10 archivos unicos, sin repetidos. **Papelera: 9 borradores** (Clip01 x6, v1 de 02/03/04).

## LO QUE FALTA (bloqueantes / decisiones del usuario)
1. **TheGrefg — falta el metraje.** VOD: https://www.twitch.tv/videos/2946594694
   («LLEGÓ EL DÍA 🤑 EL GRAN ATRACO 🤑 EL MEJOR JUGADOR DE GTA 6 🤑», 8:49:15, ~249 k vistas,
   Just Chatting -> Grand Theft Auto VI, TheGrefg 12,3 M followers).
   Twitch/YouTube/CDN (usher, gql, player, m.twitch.tv, clips.twitch.tv, static-cdn) BLOQUEADOS
   desde el sandbox (curl 000 / exit 35); fetch_page solo lee la pagina HTML (metadatos, no el video).
   Drive: 0 archivos de TheGrefg (busquedas 2946594694 / Gref / TheGrefg; sin shared drives).
   **Pedir al usuario (cualquiera vale):**
   (a) subir el VOD o los picos a Drive e indicar la carpeta;
   (b) adjuntar el archivo en el chat;
   (c) URL del archivo en host permitido (github.com / codeload.github.com / api.github.com /
       pypi.org / files.pythonhosted.org / registry.npmjs.org).
   Al recibirlo: crear carpeta `Clips_TheGrefg_GTA6_QHD_60fps` (NO existe aun), aplicar el MISMO
   flujo con **subtitulos/marca ROJOS** y handle @thegrefg.
2. **Titulos/hashtags** para publicar 02-10 (no dados aun).
3. Decidir si rehacer **clip 01** al nuevo formato (2K60, marca morada, sin blur/titulo).
4. Confirmar si vaciar la **papelera** (9 archivos) y si **renombrar** la carpeta destino.

## Trampas del entorno
- Workspace efimero: solo el git persiste. `sources/`, `renders/`, `frames/`, `tmp_model/` ignorados.
- `ffmpeg` NO instalado por defecto: `pip install imageio-ffmpeg` y copiar binario a `/usr/local/bin/ffmpeg`.
- `whisper` tampoco tras reset; reconstruir modelo CT2 desde npm si hace falta.
- git: credential helper `!gh auth git-credential` + `GIT_TERMINAL_PROMPT=0`. **Push tras cada commit.**
- Drive: nunca borrar definitivo (papelera). MD5 = `md5Checksum` de respuesta.
- La red permite solo GitHub / npm / PyPI (+ conectores). Twitch/YouTube NO.
