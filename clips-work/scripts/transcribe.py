import json, sys
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
model = WhisperModel("/tmp/whisper/model", device="cpu", compute_type="int8")
segments, info = model.transcribe(src, language="es", word_timestamps=True,
    beam_size=5, temperature=0.0, no_speech_threshold=0.6,
    condition_on_previous_text=False, hallucination_silence_threshold=2.0,
    vad_filter=True)
words=[]
for seg in segments:
    for w in seg.words:
        words.append({"start": round(w.start,3), "end": round(w.end,3), "text": w.word.strip()})
json.dump(words, open(out,"w"), ensure_ascii=False, indent=1)
print("ok", len(words), "words ->", out)
