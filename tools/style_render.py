#!/usr/bin/env python3
"""ContentPilot fixed style renderer. Same style = same code = same look, every run.

python3 tools/style_render.py <video> --style "Pink Spotlight" --shape 9:16 --transcript work/t.json \
        --out output/x/pink-916.mp4 [--work work/r916] [--accent "#FF2E93"] [--seconds 6] [--names "Grok,Claude"]

Writes: the mp4 (loudness-normalised), <work>/layouts/layout_<ms>.json every 0.5 s, <work>/masks/mask_<ms>.png,
        <work>/frames/frame_<ms>.png (for visual_qa). Styles: see STYLES. Premium rules baked in:
face never covered, captions 2-3 words under the chin on a pill that hugs the words, text contrast >= 4.5:1,
cards padded equally, 4% safe margin, nothing empty."""
import os, sys, json, re, argparse, subprocess, math, time, shutil
import numpy as np, cv2
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_kit as K
import holes as HOLES
import cutcache as CC
from visual_qa import detect_face
SHAPES = {"9:16": (1080, 1920), "4:3": (1440, 1080), "16:9": (1920, 1080)}
STOP = set("a an the and or but so to of in on at for with from is are was were be been it its this that these those i you he she we they me my your our their as if then than just very really can could would should will do does did have has had not no yes there here what when where which who how about into out up down over more most some any all one get got go going like also too".split())
BUILT = ["Pink Spotlight", "Big Word", "Word Pop"]
FILLER = {"um", "uh", "er", "erm", "ah"}


def hx(h): return K.hex2rgb(h)
def clean(w): return re.sub(r"[^\w'’-]", "", w)
def is_key(w): c = clean(w).lower(); return len(c) >= 5 and c not in STOP and c not in FILLER


# ---------- timeline from transcript ----------
def chunks_from(words, tmax=4.5):
    """Idea chunks: break on a pause over 0.5 s, 9 words or tmax seconds."""
    out, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > 0.5 or len(cur) >= 9 or w["e"] - cur[0]["s"] > tmax): out.append(cur); cur = []
        cur.append(w)
    if cur: out.append(cur)
    res = []
    for c in out:
        content = [clean(w["w"]) for w in c if is_key(w["w"])]
        key = max(content, key=len) if content else clean(c[-1]["w"])
        phrase = " ".join(content[:3]) if content else " ".join(clean(w["w"]) for w in c[:3])
        res.append({"s": c[0]["s"], "e": c[-1]["e"], "key": key, "phrase": phrase, "words": c})
    return res


def cap_groups(words, maxw, fits):
    """Groups of up to maxw words that fit the width and break at pauses."""
    groups, cur = [], []
    for w in words:
        t = clean(w["w"])
        if not t: continue
        trial = cur + [w]
        if cur and (len(trial) > maxw or w["s"] - cur[-1]["e"] > 0.45 or not fits([clean(x["w"]) for x in trial])): groups.append(cur); cur = [w]
        else: cur = trial
    if cur: groups.append(cur)
    return groups


# ---------- geometry ----------
class Geo:
    def __init__(self, shape, src_wh, face, xfrac, face_target, hair_top=None):
        self.CW, self.CH = SHAPES[shape]; self.shape = shape
        W, H = src_wh; fx, fy, fw, fh = face
        self.s = face_target * self.CH / fh                       # source -> canvas scale
        if shape == "9:16" and H > W: self.s = min(self.s, 0.96)
        if shape != "9:16": self.s = 0.85 * self.CH / (H - (hair_top if hair_top is not None else fy - 0.4 * fh))        # her head top sits near 12% so the head is never cropped, and she stays over 85% of the frame height        # wide shapes: she fills the frame (head in the top 15%, height 85% or more)
        self.px = int(xfrac * self.CW - (fx + fw / 2) * self.s)    # offset of source (0,0) in canvas
        self.py = int(self.CH - H * self.s)                        # bottom anchored
        chin = self.py + (fy + fh) * self.s; fhc = fh * self.s
        need = 0.30 * fhc + 0.02 * self.CH + (0.085 if shape == "9:16" else 0.12) * self.CH + 0.045 * min(self.CW, self.CH)
        room = self.CH - chin
        # her body is never faded or lifted off the bottom: the frame edge crops her naturally; captions sit over the chest when there is no room under the chin
        self.body_bottom = self.py + H * self.s                    # where the cut-off shoulders end (fade them if above the frame bottom)
        self.face = [self.px + fx * self.s, self.py + fy * self.s, fw * self.s, fh * self.s]
        self.head_top = self.face[1] - 0.55 * self.face[3]
        self.chin = self.face[1] + self.face[3]
        self.fcx = self.face[0] + self.face[2] / 2
        self.m = int(0.045 * min(self.CW, self.CH))               # safe margin


