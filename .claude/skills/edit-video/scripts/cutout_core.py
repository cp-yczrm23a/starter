#!/usr/bin/env python3
"""MediaPipe selfie-segmenter cutout core. Apache-2.0 model, no GPL, no third-party weights.

Usage: python3 cutout_core.py <input_video> <output_dir> [--model PATH] [max_frames]

Writes:
  <output_dir>/cutout.webm                     transparent VP9 webm (alpha = person, colour = original frame)
  <output_dir>/preview_transparency_check.mp4   cutout composited over a grey checkerboard, labelled as a PREVIEW
  <output_dir>/alpha_report.txt                 verification numbers (does NOT assume alpha worked)
"""
import sys, os, subprocess, time
import numpy as np
import cv2
from matte import MatteStream, MODEL_DEFAULT, assess_quality, stray_fraction, fringe_score


def make_checkerboard(w, h, tile=40):
    board = np.zeros((h, w, 3), dtype=np.uint8)
    light, dark = 200, 140
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            c = light if ((x // tile) + (y // tile)) % 2 == 0 else dark
            board[y:y + tile, x:x + tile] = c
    return board


def run(input_path, out_dir, model_path=MODEL_DEFAULT, max_frames=None, level=None):
    os.makedirs(out_dir, exist_ok=True)
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise SystemExit(f"could not open {input_path}")
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"input {W}x{H} @ {fps:.2f}fps, {n_total} frames", flush=True)

    if level is None:
        level = best_level(input_path, model_path)['level']
    stream = MatteStream(model_path, level=level)
    checker = make_checkerboard(W, H)

    rgba_path = os.path.join(out_dir, "_rgba_raw.rgba")
    fout = open(rgba_path, "wb")

    flicker_deltas = []
    alpha_mins, alpha_maxs, transparent_fracs = [], [], []
    prev_raw = None

    n = 0
    t0 = time.time()
    while True:
        ok, frame_bgr = cap.read()
        if not ok:
            break
        if max_frames is not None and n >= max_frames:
            break
        alpha_u8, raw_mask, rgb = stream.next(frame_bgr)

        if prev_raw is not None:
            flicker_deltas.append(float(np.mean(np.abs(raw_mask - prev_raw))))
        prev_raw = raw_mask

        alpha_mins.append(int(alpha_u8.min()))
        alpha_maxs.append(int(alpha_u8.max()))
        transparent_fracs.append(float(np.mean(alpha_u8 < 10)))

        rgba = np.dstack([rgb, alpha_u8])  # colour = ORIGINAL frame (MediaPipe gives no fgr estimate)
        fout.write(rgba.tobytes())

        n += 1
        if n % 30 == 0:
            print(n, f"{time.time()-t0:.0f}s", flush=True)

    fout.close()
    cap.release()
    stream.close()

    print("frames", n, "seconds", round(time.time() - t0, 1))

    cutout_path = os.path.join(out_dir, "cutout.webm")
    has_audio = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
         "-of", "csv=p=0", input_path], capture_output=True, text=True
    ).stdout.strip() != ""

    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", rgba_path]
    if has_audio:
        cmd += ["-i", input_path]
    cmd += ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-auto-alt-ref", "0"]
    if has_audio:
        cmd += ["-map", "0:v", "-map", "1:a", "-c:a", "libopus", "-shortest"]
    cmd += [cutout_path]
    subprocess.run(cmd, check=True)
    os.remove(rgba_path)

    checker_path = os.path.join(out_dir, "_checkerboard.png")
    cv2.imwrite(checker_path, checker)
    preview_path = os.path.join(out_dir, "preview_transparency_check.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-loop", "1", "-i", checker_path,
        "-c:v", "libvpx-vp9", "-i", cutout_path,  # must force libvpx-vp9 decode or alpha is silently dropped
        "-filter_complex", "[0:v][1:v]overlay=shortest=1[v]",
        "-map", "[v]"] + (["-map", "1:a"] if has_audio else []) + [
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        preview_path
    ], check=True)
    os.remove(checker_path)

    report_path = os.path.join(out_dir, "alpha_report.txt")
    with open(report_path, "w") as rf:
        rf.write(f"frames checked: {n}\n")
        rf.write(f"alpha min (overall): {min(alpha_mins)}\n")
        rf.write(f"alpha max (overall): {max(alpha_maxs)}\n")
        rf.write(f"mean transparent-pixel fraction (<10): {np.mean(transparent_fracs):.3f}\n")
        if flicker_deltas:
            rf.write(f"raw mask-to-mask mean abs delta (flicker metric): {np.mean(flicker_deltas):.4f}\n")
    print(open(report_path).read())

    return {
        "cutout": cutout_path,
        "preview": preview_path,
        "alpha_min": min(alpha_mins),
        "alpha_max": max(alpha_maxs),
        "transparent_frac": float(np.mean(transparent_fracs)),
        "flicker_metric": float(np.mean(flicker_deltas)) if flicker_deltas else None,
    }


