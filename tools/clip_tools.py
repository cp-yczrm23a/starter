#!/usr/bin/env python3
"""ContentPilot /clip helper.
  candidates <transcript.json> <out.json>       find up to 8 20-60s moments that start at a sentence start and
                                                 end on a stop (Claude then reads the transcript and picks)
  render <video> <start> <end> <916|43> <out.mp4> --transcript t.json [--hook "text"]
         [--accent #RRGGBB] [--no-captions]      face-centred, captioned clip
  still  <video> <start> <out.jpg>               one frame for the clip board
Nothing here is shown to the user as a score; ranking is internal."""
import json, re, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cplib
import numpy as np

FILLERS = {"um", "uh", "uhm", "erm", "er", "hmm", "mm"}
HOOK_WORDS = {"how", "why", "what", "stop", "never", "secret", "mistake", "nobody", "truth", "free",
              "easy", "fast", "simple", "biggest", "first", "only", "don't", "dont", "you", "your"}
DANGLING = {"so","and","but","because","also","then","which","this","that","these","those","it","they","he","she",
            "them","there","here","however","anyway","plus","or","well","like","as","else","another","the"}
PAYOFF = {"that's", "thats", "so", "means", "result", "why", "which", "remember", "exactly", "because"}

def units(words, gap=0.4):
    out, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] >= gap or re.search(r"[.!?]$", cur[-1]["w"])):
            out.append(cur); cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out

def candidates(tj, out):
    d = json.load(open(tj)); words = d["words"]; dur = d["duration"]
    us = units(words)
    cands = []
    for i in range(len(us)):
        for j in range(i, len(us)):
            s, e = us[i][0]["s"], us[j][-1]["e"]
            L = e - s
            if L < 20: continue
            if L > 60: break
            first = [re.sub(r"\W", "", w["w"].lower()) for w in us[i][:3]]
            if any(f in FILLERS for f in first): continue
            if first and first[0] in DANGLING: continue        # opens by pointing back at something said earlier
            if i > 0 and us[i - 1][-1]["e"] > us[i][0]["s"] - 0.3 and not re.search(r"[.!?]$", us[i - 1][-1]["w"]):
                pass
            nxt = us[j + 1][0]["s"] if j + 1 < len(us) else dur
            if nxt - e < 0.25 and j + 1 < len(us): continue   # must end on a real stop
            toks = [re.sub(r"\W", "", w["w"].lower()) for u in us[i:j + 1] for w in u]
            head = [re.sub(r"\W", "", w["w"].lower()) for w in us[i][:12]]
            tail = [re.sub(r"\W", "", w["w"].lower()) for w in us[j][-10:]]
            sc = 2 * sum(t in HOOK_WORDS for t in head) + any(c.isdigit() for t in head for c in t) * 2
            sc += 2 * sum(t in PAYOFF for t in tail)
            sc -= 3 * sum(t in FILLERS for t in toks)
            rate = len(toks) / L
            sc -= abs(rate - 2.6) * 3
            sc -= abs(L - 38) / 10
            cands.append(dict(start=round(s, 2), end=round(e, 2), dur=round(L, 1), _sc=sc,
                              text=" ".join(w["w"] for u in us[i:j + 1] for w in u)))
    cands.sort(key=lambda c: -c["_sc"])
    keep = []
    for c in cands:
        if all(c["end"] <= k["start"] or c["start"] >= k["end"] for k in keep):
            keep.append(c)
        if len(keep) == 8: break
    for c in keep: c.pop("_sc")
    json.dump(keep, open(out, "w"), indent=1)
    print(out)

def still(video, t, out):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                    "-vf", "scale=-2:720", out], check=True)
    print(out)

