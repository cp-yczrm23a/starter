#!/usr/bin/env python3
"""ContentPilot rubric gate. A video that fails ANY rubric is NON-VIABLE and is never shown or sent.

Run on every finished video (and on the storyboard stills with --storyboard):

  python3 tools/rubric_check.py video <out.mp4> --style "Pink Spotlight" --shape 9:16 \
      --source <original.mp4> --transcript work/t.json --layouts work/layouts_916 \
      --answers work/answers_916.json [--storyboard-layouts work/sb_layouts_916] [--brand "#ff2e93,#111"] [--small-copy out-small.mp4]

What it does
 * Runs every AUTOMATIC rubric (universal U01-U70 and the style's own) from real measurements.
 * Lists every VISUAL rubric. Claude must look at real frames and answer each one in the answers file:
       {"U07": {"pass": true, "evidence": "0:00 first word 'So' starts the sentence"}, ...}
   A missing answer, a blank or tiny evidence note, or pass=false = FAIL. Never answer without looking.
 * Anything that cannot be proven (no layout file, no transcript) = FAIL (not proven = not viable).
 * Writes work/scorecard-<style>-<shape>.md and prints VIABLE or NON-VIABLE. Exit 0 only if VIABLE.

Layouts: for every sampled frame t (every 0.5 s) the renderer writes <layouts>/layout_<t in ms>.json
(format in tools/visual_qa.py). Frames are extracted from the video by this tool.

  python3 tools/rubric_check.py list "Pink Spotlight"      # print all rubrics for a style (50+ always)
  python3 tools/rubric_check.py text <file> --skill script  # writing rubrics for script/repurpose/ideas/brand/optimize
"""
import argparse, glob, importlib.util, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = {"9:16": (1080, 1920), "4:3": (1440, 1080), "16:9": (1920, 1080)}


def load_universal():
    spec = importlib.util.spec_from_file_location("universal", os.path.join(HERE, "rubrics", "universal.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.U


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load_style(name):
    p = os.path.join(HERE, "rubrics", "styles", slug(name) + ".json")
    if not os.path.exists(p):
        sys.exit(f"Unknown style '{name}'. Styles: " + ", ".join(sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(HERE, 'rubrics', 'styles', '*.json')))))
    return json.load(open(p))


def sh(cmd, timeout=900):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe(path):
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path])
    try:
        return json.loads(r.stdout)
    except Exception:
        return None


def vstream(p):
    return next((s for s in (p or {}).get("streams", []) if s.get("codec_type") == "video"), None)


def astream(p):
    return next((s for s in (p or {}).get("streams", []) if s.get("codec_type") == "audio"), None)


def fps_of(s):
    try:
        a, b = s["r_frame_rate"].split("/"); return float(a) / float(b)
    except Exception:
        return 0.0


def ff_filter(path, af=None, vf=None, timeout=900):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", path]
    if af: cmd += ["-af", af, "-vn"]
    if vf: cmd += ["-vf", vf, "-an"]
    cmd += ["-f", "null", "-"]
    r = sh(cmd, timeout)
    return r.stderr


class Ctx:
    pass


# ---------------- automatic checks: each returns (ok, evidence) ----------------
def c_src_opens(c):
    p = probe(c.source) if c.source else None
    return bool(vstream(p)), "source video stream found" if vstream(p) else "source video not readable"


def c_src_length(c):
    d = float((probe(c.source) or {}).get("format", {}).get("duration", 0) or 0)
    return d >= 3, f"source is {d:.1f}s"


def c_src_audio(c):
    if c.answers.get("_silent_edit"):
        return True, "buyer chose a silent edit"
    out = ff_filter(c.source, af="volumedetect")
    m = re.search(r"mean_volume: (-?[\d.]+) dB", out)
    v = float(m.group(1)) if m else -99
    return v > -45, f"source mean volume {v} dB"


def c_words_confirmed(c):
    unconf = c.answers.get("_unconfirmed_words")
    if unconf is None:
        return False, "answers file has no _unconfirmed_words list (write [] when there are none)"
    bad = []
    for f in c.layout_files:
        for e in json.load(open(f)).get("elements", []):
            if e.get("role") != "caption" and any(w.lower() in (e.get("text") or "").lower() for w in unconf):
                bad.append(e.get("id"))
    return not bad, f"unconfirmed words {unconf}; used in graphics: {bad or 'none'}"


