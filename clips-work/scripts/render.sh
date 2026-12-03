#!/bin/bash
# Uso: render.sh <slug> <dur> <out.mp4>
# Monta un clip 9:16 2K60 a partir de clips-work/sources/vegetta_<slug>.mp4 con subs_<slug>.ass
set -e
SLUG="$1"; DUR="$2"; OUT="$3"; GAME=${4:-crop=1363:1320:38:1240}
ROOT=/home/user/dropia-clips-creaci-n-
FILTER=$(sed -e "s|@DUR@|$DUR|g" -e "s|@SUB@|clips-work/subtitles/subs_${SLUG}.ass|g" "$ROOT/clips-work/filter_template.txt" | sed "s|@GAME@|$GAME|g" | tr '\n' ';' | sed -E 's/;+/;/g; s/;$//')
cd "$ROOT"
ffmpeg -v error -y -i "clips-work/sources/vegetta_${SLUG}.mp4" \
  -filter_complex "$FILTER" -map "[out]" -map 0:a \
  -af "afade=t=in:st=0:d=0.25,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" \
  -c:v libx264 -profile:v high -preset medium -crf 18 -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$OUT"
echo "render -> $OUT"
