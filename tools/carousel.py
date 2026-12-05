#!/usr/bin/env python3
"""Render carousel slides as 1080x1350 PNG images.
Usage: carousel.py slides.json out_dir [--bg #hex] [--fg #hex] [--accent #hex] [--name "@handle"]
slides.json = [{"kind": "cover|point|recap|cta", "title": "...", "body": "...", "num": "1"}, ...]
Slides are plain: big readable text, one focal point, same layout every slide."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cplib

W, H, M = 1080, 1350, 90

def hexc(s, d):
    s = (s or d).lstrip("#")
    return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))

def wrap(dr, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=font) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def fit(dr, text, path, size, maxw, maxh, minsize=40):
    while size >= minsize:
        f = ImageFont.truetype(path, size) if path else ImageFont.load_default()
        lines = wrap(dr, text, f, maxw)
        if len(lines) * size * 1.18 <= maxh: return f, lines, size
        size -= 4
    f = ImageFont.truetype(path, minsize) if path else ImageFont.load_default()
    return f, wrap(dr, text, f, maxw), minsize

def main():
    a = sys.argv[1:]
    slides = json.load(open(a[0])); out = a[1]; os.makedirs(out, exist_ok=True)
    opt = {a[i]: a[i+1] for i in range(2, len(a) - 1, 2)}
    bg, fg = hexc(opt.get("--bg"), "#FFFFFF"), hexc(opt.get("--fg"), "#111111")
    ac = hexc(opt.get("--accent"), "#EC2882"); name = opt.get("--name", "")
    path = cplib.find_font(); n = len(slides)
    for i, s in enumerate(slides, 1):
        cover = s.get("kind") == "cover"; cta = s.get("kind") == "cta"
        im = Image.new("RGB", (W, H), ac if cover else bg); dr = ImageDraw.Draw(im)
        tc = (255, 255, 255) if cover else fg
        if cover: tc = bg if sum(bg) > 600 else (255, 255, 255)
        y = 170
        if s.get("num") and not cover:
            nf = ImageFont.truetype(path, 150) if path else ImageFont.load_default()
            dr.text((M, y - 20), str(s["num"]), font=nf, fill=ac); y += 190
        title = s.get("title", "")
        if title:
            f, lines, sz = fit(dr, title, path, 110 if cover else 78, W - 2 * M, 640 if cover else 360)
            if cover: y = (H - len(lines) * sz * 1.18) // 2 - 40
            for l in lines:
                dr.text((M, y), l, font=f, fill=tc); y += int(sz * 1.18)
            y += 40
        body = s.get("body", "")
        if body:
            f, lines, sz = fit(dr, body, path, 50, W - 2 * M, H - y - 200)
            for l in lines:
                dr.text((M, y), l, font=f, fill=tc if cover else tuple(int(c * .85 + 20) for c in fg)); y += int(sz * 1.3)
        if not cover:
            dr.rectangle([M, 60, M + 90, 70], fill=ac)
        foot = ImageFont.truetype(path, 34) if path else ImageFont.load_default()
        dr.text((M, H - 100), name, font=foot, fill=tc)
        if not cta:
            dr.text((W - M - 90, H - 100), f"{i}/{n}", font=foot, fill=tc)
        im.save(os.path.join(out, f"slide-{i:02d}.png"))
    print(os.path.join(out, "slide-01.png"))

if __name__ == "__main__":
    main()
