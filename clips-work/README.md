# Pipeline de clips Vegetta (GTA VI) — 9:16 vertical 2K60

Notas para NO PERDER el trabajo entre sesiones. Todo lo pesado (fuentes, renders, frames)
está ignorado en git; lo importante (guía, scripts, páginas y subtítulos generados) SÍ va en el repo.

## Estándar de exportación (obligatorio)
1440×2560 (2K QHD vertical) @ 60 fps · H.264 High · CRF 18 · yuv420p · BT.709 ·
AAC 48 kHz 192 kbps · +faststart. Verificar con `-f null -` y comparar MD5 tras subir a Drive.

## Dos estilos de subtítulo quemado detectados
- **Estilo división** (clips 05, 06, 07): texto blanco redondeado + reborde negro, centrado en la
  división (y≈1100–1256), una palabra activa por vez. Se elimina con el crop (cámara termina en 980,
  juego empieza en ≥1240).
- **Estilo purple-box** (clips 05 y 08 también): frase completa abajo a todo lo ancho con la palabra
  activa sobre caja morada (y≈2400–2503). Se elimina recortando el juego hasta y=2280
  (`crop=1345:1040:47:1240`) y escalando a 1440×1416.
- 07 no llevaba el segundo tipo (escena oscura); se renderiza con el corte estándar (juego hasta 2560).
- 06 se verificó: solo estilo división; el clip 01 publicado no arrastra subtítulos duplicados.

## Estructura de la fuente
Los VOD recortados llegan ya en vertical 1440×2560 con la webcam de Vegetta arriba y el juego abajo,
**y con SUBTÍTULOS QUEMADOS** (blancos, reborde negro grueso, palabra activa en morado) straddling
la división (~y 1010–1300). El re-editado los recorta por completo:
- Cámara: `crop=1180:935:130:45` (y 45–980) → scale 1440×1144
- Juego: `crop=1363:1320:38:1240` (estándar; 05 y 08 usan `crop=1345:1040:47:1240`) → scale 1440×1416
- vstack 1144+1416 = 2560 · barra morada arriba (h=9, anchura ∝ t) · marca @vegetta777 (morado) · subs ASS en la división (y≈1144)

## Reglas de edición Vigentes (2026-12-02, pedidas por el usuario)
- **Sin desenfoque inicial** (blur descartado a partir del clip 02).
- **Sin título del vídeo** superpuesto (el "LE DIJO QUE NO..." solo aplica al clip 01).
- **Sin etiqueta inicial**: la etiqueta "GTA VI - @VEGETTA777" (visible los primeros 4.3 s)
  fue eliminada por completo del pipeline el 2026-12-02 ("quita el título del inicio").
- Se conserva: barra de progreso morada, **marca @vegetta777 en #A855F7** (mismo color que
  los subtítulos — cambio del 2026-12-02) y los subtítulos palabra a palabra en la división.
- **Pendiente de analizar**: color de subtítulos/marca si aparecen OTROS streamers; el usuario
  decidirá el color de cada uno. #A855F7 es el de Vegetta.
- Estilo Vigente: Barlow Black Italic 112 px, morado #A855F7 con reborde negro (outline 8, sombra 4),
  palabra activa #C084FC al 108%.
- Juegos con subtítulos EN-GAME (diálogos) se conservan tal cual.

## Flujo
1. `scripts/transcribe.py audio.wav out.json` (faster-whisper + modelo CT2 local; HF está bloqueado).
   Whisper es fiable en contenido denso, poco fiable con silencios/música (alucina "¡Vale!").
   **Siempre verificar contra los subtítulos quemados** (frames a ±0.5 s) — esos son la verdad del editor.
2. `scripts/build_pages.py transcript.json pages.json` (auto: corta en puntuación, ≤6 palabras,
   ≤2 líneas medidas con Barlow Black Italic 112 px / límite 1180 px) → revisar y corregir a mano
   (`páginas huérfanas`, ortografía, timings finales desde frames).
3. `scripts/gen_ass.py pages.json subs.ass` (PlayRes 1440×2560; pos(720,1144)).
4. `scripts/render.sh <slug> <dur> <out.mp4> [game_crop]` (crop de quemado incluido; usa filter_template.txt).
5. Verificar: `ffmpeg -f null -` + MD5 + frames → subir a Drive carpeta
   `Clips_Vegetta_GTA6_Final_1080x1920` → re-descargar y comparar MD5 → sustituir versión vieja (papelera).

## Clips
- 01 «Le dijo que no» — ✅ publicado (file id 1hx4h7bhe1jlVAGHDh9IjbBkMHfgjlPHw) — con blur y título (versión antigua, aprobada).
- 02 «Momento» (GTA VI masacre del bus) — ✅ publicado v2 (file id 1YEAqALjvBQSiLhxfWBCII2nxOwYy5jNF) — sin etiqueta inicial, marca morada.
- 03 «Costa Rica» (lancha por la bahía) — ✅ publicado v2 (file id 1UkMTp9fhXLB-pJWDyR8Xm7gQ2KhEFZ-_) — sin etiqueta inicial, marca morada.
- 04 «Romántico» (Jason y Lucía, balcón) — ✅ publicado v2 (file id 17klerH6e4dWV5FuVMhPF2YYBX1QJm542) — sin etiqueta inicial, marca morada.
  (Las v1 de 02–04, con etiqueta inicial y marca blanca, se pasaron a la papelera el 2026-12-02.)

## Notas de sesiones
- 2026-12-02: el workspace se re-aprovisionó desde el commit base 562080c y se perdieron los commits
  75932b0/c945aee (nunca se habían pusheado). El contenido del pipeline sobrevivió como archivos sin
  rastrear; las fuentes (Picos, ~923M) y los renders se re-descargaron/re-renderizaron. Pipeline
  re-commiteado y pusheado a la rama `arena/b86b7a6c-dropia-clips-creaci-n`. Lección: **pushear tras cada commit**.
- Fuentes de trabajo (los 22 picos del directo) en Drive, carpeta Picos id `1lHhKVaaAdTy0gW5-jk9Ss_4FonRGjiAV`.
- Destino final: carpeta `1IeSr-37y7hQHL7duIfJDQwztoCaQb7_0`.
- Whisper NO queda instalado tras un reset del workspace; reconstruir solo si hace falta re-transcribir
  (las `pages_*.json` ya están revisadas y son la referencia).
