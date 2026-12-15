#!/usr/bin/env python3
"""ContentPilot first-run check for /clean, /clip and /ideas.
Silent when everything is ready. Installs what is missing. If it cannot,
the LAST printed line is the one plain sentence to tell the user."""
import importlib, os, platform, shutil, subprocess, sys

PKGS = {"faster_whisper": "faster-whisper==1.2.1", "cv2": "opencv-python-headless",
        "numpy": "numpy", "PIL": "pillow", "gdown": "gdown", "yt_dlp": "yt-dlp", "pymatting": "pymatting", "mediapipe": "mediapipe"}

def missing():
    out = []
    for mod, pkg in PKGS.items():
        try:
            importlib.import_module(mod)
        except Exception:
            out.append(pkg)
    return out

def main():
    if sys.version_info < (3, 8):
        print("Your Python is too old. Please install Python 3.9 or newer, then try again.")
        return 1
    if not shutil.which("ffmpeg"):
        cmds = {"Darwin": ["brew", "install", "ffmpeg"],
                "Linux": ["apt-get", "install", "-y", "ffmpeg"],
                "Windows": ["winget", "install", "--id", "Gyan.FFmpeg", "-e"]}.get(platform.system())
        try:
            if cmds:
                subprocess.run(cmds, capture_output=True, timeout=900)
        except Exception:
            pass
        if not shutil.which("ffmpeg"):
            print("I couldn't install the video tool (ffmpeg) here. Please install ffmpeg, then try again.")
            return 1
    need = missing()
    if need:
        # Try normal install, then --user, then --break-system-packages, then a private .venv.
        net_error = False
        for extra in ([], ["--user"], ["--break-system-packages"]):
            try:
                r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *extra, *need],
                                   capture_output=True, text=True, timeout=1500)
                out = (r.stdout or "") + (r.stderr or "")
                if any(k in out for k in ("Connection", "Temporary failure", "Name or service", "timed out", "SSLError")):
                    net_error = True
            except Exception:
                pass
            if not [p for p in missing() if p != "yt-dlp"]:
                break
        else:
            try:
                subprocess.run([sys.executable, "-m", "venv", ".venv"], capture_output=True, timeout=300)
                vp = ".venv/bin/python3" if platform.system() != "Windows" else ".venv\\Scripts\\python.exe"
                subprocess.run([vp, "-m", "pip", "install", "-q", *need], capture_output=True, timeout=1500)
            except Exception:
                pass
        # yt-dlp and gdown are nice-to-have; the others are required
        still = [p for p in missing() if p not in ("yt-dlp", "gdown")]
        if still and not os.path.exists(".venv"):
            if net_error:
                print("I couldn't finish setting up. Please check your internet and say 'try again'.")
            else:
                print("Setup hit a problem on this machine. I'm trying another way.")
            return 1
    ensure_face_model()
    return 0

def ensure_face_model():
    """Face model used by tools/visual_qa.py (the layout check). Silent; the check falls back if it cannot download."""
    here = os.path.dirname(os.path.abspath(__file__))
    dest = os.path.join(here, "models", "face_detection_yunet_2023mar.onnx")
    if os.path.exists(dest):
        return
    try:
        import urllib.request
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        urllib.request.urlretrieve("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx", dest)
    except Exception:
        pass

def network_line():
    """Return one plain sentence if YouTube or Google Drive can't be reached, else ''."""
    import urllib.request
    bad = []
    for name, url in (("YouTube", "https://www.youtube.com"), ("Google Drive", "https://drive.google.com")):
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8)
        except Exception as e:
            if getattr(e, "code", 0) < 500 and getattr(e, "code", 0) >= 400:
                continue  # site answered, so the network is open
            bad.append(name)
    if bad:
        return ("NETWORK: This chat can't reach " + " and ".join(bad) + " yet. One-time fix: in the Claude app tap the Code tab, "
                "tap your environment name, set Network access to Full, tap Save, then send your message again.")
    return ""

if __name__ == "__main__":
    rc = main()
    if rc == 0:
        line = network_line()
        if line:
            print(line)
    sys.exit(rc)
