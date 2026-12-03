#!/usr/bin/env python3
"""ContentPilot /clean helper (cuts only: no captions, graphics, music or style).
  analyze <transcript.json> <plan.json> [--script script.txt]
      -> plan with keep ranges, what was cut, repeat candidates to judge, skipped script lines
  render <video> <plan.json> <out.mp4> [--size orig|916|169|43]
Rules: long silences become ~0.2s, filler words go, and when a line is said again the LAST take is kept
(earlier takes, restarts and stutters are cut). Script lines keep their best (last) take."""
import json, os, re, subprocess, sys, difflib, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cplib

FILLER = {"um", "uh", "uhm", "umm", "erm", "er", "hmm", "mm", "ah", "eh"}
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())

def utterances(words, gap=0.5):
    out, cur = [], []
    for w in words:
        if cur and w["s"] - cur[-1]["e"] >= gap:
            out.append(cur); cur = []
        cur.append(w)
    if cur: out.append(cur)
    return out

def merge(ranges, join=0.0):
    ranges = sorted(r for r in ranges if r[1] > r[0])
    out = []
    for r in ranges:
        if out and r[0] <= out[-1][1] + join: out[-1][1] = max(out[-1][1], r[1])
        else: out.append(list(r))
    return out


STUMBLE = {"i","the","a","and","to","it","we","you","so","but","that","my","is","of","in","this","if","what"}

def retakes(words):
    """Find earlier takes. Rule: when a line is said again, the LAST take is the keeper.
    Returns cut ranges [start, end, why, text]."""
    out = []
    ns = [norm(w["w"]) for w in words]
    # a) whole earlier sentences said again (earlier one is mostly contained in a later one)
    chunks = []
    for u in utterances(words, 0.35):                 # also split at sentence ends (. ? !)
        cur = []
        for w in u:
            cur.append(w)
            if re.search(r"[.?!][\"')]*$", w["w"].strip()): chunks.append(cur); cur = []
        if cur: chunks.append(cur)
    idx, k = [], 0
    for c in chunks: idx.append((k, k + len(c))); k += len(c)
    toks = [[norm(w["w"]) for w in c] for c in chunks]
    gone = set()
    for i, ci in enumerate(chunks):
        if len(ci) < 4: continue
        for j in range(i + 1, min(i + 5, len(chunks))):
            if chunks[j][0]["s"] - ci[-1]["e"] > 25: break
            if len(chunks[j]) < 4: continue
            m = difflib.SequenceMatcher(None, toks[i], toks[j], autojunk=False)
            matched = sum(b.size for b in m.get_matching_blocks() if b.size >= 2)
            cont = matched / len(toks[i])
            same_open = toks[i][:3] == toks[j][:3]
            if cont >= 0.7 or (same_open and cont >= 0.5):
                gone.add(i); break
    for i in sorted(gone):
        c = chunks[i]
        out.append([c[0]["s"] - 0.05, c[-1]["e"] + 0.05, "earlier take", " ".join(w["w"] for w in c)])
    # b) restarts and stutters inside a sentence: "so what I, so what I wanted to say"
    skip = {w["s"] for i in gone for w in chunks[i]}
    i = 0
    while i < len(ns) - 3:
        if words[i]["s"] in skip: i += 1; continue
        hit = None
        for L in (4, 3, 2, 1):
            if i + 2 * L > len(ns): continue
            if L == 1 and ns[i] not in STUMBLE: continue
            if ns[i:i + L] == ns[i + L:i + 2 * L] and all(ns[i:i + L]):
                hit = L; break
        if not hit:
            for L in (4, 3):                           # restart after a few stumbled words
                for g in range(1, 7):
                    j = i + L + g - 0
                    if j + L <= len(ns) and ns[i:i + L] == ns[j:j + L] and words[j]["s"] - words[j - 1]["e"] < 1.2 and g <= 6:
                        hit = (L, g); break
                if hit: break
            if hit:
                L, g = hit; j = i + L + g
                out.append([words[i]["s"] - 0.03, words[j]["s"] - 0.02, "restart", " ".join(w["w"] for w in words[i:j])])
                i = j; continue
            i += 1; continue
        out.append([words[i]["s"] - 0.03, words[i + hit]["s"] - 0.02, "stutter", " ".join(w["w"] for w in words[i:i + hit])])
        i += hit
    return out

