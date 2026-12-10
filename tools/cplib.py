"""Shared helpers for ContentPilot video tools (no user-facing output)."""
import json, os, subprocess, warnings
warnings.filterwarnings("ignore")
import numpy as np

SIZES = {"916": (1080, 1920), "43": (1440, 1080), "169": (1920, 1080)}

def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:stream_tags=rotate:stream_side_data=rotation",
                          "-show_entries", "format=duration", "-of", "json", video],
                         capture_output=True, text=True).stdout
    d = json.loads(out)
    st = d["streams"][0]
    n, den = st["r_frame_rate"].split("/")
    fps = float(n) / float(den or 1) or 30.0
    rot = 0
    for sd in st.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    w, h = st["width"], st["height"]
    if abs(rot) in (90, 270):
        w, h = h, w
    return {"w": w, "h": h, "fps": fps, "dur": float(d["format"]["duration"])}

def sample_frames(video, start, dur, n=9, width=480):
    """A few small grey frames spread over the clip (fast single-frame seeks)."""
    info = probe(video)
    h = int(width * info["h"] / info["w"]) // 2 * 2
    frames = []
    for i in range(n):
        t = start + dur * (i + 0.5) / n
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                            "-vf", f"scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                           capture_output=True)
        if len(p.stdout) == width * h:
            frames.append(np.frombuffer(p.stdout, np.uint8).reshape(h, width))
    return frames, width, h

def face_box(video, start, dur):
    """Median face centre/chin as fractions of the frame: (cx, cy, chin_y). None if no face."""
    import cv2
    frames, w, h = sample_frames(video, start, dur)
    xml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "haarcascade_frontalface_default.xml")
    casc = cv2.CascadeClassifier(xml)
    pts = []
    for f in frames:
        faces = casc.detectMultiScale(f, 1.1, 5, minSize=(w // 12, w // 12))
        if len(faces):
            x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
            pts.append(((x + fw / 2) / w, (y + fh / 2) / h, (y + fh * 1.15) / h))
    if not pts:
        return person_box(video, start, dur)
    a = np.array(pts)
    return tuple(float(np.median(a[:, i])) for i in range(3))

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/image_segmenter/"
             "selfie_segmenter/float16/latest/selfie_segmenter.tflite")

def person_box(video, start, dur, n=5, width=480):
    """Fallback when no face is found (tilted head, wide-angle phone video): find the person with the
    selfie model and estimate the head from the top of the body. Returns (cx, cy, chin_y) or None."""
    try:
        import urllib.request, cv2
        import mediapipe as mp
        from mediapipe.tasks import python as mpp
        from mediapipe.tasks.python import vision as mpv
        model = os.path.join(os.path.dirname(os.path.abspath(__file__)), "selfie_segmenter.tflite")
        if not os.path.exists(model):
            urllib.request.urlretrieve(MODEL_URL, model)
        seg = mpv.ImageSegmenter.create_from_options(mpv.ImageSegmenterOptions(
            base_options=mpp.BaseOptions(model_asset_path=model), output_confidence_masks=True))
        info = probe(video); h = int(width * info["h"] / info["w"]) // 2 * 2
        pts = []
        for i in range(n):
            t = start + dur * (i + 0.5) / n
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                                "-vf", f"scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True)
            if len(r.stdout) != width * h * 3:
                continue
            rgb = np.frombuffer(r.stdout, np.uint8).reshape(h, width, 3)
            m = seg.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).confidence_masks[0]
            m = m.numpy_view().squeeze() > 0.5
            rows = np.where(m.sum(axis=1) > width * 0.04)[0]
            if len(rows) < 10:
                continue
            top, bot = rows[0], rows[-1]; ph = bot - top
            band = m[top:top + max(int(ph * 0.2), 3)]
            xs = np.where(band.any(axis=0))[0]
            if not len(xs):
                continue
            pts.append((xs.mean() / width, (top + ph * 0.2) / h, (top + ph * 0.42) / h))
        seg.close()
        if not pts:
            return None
        a = np.array(pts)
        return tuple(float(np.median(a[:, i])) for i in range(3))
    except Exception:
        return None

def crop_window(info, size, face, zoom=1.0):
    """Pixel crop (x, y, w, h) in the source for the target aspect, centred on the face."""
    W, H = info["w"], info["h"]
    ow, oh = SIZES[size]
    ar = ow / oh
    if W / H > ar:
        cw, ch = int(H * ar) // 2 * 2, H
    else:
        cw, ch = W, int(W / ar) // 2 * 2
    if zoom > 1.0:                                  # gentle push-in (smaller window, same shape)
        cw, ch = int(cw / zoom) // 2 * 2, int(ch / zoom) // 2 * 2
    cx = (face[0] if face else 0.5) * W
    cy = (face[1] if face else 0.5) * H
    x = int(min(max(cx - cw / 2, 0), W - cw)) // 2 * 2
    # keep the head in the upper-middle: vertical crop only when source is taller than target
    y = int(min(max(cy - ch * 0.38, 0), H - ch)) // 2 * 2 if ch < H else 0   # head stays in the upper-middle
    return x, y, cw, ch

def find_font(bold=True):
    for p in ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
              "/System/Library/Fonts/Helvetica.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
              "C:/Windows/Fonts/arialbd.ttf"]:
        if os.path.exists(p):
            return p
    return None

def load_words(transcript_json, start, end):
    d = json.load(open(transcript_json))
    return [dict(w=x["w"].strip(" ,.!?;:\"'"), s=x["s"] - start, e=x["e"] - start)
            for x in d["words"] if x["s"] >= start - 0.01 and x["e"] <= end + 0.05]
