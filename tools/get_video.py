#!/usr/bin/env python3
"""Get a video onto disk from a local path or a Google Drive link.
Usage: get_video.py <path-or-drive-link> <out_dir>
Prints the local file path on success. On failure prints ONE plain sentence."""
import os, re, shutil, sys

def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    if os.path.exists(src):
        dest = os.path.join(out, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dest):
            shutil.copy2(src, dest)
        print(dest); return 0
    m = re.search(r"/d/([\w-]+)|[?&]id=([\w-]+)|/folders/([\w-]+)", src)
    if not m:
        print("I couldn't read that link. Please paste the Google Drive share link again."); return 1
    try:
        import gdown
        if m.group(3):
            files = gdown.download_folder(id=m.group(3), output=out, quiet=True)
            vids = [f for f in (files or []) if f.lower().endswith((".mp4", ".mov", ".m4v", ".mkv", ".webm"))]
            if not vids:
                raise RuntimeError("no video")
            print(vids[0]); return 0
        fid = m.group(1) or m.group(2)
        path = gdown.download(id=fid, output=out + os.sep, quiet=True)
        if not path or not os.path.exists(path):
            raise RuntimeError("no file")
        print(path); return 0
    except Exception:
        print("I couldn't open that video. Set the link to 'Anyone with the link' and paste it again.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
