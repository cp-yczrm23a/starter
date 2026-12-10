"""Shared MediaPipe selfie-segmentation matte pipeline (Apache-2.0 model).

Used by cutout_core.py, blur_core.py and background_core.py so the flicker-fix /
edge-cleanup recipe lives in exactly one place.
"""
import os
import urllib.request
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

MODEL_DEFAULT = os.path.join(os.path.dirname(__file__), "selfie_segmenter.tflite")
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"


def ensure_model(model_path=MODEL_DEFAULT):
    """Download the official Google model file on first use (~250KB, Apache-2.0).
    Never committed to git, never fetched from any third-party mirror."""
    if os.path.exists(model_path) and os.path.getsize(model_path) > 0:
        return model_path
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    tmp = model_path + ".part"
    urllib.request.urlretrieve(MODEL_URL, tmp)
    os.replace(tmp, model_path)
    return model_path


class MatteStream:
    """Call .next(frame_bgr) for each frame in order; returns (alpha_u8, raw_mask)."""

    def __init__(self, model_path=MODEL_DEFAULT, level=1):
        self.erase = []
        for part in os.environ.get('CP_ERASE', '').split(';'):
            try:
                v = [float(x) for x in part.split(',')]
                if len(v) == 4: self.erase.append(v)
            except ValueError:
                pass
        self.shave = int(os.environ.get('CP_SHAVE', '0') or 0)
        self.level = level  # 0 = old behaviour, 1 = clean, 2 = stricter, 3 = strictest
        model_path = ensure_model(model_path)
        base_opts = mp_python.BaseOptions(model_asset_path=model_path)
        options = mp_vision.ImageSegmenterOptions(
            base_options=base_opts,
            running_mode=mp_vision.RunningMode.VIDEO,
            output_confidence_masks=True,
        )
        self.segmenter = mp_vision.ImageSegmenter.create_from_options(options)
        self.mask_hist = []
        self.prev_final = None
        self.frame_idx = 0
        self.kernel5 = np.ones((5, 5), np.uint8)

    def next(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = int(self.frame_idx * 33.3)
        result = self.segmenter.segment_for_video(mp_image, timestamp_ms)
        raw_mask = result.confidence_masks[0].numpy_view().squeeze().astype(np.float32)

        self.mask_hist.append(raw_mask)
        if len(self.mask_hist) > 3:
            self.mask_hist.pop(0)
        med = np.median(np.stack(self.mask_hist, axis=0), axis=0) if len(self.mask_hist) > 1 else raw_mask
        m = med if self.prev_final is None else (0.6 * med + 0.4 * self.prev_final)
        self.prev_final = m

        if self.level == 0:
            eroded = cv2.erode(m, self.kernel5)
            blurred = cv2.GaussianBlur(eroded, (0, 0), sigmaX=1.6)
            alpha_f = np.clip((blurred - 0.15) / 0.7, 0, 1)
        else:
            alpha_f = refine_alpha(m, frame_bgr, self.level)
        if self.level and self.shave:
            alpha_f = cv2.erode(alpha_f, np.ones((3, 3), np.uint8), iterations=self.shave)
        if self.erase:
            hh, ww = alpha_f.shape
            for x0, y0, x1, y1 in self.erase:       # patches the eye found: remove them, edges softened
                m_ = np.ones_like(alpha_f)
                m_[int(y0 * hh):int(y1 * hh), int(x0 * ww):int(x1 * ww)] = 0
                alpha_f = alpha_f * cv2.GaussianBlur(m_, (0, 0), 3)
        alpha_u8 = (np.nan_to_num(alpha_f, nan=0.0).clip(0, 1) * 255).astype(np.uint8)

        self.frame_idx += 1
        return alpha_u8, raw_mask, rgb

    def close(self):
        self.segmenter.close()


LEVELS = {1: dict(reach=0.045, choke=1, kill=26, open=0.0), 2: dict(reach=0.03, choke=2, kill=38, open=0.02), 3: dict(reach=0.02, choke=3, kill=52, open=0.03),
          4: dict(reach=0.03, choke=3, kill=52, open=0.05, deep=0.04)}


def refine_alpha(m, frame_bgr, level=1):
    """Clean edge: keep only the person, snap the edge to the real picture (hair strands), then remove
    any pixel that is still the old wall colour. Stricter levels are used when the check finds leftovers."""
    cfg = LEVELS[level]
    h, w = m.shape
    core = (m > 0.5).astype(np.uint8)
    if cfg['open']:
        r_ = max(3, int(w * cfg['open']))
        core = cv2.morphologyEx(core, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r_ * 2 + 1, r_ * 2 + 1)))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(core, connectivity=8)
    if n > 1:
        keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        core = (lab == keep).astype(np.uint8)
        inv = (1 - core).astype(np.uint8)                       # fill holes inside the person
        n2, lab2, st2, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
        for k in range(1, n2):
            x, y, ww, hh, a = st2[k]
            if x > 0 and y > 0 and x + ww < w and y + hh < h:
                core[lab2 == k] = 1
    reach = max(3, int(w * cfg["reach"]))
    near = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach * 2 + 1, reach * 2 + 1))).astype(np.float32)
    guide = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    try:
        # the edge-aware filter returns NaN (-> an empty cutout) on very large frames such as 4K phone video, so run it at a safe size
        gs = min(1.0, 1080.0 / max(h, w))
        gsm = cv2.resize(guide, None, fx=gs, fy=gs, interpolation=cv2.INTER_AREA) if gs < 1 else guide
        msm = cv2.resize(np.clip(m, 0, 1).astype(np.float32), (gsm.shape[1], gsm.shape[0]), interpolation=cv2.INTER_AREA) if gs < 1 else np.clip(m, 0, 1).astype(np.float32)
        g = cv2.ximgproc.guidedFilter(gsm, msm, max(4, gsm.shape[1] // 140), 2e-3)
        if gs < 1: g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
        if not np.isfinite(g).all(): raise ValueError("bad values")
    except Exception:
        g = cv2.GaussianBlur(m, (0, 0), 2)
    a = np.clip((g - 0.4) / 0.25, 0, 1) * near
    if cfg["choke"]:
        a = cv2.erode(a, np.ones((3, 3), np.uint8), iterations=cfg["choke"])
    # colour kill: pixels near the edge that still look like the old wall
    outside = m < 0.05
    if outside.sum() > 500:
        bg = np.median(frame_bgr[outside].reshape(-1, 3), axis=0)
        dist = np.linalg.norm(frame_bgr.astype(np.float32) - bg.astype(np.float32), axis=2)
        band = cv2.dilate(core, np.ones((reach * 2 + 1,) * 2, np.uint8)) - cv2.erode(core, np.ones((reach + 1,) * 2, np.uint8))
        cand = ((band > 0) & (dist < cfg["kill"]) & (a < 0.98)).astype(np.uint8)
        # only wall that is connected to the outside may go; light parts INSIDE the person (eye whites, teeth, nails) stay
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)
        outside_zone = cv2.dilate((m < 0.05).astype(np.uint8), np.ones((5, 5), np.uint8))
        keepk = np.zeros(n_, bool)
        for k_ in range(1, n_):
            x_, y_, w_, h_, _a = st_[k_]
            if outside_zone[y_:y_ + h_, x_:x_ + w_][lab_[y_:y_ + h_, x_:x_ + w_] == k_].any():
                keepk[k_] = True
        cand = keepk[lab_].astype(np.uint8)
        a = np.where(cand > 0, 0, a)
    if cfg.get("deep"):
        # strictest: let the picture itself decide near the edge. GrabCut learns the person's colours (skin, hair, clothes)
        # and the wall's colours, then re-decides only the thin band around the edge, so wall patches go and hair stays.
        sc = 400.0 / w if w > 400 else 1.0
        sm = cv2.resize(frame_bgr, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        cs = cv2.resize(core, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST)
        e = max(3, int(sm.shape[1] * cfg["deep"]))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (e * 2 + 1, e * 2 + 1))
        e2 = max(3, int(sm.shape[1] * cfg['deep'] * 2))
        sure_fg = cv2.erode(cs, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (e2 * 2 + 1, e2 * 2 + 1))); maybe = cv2.dilate(cs, k)
        gm = np.full(cs.shape, cv2.GC_BGD, np.uint8)
        gm[maybe > 0] = cv2.GC_PR_BGD; gm[cs > 0] = cv2.GC_PR_FGD; gm[sure_fg > 0] = cv2.GC_FGD
        try:
            bgm = np.zeros((1, 65), np.float64); fgm = np.zeros((1, 65), np.float64)
            cv2.grabCut(sm, gm, None, bgm, fgm, 3, cv2.GC_INIT_WITH_MASK)
            res = ((gm == cv2.GC_FGD) | (gm == cv2.GC_PR_FGD)).astype(np.uint8)
            res = cv2.resize(res, (w, h), interpolation=cv2.INTER_LINEAR)
            n3, lab3, st3, _ = cv2.connectedComponentsWithStats(res, connectivity=8)
            if n3 > 1:
                res = (lab3 == 1 + int(np.argmax(st3[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
            a = np.minimum(a, cv2.GaussianBlur(res.astype(np.float32), (0, 0), 1.5) * 1.0)
            a = np.maximum(a, 0)
        except Exception:
            pass
    a = clear_hair_holes(a, m, frame_bgr)
    return cv2.GaussianBlur(a.astype(np.float32), (0, 0), 0.9)


def clear_hair_holes(a, m, frame_bgr, win_frac=0.022, dens=0.28, lum_min=95):
    """Tiny see-through gaps in curly hair or braids must show the NEW background, not the old wall.
    A hole = a light pixel sitting inside a dark hair mass, in the head area only. The face (skin, eyes, teeth) is
    protected, and so is the body below the head, so nothing but hair gaps can go."""
    h, w = a.shape
    ys = np.where((a > 0.5).any(axis=1))[0]
    if len(ys) < 50:
        return a
    top = int(ys[0]); ylim = top + int(0.32 * h)                  # head and hair area only
    f = frame_bgr.astype(np.float32); lum = f.mean(axis=2)
    dark = ((lum < 80) & (a > 0.5)).astype(np.float32)
    win = max(9, int(w * win_frac) | 1)
    d = cv2.blur(dark, (win, win))                                # how much of the neighbourhood is hair
    light = np.clip((lum - (lum_min - 15)) / 30, 0, 1)
    # protect the face: the skin patch nearest the top of the person, as a filled outline
    ycc = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2YCrCb)
    skin = ((ycc[..., 1] > 133) & (ycc[..., 1] < 182) & (ycc[..., 2] > 75) & (ycc[..., 2] < 140) & (lum > 45) & (a > 0.5)).astype(np.uint8)
    skin[ylim:, :] = 0
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n_, lab_, st_, _ = cv2.connectedComponentsWithStats(skin, connectivity=8)
    protect = np.zeros((h, w), np.uint8)
    cands = [k for k in range(1, n_) if st_[k, cv2.CC_STAT_AREA] > 0.008 * w * h]
    if cands:
        k = max(cands, key=lambda k: st_[k, cv2.CC_STAT_AREA])
        pts = cv2.findNonZero((lab_ == k).astype(np.uint8))
        cv2.fillConvexPoly(protect, cv2.convexHull(pts), 1)
        protect = cv2.dilate(protect, np.ones((int(w * 0.01) | 1,) * 2, np.uint8))
    hole = light * np.clip((d - dens) / 0.12, 0, 1) * (a > 0.02) * (1 - protect)
    hole[ylim:, :] = 0
    hole = cv2.GaussianBlur(hole, (0, 0), 0.7)
    return np.clip(a * (1 - hole), 0, 1)


def fringe_score(alpha_u8, frame_bgr):
    """How much of the cut edge still looks like the old wall (0 = clean). Plain number for the check."""
    a = alpha_u8 > 128
    if a.sum() < 1000:
        return 1.0
    k = np.ones((3, 3), np.uint8)
    edge = cv2.dilate(a.astype(np.uint8), k, iterations=6) - cv2.erode(a.astype(np.uint8), k, iterations=6)
    outside = alpha_u8 < 10
    if outside.sum() < 500 or edge.sum() == 0:
        return 0.0
    bg = np.median(frame_bgr[outside].reshape(-1, 3), axis=0)
    dist = np.linalg.norm(frame_bgr.astype(np.float32) - bg.astype(np.float32), axis=2)
    ring = (edge > 0) & (alpha_u8 > 20)
    if ring.sum() == 0:
        return 0.0
    return float(((dist < 30) & ring).sum()) / float(ring.sum())


def disc_kernel(radius):
    """Bokeh-style disc kernel for highlight-aware background blur."""
    size = radius * 2 + 1
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    mask = (x * x + y * y) <= radius * radius
    k = mask.astype(np.float32)
    k /= k.sum()
    return k


def lens_blur(bgr_float, radius_at_full_res, downscale=0.5):
    """Disc-kernel blur with highlight boost, matching the original handoff's
    'lens'/bokeh look. bgr_float is float32 0..1, full resolution."""
    h, w = bgr_float.shape[:2]
    small = cv2.resize(bgr_float, (max(1, int(w * downscale)), max(1, int(h * downscale))), interpolation=cv2.INTER_AREA)
    # highlight boost only kicks in on genuine bright spots (lamps, window glare);
    # a plain lit wall sits around 0.8-0.9 and must not get blown out to white.
    boosted = small + 1.0 * np.clip(small - 0.92, 0, None)
    r = max(1, int(radius_at_full_res * downscale))
    k = disc_kernel(r)
    blurred = cv2.filter2D(boosted, -1, k, borderType=cv2.BORDER_REFLECT)
    return cv2.resize(blurred, (w, h), interpolation=cv2.INTER_LINEAR)


BLUR_RADIUS = {"light": 8, "medium": 15, "strong": 26}


def stray_fraction(alpha_u8, visible_thresh=80):
    """Fraction of frame pixels that are part-visible (alpha>thresh) but NOT
    in the single largest connected blob - i.e. isolated patches of the
    background bleeding through away from the person, not a clean edge."""
    binary = (alpha_u8 > visible_thresh).astype(np.uint8)
    n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if n_labels <= 1:
        return 0.0
    areas = stats[1:, cv2.CC_STAT_AREA]
    largest = areas.max()
    total_visible = areas.sum()
    strays = total_visible - largest
    return float(strays) / float(alpha_u8.size)


def assess_quality(alpha_mins, alpha_maxs, transparent_fracs, flicker_deltas, stray_fracs=None):
    """Turn a short run of per-frame cutout numbers into a plain verdict.

    Thresholds are heuristics tuned on real test clips (plain wall, busy
    bookshelf, bright window, dark-on-dark), not a guarantee - always show
    the actual preview frame too, don't rely on numbers alone."""
    reasons = []
    mean_transparent = float(np.mean(transparent_fracs)) if transparent_fracs else 0.0
    mean_flicker = float(np.mean(flicker_deltas)) if flicker_deltas else 0.0
    min_a = min(alpha_mins) if alpha_mins else 0
    max_a = max(alpha_maxs) if alpha_maxs else 0
    mean_stray = float(np.mean(stray_fracs)) if stray_fracs else 0.0

    if max_a < 200:
        reasons.append("the person never reaches full opacity - likely a half-cut edge or very soft outline")
    if min_a > 60:
        reasons.append("the background never goes fully transparent - likely bleed-through from a busy background")
    if mean_flicker > 0.06:
        reasons.append("the outline is moving a lot between frames - likely a rough, flickery edge")
    if mean_transparent < 0.15:
        reasons.append("almost nothing was cut away - the mask may have failed or the person fills the whole frame")
    if mean_stray > 0.004:
        reasons.append("isolated patches of the background are showing through as semi-visible blobs away from the person")

    return {"ok": len(reasons) == 0, "reasons": reasons}
