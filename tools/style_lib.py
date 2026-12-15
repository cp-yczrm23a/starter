"""Generic style engine: every style is a SPEC (data) built from the same premium primitives, so the look is fixed,
repeatable and checked. Used by tools/style_render.py for every style that is not one of the three hand-built ones.
A spec = background ops + person treatment + layers (behind/front primitives) + caption look (+ optional tile layout)."""
import math, os, re, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_kit as K
import style_render as R
from style_specs import SPECS

hx = K.hex2rgb
FN = {"inter": ("Inter", "ExtraBold"), "interb": ("Inter", "Bold"), "interm": ("Inter", "SemiBold"), "interblack": ("Inter", "Black"), "poppins": ("Poppins-ExtraBold", None), "poppinsb": ("Poppins-Bold", None),
      "poppinsblk": ("Poppins-Black", None), "poppinsm": ("Poppins-Medium", None), "bric": ("BricolageGrotesque", "ExtraBold"), "bricblk": ("BricolageGrotesque", "ExtraBold"),
      "play": ("PlayfairDisplay", "Bold"), "playblk": ("PlayfairDisplay", "Black"), "playi": ("PlayfairDisplay-Italic", "Bold"), "serifi": ("InstrumentSerif-Italic", None),
      "serif": ("InstrumentSerif-Regular", None), "mont": ("Montserrat", "ExtraBold"), "montblk": ("Montserrat", "Black"), "caveat": ("Caveat", "Bold"), "mono": ("JetBrainsMono", "ExtraBold")}


FILLERS = {"so", "and", "but", "okay", "ok", "um", "uh", "like", "yeah", "well", "just", "then", "now", "right"}


def F(key, size):
    n, v = FN[key]; return K.font(n, max(int(size), 8), v)


def ink(txt, f):
    l, t, r, b = f.getbbox(txt); return r - l, b - t, l, t


def wrap(txt, f, maxw, maxlines=2):
    words = txt.split(); lines = []; cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if ink(trial, f)[0] <= maxw or not cur: cur = trial
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    if len(lines) > maxlines: lines = lines[:maxlines - 1] + [" ".join(lines[maxlines - 1:])]
    return lines


def fit_font(key, txt, maxw, size, minsize=14):
    f = F(key, size)
    while ink(txt, f)[0] > maxw and f.size > minsize: f = F(key, f.size - 2)
    return f


def tracked(d, xy, txt, f, fill, sp=0.12):
    x, y = xy
    for ch in txt:
        d.text((x, y), ch, font=f, fill=fill); x += f.getlength(ch) + f.size * sp
    return x


def tracked_w(txt, f, sp=0.12):
    return sum(f.getlength(c) + f.size * sp for c in txt) - f.size * sp


def glow_layer(size, drawfn, color, radius, strength=1.0):
    m = Image.new("L", size, 0); drawfn(ImageDraw.Draw(m)); m = m.filter(ImageFilter.GaussianBlur(radius))
    a = m.point(lambda v: int(min(255, v * strength)))
    out = Image.new("RGBA", size, hx(color) + (0,)); out.putalpha(a); return out


def comp(base, ov):
    """Alpha composite a PIL RGBA overlay onto a float HxWx3 numpy array in place."""
    a = np.asarray(ov).astype(np.float32); al = a[..., 3:4] / 255
    base[:] = base * (1 - al) + a[..., :3] * al


def _lum(c):
    def f(v):
        v = v / 255; return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2])


def ensure_contrast(color, bg, need=8.2):
    """Nudge a hex colour toward white or black (whichever the pill needs) until it reaches the contrast target, keeping the hue."""
    c = list(hx(color)); b = tuple(bg[:3]); lb = _lum(b)
    tgt = (255, 255, 255) if lb < .4 else (0, 0, 0)
    for i in range(40):
        l = _lum(c); r = (max(l, lb) + .05) / (min(l, lb) + .05)
        if r >= need: break
        c = [int(c[k] + (tgt[k] - c[k]) * .08) for k in range(3)]
    return "#%02X%02X%02X" % tuple(c)


def grade(rgb, mode):
    f = rgb.astype(np.float32)
    if mode == "bw":
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32); g = np.clip((g - 128) * 1.08 + 128, 0, 255)
        return np.repeat(g[..., None], 3, 2)
    if mode == "sepia":
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        out = np.stack([g * 255 * 1.05 + 14, g * 255 * .92 + 6, g * 255 * .74], -1)
        return np.clip(f * .35 + out * .65, 0, 255)
    if mode == "teal":
        lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)[..., None] / 255
        shadow = np.array([20, 50, 62], np.float32); high = np.array([255, 190, 130], np.float32)
        return np.clip(f * .75 + (shadow * (1 - lum) + high * lum) * .25, 0, 255)
    if mode == "warm":
        return np.clip(f * np.array([1.05, 1.0, .9], np.float32) + np.array([6, 2, -4], np.float32), 0, 255)
    return f