def analyze(tj, out, script=None):
    d = json.load(open(tj)); words = d["words"]; dur = d["duration"]
    skipped = []
    cuts, report = [], {"fillers": 0, "silences": 0, "script_cut": 0}
    # 1. filler words
    for i, w in enumerate(words):
        n = norm(w["w"])
        pg = w["s"] - words[i - 1]["e"] if i else 1; ng = words[i + 1]["s"] - w["e"] if i + 1 < len(words) else 1
        stand = pg >= 0.2 and ng >= 0.2
        if n in FILLER or (n == "like" and stand) or (n == "so" and stand and pg >= 0.4 and ng >= 0.4 and i == 0):
            cuts.append([max(w["s"] - 0.03, 0), w["e"] + 0.03, "filler: " + n]); report["fillers"] += 1
    if i := 0: pass
    for i in range(len(words) - 1):
        a, b = words[i], words[i + 1]
        if norm(a["w"]) == "you" and norm(b["w"]) == "know":
            pg = a["s"] - words[i - 1]["e"] if i else 1
            ng = words[i + 2]["s"] - b["e"] if i + 2 < len(words) else 1
            if pg >= 0.2 and ng >= 0.2:
                cuts.append([a["s"] - 0.03, b["e"] + 0.03, "filler: you know"]); report["fillers"] += 1
    # 1b. earlier takes and stumbled restarts: keep the LAST take
    removed = []
    for a, b, why, txt in retakes(words):
        cuts.append([max(a, 0), b, why]); removed.append({"s": round(a, 2), "e": round(b, 2), "kind": why, "text": txt})
    report["retakes"] = len(removed)
    # 2. script alignment (chunks of speech vs script lines)
    skipped = []
    if script:
        lines = [l.strip() for l in re.split(r"[\n]+|(?<=[.!?])\s+", open(script).read()) if len(l.split()) >= 3]
        ltoks = [[norm(x) for x in l.split()] for l in lines]
        chunks = []
        for u in utterances(words, 0.3):
            while len(u) > 18:                      # split long runs at the biggest pause near the middle
                cand = range(6, len(u) - 6)
                k = max(cand, key=lambda i: u[i]["s"] - u[i - 1]["e"] - abs(i - 12) * 0.002)
                chunks.append(u[:k]); u = u[k:]
            chunks.append(u)
        info = []
        for ci, ch in enumerate(chunks):
            t = [norm(w["w"]) for w in ch]; best = (0, None)
            for li, lt in enumerate(ltoks):
                m = difflib.SequenceMatcher(None, t, lt)
                cont = sum(x.size for x in m.get_matching_blocks()) / max(len(t), 1)
                if cont > best[0]: best = (cont, li)
            info.append(best)
        best_take = {}
        for ci, (cont, li) in enumerate(info):
            if li is not None and cont >= 0.5:
                cur = best_take.get(li)
                if cur is None or cont >= cur[0] - 0.05: best_take[li] = (cont, ci)
        keep_chunks = {ci for _, ci in best_take.values()}
        for ci, ch in enumerate(chunks):
            if len(ch) >= 4 and ci not in keep_chunks:
                cuts.append([ch[0]["s"] - 0.05, ch[-1]["e"] + 0.05, "not in script" if info[ci][0] < 0.5 else "earlier take"])
                report["script_cut"] += 1
        skipped = [lines[i] for i in range(len(lines)) if i not in best_take]
    # 3. silences -> ~0.2s
    kill = merge([c[:2] for c in cuts], 0.0)
    def killed(t): return any(a <= t <= b for a, b in kill)
    for i in range(len(words) - 1):
        g0, g1 = words[i]["e"], words[i + 1]["s"]
        if g1 - g0 > 0.45 and not killed(g0 + 0.01) and not killed(g1 - 0.01):
            cuts.append([g0 + 0.1, g1 - 0.1, "silence"]); report["silences"] += 1
    lead = words[0]["s"]
    if lead > 0.4: cuts.append([0, lead - 0.15, "silence"])
    tail = dur - words[-1]["e"]
    if tail > 0.6: cuts.append([words[-1]["e"] + 0.3, dur, "silence"])
    kill = merge([c[:2] for c in cuts])
    keep, t = [], 0.0
    for a, b in kill:
        if a > t: keep.append([round(t, 3), round(a, 3)])
        t = max(t, b)
    if t < dur: keep.append([round(t, 3), round(dur, 3)])
    keep = [k for k in keep if k[1] - k[0] > 0.08]
    json.dump({"duration": dur, "keep": keep, "cuts": [dict(s=round(c[0], 2), e=round(c[1], 2), why=c[2]) for c in cuts],
               "report": report, "removed_takes": removed, "skipped_script_lines": skipped,
               "new_duration": round(sum(b - a for a, b in keep), 1)}, open(out, "w"), indent=1)
    print(out)

def render(video, planf, out, size="orig"):
    plan = json.load(open(planf)); keep = plan["keep"]
    info = cplib.probe(video)
    vf = ""
    if size != "orig":
        face = cplib.face_box(video, 0, min(info["dur"], 30))
        x, y, cw, ch = cplib.crop_window(info, size, face)
        ow, oh = cplib.SIZES[size]
        vf = f",crop={cw}:{ch}:{x}:{y},scale={ow}:{oh}:flags=lanczos"
    fc, labels = [], ""
    for i, (a, b) in enumerate(keep):
        fc.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS{vf}[v{i}]")
        fc.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={max(b-a-0.03,0):.3f}:d=0.03[a{i}]")
        labels += f"[v{i}][a{i}]"
    fc.append(f"{labels}concat=n={len(keep)}:v=1:a=1[v][a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    print(out)

if __name__ == "__main__":
    a = sys.argv; g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[1] == "analyze": analyze(a[2], a[3], g("--script"))
    elif a[1] == "render": render(a[2], a[3], a[4], g("--size", "orig"))
