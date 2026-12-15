"""Drawing kit for the fixed style renderer (premium look: soft shadows, layered glows, anti-aliased shapes,
real text measuring). Pillow + numpy only, fonts from tools/fonts/. Everything is drawn 3x then reduced so edges are smooth."""
import os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
SS = 3  # supersampling factor for shapes

_font_cache = {}


def font(name, size, variation=None):
    """name: file in tools/fonts (without .ttf). variation: e.g. 'ExtraBold' for variable fonts."""
    key = (name, int(size), variation)
    if key in _font_cache:
        return _font_cache[key]
    f = ImageFont.truetype(os.path.join(FONTS, name + ".ttf"), int(size))
    if variation:
        try:
            f.set_variation_by_name(variation)
        except Exception:
            try:
                axes = f.get_variation_axes()
                f.set_variation_by_axes([a["maximum"] if variation in ("Black", "ExtraBold", "Heavy") else a["default"] for a in axes])
            except Exception:
                pass
    _font_cache[key] = f
    return f


def hex2rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def text_size(txt, f, stroke=0):
    l, t, r, b = f.getbbox(txt, stroke_width=stroke)
    return r - l, b - t, l, t


def ink_box(txt, f):
    """Real ink size of a line of text (width, height, offset x, offset y)."""
    l, t, r, b = f.getbbox(txt)
    return r - l, b - t, l, t


# ---------------- backgrounds and light ----------------
def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def gradient_bg(W, H, top, bottom):
    t = np.linspace(0, 1, H)[:, None, None]
    a, b = np.array(hex2rgb(top), float), np.array(hex2rgb(bottom), float)
    return np.repeat((a * (1 - t) + b * t), W, axis=1)


def add_radial(img, cx, cy, radius, color, strength=1.0, power=1.6, squash=1.0):
    """Layered radial light with smooth falloff (no hard edges). img is float HxWx3."""
    H, W = img.shape[:2]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - cx) / radius) ** 2 + (((y - cy) / squash) / radius) ** 2)
    a = (1 - smoothstep(d)) ** power * strength
    c = np.array(hex2rgb(color), np.float32)
    img += (c - img) * a[..., None]
    return img


def vignette(img, amount=0.18):
    H, W = img.shape[:2]
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W * .75)) ** 2 + ((y - H / 2) / (H * .75)) ** 2)
    return img * (1 - amount * smoothstep(d))[..., None]


def grain(img, amount=1.6, seed=7):
    rng = np.random.default_rng(seed)
    return img + rng.normal(0, amount, img.shape[:2])[..., None]


def finish(img):
    return np.clip(img, 0, 255).astype(np.uint8)


# ---------------- shapes (anti-aliased) ----------------
def _shadow_of(alpha_img, blur, offset, opacity, color=(0, 0, 0)):
    """alpha_img: 'L' image. Returns RGBA soft shadow."""
    sh = Image.new("L", alpha_img.size, 0)
    sh.paste(alpha_img, offset)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    sh = sh.point(lambda v: int(v * opacity))
    out = Image.new("RGBA", alpha_img.size, color + (0,))
    out.putalpha(sh)
    return out


