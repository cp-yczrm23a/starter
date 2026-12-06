#!/usr/bin/env python3
"""Photo-led carousel covers: the person's picture is placed automatically, text never touches the face.
  carousel_photo.py <look> <photo> <out_cover.jpg> --title "..." [--kicker "..."] --accent #hex
        [--name N] [--handle @h] [--avatar photo]
Looks:  star      = you cut out, big headline behind you, on your brand colour (the viral creator cover)
        portrait  = your photo on top, headline on a clean card below
        full      = your photo fills the slide, headline on a soft shade at the bottom
Prints PHOTO OK, or PHOTO FAIL and plain reasons (photo too small, face not found, face too big, text would hide too much).
Uses the slide engine's fonts and text fitting (tools/carousel_engine)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "carousel_engine"))
sys.path.insert(0, os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts"))
import render_carousel as rc

S, W, H = rc.S, rc.W, 1350
SIDE = rc.SIDE
BW = W - 2 * SIDE
PROBLEMS = []
NOTES = []
BGMODE = "auto"
ACCENT = (214, 0, 180)


def lum(c): return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
def hexrgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def on(c): return (255, 255, 255) if lum(c) < 150 else (20, 18, 18)


def load(path):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if min(im.size) < 700:
        PROBLEMS.append(f"the photo is small ({im.width}x{im.height}); send a bigger one so it stays sharp")
    if max(im.size) > 1800:
        im.thumbnail((1800, 1800), Image.LANCZOS)
    return im


def face_of(im):
    import cv2
    gray = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
    casc = cv2.CascadeClassifier(os.path.join(HERE, "haarcascade_frontalface_default.xml"))
    fs = casc.detectMultiScale(gray, 1.1, 5, minSize=(max(24, gray.shape[1] // 14),) * 2)
    if len(fs) == 0:                                    # turned head: try the mirrored picture
        fs = casc.detectMultiScale(cv2.flip(gray, 1), 1.1, 4, minSize=(max(24, gray.shape[1] // 14),) * 2)
        fs = [(gray.shape[1] - x - w, y, w, h) for x, y, w, h in fs]
    if len(fs) == 0:
        return head_from_person(im)
    return max(fs, key=lambda b: b[2] * b[3])          # x, y, w, h


def other_people(im):
    """How many clear faces are in the picture (a second face means the cover is not just you)."""
    import cv2
    g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
    casc = cv2.CascadeClassifier(os.path.join(HERE, "haarcascade_frontalface_default.xml"))
    fs = casc.detectMultiScale(g, 1.1, 6, minSize=(max(30, g.shape[1] // 16),) * 2)
    return len(fs)


def head_from_person(im):
    """Side-on or tilted head: find the person with the cutout model and estimate the head box from the top of the body."""
    import cv2
    from matte import MatteStream
    bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    st = MatteStream(level=1)
    for _ in range(3):
        a, _, _ = st.next(bgr)
    st.close()
    m = a > 128
    rows = np.where(m.sum(axis=1) > im.width * 0.03)[0]
    if len(rows) < 20:
        return None
    top, bot = rows[0], rows[-1]; ph = bot - top
    band = m[top:top + max(6, int(ph * 0.12))]
    xs = np.where(band.any(axis=0))[0]
    if not len(xs):
        return None
    cx = float(xs.mean()); hh = ph * 0.2
    return (int(cx - hh * 0.4), int(top), int(hh * 0.8), int(hh))


def person_alpha(im, level=4, with_rgb=False):
    """Alpha mask (0-255) for the person, same size as im. Small photos are enlarged first so the edge is smoother."""
    import cv2
    from matte import MatteStream
    sc = 2 if min(im.size) < 1000 else 1
    big = im.resize((im.width * sc, im.height * sc), Image.LANCZOS) if sc > 1 else im
    bgr = cv2.cvtColor(np.array(big), cv2.COLOR_RGB2BGR)
    st = MatteStream(level=level)
    for _ in range(4):
        a, _, _ = st.next(bgr)
    st.close()
    if sc > 1:
        a = cv2.resize(a, im.size, interpolation=cv2.INTER_AREA)
    hard = tidy(a); face = face_of(im)
    try:
        a, prgb = matte_person(im, hard, face)
    except Exception:                                   # matting library missing: use the colour-based cleaner
        a, prgb = scrub(np.array(im), hard, face)
    return (a, prgb) if with_rgb else a


def face_skin_mask(im, hard, face):
    """Pixels in YOUR skin tone that are joined to the middle of your face (a bit smoothed). These are never made see-through."""
    import cv2
    H, W = hard.shape[:2]; out = np.zeros((H, W), bool)
    if face is None: return out
    fx, fy, fw, fh = face
    lab0 = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2LAB).astype(np.float32)
    patch = lab0[int(fy + fh * 0.35):int(fy + fh * 0.8), int(fx + fw * 0.25):int(fx + fw * 0.75)].reshape(-1, 3)
    if not len(patch): return out
    sk = np.median(patch, axis=0)
    near = (np.linalg.norm(lab0 - sk[None, None, :], axis=2) < 50) & (lab0[:, :, 1] > 133) & (lab0[:, :, 2] > 128)
    near = cv2.morphologyEx(near.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n_, cc_, st_, _ = cv2.connectedComponentsWithStats(near, connectivity=8)
    cy, cx = int(fy + fh * 0.6), int(fx + fw * 0.5)
    lab_c = cc_[min(cy, H - 1), min(cx, W - 1)]
    if lab_c == 0: return out
    comp = (cc_ == lab_c).astype(np.uint8)
    kk = max(9, int(31 * W / 1600)) | 1
    comp = cv2.morphologyEx(comp, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kk, kk)))
    # paler skin at the temple (it reflects the sky) is still skin: grow outward a short way, step by step, into slightly looser skin tones.
    # Sky is clearly less red/yellow (a about 124, b about 110), so it is not picked up, and nothing far from the face is.
    loose = (lab0[:, :, 1] > 130) & (lab0[:, :, 2] > 120) & (np.linalg.norm(lab0 - sk[None, None, :], axis=2) < 70)
    cap = cv2.dilate((hard > 100).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(3, int(5 * W / 1600))) > 0
    for _ in range(max(10, int(30 * W / 1600))):
        comp = np.where(cv2.dilate(comp, np.ones((3, 3), np.uint8)) > 0, (loose & cap) | (comp > 0), False).astype(np.uint8)
    return (comp > 0) & (cv2.dilate((hard > 100).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(10, int(40 * W / 1600))) > 0)


def matte_person(im, hard, face, work=1400):
    """Real alpha matting. The model's hard mask says where you surely are and surely are not; only a thin band at the edge is
    undecided (wide around the hair, narrow on clothes). Closed-form matting works out, for every undecided pixel, how much is you
    and how much is old background, and it re-paints your pixels with colours that have the old background taken out.
    So see-through hair shows the NEW colour, and clothes stay solid."""
    import cv2
    from pymatting import estimate_alpha_cf, estimate_foreground_ml
    W, H = im.size; sc = min(1.0, work / max(W, H))
    sm = im.resize((max(8, int(W * sc)), max(8, int(H * sc))), Image.LANCZOS); rgb = np.asarray(sm, np.float64) / 255
    h = cv2.resize(hard, sm.size, interpolation=cv2.INTER_AREA)
    ker = lambda px: np.ones((int(px) * 2 + 1, int(px) * 2 + 1), np.uint8)
    lab_s = cv2.cvtColor(np.asarray(sm), cv2.COLOR_RGB2LAB).astype(np.float32)
    skinlike = (lab_s[:, :, 1] > 133) & (lab_s[:, :, 2] > 128)
    hz = hair_zone((sm.height, sm.width), tuple(int(v * sc) for v in face)) if face is not None else np.zeros(h.shape, bool)
    # HAIR: flyaway curls reach far past the model's mask, so the undecided band is wide there, and only DARK pixels (or skin) are trusted as "surely you".
    sure_hair = (h > 235) & ((lab_s[:, :, 0] < 85) | skinlike)
    wide_fg = cv2.erode(sure_hair.astype(np.uint8), ker(max(2, 6 * sc)))
    wide_bg = 1 - cv2.dilate((h > 12).astype(np.uint8), ker(max(4, 70 * sc)))
    # CLOTHES: the mask is good, so the band is narrow
    nar_fg = cv2.erode((h > 235).astype(np.uint8), ker(2)); nar_bg = 1 - cv2.dilate((h > 12).astype(np.uint8), ker(3))
    tri_w = np.full(h.shape, 0.5); tri_w[wide_fg > 0] = 1; tri_w[wide_bg > 0] = 0
    tri_n = np.full(h.shape, 0.5); tri_n[nar_fg > 0] = 1; tri_n[nar_bg > 0] = 0
    hzs = cv2.dilate(hz.astype(np.uint8), ker(8 * sc)) > 0
    tri = np.where(hzs, tri_w, tri_n)
    tri[(hz == 0) & (h > 235) & (nar_fg > 0)] = 1
    alpha = estimate_alpha_cf(rgb, tri)
    fgc = estimate_foreground_ml(rgb, alpha)
    a = cv2.resize(alpha.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    f = cv2.resize(fgc.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    a8 = (a * 255).astype(np.uint8); f8 = (f * 255).astype(np.uint8)
    # leftover sky/wall seen through hair: pixels whose cleaned colour still equals the old background next to them go
    hz_full = cv2.resize(hz.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
    d, den, lab, s_ = _bg_distance(f8, a8)
    lightish = lab[:, :, 0] > 90
    gone = hz_full & (a8 > 0) & (a8 < 250) & (d < 26) & lightish & (den > 0.01)
    face_skin = face_skin_mask(im, hard, face)
    # light, colourless specks inside the hair are sky or road seen between curls, never hair (hair is dark): fade them out
    lab_o = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2LAB).astype(np.float32)
    skin_o = (lab_o[:, :, 1] > 133) & (lab_o[:, :, 2] > 128)
    Lmax = np.maximum(lab_o[:, :, 0], cv2.cvtColor(f8, cv2.COLOR_RGB2LAB)[:, :, 0].astype(np.float32))
    lightspeck = hz_full & ~(cv2.dilate((skin_o | face_skin).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=3) > 0)
    fade = np.clip((135 - Lmax) / 30.0, 0, 1)
    a8 = np.where(lightspeck, (a8 * fade).astype(np.uint8), a8)
    a8 = np.where(gone, (a8 * np.clip((d - 10) / 16, 0, 1)).astype(np.uint8), a8)
    a8 = np.where(face_skin, 255, a8).astype(np.uint8); f8 = np.where(face_skin[:, :, None], np.array(im), f8).astype(np.uint8)
    # enclosed see-through holes that are NOT the colour of the old wall (a sliver of forehead, an eye, shirt dots) are part of you: close them
    d2, den2_, lab2, _s = _bg_distance(np.array(im), a8)
    inv = (a8 < 128).astype(np.uint8)
    n, cc, st, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    area = max(1, int((a8 >= 128).sum()))
    for k in range(1, n):
        x, y, w, h_, ar = st[k]
        if x == 0 or y == 0 or x + w >= W or y + h_ >= H or ar > 0.012 * area: continue
        m = cc == k
        if float(np.median(d2[m])) > 22:
            a8[m] = 255; f8[m] = np.array(im)[m]
    # deep inside the model's outline, anything that is dark or not wall-coloured is you (skin, hair, clothes): never see-through
    # (stops thin pink stripes where the hairline meets the forehead). Light specks (sky between curls) are left to fade.
    k = max(5, int(round(10 * W / 1600)))
    deep = cv2.erode((hard > 128).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))) > 0
    solid = deep & (a8 < 255) & (d2 > 22) & ~(hz_full & (Lmax > 135))
    a8 = np.where(solid, 255, a8).astype(np.uint8); f8 = np.where(solid[:, :, None], np.array(im), f8).astype(np.uint8)
    # the forehead and temple are round: a dent bitten into them (pale skin that looked like sky) is filled by shape.
    # Only the face-side area is touched, never the curls.
    if face is not None:
        fx, fy, fw, fh = face
        reg = np.zeros((H, W), bool)
        reg[max(0, int(fy - 0.25 * fh)):int(fy + 0.7 * fh), max(0, int(fx - 0.35 * fw)):int(fx + 0.5 * fw)] = True
        kc = max(15, int(round(0.2 * fw))) | 1
        pad = kc
        base = np.pad((a8 >= 128).astype(np.uint8), pad)
        clo = cv2.morphologyEx(base, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kc, kc)))[pad:-pad, pad:-pad] > 0
        dent = clo & (a8 < 128) & reg & (lab_o[:, :, 1] > 130) & (lab_o[:, :, 2] > 118) & (cv2.dilate((hard > 100).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=max(6, int(14 * W / 1600))) > 0)
        a8 = np.where(dent, 255, a8).astype(np.uint8); f8 = np.where(dent[:, :, None], np.array(im), f8).astype(np.uint8)
    a8 = np.where(a8 >= 250, 255, np.minimum(a8, cv2.GaussianBlur(a8, (0, 0), max(1.2, 1.6 * W / 1600)))).astype(np.uint8)   # soften any stair-steps in the outline
    return a8, f8


def _bg_distance(rgb, a):
    """How far each pixel's colour is from the colour of the old background NEXT TO it (local, so sky, road and trees each count)."""
    import cv2
    s = max(rgb.shape[:2]) / 1600.0
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    out = (a < 26).astype(np.float32); sig = 22 * s
    num = cv2.GaussianBlur(lab * out[:, :, None], (0, 0), sig); den = cv2.GaussianBlur(out, (0, 0), sig)[:, :, None]
    d = np.linalg.norm(lab - num / np.maximum(den, 1e-4), axis=2)
    return d, den[:, :, 0], lab, s


