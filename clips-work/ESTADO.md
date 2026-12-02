# ESTADO — Dropia Clips / Clips Vegetta GTA VI · TheGrefg (handoff 2026-12-02)

Rama de trabajo: `arena/b86b7a6c-dropia-clips-creaci-n` · PR abierto: **#1**
(https://github.com/pauljhonny232-maker/dropia-clips-creaci-n-/pull/1) · base `main`.
Último commit del pipeline: `f24424a` (pusheado).

## ✅ Clips entregados (Drive, carpeta final `1IeSr-37y7hQHL7duIfJDQwztoCaQb7_0`)
| Clip | Archivo (v2) | File ID | MD5 (verificado tras re-descarga) |
|---|---|---|---|
| 01 «Le dijo que no» | versión original aprobada (con blur + título) | `1hx4h7bhe1jlVAGHDh9IjbBkMHfgjlPHw` | (verificada en su momento) |
| 02 «Momento» (bus) | `Vegetta_Final_02_Momento_GTA6_1440x2560_60fps.mp4` | `1YEAqALjvBQSiLhxfWBCII2nxOwYy5jNF` | 79b4636599cc73e2ee65d5d0e79d7664 |
| 03 «Costa Rica» (lancha) | `Vegetta_Final_03_Costa_Rica_GTA6_1440x2560_60fps.mp4` | `1UkMTp9fhXLB-pJWDyR8Xm7gQ2KhEFZ-_` | 69a13e87c540f831b30a1e5829c2ca1e |
| 04 «Romántico» (Jason y Lucía, balcón) | `Vegetta_Final_04_Romantico_GTA6_1440x2560_60fps.mp4` | `17klerH6e4dWV5FuVMhPF2YYBX1QJm542` | 5f5096f15a7d727c08eb6fa923342568 |

Las v1 (con etiqueta inicial y marca blanca) están en la **papelera** de Drive (recuperables ~30 días).
Clips 02/03/04 verificados 2K60, decode limpio, sin etiqueta «GTA VI», marca en #A855F7.

## Estándar vigente (pedido por el usuario)
- **1440×2560 @ 60 fps**, H.264 High CRF 18, yuv420p BT.709, AAC 48 kHz 192k, +faststart.
- Split cámara (arriba) / juego (abajo). **Sin blur inicial, sin título** (clips 02+). Clip 01 conserva blur+título (aprobado).
- Sin etiqueta inicial «GTA VI - @VEGETTA777» (eliminada 2026-12-02 del pipeline y de los clips).
- Marca `@vegetta777` en la esquina en **#A855F7** (color de subtítulos Vegetta), reborde negro.
- Subtítulos palabra a palabra Barlow Black Italic, morado #A855F7, reborde negro, activa #C084FC; pos(720,1144); barra de progreso morada.
- **Pendiente decisión del usuario**: color por streamer si aparecen otros streamers (vegetta=#A855F7). **TheGrefg = ROJO** (pedido por el usuario 2026-12-02).

## Vegetta — picos SIN editar todavía (fuentes en Drive, carpeta Picos `1lHhKVaaAdTy0gW5-jk9Ss_4FonRGjiAV`)
Ya editados: 05→clip04, 06→clip01, 07→clip02, 08→clip03. **Quedan**:
09 `1yom0X1YK5zFD04_4UVtVUA-uoYNLa5mo` (Capítulo 4 + tel. «Lista»), 10 `1Zyv3OgAhSNVt5snhO6o9DWswOe_O3blV` (mapa+tienda),
11 `180oMqdt8f9a5uDdNlC2MV-QCI0IzBFM3` (callejón/SUV), 12 `1BhZuo2RdPo7NiDc-lGUHmu6JZa92Bo_J` (showroom deportivos),
13 `1G8e2PeHgcJGJWpAFQhp7ucH4yRnWkQUz` (coche ciudad), 14 `18F6REUzQouLx4HdVnyh0e8U8FYyNFfro` (llamada «tenemos un problema»),
15 `1KzK3JS7-34x8pRT6CnXuuMDVYFARARDs` (salón «es realmente lo…»), 16 `1BDWsBmicxrMFU6H0fW1N9QM5Qos3B5hN` (local verde),
17 `1iP1cupwRCUggXrk574E4OFd6AMbvWLm7` (cutscene hawaiano), 18 `1_K2SUOFRhfkk2rl5WP_wZRETpCq2fO1j` (coche nocturno),
19 `1FKRFU8vOelIgto1OLI-1J4zhku0LKoi-` (manicura), 20 `1o5bQI3owP0lgcLKXQJdjvbfZztFSdjbk` (avioneta),
21 `1b2iwFEZutLgrpYE1drbI_1GhrQJ7rx2Y` (mujer enmascarada), 22 `1mZ2BnOSWBCjNIkT1wxGGOWHLuhBbvJcE` (bebé en cocina),
23 `1Vc9mj7qb6nIR8TWdH7T7Gcl5JP4zEGqv` (resort piscina), 24 `1h86n7Y4SYh04Tx8ZB1_iox-ldWLzwWny` (explosión del edificio),
25 `17Hyz12cjM2ij56txFPOumPUJwuLXrqO8` (traje blanco), 26 `1j8B_AHj6cwhViYh_Dr5FmUiBzHeth3PM` (mapa + centro comercial).

Agrupación temática analizando picos (editar juntos si procede):
- Hilo Lucía/apartamento: 09, 22, 19, 17, 26
- Hilo acción/Jason: 24, 11, 14, 21
- Coches: 12, 13, 18, 16
- Lujo/viajes: 20, 23, 25
Metodología: escoger los picos más altos / mayor impacto según análisis; sin reeditar lo ya publicado; formato nuevo (2K60, marca #A855F7, sin etiqueta).
Flujo completo en `clips-work/README.md` (dos estilos de subtítulo quemado, crop de juego, etc.).
`pages_*.json` revisadas existen solo para 05/07/08; el resto hay que transcribir (whisper-small
python + faster-whisper; HF bloqueado; modelo CT2 vía npm `@tabatajahoda/clapia-whisper-small-p0..p3` → `cat` → sha256; ver README).
**Whisper NO está instalado tras el reset**; `ffmpeg` normal tampoco (usar `imageio-ffmpeg` o `pip install imageio-ffmpeg` → copiar el binario a `/usr/local/bin/ffmpeg`; ya reinstalado 2026-12-02, pero puede fallar de nuevo tras otro reset).

## TheGrefg — directo NUEVO a editar (pendiente, bloqueado por falta de material)
- VOD: https://www.twitch.tv/videos/2946594694 — «LLEGÓ EL DÍA 🤑 EL GRAN ATRACO 🤑 EL MEJOR JUGADOR DE GTA 6 🤑» · categoría Just Chatting · 247.726 views · ~8h08 GTA VI · subido hace ~18h (a 2026-12-02) · TheGrefg, 12.3M followers.
- **Color característico pedido por el usuario: ROJO para los subtítulos** (y marca; análogo al #A855F7 de Vegetta).
- **Bloqueo demostrado (2026-12-02)**: esta sandbox no puede descargar de Twitch (usher.ttvnw.net, api.twitch.tv, gql.twitch.tv, www.twitch.tv → HTTP 000 / curl exit 35) y TwitchDownloader**CLI**-1.56.6-Linux-x64 (release de hoy) no es descargable (host release-assets bloqueado); el source sí (codeload HTTP 200) pero compilar .NET no sirve: el vídeo vive en usher.ttvnw.net que está bloqueado igual.
- **Lo que necesito para trabajar**: que el usuario suba los picos del directo (o el propio VOD, o me indique su ubicación en Drive); el flujo será idéntico al de Vegetta (download → transcribir → montar con rojo → Drive «Clips_TheGrefg_…»). Carpeta destino TheGrefg aún NO existe: crear en recibo del material.

## Pendientes de decisión del usuario
- Títulos/hashtags para publicar los 4 clips (02–04 ya montados).
- ¿Rehacer clip 01 al nuevo formato? (el usuario no lo ha pedido)
- Color de subtítulos para otros streamers futuros (Vegetta=#A855F7, TheGrefg=rojo).
- ¿Seguir con los 18 picos de Vegetta y/o TheGrefg cuando haya material?

## Incidencias de esta sesión (para no repetir)
- El workspace se re-aprovisionó desde `562080c` y se perdieron commits locales (75932b0/c945aee) por no haber pusheado. **Pipeline ahora pusheado y en PR #1.** El `.git/config` local quedó con `credential.helper=!gh auth git-credential` (push funciona).
- `google_drive/` y `clips-work/{sources,renders,frames}/` están git-ignorados → las fuentes se re-descargan de Drive (Picos).
- Verificación MD5 obligatoria tras cada subida: re-descargar del Drive final y comparar; las versiones malas se mandan a la papelera (nunca borrar definitivo).
- `fetch_page` SÍ lee la ficha pública de Twitch (metadata), pero no el vídeo.

## Sesión 2026-12-02 (tarde) — Clips 05–10 MONTADOS y SUBIDOS ✅
- Whisper completado (18 picos). 6 clips elegidos por impacto y recortados los muertos (silencio >3 s cortado, 0,35 s antes / 0,5 s después); sin reeditar nada ya publicado.
- Nuevo renderer en dos pasadas (`trim_render.py prepare|render`): corta con `-ss/-t` → concat demuxer → pipeline final (mismo formato 2K60, marca #A855F7, subtítulos morados Barlow, `@vegetta777`). El SIGKILL por memoria quedó resuelto.
- Resultado (todos decode-verificados, 1440x2560 @ ~60 fps, H.264 High, AAC 48 kHz):
  - 05 Hi_Baby (22_4820s) 55,9 s → `Vegetta_Final_05_Hi_Baby_GTA6_1440x2560_60fps.mp4` (Drive `1jvJw3DBjI8cPf8PaznUyJm8Pkyzlwl0L`)
  - 06 Atropellito_Travieso (17_1543s) 54,4 s → `1L1BxQlV8D0NJf_b7XorFl0k-lil_gXwO`
  - 07 El_Osito (15_4750s) 50,2 s → `1n1Re9VZ4t6pP7lMLY2cKsPiU50M48rkc`
  - 08 Capitulo_4 (09_5095s) 69,9 s → `1MyI74otqEwJPJMwQ2-BCFpDA_-ryxAsn`
  - 09 Mata_al_Guardia (14_2470s) 62,7 s → `1ED_Kyju7Dx39QdDAtEWab0UCT23mozPW`
  - 10 Ferrari_911 (12_10860s) 45,2 s → `10nMJAcoogw_5BHfjfm4pIEh7R68gdr20`
- MD5 locales == md5Checksum que devuelve Drive para los 6 (verificado). Carpeta destino: `Clips_Vegetta_GTA6_Final_1080x1920` (`1IeSr-37y7hQHL7duIfJDQwztoCaQb7_0`), junto a Clip01 y Finales 02–04.
- Commits: `504a0ff` (pipeline trim + páginas 18 picos) y `a6d07d9` (render dos pasadas). PR #1 actualizado.
- Los `pages_*.json` de los 6 llevan correcciones de texto a mano (no re-generar con `trim_render.py pages` sin reaplicarlas).