def c_lang_set(c):
    if not c.transcript:
        return False, "no transcript given"
    return bool(c.transcript.get("language")), f"transcript language {c.transcript.get('language')}"


def c_colours_set(c):
    ok = bool(c.answers.get("_colours"))
    return ok, f"colours: {c.answers.get('_colours')}" if ok else "answers file has no _colours"


def c_no_repeats(c):
    w = c.out_words
    if w is None:
        return False, "output was not re-transcribed (run tools/transcribe.py on the OUTPUT)"
    toks = [re.sub(r"[^a-z']", "", x["w"].lower()) for x in w]
    seen = {}
    for i in range(len(toks) - 3):
        g = tuple(toks[i:i + 4])
        if not all(g): continue
        if g in seen and i - seen[g] >= 4:
            return False, f"4-word run repeated: '{' '.join(g)}'"
        seen.setdefault(g, i)
    return True, "no repeated 4-word run"


def c_no_fillers(c):
    w = c.out_words
    if w is None:
        return False, "output was not re-transcribed"
    bad = [x["w"] for x in w if re.sub(r"[^a-z]", "", x["w"].lower()) in ("um", "uh", "er", "erm", "umm", "uhh", "hmm")]
    return not bad, f"fillers left: {bad or 'none'}"


def c_duration_sane(c):
    d = c.duration
    sd = float((probe(c.source) or {}).get("format", {}).get("duration", 0) or 0) if c.source else 0
    exp = c.args.expected_duration
    if exp:
        return abs(d - exp) <= 1.0, f"{d:.1f}s vs planned {exp}s"
    return (d >= 0.4 * sd and d <= sd + 1.0), f"{d:.1f}s vs source {sd:.1f}s"


