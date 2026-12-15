"""See-through hole fix for cutouts.

The segmenter sometimes keeps small patches of the OLD wall that sit inside or
against the person (the gap between a braid and the neck, between arm and body,
under the chin).  Those patches would show the old wall colour on top of the new
background.  This makes them transparent so the NEW background shows through.

fix_holes(rgb, alpha) -> alpha   (both full frame, same size; rgb is RGB uint8)
hole_report(rgb, alpha)  -> dict (how much old-wall colour is still inside the cutout)
"""
import cv2
import numpy as np


def _wall_model(lab, alpha):
    """Median Lab colour + spread of the real wall: pixels the matte says are background,
    eroded away from the person so edge blur is not counted."""
    bg = (alpha < 8).astype(np.uint8)
    near = cv2.dilate((alpha > 128).astype(np.uint8), np.ones((31, 31), np.uint8))
    sel = (bg == 1) & (near == 0)
    if sel.sum() < 2000:
        sel = bg == 1
    if sel.sum() < 500:
        return None
    px = lab[sel]
    med = np.median(px, axis=0)
    dev = _dist(px, med)
    mad = float(np.median(dev)) * 1.4826
    return med, float(np.clip(mad * 2.6, 6.0, 13.0))


def _dist(lab, med):
    """Colour distance to the wall: colour (a,b) counts fully, brightness only half
    (the wall has a light gradient, skin and cloth differ in colour)."""
    dl = (lab[..., 0] - med[0]) * 0.5
    da = lab[..., 1] - med[1]; db = lab[..., 2] - med[2]
    return np.sqrt(dl * dl + da * da + db * db)


def _wall_distance(lab, model):
    med, thr = model
    return _dist(lab, med), thr


def wall_like(rgb, alpha, scale=0.5):
    """Mask of pixels that look like the old wall (smooth, wall-coloured) at working scale."""
    h, w = alpha.shape
    sm = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    sa = cv2.resize(alpha, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(sm, cv2.COLOR_RGB2LAB).astype(np.float32)
    model = _wall_model(lab, sa)
    if model is None:
        return None, None, sa
    d, thr = _wall_distance(lab, model)
    # smooth = low local texture (hair, cloth folds and skin are textured; the wall is not)
    gray = cv2.cvtColor(sm, cv2.COLOR_RGB2GRAY).astype(np.float32)
    mu = cv2.blur(gray, (5, 5)); var = cv2.blur(gray * gray, (5, 5)) - mu * mu
    smooth = var < 18.0
    return (d < thr) & smooth, d, sa


def fix_holes(rgb, alpha, scale=0.5, max_frac=0.06):
    """Return alpha with old-wall patches inside/against the person made transparent."""
    wl, d, sa = wall_like(rgb, alpha, scale)
    if wl is None:
        return alpha
    inside = (sa > 100)
    cand = (wl & inside).astype(np.uint8)
    if cand.sum() == 0:
        return alpha
    person_area = max(int(inside.sum()), 1)
    n, lab_img, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)
    kill = np.zeros_like(cand)
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        if area < 6:
            continue
        if area > person_area * max_frac:      # a big wall-coloured area is cloth/skin, not a hole
            continue
        kill[lab_img == i] = 1
    if kill.sum() == 0:
        return alpha
    kill = cv2.dilate(kill, np.ones((3, 3), np.uint8))            # eat the blurry rim of the hole too
    ramp = cv2.GaussianBlur(kill.astype(np.float32), (0, 0), 1.2)
    ramp = cv2.resize(ramp, (alpha.shape[1], alpha.shape[0]), interpolation=cv2.INTER_LINEAR)
    out = alpha.astype(np.float32) * (1 - np.clip(ramp * 1.6, 0, 1))
    return out.astype(np.uint8)


def hole_report(rgb, alpha, scale=0.5):
    """How much old-wall colour is left inside the cutout (share of the person area)."""
    wl, d, sa = wall_like(rgb, alpha, scale)
    if wl is None:
        return {"wall_inside_frac": 0.0, "wall_inside_px": 0}
    inside = sa > 100
    bad = wl & inside
    # ignore specks smaller than 6 px at working scale
    n, li, st, _ = cv2.connectedComponentsWithStats(bad.astype(np.uint8), connectivity=8)
    px = int(sum(st[i, cv2.CC_STAT_AREA] for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 6))
    return {"wall_inside_frac": px / max(int(inside.sum()), 1), "wall_inside_px": px}