def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_caption(words, hi, style, font, ow, accent):
    """RGBA caption strip. style 0 = classic outlined text; 1 = clean pill (white on dark box);
    2 = bold highlight (outlined, spoken word in the accent colour); 3 = light pill (dark on white box).
    Styles 1-3 are one line, centred, never wider than 50% of the frame."""
    from PIL import Image, ImageDraw, ImageFont
    toks = [x["w"].upper() for x in words]
    dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    f = font
    if style:
        pad = 26
        while True:
            tw = dummy.textlength(" ".join(toks), font=f)
            if tw + (2 * pad if style in (1, 3) else 12) <= ow * 0.7 or f.size <= max(18, int(font.size * 0.85)): break
            f = ImageFont.truetype(f.path, f.size - 2)
    sw = 6 if style == 0 else 0
    text = " ".join(toks)
    bb = dummy.textbbox((0, 0), text, font=f, stroke_width=sw)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    H = th + (64 if style else 40)  # style>0: box padding 26 on all four sides (+6 margin)
    img = Image.new("RGBA", (ow, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    x0 = (ow - tw) / 2
    if style:
        box = (32, 32, 40, 235) if style in (1, 2) else (255, 255, 255, 240)
        dr.rounded_rectangle((x0 - 26, 6, x0 + tw + 26, H - 6), radius=(H - 12) // 2, fill=box)
    if style in (1, 3):
        dr.text((x0 - bb[0], (H - th) / 2 - bb[1]), text, font=f,
                fill=(255, 255, 255, 255) if style == 1 else (32, 24, 32, 255))
    else:
        x = x0 - bb[0]
        for i, t in enumerate(toks):
            col = (255, 255, 255, 255)
            if style == 2 and hi == i: col = hex2rgb(accent or "#EC2882") + (255,)
            dr.text((x, ((H - th) / 2 if style == 2 else 10) - bb[1]), t, font=f, fill=col, stroke_width=0 if style == 2 else sw, stroke_fill=(0, 0, 0, 255))
            x += dummy.textlength(t, font=f) + dummy.textlength(" ", font=f) * (1.7 if style == 0 else 1.0) + 2 * sw
    return np.array(img)

def snap(transcript, start, end):
    """Never cut mid-word: move start/end to the nearest quiet gap around the words."""
    ws = json.load(open(transcript))["words"]
    for k, w in enumerate(ws):
        if w["s"] < start < w["e"]:                       # start lands inside a word: move to its start
            start = w["s"]
        if w["s"] < end < w["e"]:
            end = w["e"]
    ws_in = [w for w in ws if w["e"] > start and w["s"] < end]
    if ws_in:
        prev = [w for w in ws if w["e"] <= ws_in[0]["s"]]
        gap_before = ws_in[0]["s"] - (prev[-1]["e"] if prev else 0)
        start = max(ws_in[0]["s"] - min(0.15, gap_before / 2), 0)
        nxt = [w for w in ws if w["s"] >= ws_in[-1]["e"]]
        gap_after = (nxt[0]["s"] if nxt else ws_in[-1]["e"] + 1) - ws_in[-1]["e"]
        end = ws_in[-1]["e"] + min(0.3, gap_after / 2)
    return start, end


def safe_caption_y(size, oh, chin_out, cap_size):
    """Caption top y that is below the chin and inside the safe zone. None = no honest room (never cover the face)."""
    if size == "916":
        y = int(max(chin_out * oh + 70, oh * 0.64)); lim = oh - 430 - cap_size * 2
    else:
        y = int(max(chin_out * oh + 40, oh * 0.62)); lim = oh * 0.88 - cap_size
    return y if y <= lim else None

def group_words(words, font, ow, maxw=3, frac=0.5):
    """Caption groups: 2 to 3 words at most, one line, never wider than 50% of the frame (fewer words, never a smaller font)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1))); groups, cur = [], []
    for w in words:
        trial = cur + [w]
        wide = d.textlength(" ".join(x["w"].upper() for x in trial), font=font) > ow * frac
        if cur and (len(trial) > maxw or wide):
            groups.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.!?,]$", w["w"]): groups.append(cur); cur = []
    if cur: groups.append(cur)
    return groups

def pick_crop(info, size, face, captions=True, cap_size=40):
    """Crop window with a caption spot below the chin. If the face is too low for captions (common in tall phone
    videos), push in gently (up to 1.4x, never below ~700 px wide) so the face moves up. Returns (cx,cy,cw,ch,y_cap,zoom)."""
    ow, oh = cplib.SIZES[size]
    for zoom in (1.0, 1.12, 1.25, 1.4):
        cx, cy, cw, ch = cplib.crop_window(info, size, face, zoom)
        if zoom > 1.0 and cw < 700: break
        chin_out = (face[2] * info["h"] - cy) / ch if face else 0.55
        y_cap = safe_caption_y(size, oh, chin_out, cap_size) if captions else 0
        if y_cap is not None: return cx, cy, cw, ch, y_cap, zoom
    return cx, cy, cw, ch, None, zoom

def render(video, start, end, size, out, transcript, hook=None, accent=None, captions=True, cap_style=0):
    from PIL import Image, ImageDraw, ImageFont
    if transcript: start, end = snap(transcript, start, end)
    info = cplib.probe(video); dur = end - start
    face = cplib.face_box(video, start, dur)
    ow, oh = cplib.SIZES[size]; fps = min(30, round(info["fps"]) or 30)
    words = cplib.load_words(transcript, start, end) if captions else []
    font_path = cplib.find_font()
    cap_size = int(oh * 0.036) if size == "916" else int(oh * 0.05)
    font = ImageFont.truetype(font_path, cap_size) if font_path else ImageFont.load_default()
    hook_font = ImageFont.truetype(font_path, int(cap_size * 1.25)) if font_path else font
    # caption y: under the chin, inside the safe zone (pushes in gently if the face is too low)
    cx, cy, cw, ch, y_cap, zoom = pick_crop(info, size, face, captions, cap_size)
    if y_cap is None:
        print("NO_SAFE_CAPTION: the face is too low or too big for captions below the chin"); sys.exit(3)
    groups = group_words(words, font, ow)
    cache = {}
    def caption_img(idx, hi=None):
        key = (idx, hi if cap_style == 2 else None)
        if key not in cache:
            cache[key] = make_caption(groups[idx], hi, cap_style, font, ow, accent)
        return cache[key]
    hook_arr = None
    if hook:
        dummy = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        lines, line = [], ""
        for wd in hook.split():
            t = (line + " " + wd).strip()
            if dummy.textbbox((0, 0), t, font=hook_font, stroke_width=5)[2] > ow * 0.78 and line:
                lines.append(line); line = wd
            else: line = t
        lines.append(line)
        lh = int(cap_size * 1.5)
        img = Image.new("RGBA", (ow, lh * len(lines) + 30), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
        for k, ln in enumerate(lines):
            bb = dr.textbbox((0, 0), ln, font=hook_font, stroke_width=5)
            dr.text(((ow - (bb[2] - bb[0])) / 2 - bb[0], 10 + k * lh), ln, font=hook_font,
                    fill=hex2rgb(accent or "#EC2882") + (255,), stroke_width=5, stroke_fill=(0, 0, 0, 255))
        hook_arr = np.array(img)
    hook_y = 270 if size == "916" else int(oh * 0.06)
    if hook_arr is not None and face:    # never put the hook on the head: skip it when there is no air above the hair
        head_top = ((face[1] - (face[2] - face[1]) * 1.9) * info["h"] - cy) / ch * oh
        if hook_y + hook_arr.shape[0] + 12 > head_top:
            hook_arr = None; print("HOOK_SKIPPED: no room above the head in this shape, so no hook text (never on the face)", file=sys.stderr)
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", video,
                            "-vf", f"crop={cw}:{ch}:{cx}:{cy},scale={ow}:{oh}:flags=lanczos,fps={fps}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{ow}x{oh}", "-r", str(fps), "-i", "-",
                            "-ss", str(start), "-t", str(dur), "-i", video,
                            "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                            "-pix_fmt", "yuv420p", "-af", f"afade=t=in:d=0.03,afade=t=out:st={dur-0.05:.2f}:d=0.05",
                            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out],
                           stdin=subprocess.PIPE)
    fsz = ow * oh * 3; n = 0
    while True:
        buf = dec.stdout.read(fsz)
        if len(buf) < fsz: break
        t = n / fps; n += 1
        frame = np.frombuffer(buf, np.uint8).reshape(oh, ow, 3).copy()
        def blend(arr, y):
            y = max(0, min(y, oh - arr.shape[0])); a = arr[:, :, 3:4] / 255.0
            frame[y:y + arr.shape[0]] = (frame[y:y + arr.shape[0]] * (1 - a) + arr[:, :, :3] * a).astype(np.uint8)
        if hook_arr is not None and t < 2.5: blend(hook_arr, hook_y)
        if groups:
            for gi, g in enumerate(groups):
                nxt = groups[gi + 1][0]["s"] if gi + 1 < len(groups) else g[-1]["e"] + 0.3
                if g[0]["s"] - 0.05 <= t < min(nxt, g[-1]["e"] + 0.4):
                    hi = max([k for k, x in enumerate(g) if x["s"] - 0.02 <= t] or [0])
                    blend(caption_img(gi, hi), y_cap); break
        enc.stdin.write(frame.tobytes())
    enc.stdin.close(); enc.wait(); dec.wait()
    print(out)

def preview(video, start, end, size, prefix, transcript, accent):
    """Three caption styles on a real frame of THIS clip: prefix_1.jpg, _2, _3 and prefix_sheet.jpg (left to right = 1, 2, 3)."""
    from PIL import Image, ImageFont
    start, end = snap(transcript, start, end)
    info = cplib.probe(video); face = cplib.face_box(video, start, end - start)
    ow, oh = cplib.SIZES[size]; cap = int(oh * 0.036) if size == "916" else int(oh * 0.05)
    cx, cy, cw, ch, y_cap, zoom = pick_crop(info, size, face, True, cap)
    words = cplib.load_words(transcript, start, end)
    mid = words[min(len(words) - 1, max(2, len(words) // 3))]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(mid["s"] + 0.1), "-i", video, "-frames:v", "1",
                          "-vf", f"crop={cw}:{ch}:{cx}:{cy},scale={ow}:{oh}:flags=lanczos",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    base = np.frombuffer(raw, np.uint8).reshape(oh, ow, 3)
    font_path = cplib.find_font(); cap = int(oh * 0.036) if size == "916" else int(oh * 0.05)
    font = ImageFont.truetype(font_path, cap) if font_path else ImageFont.load_default()
    if y_cap is None:
        print("NO_SAFE_CAPTION: the face is too low or too big for captions below the chin"); sys.exit(3)
    grp = group_words([w for w in words if w["s"] >= mid["s"] - 0.01] or words, font, ow)[0]
    paths = []
    for st in (1, 2, 3):
        fr = base.copy(); arr = make_caption(grp, 0, st, font, ow, accent)
        y = max(0, min(y_cap, oh - arr.shape[0])); al = arr[:, :, 3:4] / 255.0
        fr[y:y + arr.shape[0]] = (fr[y:y + arr.shape[0]] * (1 - al) + arr[:, :, :3] * al).astype(np.uint8)
        pth = f"{prefix}_{st}.jpg"; Image.fromarray(fr).save(pth, quality=90); paths.append(pth)
    ims = [Image.open(q) for q in paths]; W = sum(i.width for i in ims) + 20 * 2
    sheet = Image.new("RGB", (W, ims[0].height), (255, 255, 255)); x = 0
    for i in ims: sheet.paste(i, (x, 0)); x += i.width + 20
    sheet.thumbnail((1800, 1800)); sheet.save(f"{prefix}_sheet.jpg", quality=88); print(f"{prefix}_sheet.jpg")

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "candidates": candidates(a[2], a[3])
    elif a[1] == "still": still(a[2], float(a[3]), a[4])
    elif a[1] == "render":
        g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
        render(a[2], float(a[3]), float(a[4]), a[5], a[6], g("--transcript"), g("--hook"),
               g("--accent", None), "--no-captions" not in a, int(g("--cap-style", 0)))
    elif a[1] == "preview":
        preview(a[2], float(a[3]), float(a[4]), a[5], a[6], a[a.index("--transcript") + 1],
                a[a.index("--accent") + 1] if "--accent" in a else None)
