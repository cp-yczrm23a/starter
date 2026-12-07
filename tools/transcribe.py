#!/usr/bin/env python3
"""Word-by-word transcript with timestamps (faster-whisper, small, int8).
Usage: transcribe.py <video> <out.json> [--lang en]
Writes {"duration":s, "words":[{"w","s","e"}], "segments":[{"text","s","e"}]}"""
import json, subprocess, sys, tempfile, os

def main():
    video, out = sys.argv[1], sys.argv[2]
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else None
    from faster_whisper import WhisperModel
    wav = tempfile.mktemp(suffix=".wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    model = WhisperModel("small", device="cpu", compute_type="int8")
    # Whisper tidies speech by default and silently drops stumbles, repeated words and restarts, which is exactly what /clean must see.
    # A prompt written WITH disfluencies makes it write them down (verbatim), so the cleaner works from what was really said.
    verbatim = "Umm, uh, so, I, I mean, my name is, my name is, uh, you know, like, so what I, what I want to say is, hmm, okay."
    segs, info = model.transcribe(wav, word_timestamps=True, language=lang, vad_filter=False,
                                  condition_on_previous_text=False, initial_prompt=verbatim)
    words, segments = [], []
    for sg in segs:
        segments.append({"text": sg.text.strip(), "s": round(sg.start, 2), "e": round(sg.end, 2)})
        for w in sg.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)})
    os.remove(wav)
    json.dump({"duration": round(info.duration, 2), "language": info.language,
               "words": words, "segments": segments}, open(out, "w"), indent=1)
    print(out)

if __name__ == "__main__":
    main()
