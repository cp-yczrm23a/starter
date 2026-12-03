#!/usr/bin/env python3
"""ContentPilot first-run check for /clean, /clip and /ideas.
Silent when everything is ready. Installs what is missing. If it cannot,
the LAST printed line is the one plain sentence to tell the user."""
import importlib, platform, shutil, subprocess, sys

PKGS = {"faster_whisper": "faster-whisper", "cv2": "opencv-python-headless",
        "numpy": "numpy", "PIL": "pillow", "gdown": "gdown", "yt_dlp": "yt-dlp"}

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
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", *need],
                           capture_output=True, text=True, timeout=1500)
        except Exception:
            pass
        # yt-dlp and gdown are nice-to-have; the others are required
        still = [p for p in missing() if p not in ("yt-dlp",)]
        if still:
            print("I couldn't finish setting up. Please check your internet and say 'try again'.")
            return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