def rounded_card(w, h, radius, fill, outline=None, outline_w=0, shadow=(26, (0, 14), 0.22), pad=60, highlight=True):
    """Returns (RGBA image with room for the shadow, (ox, oy) = where the card's top-left sits inside it)."""
    W, H = w + 2 * pad, h + 2 * pad
    big = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    mask = Image.new("L", big.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([pad * SS, pad * SS, (pad + w) * SS - 1, (pad + h) * SS - 1], radius * SS, fill=255)
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    if shadow:
        blur, off, op = shadow
        out = Image.alpha_composite(out, _shadow_of(mask, blur * SS, (off[0] * SS, off[1] * SS), op))
    card = Image.new("RGBA", big.size, fill if len(fill) == 4 else fill + (255,))
    card.putalpha(Image.composite(Image.new("L", big.size, fill[3] if len(fill) == 4 else 255), Image.new("L", big.size, 0), mask))
    out = Image.alpha_composite(out, card)
    d = ImageDraw.Draw(out)
    if outline and outline_w:
        d.rounded_rectangle([pad * SS, pad * SS, (pad + w) * SS - 1, (pad + h) * SS - 1], radius * SS, outline=outline, width=outline_w * SS)
    if highlight:  # 1 px inner highlight along the top edge
        d.rounded_rectangle([pad * SS + SS, pad * SS + SS, (pad + w) * SS - SS - 1, (pad + h) * SS - SS - 1], max(radius - 1, 1) * SS,
                            outline=(255, 255, 255, 70), width=SS)
    return out.resize((W, H), Image.LANCZOS), (pad, pad)


def draw_text(img, xy, txt, f, fill, stroke=0, stroke_fill=None, anchor="la"):
    d = ImageDraw.Draw(img)
    d.text(xy, txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill, anchor=anchor)


def paste_center(layer, sprite, cx, cy):
    x, y = int(cx - sprite.width / 2), int(cy - sprite.height / 2)
    layer.alpha_composite(sprite, (x, y)) if x >= 0 and y >= 0 and x + sprite.width <= layer.width and y + sprite.height <= layer.height else _clip_paste(layer, sprite, x, y)
    return x, y


def _clip_paste(layer, sprite, x, y):
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + sprite.width, layer.width), min(y + sprite.height, layer.height)
    if x1 <= x0 or y1 <= y0:
        return
    layer.alpha_composite(sprite.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


# ---------------- captions ----------------
def caption_sprite(words, f_main, f_key, fg, key_fg, bg, key_idx=None, padx=42, pady=26, radius=None, border=None, shadow=True, key_scale=1.12):
    """One-line pill that hugs the words. words: list[str]. Key word(s) use f_key and key_fg.
    Returns (RGBA sprite, inner box (x, y, w, h) of the pill inside the sprite)."""
    parts = []
    for i, w in enumerate(words):
        isk = key_idx is not None and i in key_idx
        parts.append((w, f_key if isk else f_main, key_fg if isk else fg))
    gap = int(f_main.size * 0.28)
    # measure real ink
    widths, tops, bottoms = [], [], []
    for w, f, c in parts:
        l, t, r, b = f.getbbox(w)
        widths.append(r - l); tops.append(t); bottoms.append(b)
    tw = sum(widths) + gap * (len(parts) - 1)
    top, bot = min(tops), max(bottoms)
    th = bot - top
    pw, ph = tw + 2 * padx, th + 2 * pady
    radius = radius if radius is not None else ph // 2
    card, (ox, oy) = rounded_card(pw, ph, radius, bg, outline=border, outline_w=2 if border else 0,
                                  shadow=(18, (0, 8), 0.28) if shadow else None, pad=40, highlight=False)
    d = ImageDraw.Draw(card)
    x = ox + padx
    for (w, f, c), wd in zip(parts, widths):
        l = f.getbbox(w)[0]
        d.text((x - l, oy + pady - top), w, font=f, fill=c)
        x += wd + gap
    return card, (ox, oy, pw, ph)


# ---------------- person ----------------
def rim_light(alpha, color, strength=0.55, radius=9, one_side=True):
    """Soft coloured light hugging the person's outline. alpha: HxW uint8. Returns HxWx4 float (rgb, a 0..1)."""
    import cv2
    a = alpha.astype(np.float32) / 255.0
    glow = cv2.GaussianBlur(a, (0, 0), radius) * (1 - a)
    out = np.zeros(a.shape + (4,), np.float32)
    out[..., :3] = np.array(hex2rgb(color), np.float32)
    out[..., 3] = np.clip(glow * strength * 2.2, 0, 1)
    return out


def alpha_over(base_rgb, layer_rgba):
    """base float HxWx3; layer uint8 or float RGBA (HxWx4)."""
    L = layer_rgba.astype(np.float32)
    a = L[..., 3:4] / (255.0 if layer_rgba.dtype == np.uint8 else 1.0)
    rgb = L[..., :3]
    return base_rgb * (1 - a) + rgb * a