def clean_cutout(rgb, alpha):
    """Full 'no remains' clean-up. Returns (rgb_clean, alpha_clean).
    1) stray specks (bits of cutout floating away from her) are removed,
    2) the outer fringe is pulled in by a hair so no old-wall pixels ride on the edge,
    3) fringe pixels that still look like the old wall become transparent,
    4) every remaining edge pixel gets its colour from the solid inside of her (no wall tint),
    5) see-through holes (old wall inside the silhouette) become the new background."""
    a8 = fix_holes(rgb, alpha)
    # 1) specks: keep only the main body (and parts at least 4% of its size)
    b = (a8 > 90).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    if n > 2:
        areas = st[1:, cv2.CC_STAT_AREA]; big = areas.max()
        keep = np.zeros(n, np.uint8); keep[1:] = (areas >= big * 0.04)
        near = cv2.dilate(keep[lab].astype(np.uint8), np.ones((9, 9), np.uint8))
        a8 = np.where(near > 0, a8, 0).astype(np.uint8)
    a = a8.astype(np.float32) / 255.0
    # 2) pull the fringe in ~1 px, keep it soft
    a = cv2.erode(a, np.ones((3, 3), np.uint8))
    a = cv2.GaussianBlur(a, (0, 0), 0.7)
    # 3) wall-tinted fringe -> transparent (strong where the solid next to it is hair/skin, gentle on wall-coloured cloth)
    sc = 0.5
    sm = cv2.resize(rgb, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    sa = cv2.resize((alpha), (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_AREA)
    lab_ = cv2.cvtColor(sm, cv2.COLOR_RGB2LAB).astype(np.float32)
    model = _wall_model(lab_, sa)
    band = (a > 0.01) & (a < 0.985)
    if model is not None:
        d, thr = _wall_distance(lab_, model)
        core0 = (sa > 245).astype(np.float32)
        num0 = cv2.GaussianBlur(sm.astype(np.float32) * core0[..., None], (0, 0), 4); den0 = cv2.GaussianBlur(core0, (0, 0), 4)[..., None]
        fill0 = np.clip(num0 / np.maximum(den0, 1e-3), 0, 255).astype(np.uint8)
        dfill, _ = _wall_distance(cv2.cvtColor(fill0, cv2.COLOR_RGB2LAB).astype(np.float32), model)
        up = lambda x: cv2.resize(x, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
        d = up(d); notwall = up(dfill) > thr * 1.6
        k_strong = np.clip((d - thr * 1.0) / (thr * 0.5), 0, 1)
        k_gentle = np.clip((d - thr * 0.6) / (thr * 0.8), 0, 1)
        ring0 = (cv2.dilate((a > 0.985).astype(np.uint8), np.ones((9, 9), np.uint8)) - cv2.erode((a > 0.985).astype(np.uint8), np.ones((9, 9), np.uint8))) > 0
        k = np.where(notwall, k_strong, k_gentle)
        a = np.where(band | (ring0 & notwall), a * k, a)
    # 4) decontaminate colour: edge pixels take the colour of the solid inside
    core = (a > 0.985).astype(np.float32)
    core = cv2.erode(core, np.ones((3, 3), np.uint8))
    f = rgb.astype(np.float32)
    num = cv2.GaussianBlur(f * core[..., None], (0, 0), 5); den = cv2.GaussianBlur(core, (0, 0), 5)[..., None]
    fill = num / np.maximum(den, 1e-3)
    solid = (a > 0.985).astype(np.uint8)
    ring = (cv2.dilate(solid, np.ones((9, 9), np.uint8)) - cv2.erode(solid, np.ones((9, 9), np.uint8))) > 0     # ~4 px either side of the edge
    edge = ((a < 0.985) & (a > 0.01)) | ring
    # light/dark rim: an edge pixel much brighter (or darker) than the solid colour next to it is old wall showing through
    Lf = f.mean(2); Lfill = fill.mean(2)
    diff = np.abs(Lf - Lfill)
    rim = np.clip(1 - (diff - 32) / 45.0, 0, 1)
    a = np.where(ring & (a > 0.01), a * rim, a)
    use = (edge[..., None]) & (den > 0.02)
    out = np.where(use, fill, f)
    return np.clip(out, 0, 255).astype(np.uint8), np.clip(a * 255, 0, 255).astype(np.uint8)


def remains_report(rgb, alpha):
    """Measures leftovers on the FINAL cutout (placed frame):
    holes  = old-wall colour inside her;
    fringe = share of edge pixels that look like old wall while the solid colour right next to them is clearly NOT wall (hair, skin);
             (her grey sweatshirt is wall-coloured, so shirt edges cannot be judged by colour and are not counted);
    specks = pieces floating clear of her body (hair strands touching her are not specks)."""
    rep = hole_report(rgb, alpha)
    sc = 0.5
    sm = cv2.resize(rgb, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    sa = cv2.resize(alpha, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_AREA)
    lab_ = cv2.cvtColor(sm, cv2.COLOR_RGB2LAB).astype(np.float32)
    model = _wall_model(lab_, sa)
    fr = 0.0
    if model is not None:
        d, thr = _wall_distance(lab_, model)
        core = (sa > 245).astype(np.float32)
        num = cv2.GaussianBlur(sm.astype(np.float32) * core[..., None], (0, 0), 4); den = cv2.GaussianBlur(core, (0, 0), 4)[..., None]
        fill = (num / np.maximum(den, 1e-3)).astype(np.uint8)
        dfill, _ = _wall_distance(cv2.cvtColor(fill, cv2.COLOR_RGB2LAB).astype(np.float32), model)
        b = ((sa > 12) & (sa < 245)).astype(np.uint8)
        edge = (cv2.dilate(b, np.ones((3, 3), np.uint8)) > 0) & (den[..., 0] > 0.02)
        notwall = dfill > thr * 1.6
        e = edge & notwall
        fr = float(((d < thr) & e).sum()) / max(int(e.sum()), 1)
    bmask = (alpha > 90).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(bmask, connectivity=8)
    specks = 0
    if n > 2:
        areas = st[1:, cv2.CC_STAT_AREA]; bi = int(areas.argmax()) + 1
        reach = cv2.dilate((lab == bi).astype(np.uint8), np.ones((31, 31), np.uint8))   # anything within ~15 px of her body belongs to her
        for k in range(1, n):
            if k == bi or st[k, cv2.CC_STAT_AREA] < 3: continue
            if not (reach[lab == k] > 0).any(): specks += 1
    rep.update({"fringe_frac": fr, "specks": specks})
    return rep