def c_audio_present(c):
    a = astream(c.probe)
    if not a: return False, "no audio stream"
    bad = []
    n = int(c.duration)
    out = ff_filter(c.path, af="astats=metadata=1:reset=44100,ametadata=print:key=lavfi.astats.Overall.RMS_level")
    vals = [float(x) for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", out.replace("-inf", "-99"))]
    quiet = sum(1 for v in vals if v < -50)
    ok = quiet <= max(1, int(0.03 * max(len(vals), 1)))
    return ok, f"{quiet} of {len(vals)} one-second slices are silent"


def c_av_match(c):
    v, a = vstream(c.probe), astream(c.probe)
    if not a: return False, "no audio"
    dv, da = float(v.get("duration", 0) or 0), float(a.get("duration", 0) or 0)
    return abs(dv - da) <= 0.1, f"video {dv:.2f}s audio {da:.2f}s"


def _ebur(c):
    if not hasattr(c, "_eb"):
        out = ff_filter(c.path, af="ebur128=peak=true")
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
        p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", out)
        c._eb = (float(i[-1]) if i else None, float(p[-1]) if p and p[-1] != "-inf" else None)
    return c._eb


def c_loudness(c):
    i, _ = _ebur(c)
    return (i is not None and -19 <= i <= -13), f"integrated loudness {i} LUFS"


def c_true_peak(c):
    _, p = _ebur(c)
    return (p is not None and p <= -1.0), f"true peak {p} dBTP"


def c_no_long_silence(c):
    out = ff_filter(c.path, af="silencedetect=n=-40dB:d=1.5")
    n = len(re.findall(r"silence_start", out))
    return n == 0, f"{n} silent gaps over 1.5 s"


def c_resolution(c):
    v = vstream(c.probe); w, h = v["width"], v["height"]
    ew, eh = SIZES[c.shape]
    if (w, h) == (ew, eh): return True, f"{w}x{h}"
    sv = vstream(probe(c.source)) if c.source else None
    aspect_ok = abs(w / h - ew / eh) < 0.005
    lower_ok = bool(sv) and min(sv["width"], sv["height"]) < min(ew, eh) and aspect_ok
    return lower_ok, f"{w}x{h}, expected {ew}x{eh}" + (" (source is lower resolution)" if lower_ok else "")


def c_fps(c):
    v = vstream(c.probe); f = fps_of(v)
    try:
        a, b = v["avg_frame_rate"].split("/"); avg = float(a) / float(b)
    except Exception:
        avg = 0
    sf = fps_of(vstream(probe(c.source))) if c.source else f
    sf = min(sf, 30.0)   # the renderer saves phone video at 30 fps at most (60 fps is not needed for social)
    return (abs(f - sf) <= 0.5 and abs(f - avg) <= 0.5), f"{f:.2f} fps, source {sf:.2f}, average {avg:.2f}"


def c_codec(c):
    v, a = vstream(c.probe), astream(c.probe)
    ok = v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p" and a and a.get("codec_name") == "aac"
    return bool(ok), f"video {v.get('codec_name')}/{v.get('pix_fmt')} audio {a.get('codec_name') if a else None}"


def c_faststart(c):
    with open(c.path, "rb") as f:
        data = f.read(2_000_000)
    i, j = data.find(b"moov"), data.find(b"mdat")
    return (i != -1 and (j == -1 or i < j)), f"moov at {i}, mdat at {j}"


def c_no_black(c):
    out = ff_filter(c.path, vf="blackdetect=d=0.3:pix_th=0.05")
    n = len(re.findall(r"black_start", out))
    return n == 0, f"{n} black stretches"


def c_no_freeze(c):
    out = ff_filter(c.path, vf="freezedetect=n=-60dB:d=2")
    n = len(re.findall(r"freeze_start", out))
    return n == 0, f"{n} frozen stretches over 2 s"


def c_file_size(c):
    mb = os.path.getsize(c.path) / 1e6
    if mb > 500: return False, f"{mb:.0f} MB is over 500 MB"
    if mb > 30:
        sc = c.args.small_copy
        return bool(sc and os.path.exists(sc)), f"{mb:.0f} MB; small copy {'present' if sc and os.path.exists(sc) else 'MISSING'}"
    return True, f"{mb:.1f} MB"


def c_filename(c):
    n = os.path.basename(c.path)
    tag = {"9:16": "916", "4:3": "43", "16:9": "169"}[c.shape]
    ok = bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*-%s(-small)?\.mp4" % tag, n))
    return ok, n


# ----- frame level (face) -----
def sample_frames(c):
    if hasattr(c, "frames"): return c.frames
    d = tempfile.mkdtemp(prefix="rc_")
    sh(["ffmpeg", "-v", "error", "-i", c.path, "-vf", "fps=2", os.path.join(d, "f_%05d.png")])
    c.frames = sorted(glob.glob(os.path.join(d, "f_*.png")))
    return c.frames


def faces(c):
    if hasattr(c, "_faces"): return c._faces
    import cv2; sys.path.insert(0, HERE); import visual_qa
    res = []
    for i, f in enumerate(sample_frames(c)):
        img = cv2.imread(f)
        res.append((i * 0.5, img.shape[:2], visual_qa.detect_face(img), f))
    c._faces = res
    return res


def src_face_stats(c):
    if hasattr(c, "_sf"): return c._sf
    import cv2, numpy as np; sys.path.insert(0, HERE); import visual_qa
    d = tempfile.mkdtemp(prefix="rs_")
    sh(["ffmpeg", "-v", "error", "-i", c.source, "-vf", "fps=1", "-frames:v", "12", os.path.join(d, "s_%03d.png")])
    ratios, aspects, sharp = [], [], []
    for f in sorted(glob.glob(os.path.join(d, "s_*.png"))):
        img = cv2.imread(f); fc = visual_qa.detect_face(img)
        if fc:
            x, y, w, h = fc
            ratios.append(h / img.shape[0]); aspects.append(w / h)
            crop = cv2.cvtColor(img[max(y, 0):y + h, max(x, 0):x + w], cv2.COLOR_BGR2GRAY)
            sharp.append(cv2.Laplacian(cv2.resize(crop, (128, 128)), cv2.CV_64F).var())
    c._sf = (float(np.median(ratios)) if ratios else None, float(np.median(aspects)) if aspects else None, float(np.median(sharp)) if sharp else None)
    return c._sf


def c_face_found(c):
    fs = faces(c); n = sum(1 for f in fs if f[2] is not None)
    return (n >= 0.95 * len(fs) and len(fs) > 0), f"face found in {n} of {len(fs)} sampled frames"


def _mask_top(c, t):
    """Real top of her hair from the cut-out mask (fraction of frame height), or None."""
    d = getattr(c.args, "masks", None)
    if not d: return None
    p = os.path.join(d, f"mask_{int(round(t * 1000)):06d}.png")
    if not os.path.exists(p): return None
    import cv2
    m = cv2.imread(p, 0)
    if m is None or not (m > 127).any(): return None
    return float((m > 127).any(axis=1).nonzero()[0][0]) / m.shape[0]


def c_head_not_cropped(c):
    # Prefer the real hair top from the mask; the face box only estimates it (and over-shoots on close shots).
    bad = []
    for t, (H, W), fc, _ in faces(c):
        mt = _mask_top(c, t)
        if mt is not None:
            if mt < 0.02: bad.append(t)
        elif fc and fc[1] - int(0.55 * fc[3]) < int(0.02 * H): bad.append(t)
    return not bad, f"head cropped at {bad[:5] or 'no frames'}"


def c_face_size_tall(c):
    sr = src_face_stats(c)[0] or 0
    bad = [t for t, (H, W), fc, _ in faces(c) if fc and fc[3] / H < max(0.12, 0.9 * sr)]
    return not bad, f"floor {max(0.12, 0.9 * sr):.0%}; too small at {bad[:5] or 'no frames'}"


def c_face_size_wide(c):
    bad = [t for t, (H, W), fc, _ in faces(c) if fc and fc[3] / H < 0.18]
    return not bad, f"floor 18%; too small at {bad[:5] or 'no frames'}"


def c_head_top_wide(c):
    lim = 0.22 if c.style.get("tile") else 0.20
    bad = [t for t, (H, W), fc, _ in faces(c) if fc and (fc[1] - int(0.55 * fc[3])) / H > lim]
    return not bad, f"head top must be within top {lim:.0%}; lower at {bad[:5] or 'no frames'}"


def c_tall_not_corner(c):
    bad = []
    for t, (H, W), fc, _ in faces(c):
        if not fc: continue
        cx = (fc[0] + fc[2] / 2) / W; ht = fc[1] - int(0.55 * fc[3])
        if ht > 0.55 * H or not 0.15 <= cx <= 0.85: bad.append(t)
    return not bad, f"pushed to a corner at {bad[:5] or 'no frames'}"


def c_aspect_kept(c):
    import numpy as np
    # Proof first: the renderer records how much it enlarged her across and down for every frame. Equal = never stretched.
    d = getattr(c.args, "layouts", None); sc = []
    if d and os.path.isdir(d):
        for f in sorted(glob.glob(os.path.join(d, "layout_*.json"))):
            try: v = json.load(open(f)).get("person_scale")
            except Exception: v = None
            if v: sc.append(v)
    if sc and len(sc) >= 10:
        worst = max(abs(x / y - 1) for x, y in sc if y)
        return worst <= 0.01, f"enlarged evenly in every frame (largest difference across vs down {worst:.2%})"
    a = [fc[2] / fc[3] for _, _, fc, _ in faces(c) if fc]
    sa = src_face_stats(c)[1]
    if not a or not sa: return False, "could not measure"
    m = float(np.median(a))
    return abs(m - sa) / sa <= 0.06, f"face ratio {m:.2f} vs source {sa:.2f}"


def c_face_sharp(c):
    import cv2, numpy as np
    vals = []
    for t, _, fc, f in faces(c)[::4]:
        if not fc: continue
        img = cv2.imread(f); x, y, w, h = fc
        g = cv2.cvtColor(img[max(y, 0):y + h, max(x, 0):x + w], cv2.COLOR_BGR2GRAY)
        if g.size: vals.append(cv2.Laplacian(cv2.resize(g, (128, 128)), cv2.CV_64F).var())
    ss = src_face_stats(c)[2]
    if not vals or not ss: return False, "could not measure"
    m = float(np.median(vals))
    return m >= 0.6 * ss, f"sharpness {m:.0f} vs source {ss:.0f}"


# ----- layout level (visual_qa on every sampled frame that has a layout file) -----
def vqa_all(c):
    if hasattr(c, "_vqa"): return c._vqa
    sys.path.insert(0, HERE); import visual_qa
    res = {}
    frames = sample_frames(c)
    for i, f in enumerate(frames):
        lf = os.path.join(c.args.layouts or "", f"layout_{int(i * 500):06d}.json")
        if not c.args.layouts or not os.path.exists(lf):
            res[i] = None; continue
        sr = src_face_stats(c)[0]
        res[i] = visual_qa.evaluate(f, lf, sr)
    c._vqa = res
    return res


def vqa_check(code):
    def fn(c):
        r = vqa_all(c)
        missing = [i for i, v in r.items() if v is None]
        if missing:
            return False, f"NOT PROVEN: {len(missing)} of {len(r)} sampled frames have no layout file"
        bad = []
        for i, fl in r.items():
            for x in fl:
                tag = x.split()[0]
                if tag == code or (code == "V1" and tag in ("V1", "V1c", "V1t") and False) or (code == "V2" and tag == "V2"):
                    bad.append(f"{i * 0.5:.1f}s {x}")
        return not bad, ("; ".join(bad[:3]) if bad else f"passed on {len(r)} frames")
    return fn


def vqa_multi(codes):
    def fn(c):
        r = vqa_all(c)
        missing = [i for i, v in r.items() if v is None]
        if missing:
            return False, f"NOT PROVEN: {len(missing)} of {len(r)} sampled frames have no layout file"
        bad = [f"{i * 0.5:.1f}s {x}" for i, fl in r.items() for x in fl if x.split()[0] in codes]
        return not bad, ("; ".join(bad[:3]) if bad else f"passed on {len(r)} frames")
    return fn


def _caps(c):
    out = []
    for i, _ in enumerate(sample_frames(c)):
        lf = os.path.join(c.args.layouts or "", f"layout_{int(i * 500):06d}.json")
        if c.args.layouts and os.path.exists(lf):
            for e in json.load(open(lf)).get("elements", []):
                if e.get("role") == "caption": out.append((i * 0.5, e))
    return out


def c_caption_words(c):
    if not c.transcript: return False, "no transcript"
    caps = _caps(c)
    if not caps: return False, "NOT PROVEN: no caption in any layout file"
    words = c.out_words if c.out_words else c.transcript["words"]
    bad = 0
    for t, e in caps:
        spoken = {re.sub(r"[^a-z']", "", w["w"].lower()) for w in words if w["s"] - 0.5 <= t <= w["e"] + 0.8}
        cw = [re.sub(r"[^a-z']", "", x.lower()) for x in (e.get("text") or "").split()]
        if cw and sum(1 for x in cw if x in spoken) / len(cw) < 0.95: bad += 1
    return bad == 0, f"{bad} of {len(caps)} caption frames do not match the speech"


def c_graphic_timing(c):
    if not c.transcript: return False, "no transcript"
    items = c.answers.get("_graphic_words")
    if items is None: return False, "answers file has no _graphic_words: [{word, shown_at, said_at}]"
    bad = [g for g in items if abs(float(g["shown_at"]) - float(g["said_at"])) > 0.3]
    return not bad, f"{len(bad)} of {len(items)} graphics off by more than 300 ms"


def c_graphic_rate(c):
    items = c.answers.get("_graphic_words")
    if items is None: return False, "answers file has no _graphic_words"
    per10 = len(items) / max(c.duration / 10, 0.1)
    return 1.5 <= per10 <= 4 or len(items) == 0 and not c.style.get("needs_graphics", True), f"{len(items)} graphics in {c.duration:.0f}s ({per10:.1f} per 10 s, aim 2 to 3)"


def c_cutout_holes(c):
    """NO REMAINS of the old background: no old-wall patch inside the cutout (holes), no old-wall rim on the edge (fringe), no floating specks."""
    if not c.style.get("cutout"): return True, "style does not use a cutout"
    d = c.args.layouts
    if not d or not os.path.isdir(d): return False, "NOT PROVEN: pass --layouts"
    rows = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            try: rows.append((f, json.load(open(os.path.join(d, f))).get("cutout_remains")))
            except Exception: pass
    rows = [(f, r) for f, r in rows if r]
    if not rows: return False, "layouts carry no cutout_remains measurement"
    bad = [f for f, r in rows if r.get("wall_inside_frac", 0) > 0.003 or r.get("fringe_frac", 0) > 0.06 or r.get("specks", 0) > 2]
    w = max(rows, key=lambda x: x[1].get("fringe_frac", 0))[1]
    return not bad, f"remains of the old background (limits: holes 0.3%, old-wall rim on hair/skin edges 6% of edge pixels, detached specks 2) in {bad[:5] or 'no frames'}; worst rim {w.get('fringe_frac', 0):.1%}"


def c_body_present(c):
    """The WHOLE person is kept: not just a floating face. Mask must be much bigger than the face and reach well below the chin."""
    if not c.style.get("cutout"): return True, "style does not use a cutout"
    d = c.args.layouts
    if not d or not os.path.isdir(d): return False, "NOT PROVEN: pass --layouts"
    import cv2
    bad, n = [], 0
    for f in sorted(os.listdir(d)):
        if not f.endswith(".json"): continue
        try: L = json.load(open(os.path.join(d, f)))
        except Exception: continue
        mp, fb = L.get("person_mask"), L.get("face_box")
        if L.get("creator_layout") != "cutout" or not mp or not fb or not os.path.exists(mp): continue
        m = cv2.imread(mp, 0)
        if m is None: continue
        n += 1; solid = m > 127; fx, fy, fw, fh = fb
        rows = solid.any(axis=1).nonzero()[0]
        reach = (rows[-1] - (fy + fh)) / max(fh, 1) if len(rows) else 0
        area = solid.sum() / max(fw * fh, 1)
        if area < 2.0 or reach < 0.4: bad.append(f.replace("layout_", "").replace(".json", ""))
    if n < 3: return False, "NOT PROVEN: fewer than 3 cutout frames"
    return len(bad) <= max(1, int(0.03 * n)), f"whole person kept (needs area at least 2x the face and reach 0.4 face-heights below the chin); missing in {len(bad)} of {n} frames {bad[:4]}"


def c_mask_flicker(c):
    if not c.style.get("cutout"): return True, "style does not use a cutout"
    d = c.args.masks
    if not d or not os.path.isdir(d): return False, "NOT PROVEN: pass --masks <folder of mask png per 0.5 s>"
    import cv2, numpy as np
    fs = sorted(glob.glob(os.path.join(d, "*.png")))
    if len(fs) < 3: return False, "fewer than 3 masks"
    worst = 1.0
    for a, b in zip(fs, fs[1:]):
        A = cv2.imread(a, 0) > 127; B = cv2.imread(b, 0) > 127
        u = (A | B).sum() or 1; worst = min(worst, (A & B).sum() / u)
    return worst >= 0.85, f"lowest overlap between neighbouring frames {worst:.2f}"


def c_storyboard_match(c):
    d = c.args.storyboard_layouts
    if not d: return False, "NOT PROVEN: pass --storyboard-layouts"
    bad = []; n = 0
    for i, _ in enumerate(sample_frames(c)):
        a = os.path.join(d, f"layout_{int(i * 500):06d}.json"); b = os.path.join(c.args.layouts or "", f"layout_{int(i * 500):06d}.json")
        if not (os.path.exists(a) and os.path.exists(b)): continue
        la = {e["id"]: e for e in json.load(open(a))["elements"]}; lb = {e["id"]: e for e in json.load(open(b))["elements"]}
        H = vstream(c.probe)["height"]
        for k, e in la.items():
            n += 1
            if k not in lb or max(abs(e["box"][j] - lb[k]["box"][j]) for j in (0, 1)) > 0.02 * H: bad.append(f"{i * 0.5:.1f}s {k}")
    return (n > 0 and not bad), f"{len(bad)} of {n} elements moved more than 2% from the storyboard"


def c_approved(c):
    a = c.answers.get("_storyboard_approved")
    return bool(a and a.get("shown") and a.get("approved")), f"storyboard approval record: {a}"


def c_scorecard_numbers(c):
    need = ("person_height", "face_height", "caption_width", "caption_contrast")
    m = c.answers.get("_measured", {}).get(c.shape, {})
    miss = [k for k in need if k not in m]
    return not miss, f"measured values written for {c.shape}: missing {miss or 'none'}"


def c_palette(c):
    pal = [h.lower() for h in c.style.get("palette", [])] + [h.lower() for h in (c.args.brand or "").split(",") if h]
    if not pal: return True, "style has no strict palette"
    def rgb(h):
        h = h.lstrip("#"); h = "".join(ch * 2 for ch in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    P = [rgb(h) for h in pal]; bad = []
    for i, _ in enumerate(sample_frames(c)):
        lf = os.path.join(c.args.layouts or "", f"layout_{int(i * 500):06d}.json")
        if not os.path.exists(lf): return False, "NOT PROVEN: layout files missing"
        for e in json.load(open(lf)).get("elements", []):
            for key in ("fg", "bg"):
                if e.get(key):
                    r = rgb(e[key]); grey = max(r) - min(r) < 24
                    if not grey and min(sum((a - b) ** 2 for a, b in zip(r, p)) ** .5 for p in P) > 60: bad.append(f"{e['id']}.{key}={e[key]}")
    return not bad, f"colours outside the style palette: {bad[:4] or 'none'}"


def c_caption_colour(c):
    want = c.style.get("caption_box")
    if not want: return True, "style has no fixed caption box colour"
    caps = _caps(c)
    if not caps: return False, "NOT PROVEN: no caption in any layout file"
    def lum(h):
        h = h.lstrip("#"); return (int(h[0:2], 16) * .299 + int(h[2:4], 16) * .587 + int(h[4:6], 16) * .114)
    bad = 0
    for _, e in caps:
        l = lum(e.get("bg", "#000000"))
        if (want == "black" and l > 60) or (want == "white" and l < 215) or (want == "dark" and l > 90): bad += 1
    return bad == 0, f"{bad} of {len(caps)} caption frames have the wrong box colour (style wants {want})"


AUTO = {k[2:]: v for k, v in globals().items() if k.startswith("c_")}


def run_auto(name, c):
    try:
        if name.startswith("vqa:"):
            code = name[4:]
            fn = vqa_multi({"V1": ["V1"], "V1c": ["V1c"], "V1t": ["V1t"], "V2": ["V2"], "V2w": ["V2w"], "V2s": ["V2s"],
                            "V3": ["V3"], "V4": ["V4"], "V5": ["V5"], "V6": ["V6"], "V8": ["V8"]}.get(code, [code]))
            return fn(c)
        return AUTO[name](c)
    except Exception as e:
        return False, f"check crashed ({type(e).__name__}: {e}); not proven = fail"


# ---------------- main ----------------
def rubrics_for(style, shape, kind=None):
    if kind:
        sys.path.insert(0, os.path.join(HERE, "rubrics")); import commands
        k = commands.KINDS[kind]; uni = {u[0]: u for u in load_universal()}; out = []
        for rid in k["universal"]:
            u = uni.get(rid)
            if u and shape in u[5]:
                out.append({"id": rid, "group": u[1], "rule": u[2], "how": u[3], "auto": None if u[4] == "visual" else u[4]})
        for rid, rule, auto in k["extra"]:
            a = auto[5:] if auto and auto.startswith("auto:") else None
            if a == "duration_clip": a = "duration_clip"
            out.append({"id": rid, "group": kind, "rule": rule, "how": "look at real frames" if not a else "measured", "auto": a})
        return out
    out = []
    for (rid, grp, rule, how, auto, shapes) in load_universal():
        if shape in shapes:
            out.append({"id": rid, "group": grp, "rule": rule, "how": how, "auto": None if auto == "visual" else auto})
    for r in style["rubrics"]:
        if shape in r.get("shapes", ["9:16", "4:3", "16:9"]):
            out.append({"id": r["id"], "group": "Style", "rule": r["rule"], "how": r.get("how", "visual check"), "auto": r.get("auto")})
    return out


def cmd_list(a):
    st = load_style(a.name)
    for shape in SIZES:
        print(f"{st['name']} {shape}: {len(rubrics_for(st, shape))} rubrics")
    for r in rubrics_for(st, "9:16"):
        print(f"{r['id']:>5} [{r['group']}] {'AUTO' if r['auto'] else 'LOOK'}  {r['rule']}")


def c_duration_clip(c):
    d = c.duration
    return (20 <= d <= 60) or (10 <= d <= 15), f"{d:.1f}s (20 to 60, or 10 to 15 if shorter clips were chosen)"


AUTO["duration_clip"] = c_duration_clip


def cmd_video(a):
    st = {"name": a.kind or a.style, "rubrics": [], "tile": False} if a.kind else load_style(a.style)
    c = Ctx(); c.args = a; c.path = a.video; c.shape = a.shape; c.style = st; c.source = a.source
    c.probe = probe(a.video)
    if not c.probe or not vstream(c.probe):
        print("NON-VIABLE: the video file cannot be read."); sys.exit(1)
    c.duration = float(c.probe["format"]["duration"])
    c.transcript = json.load(open(a.transcript)) if a.transcript and os.path.exists(a.transcript) else None
    c.out_words = None
    if a.output_transcript and os.path.exists(a.output_transcript):
        c.out_words = json.load(open(a.output_transcript))["words"]
    c.answers = json.load(open(a.answers)) if a.answers and os.path.exists(a.answers) else {}
    c.layout_files = sorted(glob.glob(os.path.join(a.layouts, "layout_*.json"))) if a.layouts else []
    rows, failed = [], 0
    for r in rubrics_for(st, a.shape, a.kind):
        if r["auto"]:
            ok, ev = run_auto(r["auto"], c); how = "AUTO"
        else:
            ans = c.answers.get(r["id"]); how = "LOOK"
            if not ans: ok, ev = False, "NOT ANSWERED: look at real frames and record pass/fail with evidence"
            elif len(str(ans.get("evidence", "")).strip()) < 8: ok, ev = False, "evidence missing: say what you saw, and where"
            else: ok, ev = bool(ans.get("pass")), str(ans["evidence"])
        failed += 0 if ok else 1
        rows.append((r["id"], how, ok, r["rule"], ev))
    os.makedirs("work", exist_ok=True)
    name = f"work/scorecard-{slug(a.kind or a.style)}-{a.shape.replace(':', '')}.md"
    with open(name, "w") as f:
        f.write(f"# {a.kind or a.style} {a.shape}: {'VIABLE' if not failed else 'NON-VIABLE'} ({len(rows) - failed}/{len(rows)} rubrics passed)\n\n")
        for rid, how, ok, rule, ev in rows:
            f.write(f"- {'PASS' if ok else 'FAIL'} {rid} [{how}] {rule}\n    evidence: {ev}\n")
    for rid, how, ok, rule, ev in rows:
        if not ok: print(f"FAIL {rid} [{how}] {rule}\n     {ev}")
    print(f"{'VIABLE' if not failed else 'NON-VIABLE'}: {len(rows) - failed}/{len(rows)} rubrics passed. Scorecard: {name}")
    sys.exit(0 if not failed else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("video"); v.add_argument("video"); v.add_argument("--style"); v.add_argument("--kind", choices=["clean", "clip", "cutout", "blur", "background"])
    v.add_argument("--shape", required=True, choices=list(SIZES)); v.add_argument("--source")
    v.add_argument("--transcript"); v.add_argument("--output-transcript"); v.add_argument("--layouts"); v.add_argument("--answers")
    v.add_argument("--storyboard-layouts"); v.add_argument("--masks"); v.add_argument("--brand"); v.add_argument("--small-copy")
    v.add_argument("--expected-duration", type=float)
    l = sub.add_parser("list"); l.add_argument("name")
    t = sub.add_parser("text"); t.add_argument("file"); t.add_argument("--skill", required=True); t.add_argument("--answers")
    a = ap.parse_args()
    if a.cmd == "list": cmd_list(a)
    elif a.cmd == "video": cmd_video(a)
    else:
        sys.path.insert(0, HERE); import text_rubrics; text_rubrics.run(a.file, a.skill, a.answers)


if __name__ == "__main__":
    main()
