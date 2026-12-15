#!/usr/bin/env python3
"""Cut-out cache. The cut-out of a frame (matte + old-wall clean-up) does not depend on the style, and it is the slowest
part of a render. We save it once per video, so trying another style, redoing a render after a fix and the storyboard
stills all reuse the exact same pixels (nothing is approximated). Saved: her final soft edge (alpha) and only the pixels the
clean-up changed (sparse), so a frame costs well under 1 MB. Safe to delete at any time (output/ is never touched)."""
import hashlib, json, os, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CODE_FILES = [os.path.join(HERE, "holes.py"), os.path.join(HERE, "..", ".claude", "skills", "edit-video", "scripts", "matte.py"),
              os.path.join(HERE, "selfie_segmenter.tflite")]


def code_version():
    h = hashlib.sha1()
    for f in CODE_FILES:
        try: h.update(open(f, "rb").read())
        except OSError: h.update(b"-")
    for k in ("CP_ERASE", "CP_SHAVE"): h.update((os.environ.get(k, "") or "").encode())
    h.update(b"matte-level-1;contrast1.35;960")   # the settings style_render uses around the matte
    return h.hexdigest()[:12]


def video_key(path, sw, sh, fps):
    st = os.stat(path); h = hashlib.sha1(f"{st.st_size}|{sw}x{sh}|{fps:.3f}".encode())
    with open(path, "rb") as f:
        h.update(f.read(1 << 20)); f.seek(max(0, st.st_size - (1 << 20))); h.update(f.read(1 << 20))
    return h.hexdigest()[:16]


class CutCache:
    def __init__(self, root, video, sw, sh, fps, enabled=True):
        self.enabled = enabled and os.environ.get("CP_NOCACHE") != "1"
        self.dir = os.path.join(root, f"{video_key(video, sw, sh, fps)}-{code_version()}")
        self.done = os.path.join(self.dir, "complete.json")
        self.sw, self.sh = sw, sh

    need = 1   # frames the current job needs; a cache made for a shorter test clip is not enough

    def complete(self):
        if not (self.enabled and os.path.exists(self.done)): return False
        try: return json.load(open(self.done))["frames"] >= self.need
        except Exception: return False

    def start(self):
        """Begin writing a fresh cache (a half-written one is never trusted)."""
        if not self.enabled: return
        shutil.rmtree(self.dir, ignore_errors=True); os.makedirs(self.dir, exist_ok=True)

    def put(self, n, rgb, rgb_cl, alpha):
        if not self.enabled: return
        d = rgb_cl.astype(np.int16) - rgb.astype(np.int16)
        idx = np.flatnonzero(d.any(axis=2).ravel()).astype(np.int32)
        np.savez_compressed(os.path.join(self.dir, f"{n:06d}.npz"), a=alpha, i=idx, v=d.reshape(-1, 3)[idx].astype(np.int16))

    def finish(self, frames):
        if self.enabled: json.dump({"frames": frames}, open(self.done, "w"))

    def get(self, n, rgb):
        """Return (rgb_cl, alpha) exactly as the clean-up made them, or None."""
        p = os.path.join(self.dir, f"{n:06d}.npz")
        if not self.complete() or not os.path.exists(p): return None
        z = np.load(p); out = rgb.astype(np.int16).reshape(-1, 3)
        out[z["i"]] += z["v"]
        return np.clip(out, 0, 255).astype(rgb.dtype).reshape(rgb.shape), z["a"]
