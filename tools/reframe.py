#!/usr/bin/env python3
"""Change the shape of a talking-head video so it looks filmed in that shape (never a small video inside a bigger frame).
  analyze <video>                      -> JSON: head size, whether shoulders run off the sides/bottom, what each wider
                                          shape can honestly do, and caption room. Run this FIRST.
  closeup <video> <out.mp4> <169|43|916> [--still out.jpg]
                                       -> crops in on you with the head placed properly (forehead to chin always in
                                          frame with margin). Refuses if your face would be cut.
  place <video> <out.mp4> <169|43> [--bg #hex] [--still out.jpg] [--force]
                                       -> cuts you out and puts you, bigger, on a plain wall-colour background that
                                          fills the frame. Refuses if your shoulders run off the sides (hard edge).
Both write one still frame first (--still) so it can be looked at before a full render."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "skills", "edit-video", "scripts"))
import cplib
import numpy as np, cv2


def head_box(video, start=0, dur=None):
    """Median head box as fractions (x0, y0, x1, y1) with the hair and chin included. None if no face."""
    info = cplib.probe(video)
    frames, w, h = cplib.sample_frames(video, start, dur or info["dur"], n=9)
    casc = cv2.CascadeClassifier(os.path.join(os.path.dirname(os.path.abspath(__file__)), "haarcascade_frontalface_default.xml"))
    pts = []
    for f in frames:
        fs = casc.detectMultiScale(f, 1.1, 5, minSize=(w // 12, w // 12))
        if len(fs):
            x, y, fw, fh = max(fs, key=lambda b: b[2] * b[3])
            pts.append(((x - fw * 0.25) / w, (y - fh * 0.45) / h, (x + fw * 1.25) / w, (y + fh * 1.25) / h))
    if not pts:
        pb = cplib.person_box(video, start, dur or info['dur'])
        if not pb:
            return None
        cx, cy, chin = pb; hh = (chin - cy) * 1.1
        return (cx - 0.22, cy - hh * 1.3, cx + 0.22, chin + hh * 0.3)
    a = np.array(pts)
    return tuple(float(np.median(a[:, i])) for i in range(4))


def sample_masks(video, n=6):
    from matte import MatteStream
    cap = cv2.VideoCapture(video); total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 60
    out = []
    for i in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(int(total * (i + 0.5) / n) - 3, 0)); fr = []
        for _ in range(4):
            ok, f = cap.read()
            if ok: fr.append(f)
        if len(fr) < 4: continue
        st = MatteStream(level=1)
        for f in fr: a, _, _ = st.next(f)
        st.close(); out.append((a, fr[-1]))
    cap.release()
    return out


def analyze(video):
    info = cplib.probe(video); W, H = info["w"], info["h"]
    hb = head_box(video)
    ms = sample_masks(video)
    side = sum(int((a[:, :4] > 128).any() or (a[:, -4:] > 128).any()) for a, _ in ms) > len(ms) // 2
    bottom = sum(int((a[-4:] > 128).any()) for a, _ in ms) > len(ms) // 2
    res = {"size": [W, H], "face_found": hb is not None, "shoulders_cut_by_sides": bool(side), "body_reaches_bottom": bool(bottom)}
    if hb:
        res["head_height_pct"] = round((hb[3] - hb[1]) * 100)
        res["head_top_pct"] = round(hb[1] * 100); res["chin_pct"] = round(hb[3] * 100)
    wide_ok = {}
    for size in ("169", "43"):
        ow, oh = cplib.SIZES[size]
        band_h = W * oh / ow                     # height of source that fits a full-width crop
        fits = hb is not None and (hb[3] - hb[1]) * H <= band_h * 0.78
        wide_ok[size] = {"closeup_possible": bool(fits), "place_possible": (not side) and hb is not None}
    res["wider_shapes"] = wide_ok
    advice = []
    if side:
        advice.append("your shoulders or arms run off the sides of this video, so a wider shape would show a hard edge. Only a close-up crop works honestly.")
    if hb is None:
        advice.append("I could not find your face clearly, so I will not reframe it.")
    res["advice"] = advice
    print(json.dumps(res))
    return res


def closeup_window(info, size, hb):
    """Crop (x, y, w, h) for the target shape with the whole head inside with margin. None if it cannot fit."""
    W, H = info["w"], info["h"]; ow, oh = cplib.SIZES[size]; ar = ow / oh
    if W / H > ar: cw, ch = int(H * ar) // 2 * 2, H
    else: cw, ch = W, int(W / ar) // 2 * 2
    if hb is None: return cplib.crop_window(info, size, None)
    top, bot = hb[1] * H, hb[3] * H
    if (bot - top) > ch * 0.78: return None
    # head sits so there is breathing room above and the chin is at ~58% of the frame (captions go below)
    y = int(min(max(top - ch * 0.12, 0), H - ch)) // 2 * 2
    cx = (hb[0] + hb[2]) / 2 * W
    x = int(min(max(cx - cw / 2, 0), W - cw)) // 2 * 2
    return x, y, cw, ch


def wall_colour(video):
    ms = sample_masks(video, 4); px = []
    for a, f in ms:
        px.append(f[a < 5][::7])
    px = np.concatenate(px) if px else np.array([[200, 200, 200]])
    return tuple(int(v) for v in np.median(px, axis=0))  # BGR


def render_place(video, out, size, bg=None, still=None, force=False):
    from matte import MatteStream
    info = cplib.probe(video); ow, oh = cplib.SIZES[size]
    hb = head_box(video)
    if hb is None:
        print("REFUSED: no face found"); return
    ms = sample_masks(video)
    if not force and sum(int((a[:, :4] > 128).any() or (a[:, -4:] > 128).any()) for a, _ in ms) > len(ms) // 2:
        print("REFUSED: shoulders run off the sides, the edge would show"); return
    col = tuple(int(bg.lstrip("#")[i:i + 2], 16) for i in (4, 2, 0)) if bg else wall_colour(video)
    W, H = info["w"], info["h"]
    head_top = hb[1] * H; person_h = H - head_top
    s = min((oh * 0.90) / person_h, (ow * 0.55) / W)
    pw, ph = int(W * s) // 2 * 2, int(H * s) // 2 * 2
    ox = (ow - pw) // 2; oy = oh - ph + 0                      # bottom of the body sits on the bottom edge
    yy, xx = np.mgrid[0:oh, 0:ow].astype(np.float32)
    vig = 1.0 - 0.18 * (((xx - ow / 2) / (ow / 2)) ** 2 + ((yy - oh * 0.35) / oh) ** 2)
    base = (np.array(col, np.float32)[None, None, :] * np.clip(vig, 0.7, 1.08)[:, :, None]).clip(0, 255)
    cap = cv2.VideoCapture(video); fps = info["fps"]
    st = MatteStream(level=2)
    ff = None; n = 0
    if not still:
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{ow}x{oh}", "-r", str(fps), "-i", "-",
                               "-i", video, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    last = None
    while True:
        ok, f = cap.read()
        if not ok: break
        a, _, _ = st.next(f)
        fs = cv2.resize(f, (pw, ph), interpolation=cv2.INTER_AREA); al = cv2.resize(a, (pw, ph), interpolation=cv2.INTER_AREA)[:, :, None] / 255.0
        frame = base.copy()
        y0, y1 = max(oy, 0), oh; sy = y0 - oy
        frame[y0:y1, ox:ox + pw] = fs[sy:sy + (y1 - y0)] * al[sy:sy + (y1 - y0)] + frame[y0:y1, ox:ox + pw] * (1 - al[sy:sy + (y1 - y0)])
        last = frame.astype(np.uint8); n += 1
        if still and n == 40: break
        if ff: ff.stdin.write(last.tobytes())
    if still:
        cv2.imwrite(still, last if last is not None else base.astype(np.uint8)); print(still); return
    ff.stdin.close(); ff.wait(); print(out)


def render_closeup(video, out, size, still=None):
    info = cplib.probe(video); hb = head_box(video)
    win = closeup_window(info, size, hb)
    if win is None:
        print("REFUSED: your head is too big to fit this shape without cutting it"); return
    x, y, cw, ch = win; ow, oh = cplib.SIZES[size]
    vf = f"crop={cw}:{ch}:{x}:{y},scale={ow}:{oh}:flags=lanczos"
    if still:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", video, "-frames:v", "1", "-vf", vf, still], check=True); print(still); return
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", vf, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-movflags", "+faststart", out], check=True); print(out)


if __name__ == "__main__":
    a = sys.argv; g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[1] == "analyze": analyze(a[2])
    elif a[1] == "closeup": render_closeup(a[2], a[3], a[4], g("--still"))
    elif a[1] == "place": render_place(a[2], a[3], a[4], g("--bg"), g("--still"), "--force" in a)
