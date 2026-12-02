# Registro del trabajo de clips (actualizado 2026-12-02)

## Especificación
- MP4 vertical 1440 × 2560, 60 fps, 75 s. Subtítulos en español quemados, palabra por palabra, revisados.
- Gameplay + cámara: cámara arriba (45 %) centrada en el rostro, gameplay abajo (55 %) sin duplicar la
  cámara; subtítulos centrados en la frontera. Solo conversación: pantalla completa con reencuadre.
- A Drive solo los MP4 terminados, justo tras verificar cada uno; se pueden borrar las copias locales.

## Carpetas de Drive (carpeta padre 0AMQOCl6wJWCHUk9PVA)
| Streamer | Carpeta | ID | Contenido comprobado |
|---|---|---|---|
| Auron | Clips Split - Auron GTA VI #7 | 1fmHIYAWGMrqDo6VKYfKH8HHqthic1BLV | 15 clips 01–15 (el 11 con menú parcialmente visible) |
| Vegetta777 | Clips Split - Vegetta GTA VI #12 | 1lHhKVaaAdTy0gW5-jk9Ss_4FonRGjiAV | 22 MP4 `vegetta_05_…` a `vegetta_26_…` (el 2026-12-02 **no están** 01–04 en esta carpeta) |
| TheGrefg | — sin crear — | | ninguno subido todavía |

## Fuentes y candidatos
### Vegetta777 — Twitch VOD 2944331680 «GTA 6 ¡ATRACAMOS UN BANCO! 💰 #12» (~3 h 18 min)
- Candidato 27: 8170–8245 s. Subtítulos por revisar de verdad (la transcripción automática falla sobre
  todo desde el segundo 25). No subido.
- Candidato 29: 3970–4045 s. Errores de transcripción. No subido.
- 5980 s: descartado, audio silenciado por Twitch.
- Revisión completa del VOD sin confirmar; las marcas de clips de Twitch son pistas, no cobertura.

### TheGrefg — Twitch VOD 2944654351 (~8 h 9 min: Just Chatting, Clash Royale, GTA VI)
- Pistas (segundo del VOD): 10270 «lo descarga», 11466 «david mintiendole», 12862 «SE HUNDE LA MOTO DE
  AGUA» (fragmento 12845–12920 s, 1280×720@60, cámara en la zona izquierda), 16332 «creo que se me
  olvido algo». El archivo de pistas `/home/user/work/grefg_clips_pistas.json` se perdió.
- Ningún clip terminado.

### Auron — https://youtu.be/RXUEw5A9JEI
- Bloqueado por YouTube («Sign in to confirm you're not a bot»). Reanudar solo con acceso autorizado.

## Historial del entorno
- 2026-12-02: sandbox nuevo. Se perdieron `/home/user/work`, `/home/user/vods` y los scripts anteriores.
  Red limitada a PyPI, npm y GitHub: sin acceso a Twitch, YouTube, HuggingFace ni descargas de Drive,
  así que no se pudieron recuperar fuentes ni modelos de Whisper. Pipeline reconstruido en `split_clips/`
  y probado con vídeo sintético (layout split y full, subtítulos palabra por palabra).

## Receta por clip
1. `twitch_segment.py VOD inicio fin /home/user/vods/vegNN.mp4` → leer `seg_start` del `.json`.
2. Fotogramas del tramo para situar la cámara (`--cam`, centrada en el rostro) y el gameplay (`--game`,
   sin la cámara). Comprobar que el audio no esté silenciado.
3. `transcribe.py vegNN.mp4 words.json --shift <seg_start>` → revisar `words.txt`; corregir con
   `--fixes` o editando el `.ass` generado.
4. `render_clip.py vegNN.mp4 out.mp4 --start <inicio−seg_start> --dur 75 --layout split|full …
   --words words.json --words-shift -<seg_start>`; revisar fotogramas y la verificación final.
5. Subir el MP4 a la carpeta del streamer, comprobar en Drive y borrar la copia local.
