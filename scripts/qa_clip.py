#!/usr/bin/env python3
"""QA técnica y visual básica de un clip QHD vertical antes de entregar."""
import argparse, json, subprocess, sys
from pathlib import Path

FFPROBE = "ffprobe"
FFMPEG = "ffmpeg"

def run(cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("outdir")
    ap.add_argument("--ffprobe", default=FFPROBE)
    ap.add_argument("--ffmpeg", default=FFMPEG)
    ap.add_argument("--frames", type=float, nargs="*", default=None)
    a = ap.parse_args()
    clip = Path(a.clip)
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    info = json.loads(run([a.ffprobe, "-v", "error", "-show_entries",
        "format=duration,size,bit_rate:stream=index,codec_name,profile,width,height,r_frame_rate,avg_frame_rate,pix_fmt,sample_rate,channels,bit_rate,level",
        "-of", "json", str(clip)]))
    (out / "ffprobe.json").write_text(json.dumps(info, indent=2))
    dur = float(info["format"]["duration"])
    times = a.frames or [min(2.0, dur/4), dur/2, max(0.1, dur-2.0)]
    for i, t in enumerate(times, 1):
        subprocess.run([a.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
                        "-i", str(clip), "-frames:v", "1", "-q:v", "2", str(out / f"frame_{i:02d}_{t:.1f}s.jpg")], check=True)
    try:
        audio = run([a.ffmpeg, "-hide_banner", "-i", str(clip), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"])
    except subprocess.CalledProcessError as e:
        audio = e.output
    (out / "audio_ebur128.log").write_text(audio)
    print(json.dumps({"clip": str(clip), "duration": dur, "frames": times, "ffprobe": info}, indent=2))
    print("Audio loudness tail:")
    print("\n".join(audio.splitlines()[-20:]))

if __name__ == "__main__":
    main()
