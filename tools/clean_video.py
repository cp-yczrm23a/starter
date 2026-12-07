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


def align_script(words, lines):
    """For each script line find the best span of spoken words; if said several times keep the LAST good one.
    Returns (spans [{s,e,line}] in time order, skipped lines)."""
    ns = [norm(w["w"]) for w in words]
    found, skipped = [], []
    for li, line in enumerate(lines):
        lt = [norm(x) for x in line.split() if norm(x)]
        L = len(lt)
        cands = []
        for i in range(len(ns)):
            if ns[i] not in lt[:3] and (i + 1 >= len(ns) or ns[i + 1] not in lt[:2]):
                continue
            for n in range(max(3, int(L * 0.7)), int(L * 1.45) + 2):
                if i + n > len(ns): break
                m = difflib.SequenceMatcher(None, ns[i:i + n], lt, autojunk=False)
                blocks = [b for b in m.get_matching_blocks() if b.size]
                if not blocks: continue
                matched = sum(b.size for b in blocks)
                ratio = 2 * matched / (n + L)
                cover = matched / L
                if ratio >= 0.6 and cover >= 0.6:
                    a = i + blocks[0].a; z = i + blocks[-1].a + blocks[-1].size - 1
                    cands.append((ratio, a, z))
        if not cands:
            skipped.append(line); continue
        best = max(c[0] for c in cands)
        good = [c for c in cands if c[0] >= best - 0.08]
        r, a, z = max(good, key=lambda c: (c[2], c[0]))          # the last good take
        found.append({"line": li, "a": a, "z": z, "r": r})
    found.sort(key=lambda f: f["a"])
    clean = []
    for f in found:                                                  # spans must not overlap
        if clean and f["a"] <= clean[-1]["z"]:
            if f["r"] > clean[-1]["r"]: clean[-1] = f
            continue
        clean.append(f)
    # an end that is said again at the start of the next line: drop it from the earlier line
    for p, q in zip(clean, clean[1:]):
        for k in (4, 3, 2, 1):
            if p["z"] - p["a"] + 1 > k and ns[p["z"] - k + 1:p["z"] + 1] == ns[q["a"]:q["a"] + k] and words[q["a"]]["s"] - words[p["z"]]["e"] < 1.5:
                p["z"] -= k; break
    spans = [{"s": words[f["a"]]["s"] - 0.03, "e": words[f["z"]]["e"] + 0.04, "line": f["line"]} for f in clean]
    return spans, [l for i, l in enumerate(lines) if i not in {f["line"] for f in clean}]

