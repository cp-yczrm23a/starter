#!/usr/bin/env python3
"""Word-by-word transcript with timestamps (faster-whisper, small, int8).
Usage: transcribe.py <video> <out.json> [--lang en]
Writes {"duration":s, "words":[{"w","s","e"}], "segments":[{"text","s","e"}]}"""
import json, os, re, subprocess, sys

# Words people say that the small model mishears. Fed to Whisper as a hint, and used for a safety fix after.
DEFAULT_TERMS = ["Claude", "Claude Code", "ContentPilot", "Anthropic", "ChatGPT", "CapCut", "YouTube", "Instagram", "TikTok"]
MISHEARD = {"cloth": None, "clawed": "Claude", "clod": None, "claud": "Claude", "clode": "Claude", "cloud": None}  # None = only fix next to code/ai words (real words otherwise)

def vocab():
    """Default names + anything in my-brand/words.txt (one per line)."""
    terms = list(DEFAULT_TERMS)
    for f in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "my-brand", "words.txt"),):
        if os.path.exists(f):
            terms += [l.strip() for l in open(f) if l.strip() and not l.startswith("#")]
    return terms

def fix_names(words):
    """Safety net after Whisper: turn known mishearings of the names into the right spelling."""
    for i, w in enumerate(words):
        core = re.sub(r"[^A-Za-z]", "", w["w"]).lower()
        if core not in MISHEARD: continue
        fix = MISHEARD[core]
        nxt = re.sub(r"[^A-Za-z]", "", words[i + 1]["w"]).lower() if i + 1 < len(words) else ""
        if fix is None:
            if nxt not in ("code", "ai", "skill", "skills", "desktop"): continue
            fix = "Claude"
        tail = re.sub(r"[A-Za-z]", "", w["w"])
        w["w"] = fix + tail

def main():
    video, out = sys.argv[1], sys.argv[2]
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
    if lang == "auto":
        lang = None
    from faster_whisper import WhisperModel
    import numpy as np
    # Decode with ffmpeg so faster-whisper never calls PyAV (av 19 broke it: metadata_errors crash).
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "f32le", "-"], capture_output=True)
    audio = np.frombuffer(r.stdout, dtype=np.float32)
    if r.returncode != 0 or audio.size < 16000 * 0.5:
        print("NO_AUDIO: this video has no sound I can hear, so there is nothing to transcribe.")
        sys.exit(2)
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segs, info = model.transcribe(audio, word_timestamps=True, language=lang, vad_filter=False,
                                  condition_on_previous_text=False, initial_prompt="Names used: " + ", ".join(vocab()) + ".")
    words, segments = [], []

    def take(segs, off=0.0):
        for sg in segs:
            segments.append({"text": sg.text.strip(), "s": round(sg.start + off, 2), "e": round(sg.end + off, 2)})
            for w in sg.words or []:
                words.append({"w": w.word.strip(), "s": round(w.start + off, 2), "e": round(w.end + off, 2), "p": round(float(getattr(w, "probability", 1.0)), 2)})
    take(segs)
    # Second pass: Whisper sometimes skips real speech when a line is repeated. Re-do any gap over 3 s that still has sound.
    sr, dur = 16000, len(audio) / 16000
    edges = [0.0] + [x for w in words for x in (w["s"], w["e"])] + [dur]
    gaps = [(edges[i], edges[i + 1]) for i in range(0, len(edges) - 1, 2) if edges[i + 1] - edges[i] > 3]
    for a, b in gaps:
        chunk = audio[int(a * sr):int(b * sr)]
        if chunk.size == 0 or float(np.sqrt(np.mean(chunk ** 2))) < 0.01:
            continue
        extra, _ = model.transcribe(chunk, word_timestamps=True, language=lang or info.language,
                                    vad_filter=False, condition_on_previous_text=False,
                                    initial_prompt="Names used: " + ", ".join(vocab()) + ".")
        take(extra, a)
    words.sort(key=lambda w: w["s"]); fix_names(words)
    for sg in segments:
        sg["text"] = " ".join(w["w"] for w in words if sg["s"] - 0.05 <= w["s"] < sg["e"] + 0.05) or sg["text"]
    segments.sort(key=lambda s: s["s"])
    json.dump({"duration": round(info.duration, 2), "language": info.language,
               "words": words, "segments": segments}, open(out, "w"), indent=1)
    print(out)

if __name__ == "__main__":
    main()
