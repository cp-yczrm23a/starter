#!/usr/bin/env python3
"""ContentPilot hard visual QA gate. Run on EVERY storyboard still and on sampled
frames of EVERY render before anything is shown to the buyer.

Usage: python3 tools/visual_qa.py <frame.png> <layout.json> [--source-face-ratio 0.13]
Exit 0 and print PASS, or exit 1 and print one FAIL line per broken rule.

layout.json (written by the renderer for every frame it draws):
{
  "shape": "9:16" | "4:3" | "16:9",
  "person_mask": "work/mask_0001.png",        # white = creator, same size as frame
  "creator_layout": "cutout" | "tile",
  "unconfirmed_words": ["Grog", "Bolt"],      # words the buyer has not confirmed
  "allowed_decor": ["tape", "corner_marks"],  # decor the style card allows
  "elements": [
    {"id": "cap1", "role": "caption", "box": [x, y, w, h], "text": "made this in minutes",
     "fg": "#FFFFFF", "bg": "#111111", "z": "front"},
    {"id": "pop1", "role": "popup", "box": [...], "text": "EASY", "fg": "#111", "z": "behind"},
    {"id": "c1", "role": "card", "box": [...], "text": "Tool: Grok Bot", "fg": "#111", "bg": "#FFF"},
    {"id": "d1", "role": "decor", "box": [...], "kind": "tape"}
  ]
}
Roles: caption, popup (big word / sticker / graphic pop-up), card, bubble, label, title, decor, video_tile.
"""
import json, sys, argparse
import numpy as np
import cv2

CAPTION_MIN_CONTRAST = 7.0
OTHER_MIN_CONTRAST = 4.5
WIDE_CAPTION_MAX = 0.50   # share of frame width in 4:3 and 16:9
TALL_CAPTION_MAX = 0.80   # share of frame width in 9:16
SAFE_MARGIN = 0.04        # every element fully inside this margin
FACE_MIN_WIDE = 0.18      # face height / frame height, 4:3 and 16:9
FACE_MIN_TALL = 0.12      # face height / frame height, 9:16 (or source ratio * 0.9, whichever is larger)
PERSON_MIN_HEIGHT_WIDE = 0.80
EMPTY_GRID_MAX = 0.40
MIN_TEXT_PX = {"caption": 0.035, "card": 0.022, "bubble": 0.022, "label": 0.018, "title": 0.035, "popup": 0.05}


def lum(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def ratio(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def hex2rgb(h):
    h = h.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def measured_contrast(img, box):
    """Contrast measured from pixels: background = median of the box edge ring,
    text = the pixels furthest from it (top 3%). Catches see-through pills and
    text drawn over a sweater, which declared colours miss."""
    x, y, w, h = box
    crop = img[max(y, 0):y + h, max(x, 0):x + w, ::-1]
    if crop.size == 0:
        return 0.0, 0
    L = lum(crop)
    ring = np.concatenate([L[:3].ravel(), L[-3:].ravel(), L[:, :3].ravel(), L[:, -3:].ravel()])
    bg = float(np.median(ring))
    if np.quantile(ring, 0.9) - np.quantile(ring, 0.1) > 0.35:   # rounded pill corners put outside colour on the ring: use the box body instead
        bg = float(np.median(L))
    d = np.abs(L - bg)
    thr = min(np.quantile(d, 0.97), 0.7 * float(d.max()))   # short captions have fewer ink pixels than 3% of the box
    ink = L[d >= thr]
    fg = float(np.median(ink)) if ink.size else bg
    ink_mask = d > max(0.08, min(thr * 0.5, 0.2))
    return ratio(fg, bg), ink_mask


def detect_face(img, layout=None):
    """YuNet face detector (ships with OpenCV 4.8+ and 5.x). Model file:
    tools/models/face_detection_yunet_2023mar.onnx (downloaded once by setup_check from
    https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx).
    Falls back to layout['face_box'] written by the renderer."""
    import os
    H, W = img.shape[:2]
    for path in ('tools/models/face_detection_yunet_2023mar.onnx',
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'face_detection_yunet_2023mar.onnx'),
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), 'face_detection_yunet_2023mar.onnx')):
        if os.path.exists(path) and hasattr(cv2, 'FaceDetectorYN'):
            det = cv2.FaceDetectorYN.create(path, '', (W, H), 0.7)
            _, faces = det.detect(img)
            if faces is not None and len(faces):
                f = max(faces, key=lambda r: r[2] * r[3])
                return [int(v) for v in f[:4]]
            break
    if layout and layout.get('face_box'):
        return layout['face_box']
    return None


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return ix * iy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('frame')
    ap.add_argument('layout')
    ap.add_argument('--source-face-ratio', type=float, default=None)
    a = ap.parse_args()
    fails = evaluate(a.frame, a.layout, a.source_face_ratio)
    if fails:
        print('\n'.join('FAIL ' + f for f in fails))
        sys.exit(1)
    print('PASS')
    sys.exit(0)