class Gen(R.Renderer):
    def __init__(self, a):
        self.spec = SPECS[a.style]; self.XF = self.spec.get("xf", (0.5, 0.68)); self.NO_CUTOUT = not self.spec.get("cutout", True); self.FT = self.spec.get("ft")
        super().__init__(a)
        self.need_cutout = (not self.NO_CUTOUT) or bool(self.spec.get("mask_tall") and a.shape == "9:16")
        self.COVER = bool(self.spec.get("cover")) and (self.NO_CUTOUT or a.shape == "9:16")
        if self.COVER or self.NO_CUTOUT: self.cover_geo()
        self.bg = self.build_bg()
        self.sprites = {}
        _nf = lambda x: re.sub(r"[^a-z ]", "", x.lower()).strip()
        _good = [c for c in self.ideas if _nf(c["key"]) not in FILLERS and _nf(c["phrase"]) not in FILLERS]
        if _good: self.ideas = _good

    # ---------- geometry ----------
    def cover_geo(self):
        g = self.g; W, H = self.sw, self.sh
        if self.COVER:
            s = max(g.CW / W, g.CH / H); g.s = s; g.px = int((g.CW - W * s) / 2); g.py = int((g.CH - H * s) / 2)
            fx, fy, fw, fh = self.face
            g.face = [g.px + fx * s, g.py + fy * s, fw * s, fh * s]; g.head_top = g.face[1] - .55 * g.face[3]; g.chin = g.face[1] + g.face[3]; g.fcx = g.face[0] + g.face[2] / 2
            g.body_bottom = g.py + H * s + 10

    def zone(self):
        g = self.g; CW, CH = g.CW, g.CH
        if self.spec.get("zone"): return self.spec["zone"](self)
        if g.shape == "9:16": return (int(g.m * 1.6), int(.10 * CH), int(CW - g.m * 1.6), int(max(g.head_top - .03 * CH, .2 * CH)))
        return (int(g.m * 1.6), int(.12 * CH), int(g.face[0] - g.face[2] * .6), int(.80 * CH))

    # ---------- background ----------
    def build_bg(self):
        sp = SPECS[self.a.style]; g = self.g; CW, CH = g.CW, g.CH
        img = np.zeros((CH, CW, 3), np.float32)
        for op in sp.get("bg", []):
            k = op[0]
            if k == "grad": img = K.gradient_bg(CW, CH, op[1], op[2]).astype(np.float32)
            elif k == "solid": img[:] = np.array(hx(op[1]), np.float32)
            elif k == "rad": K.add_radial(img, op[1] * CW, op[2] * CH, op[3] * max(CW, CH), op[4], op[5], op[6] if len(op) > 6 else 1.5, op[7] if len(op) > 7 else 1.0)
            elif k == "facerad": K.add_radial(img, g.fcx, g.face[1] + g.face[3] * op[1], op[2] * max(CW, CH), op[3], op[4], 1.5, op[5] if len(op) > 5 else 1.0)
            elif k == "vlines":
                for x in np.linspace(0, CW, op[1])[1:-1].astype(int): img[:, x:x + 2] = img[:, x:x + 2] * (1 - op[3]) + np.array(hx(op[2]), np.float32) * op[3]
            elif k == "grid":
                st = int(op[1] * CH / 1080 * (1.0 if CW > CH else 1.0)); c = np.array(hx(op[2]), np.float32); al = op[3]
                for x in range(0, CW, st): img[:, x:x + 1] = img[:, x:x + 1] * (1 - al) + c * al
                for y in range(0, CH, st): img[y:y + 1, :] = img[y:y + 1, :] * (1 - al) + c * al
            elif k == "lined":
                st = int(op[1] * CH); c = np.array(hx(op[2]), np.float32)
                for y in range(int(st * 1.5), CH, st): img[y:y + 2, :] = img[y:y + 2, :] * (1 - op[3]) + c * op[3]
                if len(op) > 4: x = int(CW * .1); img[:, x:x + 3] = np.array(hx(op[4]), np.float32)
            elif k == "window":     # soft skewed 2x2 patch of sunlight with mullion shadows
                m = Image.new("L", (CW, CH), 0); d = ImageDraw.Draw(m)
                x0, y0, w, h = CW * .52, CH * .06, CW * .42, CH * .5
                for (ix, iy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    pts = [(x0 + ix * w / 2 + iy * 40, y0 + iy * h / 2), (x0 + (ix + 1) * w / 2 - 14 + iy * 40, y0 + iy * h / 2), (x0 + (ix + 1) * w / 2 - 14 + (iy + 1) * 40, y0 + (iy + 1) * h / 2 - 14), (x0 + ix * w / 2 + (iy + 1) * 40, y0 + (iy + 1) * h / 2 - 14)]
                    d.polygon(pts, fill=255)
                m = np.asarray(m.filter(ImageFilter.GaussianBlur(14))).astype(np.float32) / 255 * op[2]
                img += (np.array(hx(op[1]), np.float32) - img) * m[..., None]
            elif k == "lift": img = img * (1 - op[1]) + 255 * op[1]
            elif k == "vig": img = K.vignette(img, op[1])
            elif k == "grain": img = K.grain(img, op[1])
            elif k == "src_blur":   # keep her own room, softened
                s = max(CW / self.sw, CH / self.sh)
                cap = cv2.VideoCapture(self.a.video); cap.set(cv2.CAP_PROP_POS_MSEC, 1000); ok, f = cap.read(); cap.release()
                if ok:
                    f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
                    if op[1] > 0 and self.spec.get("cutout", True):   # take HER out of her own room, or a blurred twin of her shows behind her
                        f = self._room_without_her(f)
                    f = cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
                    y0 = (f.shape[0] - CH) // 2; x0 = (f.shape[1] - CW) // 2; f = f[y0:y0 + CH, x0:x0 + CW]
                    img = (cv2.GaussianBlur(f, (0, 0), op[1]) if op[1] > 0 else f).astype(np.float32)
        return K.finish(img)

    def _room_without_her(self, f):
        """Fill the space she stands in with the surrounding wall (soft), so a blurred room has no ghost of her."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "skills", "edit-video", "scripts"))
        from matte import MatteStream, MODEL_DEFAULT
        H, W = f.shape[:2]; k = 320.0 / max(H, W); sm = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        st = MatteStream(MODEL_DEFAULT, level=1)
        try:
            for _ in range(3): al = st.next(cv2.cvtColor(sm, cv2.COLOR_RGB2BGR))[0]
        finally: st.close()
        m = (al > 100).astype(np.uint8) * 255
        m = cv2.dilate(m, np.ones((9, 9), np.uint8), iterations=2)
        if m.mean() < 5: return f
        fill = cv2.inpaint(sm, m, 9, cv2.INPAINT_TELEA)
        fill = cv2.GaussianBlur(fill, (0, 0), 6)
        soft = cv2.GaussianBlur(m, (0, 0), 5).astype(np.float32)[..., None] / 255
        out = sm.astype(np.float32) * (1 - soft) + fill.astype(np.float32) * soft
        return cv2.resize(out.astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)

    # ---------- person ----------
    def person_treat(self, base, rgb_c, alpha_c, t):
        pt = self.spec.get("person", {}); a = (alpha_c.astype(np.float32) / 255)
        rgb = grade(rgb_c, pt.get("grade"))
        if pt.get("cast"):        # big soft shadow of her on the wall
            M = np.float32([[1.0, -0.18, pt["cast"][0] * self.g.CW], [0, 1.0, 0]]); sh = cv2.warpAffine(a, M, (self.g.CW, self.g.CH), flags=cv2.INTER_LINEAR)
            sh = cv2.GaussianBlur(sh, (0, 0), 28) * pt["cast"][1]; base *= (1 - sh[..., None] * np.array([.55, .6, .65], np.float32) * 1.0)
        elif pt.get("shadow", True):
            sh = np.roll(cv2.GaussianBlur(a, (0, 0), 18) * .16, 14, axis=0); base *= (1 - sh[..., None])
        if pt.get("rim"):
            rl = R.rim(alpha_c, pt["rim"][0], pt["rim"][1], pt["rim"][2] if len(pt["rim"]) > 2 else 10)
            base[:] = base * (1 - rl[..., None]) + np.array(hx(pt["rim"][0]), np.float32) * rl[..., None]
        if pt.get("sticker"):
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)); d = cv2.dilate((a * 255).astype(np.uint8), k).astype(np.float32) / 255
            d = cv2.GaussianBlur(d, (0, 0), 1.2); ring = np.clip(d - a, 0, 1)
            shd = cv2.GaussianBlur(d, (0, 0), 12) * .35; base *= (1 - np.roll(shd, 10, 0)[..., None])
            base[:] = base * (1 - ring[..., None]) + 255 * ring[..., None]
        return rgb, a

    # ---------- compose ----------
    def compose(self, rgb_c, alpha_c, t):
        g = self.g; sp = self.spec; CW, CH = g.CW, g.CH; els = []
        if sp.get("tile"): return self.compose_tile(rgb_c, t)
        base = self.bg.astype(np.float32).copy()
        idea = self.idea_at(t)
        ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        for z, name, p in sp.get("layers", []):
            if z == "behind": getattr(self, "p_" + name)(ov, els, t, idea, p, "behind")
        comp(base, ov)
        rgb, a = self.person_treat(base, rgb_c, alpha_c, t)
        base = base * (1 - a[..., None]) + rgb.astype(np.float32) * a[..., None]
        if sp.get("cover"):  # keeping her own room: person pixels already are the room
            pass
        canvas = Image.fromarray(K.finish(base)).convert("RGBA")
        if sp.get("bar_top") and g.shape == "9:16":
            d = ImageDraw.Draw(canvas); bh = int(CH * sp["bar_top"]); d.rectangle([0, 0, CW, bh], fill=(0, 0, 0, 255))
            els.append({"id": "lbx_t", "role": "decor", "kind": "letterbox", "box": [0, 0, CW, bh], "z": "front"})
        ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        for z, name, p in sp.get("layers", []):
            if z == "front": getattr(self, "p_" + name)(ov, els, t, idea, p, "front")
        canvas.alpha_composite(ov)
        self.caption(canvas, t, els, idea)
        return canvas.convert("RGB"), els

    def allowed_decor(self):
        return ["panel", "light", "letterbox", "ticker", "tape", "progress", "frame", "scan", "rule", "bars", "stamp", "badge"]

    # ---------- captions ----------
    def caption(self, canvas, t, els, idea):
        look = self.spec.get("cap")
        if look is None: return
        g = self.g; CW, CH = g.CW, g.CH
        groups = self.cache.get("groups") or self.caption_plan(); self.cache["groups"] = groups
        gr = self.active_group(groups, t)
        if not gr: return
        words = [R.clean(w["w"]) for w in gr]
        if look.get("oneword"): words = [words[min(len(words) - 1, max(0, sum(1 for w in gr if w["s"] <= t) - 1))]]
        keys = [i for i, w in enumerate(words) if R.is_key(w) or w.lower() in self.names][:1]
        fgc = ensure_contrast(look["fg"], look["bg"])
        k = ("cap", tuple(words), tuple(keys), id(look))
        if k not in self.cache:
            size = int(CH * look.get("size", 0.040 if g.shape == "9:16" else 0.054)); fm = F(look["main"], size); fk = F(look.get("keyf", look["main"]), int(size * look.get("keyscale", 1.0)))
            ws = [w.upper() if look.get("upper") else w for w in words]
            keyc = ensure_contrast(look.get("key", look["fg"]), look["bg"])
            sprite, box = K.caption_sprite(ws, fm, fk, fgc, keyc, look["bg"], key_idx=keys, padx=int(size * .62), pady=int(size * .36),
                                           border=look.get("border"), shadow=True)
            if False:
                gl = Image.new("RGBA", sprite.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(gl); ox, oy, pw, ph = box
                m = glow_layer(sprite.size, lambda d: d.rounded_rectangle([ox, oy, ox + pw, oy + ph], ph // 2, fill=255), look["glow"], 10, 1.4)
                sprite = Image.alpha_composite(m, sprite)
            self.cache[k] = (sprite, box)
        sprite, (ox, oy, pw, ph) = self.cache[k]
        cx = min(max(getattr(self, "cap_cx", g.fcx), g.m + pw / 2), CW - g.m - pw / 2)
        top = self.cap_top or (g.chin + g.face[3] * .36)
        if look.get("bottom"): top = max(top, CH * look["bottom"] - ph)
        if look.get("pos") == "tile": cx, top = self.tile_cap_pos(pw, ph)
        top = min(top, CH * (1 - self.spec.get('cap_floor', 0)) - g.m - ph)
        canvas.alpha_composite(sprite, (int(cx - sprite.width / 2), int(top - oy)))
        els.append({"id": "cap", "role": "caption", "box": [int(cx - pw / 2), int(top), pw, ph], "text": " ".join(words), "fg": fgc, "bg": "#%02X%02X%02X" % tuple(look["bg"][:3]), "z": "front"})

    # ---------- primitives ----------
    def _name(self, v, i, c):
        if callable(v):
            try: return v(i, c, self)
            except TypeError: return v(i, c)
        return v

    def _put(self, ov, sprite, x, y):
        R.K._clip_paste(ov, sprite, int(x), int(y))

    def _place_box(self, w, h, anchor="auto"):
        """Where a w x h block goes: tall = centred in the zone's top; wide = centred in the left zone."""
        z = self.zone(); g = self.g
        if g.shape == "9:16": return (z[0] + (z[2] - z[0] - w) / 2, z[1] + max(0, (z[3] - z[1] - h) * (0.35 if anchor == "auto" else 0.0)))
        return (z[0] + max(0, (z[2] - z[0] - w) / 2), z[1] + max(0, (z[3] - z[1] - h) / 2))

    def p_title(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CH = g.CH; zn = self.zone(); maxw = zn[2] - zn[0]
        txt = c["key"] if p.get("src") == "key" else (c["phrase"] if p.get("src", "phrase") == "phrase" else p["src"])
        if p.get("upper"): txt = txt.upper()
        if p.get("lower"): txt = txt.lower()
        size = int(CH * p.get("size", .05) * (1 if g.shape == "9:16" else 1.1))
        f = F(p["font"], size); lines = wrap(txt, f, maxw, p.get("lines", 2))
        while max(ink(l, f)[0] for l in lines) > maxw and f.size > 18: f = F(p["font"], f.size - 3); lines = wrap(txt, f, maxw, p.get("lines", 2))
        lh = int(f.size * 1.12); kick = self._name(p.get("kicker"), i, c)
        kf = F(p.get("kfont", "interb"), int(f.size * .34)) if kick else None
        kh = int(kf.size * 1.8) if kick else 0
        bw = max([ink(l, f)[0] for l in lines] + ([int(tracked_w(kick, kf))] if kick else [])); bh = kh + lh * len(lines)
        x0, y0 = self._place_box(bw, bh, p.get("anchor", "auto"))
        age = max(0, t - c["s"]); a_ = K.smoothstep(age / .18) if p.get("fade", True) else 1.0
        layer = Image.new("RGBA", ov.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer); y = y0
        al = p.get("align", "center" if g.shape == "9:16" else "left")
        if kick:
            kw = tracked_w(kick, kf); kx = x0 + ((bw - kw) / 2 if al == "center" else 0); tracked(d, (kx, y - ink(kick, kf)[3] + kf.size * .2), kick, kf, hx(p.get("kcolor", "#888888")) + (255,)); y += kh
        words_acc = p.get("accent")
        for ln in lines:
            w = ink(ln, f)[0]; x = x0 + ((bw - w) / 2 if al == "center" else 0)
            if words_acc and c["key"].lower() in ln.lower():
                for wd in ln.split(" "):
                    isk = R.clean(wd).lower() == c["key"].lower(); ff = F(words_acc[0], int(f.size * words_acc[2])) if isk else f
                    col = hx(words_acc[1] if isk else p["color"]) + (255,)
                    if p.get("shadow"): d.text((x + 3, y + 4 - ink(wd, ff)[3]), wd, font=ff, fill=(0, 0, 0, 120))
                    d.text((x - ink(wd, ff)[2], y - ink(wd, ff)[3] + (0 if not isk else -f.size * .08)), wd, font=ff, fill=col); x += ff.getlength(wd + " ")
            else:
                if p.get("shadow"): d.text((x + 3, y + 4 - ink(ln, f)[3]), ln, font=f, fill=(0, 0, 0, 120))
                d.text((x - ink(ln, f)[2], y - ink(ln, f)[3]), ln, font=f, fill=hx(p["color"]) + (255,))
            y += lh
        if p.get("glow"):
            gl = glow_layer(ov.size, lambda dd: [dd.text((x0, y0), "", font=f)], p["glow"], 8)
        if a_ < 1: layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a_)))
        ov.alpha_composite(layer)
        els.append({"id": "title", "role": "title", "box": [int(x0) - 4, int(y0 + kh) - 4, int(bw) + 8, int(lh * len(lines)) + 8], "text": txt, "fg": p["color"], "bg": p.get("on", "#FFFFFF"), "z": z})

    def p_card(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; zn = self.zone()
        last = p.get("flip") and i == len(self.ideas) - 1 and t > c["s"] + .6
        tall = g.shape == "9:16"; zw = zn[2] - zn[0]; zh = zn[3] - zn[1]
        cw = int(zw * (p.get("wt", .94) if tall else p.get("ww", .98))); ch = int(min(zh * (p.get("ht", 1.0) if tall else 1.0), CH * (p.get("hmax", .23) if tall else p.get("hmaxw", .42))))
        if ch < CH * .09: return
        key = ("card", p["name"], c["phrase"], cw, ch, last, i)
        if key not in self.sprites:
            kind = p.get("kind", "light"); fill = {"light": (255, 255, 255, 255), "dark": (24, 24, 30, 255), "glass": (255, 255, 255, 120), "paper": (250, 244, 232, 255), "sticky": (255, 228, 92, 255), "pink": (255, 179, 209, 255)}[kind]
            if p.get("fill"): fill = p["fill"]
            fg = p.get("fg", "#14141A"); lab_fg = p.get("labfg", "#46464F")
            card, (ox, oy) = K.rounded_card(cw, ch, int(ch * p.get("radius", .16)), fill, outline=(255, 255, 255, 190) if kind == "glass" else p.get("outline"), outline_w=2 if (kind == "glass" or p.get("outline")) else 0, shadow=(30, (0, 16), .22 if kind != "glass" else .14), pad=60)
            d = ImageDraw.Draw(card)
            label = self._name(p.get("label"), i, c) if not last else None
            txt = c["key"] if last else c["phrase"]
            if label:
                fl = F("interb", int(ch * .11)); lw = tracked_w(label, fl, .1)
                lh_ = ink(label, fl)[1]; fh_ = int(ch * .36) if p.get("field", True) else int(ch * .4); gap = int(ch * .09); tot = lh_ + gap + fh_; y0 = oy + (ch - tot) // 2; fx_ = ox + int(cw * .08); fw_ = int(cw * .84)
                tracked(d, (fx_, y0 - ink(label, fl)[3]), label, fl, hx(lab_fg) + (255,), .1)
                fy_ = y0 + lh_ + gap
                if p.get("field", True):
                    fld = Image.new("RGBA", (fw_ * 3, fh_ * 3), (0, 0, 0, 0)); fd = ImageDraw.Draw(fld)
                    fd.rounded_rectangle([0, 0, fw_ * 3 - 1, fh_ * 3 - 1], fh_ * 3 // 2, fill=(50, 50, 60, 255) if kind == "dark" else (250, 245, 247, 255), outline=hx(p.get("ring", "#D81B7A")) + (255,), width=9)
                    card.alpha_composite(fld.resize((fw_, fh_), Image.LANCZOS), (fx_, fy_))
                ft = fit_font(p.get("font", "inter"), txt, fw_ * .84, int(fh_ * .5)); tw, th_, tl, tt = ink(txt, ft)
                d.text((fx_ + (fw_ - tw) // 2 - tl, fy_ + (fh_ - th_) // 2 - tt), txt, font=ft, fill=hx(fg if kind == "light" or kind == "glass" or kind == "paper" or kind == "sticky" or kind == "pink" else "#FFFFFF") + (255,))
                trect = (fx_ + (fw_ - tw) // 2 - 10, fy_ + (fh_ - th_) // 2 - 8, tw + 20, th_ + 16); tbg = ((50, 50, 60) if kind == "dark" else (250, 245, 247)) if p.get("field", True) else None
            else:
                ft = fit_font(p.get("rfont", "serifi"), txt, cw * .8, int(ch * .55)); tw, th_, tl, tt = ink(txt, ft)
                d.text((ox + (cw - tw) // 2 - tl, oy + (ch - th_) // 2 - tt), txt, font=ft, fill=hx(p.get("rcolor", "#D81B7A")) + (255,))
                trect = (ox + (cw - tw) // 2 - 10, oy + (ch - th_) // 2 - 8, tw + 20, th_ + 16); tbg = None
            if p.get("rot"): card = card.rotate(p["rot"], resample=Image.BICUBIC)
            if p.get("tape"):
                tp = Image.new("RGBA", (int(cw * .22), int(ch * .16)), hx(p["tape"]) + (200,)); card.alpha_composite(tp, (int(card.width / 2 - tp.width / 2), oy - tp.height // 2))
            self.sprites[key] = card; self.sprites[key + ("r",)] = (trect, tbg)
        sp = self.sprites[key]; age = max(0, t - c["s"]); slide = 0 if age > .25 else (1 - K.smoothstep(age / .25)) * 40
        x, y = self._place_box(cw, ch, p.get("anchor", "auto")); x = int(x - 60); y = int(y - 60 + slide)
        if p.get("at") == "right" and not tall: x = int(CW - cw - g.m * 2 - 60)
        self._put(ov, sp, x, y)
        txt = c["key"] if last else c["phrase"]
        (rx, ry, rw, rh), tbg = self.sprites[key + ("r",)]
        fillc = p.get("fill") or {"light": (255, 255, 255), "dark": (24, 24, 30), "glass": (255, 255, 255), "paper": (250, 244, 232), "sticky": (255, 228, 92), "pink": (255, 179, 209)}[p.get("kind", "light")]
        bgc = tbg or tuple(fillc[:3]); onfield = p.get("kind", "light") in ("light", "glass", "paper", "sticky", "pink")
        tcol = (p.get("fg", "#14141A") if (onfield and tbg) or (tbg is None and onfield) else "#FFFFFF") if tbg is None else (p.get("fg", "#14141A") if p.get("kind", "light") in ("light", "glass", "paper", "sticky", "pink") else "#FFFFFF")
        if last: tcol = p.get("rcolor", "#D81B7A")
        els.append({"id": "card_" + p["name"], "role": "card", "box": [x + int(rx), y + int(ry), int(rw), int(rh)], "text": txt, "fg": tcol, "bg": "#%02X%02X%02X" % tuple(bgc), "z": z})

    def p_bigword(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; tall = g.shape == "9:16"; age = max(0.0, t - c["s"])
        word = c["key"]; word = word.upper() if p.get("upper", True) else (word.lower() if p.get("lower") else word)
        zn = self.zone(); wide_w = (zn[2] - zn[0]) if not tall else CW * .9
        size = int(CH * p.get("size", .2)); f = F(p["font"], size)
        while ink(word, f)[0] * 1.12 > wide_w and f.size > 40: f = F(p["font"], f.size - 6)
        w, h, ox, oy = ink(word, f)
        if tall:
            cx = CW / 2; cy = min(g.head_top - h * .45, g.head_top * .62); cy = max(cy, g.m + h * .6 + CH * .06)
        else:
            cx = (zn[0] + zn[2]) / 2; cy = CH * p.get("cy", .5)
        punch = 1.15 - .15 * K.smoothstep(age / .22) if (p.get("punch", True) and age < .22) else 1.0
        sp = Image.new("RGBA", (int(w + 200), int(h + 200)), (0, 0, 0, 0)); d = ImageDraw.Draw(sp); px_, py_ = 100 - ox, 100 - oy
        if p.get("glow"):
            gl = glow_layer(sp.size, lambda dd: dd.text((px_, py_), word, font=f, fill=255), p["glow"], 16, 2.2); sp.alpha_composite(gl)
        if p.get("extrude"):
            for k in range(p["extrude"][1], 0, -2): d.text((px_ + k * .8, py_ + k * .9), word, font=f, fill=hx(p["extrude"][0]) + (255,))
        if p.get("shadow"): d.text((px_ + 6, py_ + 8), word, font=f, fill=(0, 0, 0, 90))
        if p.get("gradient"):
            m = Image.new("L", sp.size, 0); ImageDraw.Draw(m).text((px_, py_), word, font=f, fill=255)
            gr = np.zeros((sp.size[1], sp.size[0], 4), np.uint8); a_, b_ = np.array(hx(p["gradient"][0])), np.array(hx(p["gradient"][1]))
            tt = np.linspace(0, 1, sp.size[0])[None, :, None]; gr[..., :3] = (a_ * (1 - tt) + b_ * tt).astype(np.uint8); gr[..., 3] = np.asarray(m)
            sp.alpha_composite(Image.fromarray(gr))
        else:
            d.text((px_, py_), word, font=f, fill=hx(p["fill"]) + (int(p.get("alpha", 1) * 255),), stroke_width=p.get("stroke", 0), stroke_fill=hx(p["fill"]) + (255,))
        if p.get("rot"): sp = sp.rotate(p["rot"], resample=Image.BICUBIC, expand=True)
        if punch != 1.0: sp = sp.resize((int(sp.width * punch), int(sp.height * punch)), Image.LANCZOS)
        self._put(ov, sp, cx - sp.width / 2, cy - sp.height / 2)
        els.append({"id": "bigword", "role": "popup", "box": [int(cx - w * punch / 2) - 10, int(cy - h * punch / 2) - 10, int(w * punch) + 20, int(h * punch) + 20], "text": word, "fg": p.get("fill") or p["gradient"][0], "bg": p.get("on", "#000000"), "z": z})
        if p.get("label"):
            _ws = [R.clean(x["w"]) for x in c["words"]]; _k = [j for j, x in enumerate(_ws) if x.lower() == c["key"].lower()]
            _pre = [x for x in (_ws[max(0, _k[0] - 3):_k[0]] if _k else []) if x and x.lower() not in FILLERS][-2:]
            lab = (" ".join(_pre).upper() if _pre else "THE IDEA")
            fl = F("interb", int(CH * .034)); lab = lab[:18]; lw = tracked_w(lab, fl, .12); d2 = ImageDraw.Draw(ov); lx = cx - lw / 2; ly = cy - h / 2 * punch - CH * .06
            tracked(d2, (lx, ly - ink(lab, fl)[3]), lab, fl, hx(p.get("label_fg", "#FFFFFF")) + (255,), .12)
            els.append({"id": "bwlabel", "role": "label", "box": [int(lx) - 4, int(ly) - 4, int(lw) + 8, int(ink(lab, fl)[1]) + 8], "text": lab, "fg": p.get("label_fg", "#FFFFFF"), "bg": p.get("on", "#000000"), "z": z})

    def p_tag(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; i, c = idea if idea else (0, {"phrase": "", "key": "", "s": 0})
        txt = self._name(p["text"], i, c)
        if not txt: return
        if p.get("blink") and int(t * 2) % 2 == 1 and not p.get("blink_text_only"): pass
        size = int(CH * p.get("size", .022)); f = F(p.get("font", "interb"), size)
        padx, pady = int(size * .8), int(size * .5); tw = tracked_w(txt, f, .12) if p.get("spaced", True) else ink(txt, f)[0]
        bw, bh = int(tw + 2 * padx), int(ink("H", f)[1] + 2 * pady)
        zn = self.zone(); pos = p.get("pos", "tl")
        x = zn[0] if pos == "tl" else (CW - g.m * 1.6 - bw if pos == "tr" else (CW - bw) / 2)
        y = zn[1] - bh - int(CH * .012) if p.get("above_zone", True) else p.get("y", .05) * CH
        y = max(y, g.m * 1.2)
        card, (ox, oy) = K.rounded_card(bw, bh, bh // 2 if p.get("pill", True) else int(bh * .12), hx(p["bg"]) + (255,), shadow=(8, (0, 3), .18) if p.get("shadow", True) else None, pad=30, highlight=False)
        d = ImageDraw.Draw(card); tracked(d, (ox + padx, oy + pady - ink(txt, f)[3]), txt, f, hx(p["fg"]) + (255,), .12 if p.get("spaced", True) else 0)
        self._put(ov, card, x - ox, y - oy)
        els.append({"id": "tag_" + p.get("name", "t"), "role": "label", "box": [int(x), int(y), bw, bh], "text": txt, "fg": p["fg"], "bg": p["bg"], "z": z})

    def p_stat(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; zn = self.zone(); age = max(0, t - c["s"]); k = K.smoothstep(age / .7)
        num = f"{int(round((i + 1) * k)):02d}" if p.get("count", True) else f"{i + 1:02d}"; fcol = p.get("color", "#FFFFFF")
        size = int(CH * (.12 if g.shape == "9:16" else .17)); f = F(p.get("font", "inter"), size); w, h, ox, oy = ink("00", f)
        x0, y0 = self._place_box(int(w * 2.2), h + int(CH * .05))
        d = ImageDraw.Draw(ov); d.text((x0 - ox, y0 - oy), num, font=f, fill=hx(fcol) + (255,))
        d.rounded_rectangle([x0, y0 + h + 14, x0 + w * k, y0 + h + 22], 4, fill=hx(p.get("accent", "#FF2E93")) + (255,))
        bx = x0 + w + int(w * .35); bw_ = int(w * .22); maxh = h
        for j, hh in enumerate((.45, .75, .6, 1.0)):
            bh_ = int(maxh * hh * K.smoothstep((age - j * .08) / .5)); xx = bx + j * (bw_ + 10)
            if bh_ > 2: d.rounded_rectangle([xx, y0 + h - bh_, xx + bw_, y0 + h], 6, fill=hx(p.get("accent", "#FF2E93")) + (230,))
        lab = c["phrase"].upper(); fl = F("interb", int(CH * .026)); d.text((x0, y0 + h + 36), lab, font=fl, fill=hx("#C9C9D1") + (255,))
        els.append({"id": "stat", "role": "title", "box": [int(x0) - 4, int(y0) - 4, int(bx + 4 * (bw_ + 10) - x0) + 8, int(h + 36 + fl.size * 1.2) + 8], "text": num + " " + lab, "fg": fcol, "bg": p.get("on", "#000000"), "z": z})

    def p_ticker(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; bh = int(CH * .045)
        d = ImageDraw.Draw(ov); d.rectangle([0, CH - bh, CW, CH], fill=hx(p["bg"]) + (255,))
        f = F("interb", int(bh * .52)); phrases = [c["phrase"].upper() for c in self.ideas if c["s"] <= t] or ["LIVE"]
        s = "   ●   ".join(phrases) + "   ●   "; wtxt = ink(s, f)[0]; off = int((t * 90) % max(wtxt, 1))
        lay = Image.new("RGBA", (CW, bh), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        x = -off
        while x < CW: ld.text((x, (bh - ink(s, f)[1]) / 2 - ink(s, f)[3]), s, font=f, fill=hx(p["fg"]) + (255,)); x += wtxt
        ov.alpha_composite(lay, (0, CH - bh))
        els.append({"id": "ticker", "role": "decor", "kind": "ticker", "box": [0, CH - bh, CW, bh], "z": z})

    def p_chat(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CH = g.CH; zn = self.zone(); zw = zn[2] - zn[0]
        msgs = [("in", "how do I " + self.ideas[0]["phrase"].lower() + "?")] + [("out", self.ideas[j]["phrase"]) for j in range(max(0, i - 1), i + 1)]
        f = F("interb", int(CH * (.026 if g.shape == "9:16" else .034))); y = zn[1] + 4; d = ImageDraw.Draw(ov)
        for who, txt in msgs[-3:]:
            ln = wrap(txt, f, zw * .62, 2); bw = int(max(ink(l, f)[0] for l in ln) + f.size * 1.6); bh = int(len(ln) * f.size * 1.25 + f.size * .9)
            x = zn[0] if who == "in" else zn[2] - bw
            col = (229, 229, 234, 255) if who == "in" else hx(p.get("blue", "#0A84FF")) + (255,); tcol = (20, 20, 24, 255) if who == "in" else (255, 255, 255, 255)
            d.rounded_rectangle([x, y, x + bw, y + bh], int(f.size * .95), fill=col)
            for k, l in enumerate(ln): d.text((x + f.size * .8 - ink(l, f)[2], y + f.size * .45 + k * f.size * 1.25 - ink(l, f)[3]), l, font=f, fill=tcol)
            els.append({"id": f"msg{y}", "role": "bubble", "box": [int(x) + 6, int(y) + 6, bw - 12, bh - 12], "text": " ".join(ln), "fg": "#%02X%02X%02X" % tcol[:3], "bg": "#%02X%02X%02X" % col[:3], "z": z})
            y += bh + int(f.size * .4)
        if int(t * 3) % 2 == 0 and y + f.size * 2 < zn[3]:
            d.rounded_rectangle([zn[2] - f.size * 3.2, y, zn[2], y + f.size * 1.8], int(f.size * .9), fill=(229, 229, 234, 255))
            for k in range(3): d.ellipse([zn[2] - f.size * 2.6 + k * f.size * .8, y + f.size * .75, zn[2] - f.size * 2.6 + k * f.size * .8 + f.size * .3, y + f.size * 1.05], fill=(140, 140, 150, 255))

    def p_arc(self, ov, els, t, idea, p, z):
        if not idea: return
        if self.g.shape != "9:16": return self.p_title(ov, els, t, idea, {"font": p["font"], "color": p["fill"], "on": p.get("on", "#000000"), "size": .1, "src": "key", "lines": 1, "shadow": True, "align": "left"}, z)
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; word = c["key"]; age = max(0, t - c["s"])
        size = int(CH * .09); f = F(p["font"], size); n = len(word); cx = g.fcx if g.shape != "9:16" else CW / 2; R_ = max(g.face[2] * 1.1, 260); cy = g.head_top + R_ * .9
        span = min(math.radians(110), n * .22); d_ = Image.new("RGBA", ov.size, (0, 0, 0, 0))
        for k, ch in enumerate(word):
            th = -span / 2 + span * (k / max(1, n - 1)) if n > 1 else 0; prog = K.smoothstep((age - k * .05) / .18)
            if prog <= 0: continue
            lw, lh, ox, oy = ink(ch, f); sp = Image.new("RGBA", (int(lw + 40), int(lh + 40)), (0, 0, 0, 0)); ImageDraw.Draw(sp).text((20 - ox, 20 - oy), ch, font=f, fill=hx(p["fill"]) + (int(255 * prog),))
            sp = sp.rotate(-math.degrees(th), resample=Image.BICUBIC, expand=True)
            px = cx + R_ * math.sin(th) - sp.width / 2; py = cy - R_ * math.cos(th) - sp.height / 2 + (1 - prog) * 30
            self._put(d_, sp, px, py)
        ov.alpha_composite(d_)
        els.append({"id": "arc", "role": "popup", "box": [int(cx - R_ * math.sin(span / 2) - size * .4), int(cy - R_ - size * .6), int(2 * R_ * math.sin(span / 2) + size * .8), int(size * 1.4)], "text": word, "fg": p["fill"], "bg": p.get("on", "#0E3B44"), "z": z})

    def p_checklist(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CH = g.CH; zn = self.zone(); zw = zn[2] - zn[0]
        items = [self.ideas[j]["phrase"] for j in range(max(0, i - 2), i + 1)]
        f = F("interb", int(CH * (.026 if g.shape == "9:16" else .034))); rowh = int(f.size * 2.1); cw = int(zw * (.92 if g.shape == "9:16" else 1)); ch = rowh * len(items) + int(f.size * 1.4)
        ch = min(ch, int((zn[3] - zn[1]) * 1.0))
        card, (ox, oy) = K.rounded_card(cw, ch, int(f.size * 1.1), hx(p.get("fill", "#FFFFFF")) + (255 if p.get("kind") != "glass" else 170,), outline=(255, 255, 255, 190) if p.get("kind") == "glass" else None, outline_w=2 if p.get("kind") == "glass" else 0, shadow=(26, (0, 12), .2), pad=50)
        d = ImageDraw.Draw(card); y = oy + int(f.size * .7)
        for k, it in enumerate(items):
            done = k < len(items) - 1; col = hx(p.get("tick", "#FF2E93")) if done else (160, 160, 170)
            d.ellipse([ox + f.size * .7, y + rowh * .2, ox + f.size * .7 + rowh * .6, y + rowh * .2 + rowh * .6], fill=col + (255,))
            if done: d.line([ox + f.size * .7 + rowh * .15, y + rowh * .5, ox + f.size * .7 + rowh * .27, y + rowh * .62, ox + f.size * .7 + rowh * .46, y + rowh * .36], fill=(255, 255, 255, 255), width=max(3, int(f.size * .15)))
            ft = fit_font("interb", it, cw - f.size * 3.6, f.size); d.text((ox + f.size * 1.2 + rowh * .6, y + (rowh - ink(it, ft)[1]) / 2 - ink(it, ft)[3]), it, font=ft, fill=(20, 20, 24, 255) if done else (85, 85, 95, 255)); y += rowh
        x, y0 = self._place_box(cw, ch); self._put(ov, card, x - 50, y0 - 50)
        tw_ = max(ink(it, fit_font("interb", it, cw - f.size * 3.6, f.size))[0] for it in items); tx0 = int(x + f.size * 1.2 + rowh * .6 - 6)
        els.append({"id": "checklist", "role": "card", "box": [tx0, int(y0 + f.size * .7), int(tw_ + 12), int(rowh * len(items))], "text": " ".join(items), "fg": "#14141A", "bg": "#FFFFFF", "z": z})

    def p_projection(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; zn = self.zone(); zw = zn[2] - zn[0]
        cw = int(zw * .96); ch = int(min((zn[3] - zn[1]), CH * (.22 if g.shape == "9:16" else .34)))
        f = F("inter", int(ch * .2)); lines = [c["phrase"]] + [self.ideas[j]["phrase"] for j in range(max(0, i - 2), i)]
        card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
        d.rounded_rectangle([0, 0, cw - 1, ch - 1], int(ch * .08), fill=(30, 40, 60, 235), outline=(150, 190, 255, 255), width=3)
        fh = F("interb", int(ch * .1)); d.text((cw * .05, ch * .08), "SEARCH", font=fh, fill=(130, 190, 255, 255))
        ft = fit_font("inter", c["phrase"], cw * .86, int(ch * .26)); d.text((cw * .05, ch * .3), c["phrase"], font=ft, fill=(255, 255, 255, 255))
        d.rounded_rectangle([cw * .05, ch * .72, cw * .05 + cw * .5 * K.smoothstep((t - c["s"]) / .6), ch * .78], 4, fill=(120, 190, 255, 255))
        for y in range(0, ch, 6): d.line([0, y, cw, y], fill=(0, 0, 0, 40))
        card = card.rotate(p.get("rot", 2.5), resample=Image.BICUBIC, expand=True)
        x, y0 = self._place_box(cw, ch)
        beam = glow_layer(ov.size, lambda dd: dd.polygon([(zn[0] - 40, 0), (zn[2] + 40, 0), (zn[2] + 80, zn[3]), (zn[0] - 80, zn[3])], fill=70), "#7FB8FF", 40, .8)
        ov.alpha_composite(beam); self._put(ov, card, x, y0)
        els.append({"id": "proj", "role": "card", "box": [int(x + cw * .08), int(y0 + ch * .22), int(cw * .84), int(ch * .6)], "text": c["phrase"], "fg": "#FFFFFF", "bg": "#1E283C", "z": z})

    def p_notes(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CH = g.CH; zn = self.zone(); zw = zn[2] - zn[0]
        items = [(j, self.ideas[j]["phrase"]) for j in range(max(0, i - 1), i + 1)]
        nw = int(zw * (.5 if g.shape == "9:16" else .8)); nh = int(min((zn[3] - zn[1]) * (1 if g.shape == "9:16" else .46), CH * .2))
        for k, (j, txt) in enumerate(items):
            col = p["colors"][j % len(p["colors"])]; rot = (-6, 5)[j % 2]; age = max(0, t - self.ideas[j]["s"]); slap = 1.0 if age > .15 else .9 + .1 * K.smoothstep(age / .15)
            card, (ox, oy) = K.rounded_card(nw, nh, int(nh * .06), hx(col) + (255,), shadow=(14, (0, 8), .25), pad=40, highlight=False)
            d = ImageDraw.Draw(card); ft = F(p.get("font", "serifi"), int(nh * .34)); lns = wrap(txt, ft, nw * .84, 2)
            while max(ink(l_, ft)[0] for l_ in lns) > nw * .84 and ft.size > 14: ft = F(p.get("font", "serifi"), ft.size - 2); lns = wrap(txt, ft, nw * .84, 2)
            lh_ = int(ft.size * 1.15); y_ = oy + (nh - lh_ * len(lns)) / 2
            for l_ in lns: d.text((ox + (nw - ink(l_, ft)[0]) / 2 - ink(l_, ft)[2], y_ - ink(l_, ft)[3] + (lh_ - ink(l_, ft)[1]) / 2), l_, font=ft, fill=hx(p.get("ink", "#2B2420")) + (255,)); y_ += lh_
            tp = Image.new("RGBA", (int(nw * .3), int(nh * .16)), (255, 255, 255, 170)); card.alpha_composite(tp, (int(card.width / 2 - tp.width / 2), oy - tp.height // 2))
            card = card.rotate(rot, resample=Image.BICUBIC, expand=True)
            if slap != 1: card = card.resize((int(card.width * slap), int(card.height * slap)), Image.LANCZOS)
            if g.shape == "9:16": x = zn[0] + k * (zw - nw) + (0 if k == 0 else 0); y = zn[1] + k * nh * .45
            else: x = zn[0]; y = zn[1] + k * (nh + 30)
            self._put(ov, card, x - 40, y - 40)
            els.append({"id": f"note{k}", "role": "card", "box": [int(x + nw * .1), int(y + nh * .1), int(nw * .8), int(nh * .8)], "text": txt, "fg": p.get("ink", "#2B2420"), "bg": col, "z": z})

    def p_progress(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; d = ImageDraw.Draw(ov)
        if p.get("kind") == "story":
            n = max(len(self.ideas), 1); y = int(CH * .028); gap = 8; w = (CW - 2 * g.m - gap * (n - 1)) / n
            for j in range(n):
                done = self.ideas[j]["e"] < t; cur = self.ideas[j]["s"] <= t <= self.ideas[j]["e"]
                fr = 1.0 if done else (min(1, (t - self.ideas[j]["s"]) / max(.1, self.ideas[j]["e"] - self.ideas[j]["s"])) if cur else 0)
                x = g.m + j * (w + gap); d.rounded_rectangle([x, y, x + w, y + 8], 4, fill=(255, 255, 255, 90)); d.rounded_rectangle([x, y, x + w * fr, y + 8], 4, fill=(255, 255, 255, 255))
            els.append({"id": "story", "role": "decor", "kind": "progress", "box": [g.m, y, CW - 2 * g.m, 8], "z": z})
        else:
            y = int(CH * .955); w = CW - 2 * int(g.m * 1.6); x = int(g.m * 1.6); fr = min(1, t / max(self.dur, 1))
            d.rounded_rectangle([x, y, x + w, y + 12], 6, fill=(255, 255, 255, 110)); d.rounded_rectangle([x, y, x + w * fr, y + 12], 6, fill=(255, 255, 255, 255)); d.ellipse([x + w * fr - 14, y - 8, x + w * fr + 14, y + 20], fill=(255, 255, 255, 255))
            els.append({"id": "slider", "role": "decor", "kind": "progress", "box": [x, y - 8, w, 28], "z": z})

    def p_frame(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; d = ImageDraw.Draw(ov); m = int(CW * p.get("inset", .02)); col = hx(p["color"])
        gl = glow_layer(ov.size, lambda dd: dd.rounded_rectangle([m, m, CW - m, CH - m], 40, outline=255, width=8), p["color"], 12, 1.6); ov.alpha_composite(gl)
        d.rounded_rectangle([m, m, CW - m, CH - m], 40, outline=col + (255,), width=5)
        for nm, bx in (("t", [m, m, CW - 2 * m, 6]), ("b", [m, CH - m - 6, CW - 2 * m, 6]), ("l", [m, m, 6, CH - 2 * m]), ("r", [CW - m - 6, m, 6, CH - 2 * m])):
            els.append({"id": "frame_" + nm, "role": "decor", "kind": "frame", "box": bx, "z": z})

    def p_rule(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; d = ImageDraw.Draw(ov); y = int(CH * p.get("y", .075)); x0 = int(g.m * 1.6); x1 = CW - x0
        d.line([x0, y, x1, y], fill=hx(p.get("color", "#111111")) + (255,), width=3)
        txt = p["text"]; f = F("interb", int(CH * .02)); tracked(d, (x0, y + 10 - ink(txt, f)[3]), txt, f, hx(p.get("color", "#111111")) + (255,), .12)
        els.append({"id": "rule", "role": "label", "box": [x0, y + 6, int(tracked_w(txt, f, .12)), int(ink(txt, f)[1]) + 12], "text": txt, "fg": p.get("color", "#111111"), "bg": p.get("on", "#F4EFE6"), "z": z})

    def p_ghost(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; word = c["key"].upper() if p.get("upper", True) else c["key"]
        f = F(p["font"], int(CH * p.get("size", .26)))
        while ink(word, f)[0] > CW * .98 and f.size > 40: f = F(p["font"], f.size - 8)
        w, h, ox, oy = ink(word, f); cx = CW / 2; cy = CH * p.get("cy", .5)
        lay = Image.new("RGBA", ov.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).text((cx - w / 2 - ox, cy - h / 2 - oy), word, font=f, fill=hx(p["color"]) + (int(255 * p.get("alpha", .1)),))
        ov.alpha_composite(lay)
        els.append({"id": "ghost", "role": "decor", "kind": "light", "box": [int(cx - w / 2), int(cy - h / 2), int(w), int(h)], "z": z})

    def p_titlew(self, ov, els, t, idea, p, z):
        if self.g.shape == "9:16": return
        return self.p_title(ov, els, t, idea, {"font": "interb", "color": "#14141A", "on": "#E8E2DA", "size": .05, "src": "phrase", "lines": 2, "align": "left"}, z)

    def p_strip(self, ov, els, t, idea, p, z):
        g = self.g; CW, CH = g.CW, g.CH; w = int(CW * .012) + 4
        gl = glow_layer(ov.size, lambda dd: dd.rectangle([CW - w, 0, CW, CH], fill=255), p["color"], 14, 1.6); ov.alpha_composite(gl)
        ImageDraw.Draw(ov).rectangle([CW - w, 0, CW, CH], fill=hx(p["color"]) + (255,))
        els.append({"id": "strip", "role": "decor", "kind": "light", "box": [CW - w, 0, w, CH], "z": z})

    def _pw(self, idea):
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; word = c["key"]
        f = F("serifi", int(CH * (.2 if g.shape == "9:16" else .3))); zn = self.zone(); maxw = (CW * .92) if g.shape == "9:16" else (zn[2] - zn[0])
        while ink(word, f)[0] > maxw and f.size > 40: f = F("serifi", f.size - 6)
        w, h, ox, oy = ink(word, f)
        if g.shape == "9:16": cx = CW / 2; cy = max(g.head_top - h * .62, g.m + h * .6 + CH * .04)
        else: cx = (zn[0] + zn[2]) / 2; cy = CH * .30
        return word, f, cx, cy, w, h, ox, oy

    def p_popword(self, ov, els, t, idea, p, z):
        if not idea: return
        i, c = idea; age = max(0.0, t - c["s"]); word, f, cx, cy, w, h, ox, oy = self._pw(idea)
        sc = .82 + .18 * K.smoothstep(age / .2); 
        sp = Image.new("RGBA", (int(w + 120), int(h + 120)), (0, 0, 0, 0)); ImageDraw.Draw(sp).text((60 - ox, 60 - oy), word, font=f, fill=(14, 12, 16, 255), stroke_width=int(f.size * .035), stroke_fill=(14, 12, 16, 255))
        if sc != 1: sp = sp.resize((int(sp.width * sc), int(sp.height * sc)), Image.LANCZOS)
        self._put(ov, sp, cx - sp.width / 2, cy - sp.height / 2)
        els.append({"id": "popword", "role": "popup", "box": [int(cx - w * sc / 2), int(cy - h * sc / 2), int(w * sc), int(h * sc)], "text": word, "fg": "#0E0C10", "bg": "#E8E2DA", "z": "behind"})

    def p_outline_over(self, ov, alpha_c, t, idea, p):
        if not idea: return
        i, c = idea; g = self.g; CW, CH = g.CW, g.CH; word = c["key"]
        f = F("serifi", int(CH * .2));
        while ink(word, f)[0] > CW * .92 and f.size > 40: f = F("serifi", f.size - 6)
        w, h, ox, oy = ink(word, f); cx = CW / 2; cy = g.chin + h * .55 + g.face[3] * .1; cy = min(cy, CH * .70)
        layer = Image.new("L", ov.size, 0); ImageDraw.Draw(layer).text((cx - w / 2 - ox, cy - h / 2 - oy), word, font=f, fill=255, stroke_width=3)
        body = (alpha_c > 127).astype(np.uint8) * 255
        body[: int(g.chin + g.face[3] * .15)] = 0
        edge = np.asarray(layer).astype(np.float32) / 255
        out = np.zeros((CH, CW, 4), np.uint8)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)); inner = cv2.erode(np.asarray(layer), k)
        outline = np.clip(np.asarray(layer).astype(np.int16) - inner.astype(np.int16), 0, 255).astype(np.uint8)
        out[..., :3] = 255; out[..., 3] = np.where(body > 0, outline, 0); ov.alpha_composite(Image.fromarray(out))
        self.cache["pw"] = (word, f, cx, cy, w, h, ox, oy)

    # ---------- tiles ----------
    def video_tile(self, canvas, rect, radius, border=None, bw=0, headonly=False, shadow=True, zoom=None, cyf=None):
        """Her real video, face-centred, in a rounded rectangle."""
        x0, y0, x1, y1 = [int(v) for v in rect]; w, h = x1 - x0, y1 - y0; src = self.cur_src; H, W = src.shape[:2]
        fx, fy, fw, fh = [float(v) for v in (self.live_src or self.face)]
        ch_ = fh * (zoom or (1.8 if headonly else 2.3)); ch_ = min(ch_, H)
        cw_ = ch_ * w / h
        if cw_ > W: cw_ = W; ch_ = cw_ * h / w
        cx = fx + fw / 2; cy = fy + fh * (cyf or (.85 if headonly else 1.2))
        sx0 = int(np.clip(cx - cw_ / 2, 0, max(W - cw_, 0))); sy0 = int(np.clip(cy - ch_ / 2, 0, max(H - ch_, 0)))
        crop = src[sy0:sy0 + int(ch_), sx0:sx0 + int(cw_)]; self.tile_scale = (w / max(1, crop.shape[1]), h / max(1, crop.shape[0])); crop = cv2.resize(crop, (w, h), interpolation=cv2.INTER_AREA if cw_ > w else cv2.INTER_LINEAR)
        spr = Image.fromarray(crop).convert("RGBA"); m = Image.new("L", (w * 3, h * 3), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], radius * 3, fill=255); m = m.resize((w, h), Image.LANCZOS); spr.putalpha(m)
        if shadow:
            sh = _shadow(w, h, radius); canvas.alpha_composite(sh, (x0 - 60, y0 - 60 + 14))
        canvas.alpha_composite(spr, (x0, y0))
        if border:
            d = ImageDraw.Draw(canvas); d.rounded_rectangle([x0, y0, x1, y1], radius, outline=hx(border) + (255,), width=bw)

    def tile_cap_pos(self, pw, ph):
        r = self.tile_rect; return ((r[0] + r[2]) / 2, r[3] - ph - (r[3] - r[1]) * .03)

    def compose_tile(self, rgb_c, t):
        from style_tiles import compose_tile
        return compose_tile(self, t)


def _shadow(w, h, radius):
    m = Image.new("L", (w + 120, h + 120), 0); ImageDraw.Draw(m).rounded_rectangle([60, 60, 60 + w, 60 + h], radius, fill=255)
    m = m.filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * .28)); o = Image.new("RGBA", m.size, (0, 0, 0, 0)); o.putalpha(m); return o