def run_preflight(input_path, out_dir, model_path=MODEL_DEFAULT, sample_frames=15):
    """Quick check before any full render: cuts out a short run of frames from
    roughly 40% into the clip, saves ONE preview frame over a checkerboard,
    and writes a plain verdict. Never renders the full video."""
    os.makedirs(out_dir, exist_ok=True)
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        raise SystemExit(f"could not open {input_path}")
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n_total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or sample_frames
    start = max(0, int(n_total * 0.4) - sample_frames // 2)
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)

    stream = MatteStream(model_path, level=1)
    checker = make_checkerboard(W, H)

    alpha_mins, alpha_maxs, transparent_fracs, flicker_deltas, stray_fracs = [], [], [], [], []
    prev_raw = None
    mid_rgba = None

    for i in range(sample_frames):
        ok, frame_bgr = cap.read()
        if not ok:
            break
        alpha_u8, raw_mask, rgb = stream.next(frame_bgr)
        if prev_raw is not None:
            flicker_deltas.append(float(np.mean(np.abs(raw_mask - prev_raw))))
        prev_raw = raw_mask
        alpha_mins.append(int(alpha_u8.min()))
        alpha_maxs.append(int(alpha_u8.max()))
        transparent_fracs.append(float(np.mean(alpha_u8 < 10)))
        stray_fracs.append(stray_fraction(alpha_u8))
        if i == sample_frames // 2:
            mid_rgba = np.dstack([rgb, alpha_u8])

    cap.release()
    stream.close()

    if mid_rgba is None:
        raise SystemExit("could not read enough frames for a preflight check")

    bgr = cv2.cvtColor(mid_rgba[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32) / 255.0
    a = mid_rgba[:, :, 3:4].astype(np.float32) / 255.0
    comp = (bgr * a + (checker.astype(np.float32) / 255.0) * (1 - a)) * 255.0
    preview_path = os.path.join(out_dir, "preview_frame.png")
    cv2.imwrite(preview_path, comp.astype(np.uint8))

    verdict = assess_quality(alpha_mins, alpha_maxs, transparent_fracs, flicker_deltas, stray_fracs)
    bl = best_level(input_path, model_path)
    verdict['reasons'] += bl['advice']; verdict['ok'] = verdict['ok'] and bl['ok'] and not bl['advice']
    report_path = os.path.join(out_dir, "preflight_report.txt")
    with open(report_path, "w") as rf:
        rf.write("OK\n" if verdict["ok"] else "CHECK\n")
        for r in verdict["reasons"]:
            rf.write(r + "\n")
        rf.write(f"level: {bl['level']}\n")
    print(open(report_path).read())
    return {"preview_frame": preview_path, "report": report_path, **verdict}


def best_level(input_path, model_path=MODEL_DEFAULT, n=8):
    """Look at frames from the WHOLE video, try the cleaner settings in order and keep the first one with
    no leftover wall around the hair or shoulders. Also collects plain-word advice for the user.
    Returns {level, fringe, stray, advice[], ok}."""
    cap = cv2.VideoCapture(input_path)
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 60
    spots = [int(total * (i + 0.5) / n) for i in range(n)]
    clips = []
    for sp in spots:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(sp - 3, 0)); fr = []
        for _ in range(4):
            ok, f = cap.read()
            if ok:
                if max(f.shape[:2]) > 1920:     # 4K phone video: judge on a 1080p-sized copy (same answer, about 4x faster)
                    s_ = 1920.0 / max(f.shape[:2]); f = cv2.resize(f, None, fx=s_, fy=s_, interpolation=cv2.INTER_AREA)
                fr.append(f)
        if len(fr) == 4: clips.append(fr)
    cap.release()
    W = clips[0][0].shape[1] if clips else W
    result = None
    for level in (1, 2, 3, 4):
        worst_f, worst_s, cents, touch_bottom, touch_side = 0.0, 0.0, [], 0, 0
        for fr in clips:
            st = MatteStream(model_path, level=level)
            for f in fr: a, raw, rgb = st.next(f)
            st.close()
            worst_f = max(worst_f, fringe_score(a, fr[-1])); worst_s = max(worst_s, stray_fraction(a))
            ys, xs = np.where(a > 128)
            if len(xs):
                cents.append(xs.mean() / W)
                touch_bottom += int((a[-3:] > 128).any()); touch_side += int((a[:, :3] > 128).any() or (a[:, -3:] > 128).any())
        ok = worst_f < 0.03 and worst_s < 0.004
        result = {"level": level, "fringe": round(worst_f, 3), "stray": round(worst_s, 4), "ok": ok}
        if ok: break
    advice = []
    if not result["ok"]:
        advice.append("some of your old background is still touching your hair or shoulders in a few moments (even at the strictest cleaning)")
    if cents and (max(cents) - min(cents)) > 0.12:
        advice.append("you move around a lot in the frame, which can make the edge shimmer")
    if clips and touch_side > len(clips) // 2:
        advice.append("your shoulders or arms run off the sides of the frame")
    result["advice"] = advice
    return result


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--sheet":
        # contact sheet over green: 8 moments across the video with the current settings, for the EYE check.
        # CP_ERASE="x0,y0,x1,y1;..." (fractions) removes a patch, CP_SHAVE=N trims the edge, CP_LEVEL picks strictness.
        cap = cv2.VideoCapture(sys.argv[2]); total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 60; tiles = []
        lvl = int(os.environ.get("CP_LEVEL", "3"))
        for i in range(8):
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(int(total * (i + 0.5) / 8) - 3, 0)); fr = []
            for _ in range(4):
                ok, f = cap.read()
                if ok: fr.append(f)
            if len(fr) < 4: continue
            st = MatteStream(level=lvl)
            for f in fr: a, _, _ = st.next(f)
            al = a[:, :, None] / 255.0
            im = (fr[-1] * al + np.full(fr[-1].shape, (60, 200, 60), np.uint8) * (1 - al)).astype(np.uint8)
            tiles.append(cv2.resize(im, (360, int(360 * im.shape[0] / im.shape[1]))))
        sh = tiles[0].shape[0]
        rows = [np.hstack(tiles[:4]), np.hstack(tiles[4:8])] if len(tiles) == 8 else [np.hstack(tiles)]
        cv2.imwrite(sys.argv[3], np.vstack(rows)); print(sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == "--check":
        import json; print(json.dumps(best_level(sys.argv[2])))
    elif len(sys.argv) > 1 and sys.argv[1] == "--preflight":
        inp = sys.argv[2]
        out = sys.argv[3]
        model = sys.argv[4] if len(sys.argv) > 4 else MODEL_DEFAULT
        run_preflight(inp, out, model)
    else:
        inp = sys.argv[1]
        out = sys.argv[2]
        model = sys.argv[3] if len(sys.argv) > 3 else MODEL_DEFAULT
        max_frames = int(sys.argv[4]) if len(sys.argv) > 4 else None
        run(inp, out, model, max_frames)