def verify(video, planf, script=None):
    """Check the finished file before anyone sees it. Prints PASS or FAIL plus plain reasons."""
    import tempfile
    info = cplib.probe(video); plan = json.load(open(planf)); reasons = []
    a = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=duration", "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip()
    if not a: reasons.append("no sound track in the file")
    else:
        sd = subprocess.run(["ffmpeg", "-v", "info", "-i", video, "-af", "silencedetect=n=-42dB:d=1.2,volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        mv = re.search(r"mean_volume: (-?[\d.]+)", sd)
        if mv and float(mv.group(1)) < -45: reasons.append("the sound is almost silent")
        sil = sum(float(x) for x in re.findall(r"silence_duration: ([\d.]+)", sd))
        if sil > 0.2 * info["dur"]: reasons.append("long stretches of the sound are missing")
    if info["dur"] < 3 or info["dur"] < 0.15 * plan["duration"]:
        reasons.append("the result is far shorter than your video")
    t = tempfile.mktemp(suffix=".json")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcribe.py"), video, t], capture_output=True)
    if os.path.exists(t):
        ws = json.load(open(t))["words"]; ns = [norm(w["w"]) for w in ws]
        rep = 0
        for L in (3, 2, 1):
            for i in range(len(ns) - 2 * L + 1):
                if ns[i:i + L] == ns[i + L:i + 2 * L] and (L > 1 or ns[i] in STUMBLE | {"hi", "hello"}): rep += 1
        if rep: reasons.append(f"{rep} repeated words or phrases are still in it")
        fl = sum(1 for n in ns if n in FILLER)
        if fl: reasons.append(f"{fl} filler words are still in it")
        if script:
            txt = open(script).read()
            for sl in plan.get("skipped_script_lines", []): txt = txt.replace(sl, " ")
            st = [norm(x) for x in txt.split() if norm(x)]
            m = difflib.SequenceMatcher(None, ns, st, autojunk=False)
            cov = sum(b.size for b in m.get_matching_blocks()) / max(len(st), 1)
            if cov < 0.8: reasons.append(f"only {int(cov*100)}% of your script is in it")
            extra = 1 - sum(b.size for b in m.get_matching_blocks()) / max(len(ns), 1)
            if extra > 0.2: reasons.append("it still has words that are not in your script")
    print("PASS" if not reasons else "FAIL")
    for r in reasons: print(r)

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
    # 2. script alignment: find where each script line is best said (the LAST good take), cut the rest
    skipped = []
    spans = []
    if script:
        lines = [l.strip() for l in re.split(r"[\n]+|(?<=[.!?])\s+", open(script).read()) if len(l.split()) >= 3]
        spans, skipped = align_script(words, lines)
        if spans:
            # retakes/stutters only count inside a kept line; everything outside a kept line goes
            inside = lambda a_, b_: any(sp["s"] - 0.1 <= a_ and b_ <= sp["e"] + 0.1 for sp in spans)
            cuts = [c for c in cuts if c[2].startswith("filler") or inside(c[0], c[1])]
            removed = [r for r in removed if inside(r["s"], r["e"])]
            prev_end = 0.0
            for sp in spans:
                if sp["s"] - prev_end > 0.12 and any(prev_end - 0.01 <= w["s"] and w["e"] <= sp["s"] + 0.01 for w in words):
                    cuts.append([prev_end, sp["s"] - 0.02, "not in script / earlier take"]); report["script_cut"] += 1
                prev_end = sp["e"] + 0.04
            if dur - prev_end > 0.3 and any(w["s"] >= prev_end - 0.01 for w in words):
                cuts.append([prev_end, dur, "not in script / earlier take"]); report["script_cut"] += 1
        else:
            skipped = lines   # nothing matched: leave the video alone and say so
            report["script_matched"] = 0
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
    # final safety check: a phrase (4+ words) still said twice in what is KEPT would play as a repeat. Flag it so the take can be chosen.
    kept_words = [w for w in words if any(a_ - 0.02 <= (w["s"] + w["e"]) / 2 <= b_ + 0.02 for a_, b_ in keep)]
    toks = [norm(w["w"]) for w in kept_words]; seen = {}; repeat_warnings = []
    for i in range(len(toks) - 3):
        g = tuple(toks[i:i + 4])
        if not all(g): continue
        if g in seen and kept_words[i]["s"] - kept_words[seen[g]]["s"] > 2.0:
            j = seen[g]
            if not any(abs(r["second_at"] - kept_words[i]["s"]) < 3 for r in repeat_warnings):
                repeat_warnings.append({"phrase": " ".join(w["w"] for w in kept_words[i:i + 6]),
                                        "first_at": round(kept_words[j]["s"], 2), "second_at": round(kept_words[i]["s"], 2)})
        else:
            seen.setdefault(g, i)
    report["repeat_warnings"] = len(repeat_warnings)
    json.dump({"duration": dur, "keep": keep, "cuts": [dict(s=round(c[0], 2), e=round(c[1], 2), why=c[2]) for c in cuts],
               "repeat_warnings": repeat_warnings,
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
    elif a[1] == "verify": verify(a[2], a[3], g("--script"))
    elif a[1] == "render": render(a[2], a[3], a[4], g("--size", "orig"))
