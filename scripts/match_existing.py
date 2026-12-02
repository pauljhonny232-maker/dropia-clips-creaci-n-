#!/usr/bin/env python3
"""Locate already-delivered clips inside the VOD by normalized audio correlation.

Uses a 2 kHz mono waveform (speech/music remain highly identifiable) and FFT
cross-correlation of a central clip segment against the full VOD. The clip
files were re-encoded and loudness-normalized, so this is correlation of the
same source audio, not a fingerprint of the final delivery.
"""
import argparse, glob, json, os, subprocess, sys
import numpy as np
from scipy.signal import fftconvolve

SR = 2000

def decode(path, ffmpeg):
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-i', path,
           '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype='<f4').copy()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('vod')
    ap.add_argument('clips_glob')
    ap.add_argument('out')
    ap.add_argument('--ffmpeg', default='ffmpeg')
    ap.add_argument('--segment', type=float, default=30.0)
    args = ap.parse_args()

    print('Decoding VOD...', flush=True)
    vod = decode(args.vod, args.ffmpeg)
    print('VOD samples', len(vod), 'seconds', len(vod)/SR, flush=True)
    # Remove DC and normalize globally; correlation is local below.
    vod = vod - np.mean(vod)
    vod_energy = np.sqrt(np.convolve(vod*vod, np.ones(SR*2, dtype=np.float32), mode='same') + 1e-9)
    results = {}
    for path in sorted(glob.glob(args.clips_glob)):
        name = os.path.basename(path)
        clip = decode(path, args.ffmpeg)
        dur = len(clip)/SR
        seg_len = min(args.segment, max(5.0, dur - 10.0))
        start = max(0.0, (dur - seg_len)/2)
        i0, i1 = int(start*SR), int((start+seg_len)*SR)
        seg = clip[i0:i1].copy()
        seg -= np.mean(seg)
        # Correlate whitened-ish normalized waveform. Local normalization
        # handles the delivery loudnorm and source gain differences.
        seg /= (np.sqrt(np.sum(seg*seg)) + 1e-9)
        corr = fftconvolve(vod, seg[::-1], mode='valid')
        # normalize by local VOD energy over segment window
        w = len(seg)
        local = np.sqrt(np.convolve(vod*vod, np.ones(w, dtype=np.float32), mode='valid') + 1e-9)
        score = corr / (local + 1e-9)
        # exclude trivially silent alignments
        score[local < 0.02] = 0
        best = int(np.argmax(score))
        peak = float(score[best])
        med = float(np.median(np.abs(score)) + 1e-9)
        offset = best/SR - start
        results[name] = {
            'clip_duration': dur,
            'segment_start_in_clip': start,
            'segment_seconds': seg_len,
            'matched_vod_offset_seconds': offset,
            'matched_vod_hms': f'{int(offset//3600)}:{int(offset%3600//60):02d}:{int(offset%60):02d}',
            'correlation_peak': peak,
            'peak_to_median': peak/med,
        }
        print(name, json.dumps(results[name]), flush=True)
        with open(args.out, 'w') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

if __name__ == '__main__':
    main()