def evaluate(frame, layout, source_face_ratio=None):
    """Return a list of failure strings (each starts with its rule code, e.g. 'V2 ...'). Empty list = PASS."""
    class A:  # keeps the body below unchanged
        pass
    a = A()
    a.frame, a.layout, a.source_face_ratio = frame, layout, source_face_ratio
    img = cv2.imread(a.frame)
    H, W = img.shape[:2]
    lay = json.load(open(a.layout)) if isinstance(a.layout, str) else a.layout
    wide = lay['shape'] in ('4:3', '16:9')
    fails = []
    mask = None
    if lay.get('person_mask'):
        mask = cv2.imread(lay['person_mask'], 0)
        mask = cv2.resize(mask, (W, H)) > 127

    # V3/V4: face, head, scale floor
    face = detect_face(img, lay)
    if face is None:
        fails.append('V3 face not found: cannot prove the face is clear. Fix framing or lighting, do not ship.')
        zone = None
    else:
        fx, fy, fw, fh = map(int, face)
        head_top = fy - int(0.55 * fh)
        if mask is not None:   # real hair top from the cutout, above her face only (a raised hand next to her does not count)
            span = mask[:, max(fx - int(0.3 * fw), 0):fx + int(1.3 * fw)]
            rows = np.where(span.sum(1) > 0.12 * span.shape[1])[0]
            if rows.size: head_top = max(int(rows.min()), fy - int(0.6 * fh))
        zone = (fx - int(0.25 * fw), head_top, int(1.5 * fw), int(fy + 1.3 * fh - head_top))  # hair top to neck (neck ends 0.3 face-heights below the chin)
        if head_top < int(0.02 * H):
            fails.append(f'V3 head cropped: top of hair at y={head_top}, must be >= {int(0.02 * H)}')
        floor = FACE_MIN_WIDE if wide else max(FACE_MIN_TALL, (a.source_face_ratio or 0) * 0.9)
        if fh / H < floor:
            fails.append(f'V4 creator too small: face is {fh / H:.0%} of frame height, floor is {floor:.0%}')
        cx = (fx + fw / 2) / W
        if not wide and (head_top > 0.55 * H or not 0.15 <= cx <= 0.85):
            fails.append(f'V4 creator pushed into a corner: head top at {head_top / H:.0%} height, face centre at {cx:.0%} width')
        lim = 0.22 if lay.get('creator_layout') == 'tile' else 0.20  # tile styles allow a little more wall above
        if wide and head_top > lim * H:
            fails.append(f'V4 creator shrunk: top of her head is at {head_top / H:.0%} of the frame height; in 4:3/16:9 it must be within the top {lim:.0%}')
        for e in lay['elements']:
            if e['role'] == 'video_tile':
                continue
            ov = overlap(zone, e['box'])
            if not ov:
                continue
            if e.get('z') == 'behind' and mask is not None:
                # A pop-up layered BEHIND her passes only if the person mask is composited on top.
                continue
            if e.get('z') == 'behind':
                fails.append(f"V3 {e['id']} claims to be behind her but no person_mask was given to prove it")
                continue
            fails.append(f"V3 {e['id']} ({e['role']}) overlaps face/head/chin/neck zone by {ov}px. Move it beside or behind her.")
        if wide and mask is not None:
            rows = np.where(mask.any(1))[0]
            if rows.size and (H - rows.min()) / H < PERSON_MIN_HEIGHT_WIDE:
                fails.append(f'V4 creator height {(H - rows.min()) / H:.0%} of frame, floor {PERSON_MIN_HEIGHT_WIDE:.0%}')

    unconf = [w.lower() for w in lay.get('unconfirmed_words', [])]
    covered = np.zeros((H, W), bool)
    if mask is not None:
        covered |= mask
    for e in lay['elements']:
        x, y, w, h = e['box']
        covered[max(y, 0):y + h, max(x, 0):x + w] = True
        role = e['role']
        # safe area / clipping
        m = int(SAFE_MARGIN * min(W, H))
        if role not in ('decor',) and (x < m or y < m or x + w > W - m or y + h > H - m):
            fails.append(f"V5 {e['id']} goes outside the safe area (clipped or touching the edge)")
        if role == 'decor':
            if e.get('kind') not in lay.get('allowed_decor', []):
                fails.append(f"V5 {e['id']} decor '{e.get('kind')}' is not in the style card. Remove it.")
            continue
        if role == 'video_tile':
            continue
        text = (e.get('text') or '').strip()
        if not text:
            fails.append(f"V5 {e['id']} ({role}) is an empty box. Every box needs real text or must go.")
            continue
        if any(u in text.lower() for u in unconf) and role != 'caption':
            fails.append(f"V8 {e['id']} uses an unconfirmed word in '{text}'. Ask the buyer or leave it out of graphics.")
        need = CAPTION_MIN_CONTRAST if role == 'caption' else OTHER_MIN_CONTRAST
        mc, ink = measured_contrast(img, e['box'])
        dc = ratio(lum(hex2rgb(e['fg'])), lum(hex2rgb(e['bg']))) if e.get('fg') and e.get('bg') else mc
        c = min(mc, dc)
        if c < need:
            fails.append(f"{'V1c' if role == 'caption' else 'V1'} {e['id']} ({role}) contrast {c:.1f}:1, needs {need}:1")
        ink_w = ink_h = 0
        if isinstance(ink, np.ndarray) and ink.any():
            ys, xs = np.where(ink)
            ink_w, ink_h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            if ink_h < MIN_TEXT_PX.get(role, 0.02) * H * 0.7:
                fails.append(f"V1t {e['id']} text too small ({ink_h}px tall)")
            if role in ('card', 'bubble', 'label') and ink_w * ink_h < 0.15 * w * h:
                fails.append(f"V5 {e['id']} box is mostly empty (text fills {ink_w * ink_h / (w * h):.0%}). Shrink the box to the text.")
            if role == 'caption':
                pad = max(48, int(1.2 * ink_h))
                if w - ink_w > 2 * pad:
                    fails.append(f"V2s {e['id']} caption box not snug: {w}px wide for {ink_w}px of text")
        if role == 'caption':
            lim = WIDE_CAPTION_MAX if wide else TALL_CAPTION_MAX
            if w / W > lim:
                fails.append(f"V2 {e['id']} caption is {w / W:.0%} of frame width, max {lim:.0%}")
            if len(text.split()) > 4:
                fails.append(f"V2w {e['id']} caption shows {len(text.split())} words, max 4 at a time")

    # V6 empty frame
    g = 6
    empty = 0
    for i in range(g):
        for j in range(g):
            if not covered[i * H // g:(i + 1) * H // g, j * W // g:(j + 1) * W // g].any():
                empty += 1
    if empty / (g * g) > EMPTY_GRID_MAX:
        fails.append(f'V6 {empty}/36 grid cells are empty background (max {int(EMPTY_GRID_MAX * 36)})')

    return fails


if __name__ == '__main__':
    main()