def hair_zone(im_shape, face):
    """Where hair can be: around the head, above the chin line. Clothes outside this area are never colour-cleaned."""
    h, w = im_shape[:2]; z = np.zeros((h, w), np.uint8)
    if face is None: return z.astype(bool)
    fx, fy, fw, fh = face
    import cv2
    cv2.ellipse(z, (int(fx + fw / 2), int(fy + fh * 0.6)), (int(fw * 1.5), int(fh * 0.55)), 0, 0, 360, 1, -1)   # side curls
    z[:int(fy + fh * 0.75)] = 1                                       # everything above the chin line is head and hair
    return z.astype(bool)


def scrub(rgb, a, face=None, T=16):
    """Clean the old background out of the cutout.
    HAIR (around the head): where hair is see-through the person must show the NEW colour behind it, not the old wall or sky. Each hair pixel is
    un-mixed: how much is hair, how much is old background. Only the hair part is kept, and it is painted in the hair's own colour.
    CLOTHES: solid. No see-through patches, no ragged grey smears: a pixel is either the person or not.
    Then holes punched in the person (eyes, shirt dots) are closed, and the outline is smoothed."""
    import cv2
    a = a.copy(); hz = hair_zone(rgb.shape, face)
    d, den, lab, s = _bg_distance(rgb, a)
    out_rgb = rgb.copy()
    if hz.any():
        Lc = lab[:, :, 0]
        solid = (a > 240) & hz & (Lc < 45)
        F = np.median(lab[solid], axis=0) if solid.sum() > 200 else np.array([25, 128, 128], np.float32)
        # background to compare against: the old wall colour next to each pixel (use a wider reach inside hair gaps)
        out = (a < 26).astype(np.float32); sig = 30 * s
        num = cv2.GaussianBlur(lab * out[:, :, None], (0, 0), sig); den2 = cv2.GaussianBlur(out, (0, 0), sig)[:, :, None]
        B = num / np.maximum(den2, 1e-4)
        num3 = cv2.GaussianBlur(lab * out[:, :, None], (0, 0), 110 * s); den3 = cv2.GaussianBlur(out, (0, 0), 110 * s)[:, :, None]
        B = np.where(den2 > 0.02, B, num3 / np.maximum(den3, 1e-4)); den2 = np.maximum(den2, den3 * 0 + np.where(den2 > 0.02, den2, den3))
        dist_in = cv2.distanceTransform((a >= 26).astype(np.uint8), cv2.DIST_L2, 5)
        FB = F[None, None, :] - B
        denom = np.maximum((FB ** 2).sum(axis=2), 1.0)
        alpha = np.clip(((lab - B) * FB).sum(axis=2) / denom, 0, 1)
        alpha = np.clip((alpha - 0.1) / 0.45, 0, 1)                      # keep clearly-hair pixels, drop clearly-wall ones
        alpha = np.where(np.linalg.norm(lab - B, axis=2) < 38, alpha, 1.0)   # only pixels that look like the old wall are ever made see-through
        fx, fy, fw, fh = face
        patch = lab[int(fy + fh * 0.35):int(fy + fh * 0.8), int(fx + fw * 0.25):int(fx + fw * 0.75)].reshape(-1, 3)
        skin_c = np.median(patch, axis=0) if len(patch) else np.array([100, 140, 145], np.float32)
        near_skin = (np.linalg.norm(lab - skin_c[None, None, :], axis=2) < 60) & (lab[:, :, 1] > 131) & (lab[:, :, 2] > 126)           # your own skin tone is never touched
        near_skin = cv2.dilate(near_skin.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        active = hz & ~near_skin & (den2[:, :, 0] > 0.02) & (dist_in <= 90 * s) & (a > 0) & ((lab[:, :, 1] < 140) | (lab[:, :, 2] < 135))
        na = np.where(active, np.minimum(a.astype(np.float32), alpha * 255), a.astype(np.float32))
        # darker than hair already? it is hair: keep.
        na = np.where(active & (Lc < F[0] + 8), a.astype(np.float32), na)
        a = na.astype(np.uint8)
        # paint see-through hair with the hair colour (never the old wall)
        Fp = F.copy(); Fp[0] *= 0.75; Fp[1] = 128 + (Fp[1] - 128) * 0.3; Fp[2] = 128 + (Fp[2] - 128) * 0.3   # painted a little darker and neutral, like the real hair
        hair_rgb = cv2.cvtColor(np.uint8([[Fp]]).clip(0, 255), cv2.COLOR_LAB2RGB)[0, 0]
        soft = active & (a < 235) & (Lc > F[0] + 4)
        out_rgb[soft] = hair_rgb
    cl = ~hz
    a[cl & (a >= 90)] = 255; a[cl & (a < 90)] = 0                       # clothes: solid or gone
    a = tidy(a)
    d, den, lab, s = _bg_distance(rgb, a)
    inv = (a < 235).astype(np.uint8)
    n, lab_cc, st, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    person_area = max(1, int((a >= 128).sum()))
    for k in range(1, n):
        x, y, w, h, ar = st[k]
        if x == 0 or y == 0 or x + w >= a.shape[1] or y + h >= a.shape[0]: continue
        if ar > 0.01 * person_area: continue
        m = lab_cc == k
        if float(np.median(d[m])) > T * 1.5: a[m] = 255
    sm = cv2.GaussianBlur(a.astype(np.float32), (0, 0), max(1.0, 1.6 * s))
    a = np.where(a > 8, np.clip((sm - 70) * (255 / 120.0), 0, 255), 0).astype(np.uint8)
    return a, out_rgb


def tidy(a):
    """Remove tiny floating specks and fill tiny holes so the cutout has a calm, solid outline."""
    import cv2
    b = (a > 128).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    if n > 1:
        big = st[1:, cv2.CC_STAT_AREA].max()
        for k in range(1, n):
            if st[k, cv2.CC_STAT_AREA] < max(60, 0.002 * big):
                a[lab == k] = 0
    inv = (a < 128).astype(np.uint8)
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    for k in range(1, n2):
        x, y, w, h, ar = st2[k]
        if ar < 0.0025 * a.size and x > 0 and y > 0 and x + w < a.shape[1] and y + h < a.shape[0]:
            a[lab2 == k] = 255
    return a


def decontaminate(rgb, a):
    """Replace the colour of edge pixels with the colour of the person just inside, so no old wall shows at the edge."""
    import cv2
    af = a.astype(np.float32) / 255.0
    solid = (af > 0.97).astype(np.float32)
    solid = cv2.erode(solid, np.ones((3, 3), np.uint8))
    num = cv2.GaussianBlur(rgb.astype(np.float32) * solid[:, :, None], (0, 0), 6)
    den = cv2.GaussianBlur(solid, (0, 0), 6)[:, :, None]
    inner = num / np.maximum(den, 1e-3)
    w = np.clip((0.97 - af) / 0.97, 0, 1)[:, :, None] * (den > 0.02)
    return (rgb * (1 - w) + inner * w).clip(0, 255).astype(np.uint8)


def cutout_quality(a, bgr, fgbgr=None):
    """Plain numbers for the gate: leftover wall at the edge, ragged edge, more than one person."""
    import cv2
    from matte import fringe_score
    if fgbgr is None:
        fr = fringe_score(a, bgr)
    else:                                               # edge pixels, in their CLEANED colours, still equal to the old wall?
        k3 = np.ones((3, 3), np.uint8); m_ = (a > 128).astype(np.uint8)
        edge_ = cv2.dilate(m_, k3, iterations=6) - cv2.erode(m_, k3, iterations=6)
        outside = a < 10
        if outside.sum() < 500: fr = 0.0
        else:
            wall = np.median(bgr[outside].reshape(-1, 3), axis=0).astype(np.float32)
            dist = np.linalg.norm(fgbgr.astype(np.float32) - wall, axis=2)
            ring = (edge_ > 0) & (a > 20)
            fr = float(((dist < 30) & ring & (a > 200)).sum()) / max(1, int(ring.sum()))
    b = (a > 128).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    areas = sorted(st[1:, cv2.CC_STAT_AREA], reverse=True) if n > 1 else [0]
    others = len(areas) > 1 and areas[1] > 0.2 * areas[0]
    edge = cv2.dilate(b, np.ones((3, 3), np.uint8), iterations=3) - cv2.erode(b, np.ones((3, 3), np.uint8), iterations=3)
    semi = ((a > 25) & (a < 230) & (edge > 0)).sum() / max(1, (edge > 0).sum())
    return {"fringe": fr, "semi": float(semi), "others": bool(others)}


def cutout(im):
    """Person on transparent background (strictest edge setting, edge colours cleaned). Returns (rgba, (head_x, head_top), quality)."""
    import cv2
    a, prgb = person_alpha(im, 4, True)
    bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    q = cutout_quality(a, bgr, cv2.cvtColor(prgb, cv2.COLOR_RGB2BGR))   # judge the cleaned colours against the old wall
    rgb = decontaminate(prgb, a)
    out = Image.fromarray(rgb).convert("RGBA"); out.putalpha(Image.fromarray(a))
    bb = out.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    if not bb or (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.12 * im.width * im.height:
        PROBLEMS.append("I could not find you clearly in the photo; send one where your head and shoulders are in view")
        return None, None, q
    touches_bottom = (a[-3:] > 128).any()
    touches_left = (a[:, :3] > 128).any(); touches_right = (a[:, -3:] > 128).any()
    out = out.crop(bb)
    if touches_left or touches_right:                    # shoulders cut by the photo's sides: soften them so it never looks pasted
        arr = np.array(out); w_ = arr.shape[1]; k = max(8, int(w_ * 0.07)); ramp = np.ones(w_, np.float32)
        if touches_left: ramp[:k] = np.linspace(0, 1, k) ** 1.5
        if touches_right: ramp[-k:] = np.minimum(ramp[-k:], np.linspace(1, 0, k) ** 1.5)
        arr[:, :, 3] = (arr[:, :, 3] * ramp[None, :]).astype(np.uint8); out = Image.fromarray(arr)
    if not touches_bottom:                               # person ends inside the picture: fade the lower edge, never a hard cut
        arr = np.array(out); h = arr.shape[0]; fade = np.ones(h, np.float32)
        k = int(h * 0.12); fade[-k:] = np.linspace(1, 0, k)
        arr[:, :, 3] = (arr[:, :, 3] * fade[:, None]).astype(np.uint8); out = Image.fromarray(arr)
    aa = np.array(out.getchannel("A")); rows = np.where((aa > 128).sum(axis=1) > 6)[0]
    top = rows[0]; band = aa[top:top + max(8, int(aa.shape[0] * 0.12))] > 128
    xs = np.where(band.any(axis=0))[0]
    head_x = float(xs.mean()) if len(xs) else out.width / 2
    return out, (head_x, int(top)), q


def busyness(im, a):
    """How busy the background is (0 calm, 1 very busy): edges and colour variety outside the person."""
    import cv2
    out = a < 20
    if out.sum() < 2000:
        return 0.0
    g = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2GRAY)
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F))[out].mean()
    col = np.array(im)[out].reshape(-1, 3).std(axis=0).mean()
    return float(min(1.0, lap / 18.0 * 0.5 + col / 70.0 * 0.5))