def place(src_rgb, alpha, g):
    """Scale source frame + alpha into canvas coordinates. Returns full-canvas rgb, alpha (uint8)."""
    H, W = src_rgb.shape[:2]
    M = np.float32([[g.s, 0, g.px], [0, g.s, g.py]])
    rgb = cv2.warpAffine(src_rgb, M, (g.CW, g.CH), flags=cv2.INTER_AREA if g.s < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a = cv2.warpAffine(alpha, M, (g.CW, g.CH), flags=cv2.INTER_LINEAR, borderValue=0)
    return rgb, a


# ---------- sprites ----------
def pill(words, g, key_idx, fg, key_fg, bg=(17, 17, 17, 255), main=("Inter", "ExtraBold"), keyf=("InstrumentSerif-Italic", None), upper=False, size=None):
    size = size or int(g.CH * (0.040 if g.shape == "9:16" else 0.054))
    fm = K.font(main[0], size, main[1]); fk = K.font(keyf[0], int(size * 1.22), keyf[1])
    ws = [w.upper() if upper else w for w in words]
    sp, box = K.caption_sprite(ws, fm, fk, fg, key_fg, bg, key_idx=key_idx, padx=int(size * .62), pady=int(size * .36))
    return sp, box


def fit_pill_width(g, maxw_frac=0.88):
    return int(g.CW * maxw_frac)


# ---------- per-style ----------
def make_bg(style, g, accent):
    CW, CH = g.CW, g.CH
    if style == "Pink Spotlight":
        img = K.gradient_bg(CW, CH, "#F7E9DC", "#EBD3C2").astype(np.float32)
        K.add_radial(img, g.fcx, g.face[1] - g.face[3] * .1, max(CW, CH) * 0.55, "#FF9FCB", .95, 1.5, squash=1.15)
        K.add_radial(img, g.fcx, g.face[1] + g.face[3], max(CW, CH) * 0.33, "#FFD0E4", .55, 1.4)
    elif style == "Big Word":
        img = K.gradient_bg(CW, CH, "#0B0B0D", "#17121A").astype(np.float32)
        K.add_radial(img, g.fcx, g.face[1] + g.face[3] * .3, max(CW, CH) * 0.5, "#4A1233", .8, 1.6)
        K.add_radial(img, CW * .5, -CH * .02, max(CW, CH) * .55, "#7A1C52", .55, 1.3, squash=.45)      # soft pink haze from the top edge
        K.add_radial(img, CW * .5, CH * 1.02, max(CW, CH) * .6, "#7A1C52", .5, 1.3, squash=.4)        # pink floor light
    else:  # Word Pop
        img = K.gradient_bg(CW, CH, "#F8F6F2", "#E7E3DD").astype(np.float32)
    img = K.vignette(img, 0.10 if style != "Big Word" else 0.28)
    img = K.grain(img, 1.2)
    return K.finish(img)


def rim(alpha_c, color, strength, radius):
    a = alpha_c.astype(np.float32) / 255.0
    glow = cv2.GaussianBlur(a, (0, 0), radius) * (1 - a)
    return np.clip(glow * strength * 2.4, 0, 1)


class Renderer:
    def __init__(self, a):
        self.a = a; self.style = a.style; self.shape = a.shape
        T = json.load(open(a.transcript)); self.words = [w for w in T["words"] if clean(w["w"]) and clean(w["w"]).lower() not in FILLER]
        self.dur = T["duration"] if not a.seconds else min(a.seconds, T["duration"])
        merged = []
        for w in self.words:
            if merged and w["w"].lstrip().startswith("-"):
                merged[-1] = {"w": merged[-1]["w"] + w["w"].strip(), "s": merged[-1]["s"], "e": w["e"]}
            else: merged.append(dict(w))
        self.words = [w for w in merged if w["s"] < self.dur]
        self.names = {n.strip().lower() for n in (a.names or "").split(",") if n.strip()}
        try:   # iPhone HDR video looks washed out unless converted; stop with a plain message instead of shipping bad colour
            _tr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer", "-of", "csv=p=0", a.video], capture_output=True, text=True).stdout.strip()
            if _tr in ("arib-std-b67", "smpte2084"): raise SystemExit("HDR_VIDEO: this video is HDR, so its colours would come out washed out")
        except FileNotFoundError: pass
        a.video = self.normalise_source(a)   # 4K / 60 fps phone video is shrunk once to 1080p / 30 fps: same look in the final video, many times faster
        cap = cv2.VideoCapture(a.video); self.sw = int(cap.get(3)); self.sh = int(cap.get(4)); self.fps = cap.get(5) or 30.0; cap.release()
        self.work = a.work; [os.makedirs(os.path.join(self.work, d), exist_ok=True) for d in ("layouts", "masks", "frames")]
        self.accent = a.accent or "#FF2E93"
        self.face = self.find_face()
        xf = {"Pink Spotlight": (0.5, 0.68), "Big Word": (0.5, 0.68), "Word Pop": (0.5, 0.68)}.get(self.style, getattr(self, "XF", (0.5, 0.68)))
        tall = self.shape == "9:16"
        self.g = Geo(self.shape, (self.sw, self.sh), self.face, xf[0] if tall else xf[1], (self.FT[0] if getattr(self, "FT", None) else (0.31 if self.style == "Big Word" else 0.27)) if tall else (0.30 if self.shape == "16:9" else 0.27), hair_top=None if (tall or getattr(self, "NO_CUTOUT", False)) else self.find_hair_top())
        self.ideas = chunks_from(self.words)
        _nf = lambda x: re.sub(r"[^a-z ]", "", x.lower()).strip()
        _SK = {"so", "and", "but", "okay", "ok", "like", "yeah", "well", "just", "then", "now", "right"}
        _good = [c for c in self.ideas if _nf(c["key"]) not in _SK and _nf(c["phrase"]) not in _SK]
        if _good: self.ideas = _good
        self.need_cutout = True; self.cur_src = None
        self.cc = CC.CutCache(os.path.join(HERE, '..', 'work', 'cutcache'), a.video, self.sw, self.sh, self.fps)
        self.bg = self.build_bg()
        self.cache = {}
        self.cap_top = None; self.live = None; self.live_src = None
        mp = os.path.join(HERE, "models", "face_detection_yunet_2023mar.onnx")
        self.det = cv2.FaceDetectorYN.create(mp, "", (320, 320), 0.6) if os.path.exists(mp) else None

    def track_face(self, frame):
        """Live face every frame (YuNet), in canvas pixels; keeps captions below the real chin even when she moves."""
        g = self.g
        if self.det is not None:
            k = min(1.0, 960.0 / max(self.sw, self.sh)); sm = cv2.resize(frame, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else frame
            self.det.setInputSize((sm.shape[1], sm.shape[0])); _, fs = self.det.detect(sm)
            if fs is not None and len(fs):
                f = max(fs, key=lambda r: r[2] * r[3]); x, y, w, h = [float(v) / k for v in f[:4]]
                self.live = [g.px + x * g.s, g.py + y * g.s, w * g.s, h * g.s]; self.live_src = [x, y, w, h]
        lf = self.live or g.face
        req = lf[1] + lf[3] + lf[3] * 0.36
        self.cap_top = req if self.cap_top is None else max(req, self.cap_top * 0.9 + req * 0.1)
        self.cap_cx = lf[0] + lf[2] / 2

    def build_bg(self):
        return make_bg(self.style, self.g, self.accent)

    def find_hair_top(self):
        """Real top of her hair (source pixels), measured from the cutout on the first second, so the 85% height rule is exact."""
        sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts"))
        from matte import MatteStream, MODEL_DEFAULT
        st = MatteStream(MODEL_DEFAULT, level=1); cap = cv2.VideoCapture(self.a.video); tops = []
        k = min(1.0, 960.0 / max(self.sw, self.sh))
        for i in range(24):
            ok, f = cap.read()
            if not ok: break
            sm = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else f
            al, _, _ = st.next(sm)
            if i >= 10:
                fx0, fy0, fw0, fh0 = [v * k for v in self.face]
                span = (al[:, max(int(fx0 - .3 * fw0), 0):int(fx0 + 1.3 * fw0)] > 127)
                rows = np.where(span.sum(1) > 0.12 * span.shape[1])[0]
                if rows.size: tops.append(max(rows.min(), fy0 - .6 * fh0) / k)
        cap.release(); st.close()
        return float(np.median(tops)) if tops else None

    def normalise_source(self, a):
        """Phone clips are often 4K at 60 fps. Every output is at most 1920 px wide at 30 fps, so process a 1080p / 30 fps copy."""
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", a.video], capture_output=True, text=True).stdout.strip().split(",")
            w, h = int(r[0]), int(r[1]); num, den = r[2].split("/"); fps = float(num) / float(den or 1)
        except Exception: return a.video
        if max(w, h) <= 1920 and fps <= 30.5: return a.video
        work = a.work or "work/render"; os.makedirs(work, exist_ok=True)
        out = os.path.join(work, "src_norm.mp4")
        if not (os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(a.video)):
            k = 1920.0 / max(w, h) if max(w, h) > 1920 else 1.0
            vf = (f"scale=trunc(iw*{k:.6f}/2)*2:trunc(ih*{k:.6f}/2)*2:flags=lanczos," if k < 1 else "") + "fps=30"
            tmp = out + ".part.mp4"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", tmp], check=True)
            os.replace(tmp, out)
        return out

    def find_face(self):
        cap = cv2.VideoCapture(self.a.video); fs = []
        for t in (0.5, 1.2, 2.0, 3.0, 4.0):
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, f = cap.read()
            if ok:
                r = detect_face(f)
                if r: fs.append(r)
        cap.release()
        if not fs: raise SystemExit("NO_FACE: no face found in the first seconds")
        self.check_source()
        return [float(np.median([f[i] for f in fs])) for i in range(4)]

    def check_source(self):
        """Stop BEFORE a long render if this is not one person talking to the camera (screen recordings, graphics, tiny inset, face often missing)."""
        cap = cv2.VideoCapture(self.a.video); n = int(cap.get(7) or 0); fps = cap.get(5) or 30.0; dur = n / fps if n else getattr(self, "dur", 0)
        dur = min(dur, getattr(self, "dur", dur) or dur); hs, xs, seen, tot = [], [], 0, 0
        for k in range(12):
            t = 0.3 + (max(dur - 0.6, 0.1)) * k / 11.0
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, f = cap.read()
            if not ok: continue
            tot += 1; r = detect_face(f)
            if r: seen += 1; hs.append(r[3] / f.shape[0]); xs.append((r[0] + r[2] / 2) / f.shape[1])
        cap.release()
        if tot >= 6:
            if seen / tot < 0.8: raise SystemExit(f"BAD_SOURCE: your face is only visible in {seen} of {tot} moments, so the cutout would break")
            if float(np.median(hs)) < 0.07: raise SystemExit("BAD_SOURCE: you are too small in the picture")
            if max(hs) / max(min(hs), 1e-3) > 1.8 or (max(xs) - min(xs)) > 0.25: raise SystemExit("BAD_SOURCE: the picture jumps between very different zoom levels or shows graphics")

    # ----- captions (shared) -----
    def caption_plan(self):
        g = self.g; maxw = 3
        fs = int(g.CH * (0.040 if g.shape == "9:16" else 0.054))
        fm = K.font("Inter", fs, "ExtraBold")
        limit = int(g.CW * (0.80 if g.shape == "9:16" else 0.44)) - int(fs * 1.24)
        up = self.style == "Big Word"
        def fits(ws):
            ws = [w.upper() if up else w for w in ws]
            return sum(fm.getbbox(w)[2] for w in ws) * 1.12 + fs * .28 * len(ws) <= limit
        return cap_groups(self.words, maxw, fits)

    def active_group(self, groups, t):
        for i, gr in enumerate(groups):
            end = groups[i + 1][0]["s"] if i + 1 < len(groups) and groups[i + 1][0]["s"] - gr[-1]["e"] < .3 else gr[-1]["e"] + .25
            if gr[0]["s"] - .05 <= t < end: return gr
        return None

    def caption_sprite(self, gr, key_fg, t):
        words = [clean(w["w"]) for w in gr]
        keys = [i for i, w in enumerate(words) if is_key(w) or w.lower() in self.names]
        keys = keys[:1]
        k = ("cap", tuple(words), tuple(keys), key_fg, self.style)
        if k not in self.cache:
            upper = self.style == "Big Word"
            if self.style == "Word Pop": sp, box = pill(words, self.g, keys, "#FFFFFF", key_fg, main=("Inter", "ExtraBold"), keyf=("Inter", "Black") if False else ("Inter", "ExtraBold"))
            elif self.style == "Big Word": sp, box = pill(words, self.g, keys, "#FFFFFF", key_fg, bg=(0, 0, 0, 245), upper=True, keyf=("Inter", "ExtraBold"))
            else: sp, box = pill(words, self.g, keys, "#FFFFFF", key_fg)
            self.cache[k] = (sp, box)
        return self.cache[k]

    # ----- frame -----
    def compose(self, rgb_c, alpha_c, t):
        g = self.g; CW, CH = g.CW, g.CH
        base = self.bg.astype(np.float32).copy(); els = []
        behind = self.behind(base, t, els)                   # style-specific things behind the person
        base = behind
        if self.style == "Big Word":
            els.append({"id": "haze", "role": "decor", "kind": "light", "box": [0, 0, self.g.CW, int(.17 * self.g.CH)], "z": "behind"})
            els.append({"id": "floor", "role": "decor", "kind": "light", "box": [0, int(.83 * self.g.CH), self.g.CW, int(.17 * self.g.CH)], "z": "behind"})
        # person with rim light
        if self.style in ("Pink Spotlight", "Big Word"):
            rl = rim(alpha_c, self.accent, .55 if self.style == "Pink Spotlight" else .7, 10)
            base = base * (1 - rl[..., None]) + np.array(hx("#FF5FA8" if self.style == "Pink Spotlight" else self.accent), np.float32) * rl[..., None]
        # soft contact shadow on the light styles
        if self.style != "Big Word":
            sh = cv2.GaussianBlur(alpha_c.astype(np.float32) / 255, (0, 0), 18) * .18
            sh = np.roll(sh, 14, axis=0); base = base * (1 - sh[..., None])
        a = (alpha_c.astype(np.float32) / 255)[..., None]
        base = base * (1 - a) + rgb_c.astype(np.float32) * a
        canvas = Image.fromarray(K.finish(base)).convert("RGBA")
        self.front(canvas, t, els)
        return canvas.convert("RGB"), els

    # ----- Pink Spotlight -----
    def idea_at(self, t):
        cur = None
        for i, c in enumerate(self.ideas):
            if c["s"] - .1 <= t: cur = (i, c)
        if cur is None and self.ideas: cur = (0, self.ideas[0])      # before the first word the first idea is already on screen (never an empty frame)
        return cur

    def behind(self, base, t, els):
        if self.style == "Word Pop":
            idea = self.idea_at(t)
            if idea:
                i, c = idea; kw = [w for w in c["words"] if clean(w["w"]).lower() == c["key"].lower()]
                ks = kw[0]["s"] if kw else c["s"]
                age = t - ks
                col = "#18B4F4" if i % 2 == 0 else "#FF3B3B"
                big = (i % 2 == 0 or True) and len(c["key"]) >= 5
                if 0 <= age < 1.5 and big:
                    k = min(1, age / .18); out = min(1, (1.5 - age) / .2)
                    prog = K.smoothstep(k) * out if age < 1.3 else out * 1.0
                    # colour card slides in from the left edge, fills behind her, never over her
                    CW, CH = self.g.CW, self.g.CH
                    wx = int(CW * prog)
                    base[:, :wx] = np.array(hx(col), np.float32)
                    if wx > 0: els.append({"id": "fill", "role": "decor", "kind": "panel", "box": [0, 0, wx, self.g.CH], "z": "behind"})
                    if prog >= 0.999: self.pop_word(base, c["key"].upper(), col, prog, els)
                else:
                    self.panel(base, i, c, els)
                    gl = max(0, 1 - age / 1.2) if age >= 0 else 0
                    K.add_radial(base, self.g.fcx, self.g.face[1] + self.g.face[3] * .6, max(self.g.CW, self.g.CH) * .38, col, .5 * gl, 1.5)
            else:
                self.panel(base, 0, {"phrase": "intro"}, els)
        elif self.style == "Big Word":
            idea = self.idea_at(t)
            if idea:
                i, c = idea; age = t - c["s"]
                self.giant_word(base, c, age, els)
        return base

    def panel(self, base, i, c, els):
        g = self.g; CW, CH = g.CW, g.CH; tall = g.shape == "9:16"
        tint = "#D3ECFA" if i % 2 == 0 else "#FBDADA"
        pw = int(CW * (.9 if tall else .62)); top = int(CH * (.24 if tall else .06)); ph = CH - top + 80
        key = ("panel", pw, ph, tint)
        if key not in self.cache:
            sp, (ox, oy) = K.rounded_card(pw, ph, int(pw * .12), hx(tint) + (255,), shadow=(36, (0, 10), .10), pad=70, highlight=False)
            self.cache[key] = sp
        sp = self.cache[key]; x = int(g.fcx - sp.width / 2); y = top - 70
        x = max(min(x, CW - sp.width), -70) if tall else x
        arr = np.array(sp).astype(np.float32); al = arr[..., 3:4] / 255
        y0, y1 = max(y, 0), min(y + sp.height, CH); x0, x1 = max(x, 0), min(x + sp.width, CW)
        sub = arr[y0 - y:y1 - y, x0 - x:x1 - x]; sa = al[y0 - y:y1 - y, x0 - x:x1 - x]
        base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - sa) + sub[..., :3] * sa
        els.append({"id": "panel", "role": "decor", "kind": "panel", "box": [x + 70, y + 70, pw, ph], "z": "behind"})
        lab = c["phrase"].upper() if c.get("phrase") != "intro" else "WATCH THIS"
        fl = K.font("Inter", int(CH * (0.017 if tall else 0.026)), "Bold"); d = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        lw = int(d.textlength(lab, font=fl)); lh = fl.getbbox(lab)[3] - fl.getbbox(lab)[1]
        padx, pady = int(lh * 1.2), int(lh * .9); bw, bh = lw + 2 * padx, lh + 2 * pady
        lx = int(CW / 2 - bw / 2) if tall else int(CW * .26 - bw / 2); ly = int(CH * (.115 if tall else .12))
        card, (ox, oy) = K.rounded_card(bw, bh, bh // 2, (255, 255, 255, 235), shadow=(10, (0, 4), .12), pad=30, highlight=False)
        dd = ImageDraw.Draw(card); dd.text((ox + padx - fl.getbbox(lab)[0], oy + pady - fl.getbbox(lab)[1]), lab, font=fl, fill=(17, 17, 17, 255))
        arr = np.array(card).astype(np.float32); al = arr[..., 3:4] / 255; cy0, cx0 = ly - oy, lx - ox
        if cy0 >= 0 and cx0 >= 0 and cy0 + card.height <= CH and cx0 + card.width <= CW:
            base[cy0:cy0 + card.height, cx0:cx0 + card.width] = base[cy0:cy0 + card.height, cx0:cx0 + card.width] * (1 - al) + arr[..., :3] * al
        els.append({"id": "lab", "role": "label", "box": [lx, ly, bw, bh], "text": lab, "fg": "#111111", "bg": "#FFFFFF", "z": "behind"})

    def pop_word(self, base, word, col, prog, els):
        g = self.g; CW, CH = g.CW, g.CH
        tall = g.shape == "9:16"
        region_w = CW if tall else int(g.fcx - g.face[2] * .2)         # the colour card fills the left of her in wide shapes
        size = int(CH * .24)
        f = K.font("BricolageGrotesque", size, "ExtraBold")
        while f.getbbox(word)[2] > region_w * .86 and size > 30: size -= 6; f = K.font("BricolageGrotesque", size, "ExtraBold")
        w, h, ox, oy = K.ink_box(word, f)
        cx = region_w / 2
        cy = (g.head_top - self.g.m - h / 2 - 30) if tall else CH * .5
        cy = max(cy, g.m + h / 2 + (CH * .12 if tall else 0))
        img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        fg = "#0F0F10"
        d.text((cx - w / 2 - ox, cy - h / 2 - oy), word, font=f, fill=fg)
        arr = np.array(img).astype(np.float32); al = arr[..., 3:4] / 255 * (1 if prog > .7 else prog)
        base[:] = base * (1 - al) + arr[..., :3] * al
        els.append({"id": "pop", "role": "popup", "box": [int(cx - w / 2), int(cy - h / 2), int(w), int(h)], "text": word, "fg": fg, "z": "behind", "bg": col})

    def giant_word(self, base, c, age, els):
        g = self.g; CW, CH = g.CW, g.CH; word = c["key"].upper()
        size = int(CH * .2); f = K.font("BricolageGrotesque", size, "ExtraBold")
        while f.getbbox(word)[2] * 1.15 > CW * .9 and size > 40: size -= 8; f = K.font("BricolageGrotesque", size, "ExtraBold")
        punch = 1.15 - .15 * K.smoothstep(age / .22) if age < .22 else 1.0
        wide = g.shape != "9:16"
        if wide:
            rr = g.face[0] - g.face[2] * .25; rw = rr - g.m
            while f.getbbox(word)[2] * 1.15 > rw * .96 and size > 40: size -= 8; f = K.font("BricolageGrotesque", size, "ExtraBold")
        w, h, ox, oy = K.ink_box(word, f)
        cx = (g.m + rr) / 2 if wide else CW / 2
        cy = g.head_top - h * .45
        if g.shape == "9:16": cy = min(cy, g.head_top * 0.62)
        cy = max(cy, g.m + h * .6 + CH * .06)
        if wide: cy = CH * .5
        img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.text((cx - w / 2 - ox, cy - h / 2 - oy), word, font=f, fill=hx(self.accent) + (255,))
        others = [clean(x["w"]) for x in c["words"] if clean(x["w"]).lower() != c["key"].lower()][:2]; lab = (" ".join(others) or "THE IDEA").upper(); fl = K.font("Inter", int(CH * .034), "Bold")
        lw = d.textlength(lab, font=fl)
        d.text((cx - lw / 2, cy - h / 2 - CH * .05), lab, font=fl, fill=(255, 255, 255, 255))
        if punch != 1.0:
            m = Image.fromarray(np.array(img)); nw, nh = int(CW * punch), int(CH * punch)
            m = m.resize((nw, nh), Image.LANCZOS); img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); img.alpha_composite(m, (int((CW - nw) / 2 + (cx - CW / 2) * (1 - punch)), int((CH - nh) / 2 + (cy - CH / 2) * (1 - punch))))
        arr = np.array(img).astype(np.float32); al = arr[..., 3:4] / 255
        base[:] = base * (1 - al) + arr[..., :3] * al
        els.append({"id": "bigword", "role": "popup", "box": [int(cx - w * punch / 2), int(cy - h * punch / 2), int(w * punch), int(h * punch)], "text": word, "fg": self.accent, "bg": "#0B0B0D", "z": "behind"})
        lbb = fl.getbbox(lab); els.append({"id": "bwlabel", "role": "label", "box": [int(cx - lw / 2) - 4, int(cy - h / 2 - CH * .05) + lbb[1] - 4, int(lw) + 8, lbb[3] - lbb[1] + 8], "text": lab, "fg": "#FFFFFF", "bg": "#0B0B0D", "z": "behind"})

    def front(self, canvas, t, els):
        g = self.g; CW, CH = g.CW, g.CH
        if self.style == "Pink Spotlight": self.card(canvas, t, els)
        groups = self.caption_plan() if "groups" not in self.cache else self.cache["groups"]; self.cache["groups"] = groups
        gr = self.active_group(groups, t)
        if gr:
            idea = self.idea_at(t); i = idea[0] if idea else 0
            key_fg = {"Pink Spotlight": "#FF7FB8", "Big Word": "#FF5FA8", "Word Pop": "#18B4F4" if i % 2 == 0 else "#FF6B6B"}[self.style]
            sp, (ox, oy, pw, ph) = self.caption_sprite(gr, key_fg, t)
            age = t - gr[0]["s"]; sc = 1.0 if age > .12 or age < 0 else .92 + .08 * K.smoothstep(age / .12)
            if sc != 1.0: sp = sp.resize((int(sp.width * sc), int(sp.height * sc)), Image.LANCZOS); ox, oy, pw, ph = int(ox * sc), int(oy * sc), int(pw * sc), int(ph * sc)
            cx = min(max(getattr(self, 'cap_cx', g.fcx), g.m + pw / 2), CW - g.m - pw / 2)
            top = self.cap_top or (g.chin + g.face[3] * .38)
            top = min(top, CH - g.m - ph)
            canvas.alpha_composite(sp, (int(cx - sp.width / 2), int(top - oy))) if True else None
            txt = " ".join(clean(w["w"]) for w in gr)
            els.append({"id": "cap", "role": "caption", "box": [int(cx - pw / 2), int(top), pw, ph], "text": txt, "fg": "#FFFFFF", "bg": "#111111", "z": "front"})

    def card(self, canvas, t, els):
        g = self.g; CW, CH = g.CW, g.CH; idea = self.idea_at(t)
        if not idea: return
        i, c = idea; age = max(0.0, t - c["s"]); last = i == len(self.ideas) - 1 and t > c["s"] + .6
        tall = g.shape == "9:16"
        if tall:
            cw = int(CW * .78); top = int(CH * .12); ch = int(min(CH * .21, g.head_top - top - CH * .03))
            cx = CW / 2
        else:
            cw = int(CW * .44); ch = int(CH * .46); cx = CW * .27; top = int(CH * .28)
        if ch < CH * .1: return
        key = (c["phrase"], cw, ch, last, i)
        if key not in self.cache:
            card, (ox, oy) = K.rounded_card(cw, ch, int(ch * .16), (255, 255, 255, 255), shadow=(30, (0, 16), .25), pad=60)
            d = ImageDraw.Draw(card)
            if not last:
                lab = f"STEP {i + 1}"; fl = K.font("Inter", int(ch * .11), "Bold")
                lw = d.textlength(lab, font=fl)
                fw_ = int(cw * .84); fh_ = int(ch * .36)
                fx_ = ox + (cw - fw_) // 2
                lab_h = fl.getbbox(lab)[3] - fl.getbbox(lab)[1]
                gap = int(ch * .08); tot = lab_h + gap + fh_; y0 = oy + (ch - tot) // 2
                d.text((fx_, y0 - fl.getbbox(lab)[1]), lab, font=fl, fill=(70, 70, 80, 255))
                fy_ = y0 + lab_h + gap
                fld = Image.new("RGBA", (fw_ * 3, fh_ * 3), (0, 0, 0, 0)); fd = ImageDraw.Draw(fld)
                fd.rounded_rectangle([0, 0, fw_ * 3 - 1, fh_ * 3 - 1], fh_ * 3 // 2, fill=(250, 245, 247, 255), outline=hx("#D81B7A") + (255,), width=9)
                fld = fld.resize((fw_, fh_), Image.LANCZOS); card.alpha_composite(fld, (fx_, fy_))
                txt = c["phrase"]; ft = K.font("Inter", int(fh_ * .5), "ExtraBold")
                while ft.getbbox(txt)[2] > fw_ * .84 and ft.size > 12: ft = K.font("Inter", ft.size - 2, "ExtraBold")
                tw, th_, tl, tt = K.ink_box(txt, ft)
                d.text((fx_ + (fw_ - tw) // 2 - tl, fy_ + (fh_ - th_) // 2 - tt), txt, font=ft, fill=(20, 20, 24, 255))
                ink = (fx_, fy_)
            else:
                txt = c["key"]; ft = K.font("InstrumentSerif-Italic", int(ch * .55))
                while ft.getbbox(txt)[2] > cw * .8 and ft.size > 14: ft = K.font("InstrumentSerif-Italic", ft.size - 2)
                tw, th_, tl, tt = K.ink_box(txt, ft)
                d.text((ox + (cw - tw) // 2 - tl, oy + (ch - th_) // 2 - tt), txt, font=ft, fill=hx("#D81B7A") + (255,))
            self.cache[key] = card.rotate(1.5, resample=Image.BICUBIC, expand=False)
        sp = self.cache[key]
        slide = 0 if age > .25 else (1 - K.smoothstep(age / .25)) * 40
        x = int(cx - sp.width / 2); y = int(top - 60 + slide)
        sp2 = sp if slide == 0 else sp
        canvas.alpha_composite(sp2, (x, y))
        txt = c["key"] if last else c["phrase"]
        els.append({"id": "card", "role": "card", "box": [x + 60 + int(cw * .06), y + 60 + int(ch * .08), int(cw * .88), int(ch * .84)], "text": txt, "fg": "#14141A" if not last else "#D81B7A", "bg": "#FFFFFF", "z": "front"})

    # ----- run -----
    def run_stills(self, times):
        """Render single frames at the given seconds (fast check of a look): frames, masks and layouts only."""
        a = self.a; g = self.g
        sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts"))
        from matte import MatteStream, MODEL_DEFAULT
        for t0 in times:
            stream = MatteStream(MODEL_DEFAULT, level=1) if self.need_cutout else None
            st = max(0.0, t0 - 0.5)
            dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(st), "-i", a.video, "-t", "0.6", "-vf", f"fps={self.fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
            fsz = self.sw * self.sh * 3; n = 0; last = None
            while True:
                buf = dec.stdout.read(fsz)
                if len(buf) < fsz: break
                frame = np.frombuffer(buf, np.uint8).reshape(self.sh, self.sw, 3)
                ms_ = min(1.0, 960.0 / max(self.sw, self.sh)); small = cv2.resize(frame, None, fx=ms_, fy=ms_, interpolation=cv2.INTER_AREA) if ms_ < 1 else frame
                self.track_face(frame)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB); self.cur_src = rgb
                hit = self.cc.get(int(round(st * self.fps)) + n, rgb) if stream else None   # the very pixels the final video will have
                if hit is not None: rgb_cl, alpha = hit
                else:
                    alpha = stream.next(small)[0] if stream else np.zeros(small.shape[:2], np.uint8)
                    if ms_ < 1:
                        alpha = cv2.resize(alpha, (self.sw, self.sh), interpolation=cv2.INTER_LINEAR)
                        alpha = np.clip((alpha.astype(np.float32) - 128) * 1.35 + 128, 0, 255).astype(np.uint8)
                    if stream: rgb_cl, alpha = HOLES.clean_cutout(rgb, alpha)   # no remains of the old wall
                    else: rgb_cl = rgb
                last = (rgb_cl, alpha); n += 1
            dec.stdout.close(); dec.wait()
            if stream: stream.close()
            if last is None: continue
            rgb_c, alpha_c = place(*last, g); t = st + (n - 1) / self.fps
            out, els = self.compose(rgb_c, alpha_c, t)
            ms = int(round(t0 * 1000))
            Image.fromarray(np.asarray(out)).save(os.path.join(self.work, "frames", f"frame_{ms:06d}.png"))
            cv2.imwrite(os.path.join(self.work, "masks", f"mask_{ms:06d}.png"), alpha_c if self.need_cutout else np.zeros_like(alpha_c))
            lay = {"shape": self.shape, "person_mask": os.path.abspath(os.path.join(self.work, "masks", f"mask_{ms:06d}.png")) if self.need_cutout else None,
                   "creator_layout": "cutout" if self.need_cutout else "tile", "person_scale": self.scale_for_layout(), "unconfirmed_words": [], "allowed_decor": self.allowed_decor(), "elements": els, "face_box": [int(v) for v in g.face], "cutout_holes": (HOLES.remains_report(rgb_c, alpha_c)["wall_inside_frac"] if self.need_cutout else 0.0), "cutout_remains": (HOLES.remains_report(rgb_c, alpha_c) if self.need_cutout else {})}
            json.dump(lay, open(os.path.join(self.work, "layouts", f"layout_{ms:06d}.json"), "w"), indent=1)
        print("STILLS_DONE", len(times))

    def progress(self, n):
        """work/<dir>/progress.json: lets the skill say '40% done, about N min left' in plain words."""
        try:
            now = time.time(); self._t0 = getattr(self, "_t0", now); total = max(1, int(self.dur * self.fps)); done = n / total
            el = now - self._t0; eta = el / done - el if done > 0.02 else None
            json.dump({"percent": int(done * 100), "minutes_left": (None if eta is None else int(eta / 60) + 1)}, open(os.path.join(self.work, "progress.json"), "w"))
        except Exception: pass

    def prep(self):
        """Do the slow cut-out once for the whole video and save it (style-independent). Storyboard stills and every style then reuse it."""
        self.cc.need = max(1, int(self.dur * self.fps) - 2)
        if self.cc.complete(): print("PREP_CACHED"); return
        sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts"))
        from matte import MatteStream, MODEL_DEFAULT
        need_b = int(self.dur * self.fps * 0.25 * 1024 * 1024) + (500 << 20)   # about 4 MB per second of video, plus room to render
        os.makedirs(self.cc.dir, exist_ok=True)
        if shutil.disk_usage(self.cc.dir).free < need_b: raise SystemExit("LOW_DISK: not enough free space on this device to cut you out of this video")
        stream = MatteStream(MODEL_DEFAULT, level=1); self.cc.start(); self._t0 = time.time()
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.a.video, "-t", str(self.dur), "-vf", f"fps={self.fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
        n = 0; fsz = self.sw * self.sh * 3; ms_ = min(1.0, 960.0 / max(self.sw, self.sh))
        while True:
            buf = dec.stdout.read(fsz)
            if len(buf) < fsz: break
            frame = np.frombuffer(buf, np.uint8).reshape(self.sh, self.sw, 3)
            small = cv2.resize(frame, None, fx=ms_, fy=ms_, interpolation=cv2.INTER_AREA) if ms_ < 1 else frame
            alpha = stream.next(small)[0]
            if ms_ < 1:
                alpha = cv2.resize(alpha, (self.sw, self.sh), interpolation=cv2.INTER_LINEAR)
                alpha = np.clip((alpha.astype(np.float32) - 128) * 1.35 + 128, 0, 255).astype(np.uint8)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB); rgb_cl, alpha = HOLES.clean_cutout(rgb, alpha)
            self.cc.put(n, rgb, rgb_cl, alpha); n += 1
            if n % 15 == 0: self.progress(n)
        dec.stdout.close(); dec.wait(); stream.close(); self.cc.finish(n); print(f"PREP_DONE frames={n}")

    def scale_for_layout(self):
        """How much her picture was enlarged across and down. Equal numbers prove she was never stretched."""
        ts = getattr(self, "tile_scale", None) if getattr(self, "NO_CUTOUT", False) else None
        sx, sy = ts if ts else (self.g.s, self.g.s)
        return [round(float(sx), 5), round(float(sy), 5)]

    def allowed_decor(self):
        return ["panel", "light"]

    def run(self):
        a = self.a; g = self.g; CW, CH = g.CW, g.CH
        sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts"))
        from matte import MatteStream, MODEL_DEFAULT
        stream = MatteStream(MODEL_DEFAULT, level=1)
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.video, "-t", str(self.dur), "-vf", f"fps={self.fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
        tmp = os.path.join(self.work, "silent.mp4")
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{CW}x{CH}", "-r", str(self.fps), "-i", "-",
                                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
        n = 0; fsz = self.sw * self.sh * 3; step = max(1, int(round(self.fps / 2)))
        self.cc.need = max(1, int(self.dur * self.fps) - 2)
        if not self.cc.complete(): self.cc.start()
        was_cached = self.cc.complete()
        while True:
            buf = dec.stdout.read(fsz)
            if len(buf) < fsz: break
            frame = np.frombuffer(buf, np.uint8).reshape(self.sh, self.sw, 3)
            ms_ = min(1.0, 960.0 / max(self.sw, self.sh))
            small = cv2.resize(frame, None, fx=ms_, fy=ms_, interpolation=cv2.INTER_AREA) if ms_ < 1 else frame
            self.track_face(frame)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB); self.cur_src = rgb
            hit = self.cc.get(n, rgb) if self.need_cutout else None
            if hit is not None: rgb_cl, alpha = hit            # same pixels as a fresh cut-out, already done for this video
            else:
                alpha = stream.next(small)[0] if self.need_cutout else np.zeros(small.shape[:2], np.uint8)
                if ms_ < 1:
                    alpha = cv2.resize(alpha, (self.sw, self.sh), interpolation=cv2.INTER_LINEAR)
                    alpha = np.clip((alpha.astype(np.float32) - 128) * 1.35 + 128, 0, 255).astype(np.uint8)
                rgb_cl = rgb
                if self.need_cutout:
                    rgb_cl, alpha = HOLES.clean_cutout(rgb, alpha)   # no remains of the old wall
                    self.cc.put(n, rgb, rgb_cl, alpha)
            rgb_c, alpha_c = place(rgb_cl, alpha, g)
            t = n / self.fps
            out, els = self.compose(rgb_c, alpha_c, t)
            enc.stdin.write(np.asarray(out).tobytes())
            if n % 15 == 0: self.progress(n)
            if n % step == 0:
                ms = int(round(t * 1000 / 500) * 500)
                Image.fromarray(np.asarray(out)).save(os.path.join(self.work, "frames", f"frame_{ms:06d}.png"))
                cv2.imwrite(os.path.join(self.work, "masks", f"mask_{ms:06d}.png"), alpha_c)
                lay = {"shape": self.shape, "person_mask": os.path.abspath(os.path.join(self.work, "masks", f"mask_{ms:06d}.png")) if self.need_cutout else None, "creator_layout": "cutout" if self.need_cutout else "tile",
                       "person_scale": self.scale_for_layout(), "unconfirmed_words": [], "allowed_decor": self.allowed_decor(), "elements": els, "face_box": [int(v) for v in g.face], "cutout_holes": (HOLES.remains_report(rgb_c, alpha_c)["wall_inside_frac"] if self.need_cutout else 0.0), "cutout_remains": (HOLES.remains_report(rgb_c, alpha_c) if self.need_cutout else {})}
                json.dump(lay, open(os.path.join(self.work, "layouts", f"layout_{ms:06d}.json"), "w"), indent=1)
            n += 1
        enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.wait(); stream.close()
        if not was_cached and self.need_cutout: self.cc.finish(n)
        af = "loudnorm=I=-16:TP=-1.5:LRA=11"
        try:   # two-pass: measure, then apply exactly (single pass undershoots on quiet clips)
            m = subprocess.run(["ffmpeg", "-hide_banner", "-i", a.video, "-t", str(self.dur), "-af", af + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
            j = json.loads(m[m.rindex("{"):m.rindex("}") + 1])
            if any(not math.isfinite(float(j[k])) for k in ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset')): raise ValueError('silent or too short to measure')   # fall back to one pass instead of crashing
            af = (f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
        except Exception:
            pass
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", a.video, "-map", "0:v", "-map", "1:a?", "-t", str(self.dur), "-c:v", "copy", "-af", af,
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", a.out], check=True)
        print(f"DONE {a.out} frames={n} face_h={g.face[3] / CH:.3f}")


def main():
    import style_lib
    if "--list" in sys.argv: print("\n".join(BUILT + [k for k in style_lib.SPECS if k not in BUILT])); return
    p = argparse.ArgumentParser(); p.add_argument("video"); p.add_argument("--style", required=True); p.add_argument("--shape", required=True, choices=list(SHAPES))
    p.add_argument("--transcript", required=True); p.add_argument("--out"); p.add_argument("--work"); p.add_argument("--accent"); p.add_argument("--seconds", type=float); p.add_argument("--names")
    p.add_argument("--prep", action="store_true", help="only do the slow cut-out once and save it for every style"); p.add_argument("--stills", help="comma separated seconds: render single frames only (fast look check)")
    a = p.parse_args()
    if a.style not in BUILT and a.style not in style_lib.SPECS: sys.exit("STYLE_NOT_BUILT: " + a.style)
    a.work = a.work or f"work/render_{a.shape.replace(':', '')}"
    cls = Renderer if a.style in BUILT else style_lib.Gen
    r = cls(a)
    if a.prep: r.prep(); return
    if a.stills: r.run_stills([float(x) for x in a.stills.split(",")]); return
    if not a.out: sys.exit("--out is required")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); r.run()


if __name__ == "__main__": main()
