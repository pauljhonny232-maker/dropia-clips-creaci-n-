# split_clips — pipeline de clips verticales (1440×2560 @ 60 fps, 75 s)

Herramientas para el encargo de clips de directos (Auron, Vegetta777, TheGrefg). El estado del
trabajo y las carpetas de Drive están en `REGISTRO.md`.

## Instalación

**Windows:** doble clic no hace falta; desde una terminal en la carpeta del repo:
```
split_clips\clips.bat hacer --help
```
La primera vez crea `.venv`, instala `yt-dlp imageio-ffmpeg faster-whisper numpy` y ejecuta
`split_clips\clips.py` con los mismos argumentos (`hacer`, `segment`, `transcribe`, `render`).

**Linux / macOS:**
```
python3 -m venv .venv && .venv/bin/pip install yt-dlp imageio-ffmpeg faster-whisper numpy
.venv/bin/python split_clips/clips.py hacer --help
```

`imageio-ffmpeg` aporta un ffmpeg estático con libass, libx264 y aac (no hace falta ffmpeg aparte);
los subtítulos usan `fuentes/Anton-Regular.ttf` del repo. Todo el trabajo se guarda en
`trabajo/split/<name>/` (fuera de git).

## Un clip en dos comandos

```
:: 1) baja el tramo, saca 4 fotogramas con rejilla (celdas de 100 px, etiquetas cada 500 px) y transcribe
split_clips\clips.bat hacer --vod 2944331680 --start 8170 --end 8245 --name vegetta_27

:: 2) con los recortes leídos en los fotogramas, monta
split_clips\clips.bat hacer --vod 2944331680 --start 8170 --end 8245 --name vegetta_27 --steps render --layout split --cam 1400,120,480,480 --game 0,0,1104,1080
```

- `--cam x,y,w,h`: zona de la cámara web en el fotograma, centrada en el rostro (va arriba, 45 %).
- `--game x,y,w,h`: zona de gameplay **sin** la cámara original (va abajo, 55 %). Subtítulos en la frontera.
- Solo conversación: `--layout full --rect x,y,w,h` (reencuadre del hablante a pantalla completa; sin `--rect`, recorte central).
- Subtítulos: revisa `trabajo\split\<name>\<name>_words.txt`. Correcciones rápidas con `--fixes fixes.json`
  (`[["como lo oí","como lo oi"], ...]`, se aplican a tokens consecutivos sin distinguir mayúsculas) o
  edita el `.ass` generado tras el primer montaje y repite con `render ... --subs corregido.ass`.
- `--src archivo.mp4 --seg-start S` usa un vídeo ya descargado en vez de bajar (S = segundo del VOD donde empieza).
- `--model medium` si el equipo tiene 8 GB o más; `small` por defecto.
- El montaje verifica códec, 1440×2560, 60 fps, duración, audio y nivel máximo, y avisa si pasa de 95 MB.

Resulta `trabajo\split\<name>\<name>.mp4`: súbelo a la carpeta de Drive del streamer (ver `REGISTRO.md`)
y borra la copia local. Un clip de 75 s tarda ~3 min en 2 núcleos.

## YouTube (Auron)

Para un vídeo de YouTube, bajar el tramo con yt-dlp y seguir con `--src`:
```
.venv\Scripts\yt-dlp --download-sections "*1:23:45-1:24:55" -f "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b" --force-keyframes-at-cuts -o trabajo\split\auron_16\auron_16_src.mp4 "https://youtu.be/RXUEw5A9JEI"
split_clips\clips.bat hacer --start 5025 --end 5100 --name auron_16 --src trabajo\split\auron_16\auron_16_src.mp4 --seg-start 5025 --steps transcribe
```
(`--seg-start` es 1:23:45 = 5025 s; así los tiempos de la transcripción quedan en tiempo del vídeo.)

## Scripts sueltos

| Script | Qué hace |
|---|---|
| `twitch_segment.py VOD_ID INICIO FIN salida.mp4 [--pref 1080p60]` | Baja solo el tramo (GQL → usher → playlist local con los segmentos HLS que lo cubren). Deja `salida.json` con `seg_start` y avisa si el audio viene silenciado. |
| `transcribe.py SRC words.json [--shift S] [--model small]` | faster-whisper int8 con tiempos por palabra; `--shift` suma S a los tiempos (para expresarlos en tiempo del VOD). También deja un `.txt` por segmentos. |
| `render_clip.py SRC out.mp4 --start S --dur 75 --layout split\|full --cam … --game … --words words.json --words-shift -S` | Monta el clip. `--start` es el segundo dentro del archivo descargado (= inicio deseado − `seg_start`). |
| `hacer_clip.py` (`clips.bat hacer`) | Orquesta lo anterior y guarda todo en `trabajo/split/<name>/`. |