def fix_background(im, mode, accent=(214, 0, 180)):
    """mode 'original' keeps it, 'blur' blurs and tones down the background behind the sharp person. Returns (image, note)."""
    import cv2
    a = person_alpha(im, 2)
    b = busyness(im, a)
    if mode == "auto":
        mode = "blur" if b > 0.45 else "original"
    if mode == "original":
        return im, None
    if mode == "colour":
        a2, prgb2 = person_alpha(im, 4, True)
        q = cutout_quality(a2, __import__("cv2").cvtColor(np.array(im), __import__("cv2").COLOR_RGB2BGR), __import__("cv2").cvtColor(prgb2, __import__("cv2").COLOR_RGB2BGR))
        if q["fringe"] > 0.04 or q["others"]:
            PROBLEMS.append("I cannot put you on a colour background cleanly with this photo; try the blurred background instead")
            return im, None
        g = np.zeros((im.height, im.width, 3), np.float32) + np.array(accent, np.float32)
        yy, xx = np.mgrid[0:im.height, 0:im.width].astype(np.float32)
        k = np.clip(1 - np.sqrt(((xx - im.width / 2) / (im.width * 0.7)) ** 2 + ((yy - im.height * 0.55) / (im.height * 0.6)) ** 2), 0, 1)[:, :, None] * 0.22
        g = g * (1 - k) + 255 * k
        rgb = decontaminate(prgb2, a2)
        m = Image.fromarray(a2)
        return Image.composite(Image.fromarray(rgb), Image.fromarray(g.clip(0, 255).astype(np.uint8)), m), "I replaced your background with your brand colour"
    r = max(18, im.width // 28)
    bl = Image.fromarray(cv2.GaussianBlur(np.array(im), (0, 0), r))
    bl = Image.blend(bl, Image.new("RGB", im.size, (30, 30, 34)), 0.28)
    m = Image.fromarray(cv2.GaussianBlur(a, (0, 0), 2.0))
    return Image.composite(im, bl, m), "your photo's background was busy, so I blurred and darkened it behind you"


def bg_for(accent, glow=True):
    base = np.zeros((H * S, W * S, 3), np.float32) + np.array(accent, np.float32)
    if glow:
        yy, xx = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
        r = np.sqrt(((xx - W * S / 2) / (W * S * 0.7)) ** 2 + ((yy - H * S * 0.62) / (H * S * 0.6)) ** 2)
        k = np.clip(1 - r, 0, 1)[:, :, None] * 0.22
        base = base * (1 - k) + np.array([255, 255, 255], np.float32) * k
        base *= (1 - 0.18 * np.clip(r - 0.6, 0, 1)[:, :, None])
    return Image.fromarray(base.clip(0, 255).astype(np.uint8))


def header_chip(img, name, handle, fg, avatar, pill=False):
    d = ImageDraw.Draw(img)
    x, y = SIDE * S, 60 * S
    tx = x
    if avatar is not None:
        av, mask = rc.disc(avatar, 48 * S, "", fg, fg)
        img.paste(av, (x, y), mask); tx = x + 64 * S
    label = handle or name
    if label:
        f = rc.font("sans", 26 * S, "SemiBold")
        if pill:
            tw = d.textlength(label, font=f)
            d.rounded_rectangle([tx - 12 * S, y - 4 * S, tx + tw + 20 * S, y + 52 * S], 28 * S, fill=(0, 0, 0, 120) if False else (20, 18, 18))
        d.text((tx, y + 9 * S), label, font=f, fill=fg)


def cover_star(title, kicker, accent, photo, name, handle, avatar):
    im = load(photo)
    if face_of(im) is None:
        PROBLEMS.append("I cannot see a clear face in the photo; use one looking at the camera, well lit")
    if other_people(im) >= 2:
        PROBLEMS.append("there is more than one person in the photo, so I cannot cut just you out cleanly; use a photo of only you (look 7 or 8 can still use this one)")
        return None
    cut, head, q = cutout(im)
    if cut is None:
        return None
    if q["fringe"] > 0.04 or q["semi"] > 0.85:
        PROBLEMS.append("the cutout would not be clean enough on this photo (the edge keeps old background); use look 7 or 8, or a photo against a plain wall")
    if q["others"]:
        PROBLEMS.append("there is more than one person in the photo, so I cannot cut you out cleanly; use look 7 or 8, or a photo of just you")
    img = bg_for(accent); draw = ImageDraw.Draw(img)
    fg = on(accent)
    rc_fg = "#%02x%02x%02x" % fg
    header_chip(img, name, handle, fg, avatar)
    # headline first (top), then the person as tall as the space below it allows (head may dip 30px behind the last line)
    if kicker:
        pass
    max_h = int(H * 0.31)
    f, lines, size = rc.fit(draw, title, "sans", "Black", BW, max_h, 150, 84, 1.0, "cover", balance=True)
    total = rc.bh(lines, size, 1.0)
    y = 130 * S + (0 if not kicker else 44 * S)
    text_bottom = y + total
    th = int(min(H * 0.80 * S, H * S - text_bottom + 6 * S)); sc = th / cut.height
    if cut.width * sc > W * S * 1.0: sc = W * S * 1.0 / cut.width
    pw, ph = int(cut.width * sc), int(cut.height * sc)
    cutr = cut.resize((pw, ph), Image.LANCZOS)
    px = int(W * S / 2 - head[0] * sc); px = min(max(px, int(-0.04 * W * S)), int(W * S - pw + 0.04 * W * S))
    py = H * S - ph
    head_top = py + int(head[1] * sc)
    if kicker:
        draw.text((SIDE * S, 112 * S), kicker.upper(), font=rc.font("sans", 28 * S, "Bold"), fill=fg)
    text_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(text_layer)
    rc.draw_lines(td, lines, f, SIDE * S, y, size, 1.0, fg + (255,), (255, 236, 120, 255) if lum(accent) < 150 else (190, 20, 100, 255))
    img.paste(text_layer, (0, 0), text_layer)
    if text_bottom > head_top + 12 * S:
        PROBLEMS.append("the headline is too long for the space above your head; shorten it")
    alpha = np.zeros((H * S, W * S), np.uint8)
    full_a = Image.new("L", img.size, 0); full_a.paste(cutr.getchannel("A"), (px, py))
    hidden = (np.array(text_layer.getchannel("A")) > 0) & (np.array(full_a) > 128)
    tot = (np.array(text_layer.getchannel("A")) > 0).sum()
    if tot and hidden.sum() / tot > 0.10:
        PROBLEMS.append("you cover too much of the headline; shorten it or use a photo with a lower head")
    img.paste(cutr, (px, py), cutr)
    return img


def cover_portrait(title, kicker, accent, photo, name, handle, avatar):
    im = load(photo)
    if other_people(im) >= 2: NOTES.append("there are other people in this photo; a photo of just you looks stronger")
    im, note = fix_background(im, BGMODE, ACCENT); NOTES.append(note) if note else None
    f0 = face_of(im)
    if f0 is None:
        PROBLEMS.append("I cannot see a clear face in the photo; use one looking at the camera, well lit")
    ph = int(H * 0.60)
    fy = 0.35
    if f0 is not None:
        cy = (f0[1] + f0[3] / 2) / im.height
        sc = max(W / im.width, ph / im.height); vis = ph / (im.height * sc)
        fy = min(max((cy - vis * 0.42) / max(1 - vis, 0.001), 0), 1) if vis < 1 else 0.5
        if f0[3] * sc > ph * 0.62:
            PROBLEMS.append("your face is too big in this photo for a card cover; use one with your shoulders in view")
    top = rc.cover_crop(im, W * S, ph * S, fy)
    card = (246, 240, 230) if lum(accent) < 200 else (20, 20, 22)
    fg = on(card)
    img = Image.new("RGB", (W * S, H * S), card); img.paste(top, (0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, ph * S, W * S, ph * S + 14 * S], fill=accent)
    y0 = ph * S + 60 * S
    avail = H - ph - 60 - 120
    if kicker:
        d.text((SIDE * S, y0), kicker.upper(), font=rc.font("sans", 28 * S, "Bold"), fill=accent)
        y0 += 52 * S; avail -= 52
    f, lines, size = rc.fit(d, title, "serif", "Regular", BW, avail, 118, 70, 1.02, "cover", balance=True)
    rc.draw_lines(d, lines, f, SIDE * S, y0, size, 1.02, fg, accent)
    header_chip(img, name, handle, (255, 255, 255), avatar, pill=True)
    return img


def cover_full(title, kicker, accent, photo, name, handle, avatar):
    im = load(photo)
    if other_people(im) >= 2: NOTES.append("there are other people in this photo; a photo of just you looks stronger")
    im, note = fix_background(im, BGMODE, ACCENT); NOTES.append(note) if note else None
    f0 = face_of(im)
    if f0 is None:
        PROBLEMS.append("I cannot see a clear face in the photo; use one looking at the camera, well lit")
    fy = 0.2
    if f0 is not None:
        sc = max(W / im.width, H / im.height); vis = H / (im.height * sc)
        cy = (f0[1] + f0[3] / 2) / im.height
        fy = min(max((cy - vis * 0.30) / max(1 - vis, 0.001), 0), 1) if vis < 1 else 0.5
    base = rc.cover_crop(im, W * S, H * S, fy).convert("RGBA")
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for row in range(base.height):
        t = max(0.0, (row - base.height * 0.42) / (base.height * 0.58))
        sd.line([(0, row), (base.width, row)], fill=(0, 0, 0, int(min(1, t ** 1.2) * 225)))
    img = Image.alpha_composite(base, sh).convert("RGB"); d = ImageDraw.Draw(img)
    avail = int(H * 0.40)
    f, lines, size = rc.fit(d, title, "serif", "Regular", BW, avail, 150, 80, 1.0, "cover", balance=True)
    total = rc.bh(lines, size, 1.0)
    y = (H - 150) * S - total
    if kicker:
        d.text((SIDE * S, y - 70 * S), kicker.upper(), font=rc.font("sans", 28 * S, "Bold"), fill=(255, 255, 255))
    tint = tuple(int(c * 0.35 + 255 * 0.65) for c in accent)           # light version of the brand colour, readable on any photo
    rc.draw_lines(d, lines, f, SIDE * S, y, size, 1.0, (255, 255, 255), tint)
    # the headline must sit below the chin
    if f0 is not None:
        sc = max(W / im.width, H / im.height)
        chin = ((f0[1] + f0[3] * 1.15) * sc - (im.height * sc - H) * fy)
        if y / S < chin + 30:
            PROBLEMS.append("the headline would touch your face; use a photo where your face is higher, or shorten the headline")
    header_chip(img, name, handle, (255, 255, 255), avatar, pill=True)
    return img


LOOKS = {"star": cover_star, "portrait": cover_portrait, "full": cover_full}


def main():
    a = sys.argv[1:]
    look, photo, out = a[0], a[1], a[2]
    opt = {a[i].lstrip("-"): a[i + 1] for i in range(3, len(a) - 1, 2)}
    accent = hexrgb(opt.get("accent", "#D600B4"))
    avatar = None
    if opt.get("avatar"):
        avatar = rc.load_image(opt["avatar"], os.getcwd())
    global BGMODE, ACCENT
    BGMODE = opt.get("bg", "auto"); ACCENT = accent
    img = LOOKS[look](opt.get("title", ""), opt.get("kicker", ""), accent, photo, opt.get("name", ""), opt.get("handle", ""), avatar)
    if os.path.exists(out) and PROBLEMS:
        os.remove(out)                                   # never leave a cover behind that failed its checks
    if img is not None and not PROBLEMS:
        img.resize((W, H), Image.LANCZOS).save(out, "JPEG", quality=92)
    if PROBLEMS:
        print("PHOTO FAIL:"); [print(" -", p) for p in PROBLEMS]; sys.exit(4)
    for n in NOTES: print("NOTE:", n)
    print(out); print("PHOTO OK")


if __name__ == "__main__":
    main()
