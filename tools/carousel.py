#!/usr/bin/env python3
"""Make carousel slide pictures from a spec, in one of 5 looks, and fail loudly on any problem.
  carousel.py spec.json out_dir --sheet [--accent #hex] [--name N] [--handle @h] [--avatar img]
        -> ONE picture (looks.jpg) showing the cover + 2 slides of YOUR carousel in all 5 looks
  carousel.py spec.json out_dir --look 1..5 [--accent #hex] [--name N] [--handle @h] [--avatar img]
        -> the real slides (slide-01.jpg ...), contact-sheet.png and cover-grid.png
Looks: 1 Paper (warm, serif)  2 Night (dark, serif)  3 Bold (heavy sans, light)  4 Notes (plain phone-notes)  5 Cards (tweet-style)
Photo looks (need --photo, a clear picture of the person): 6 Star (you cut out, headline behind you, on your colour)
       7 Portrait (your photo on top, headline on a card)  8 Full (your photo fills the cover, headline at the bottom)
       Background of the photo (looks 7 and 8): --bg auto (default: blurs it only if busy) | original | blur | colour (you on your brand colour)
       The photo is placed automatically (face found, head room, text never on the face) and also becomes the small avatar on every slide.
Prints LINT OK, or LINT FAIL and the problems (text too small, too many words, text on a face, no source on a number...).
spec.json = see references/carousel-design-rules.md (theme + slides). The engine is in tools/carousel_engine/."""
import copy, json, os, subprocess, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "carousel_engine", "render_carousel.py")
PHOTO_LOOKS = {6: ("star", "Star", (2,)), 7: ("portrait", "Portrait", (1,)), 8: ("full", "Full photo", (2,))}  # (cover style, name, inner look)
LOOKS = {1: ("editorial", "light", "serif", "Paper"), 2: ("editorial", "dark", "serif", "Night"),
         3: ("editorial", "light", "sans", "Bold"), 4: ("notes", "light", None, "Notes"), 5: ("tweet", "light", None, "Cards")}


def _lum(c):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255 + 0.055) / 1.055) ** 2.4)
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def readable_accent(hexcol, bg=(18, 18, 18), need=4.5):
    """On dark slides a deep brand colour (blue, purple) goes dim; lighten it just enough to read."""
    h = hexcol.lstrip("#"); c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    for _ in range(12):
        ratio = (_lum(c) + 0.05) / (_lum(bg) + 0.05)
        if ratio >= need: break
        c = [int(v + (255 - v) * 0.12) for v in c]
    return "#%02X%02X%02X" % tuple(c)


def run(spec, look, out):
    s = copy.deepcopy(spec); p, m, f, _ = LOOKS[look]
    if m == "dark" and s.get("theme", {}).get("accent"):
        s["theme"]["accent"] = readable_accent(s["theme"]["accent"])
    s.setdefault("theme", {}).update({"preset": p, "mode": m})
    if f: s["theme"]["headline_font"] = f
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "_spec.json"); json.dump(s, open(tmp, "w"))
    r = subprocess.run([sys.executable, ENGINE, tmp, "--out", out], capture_output=True, text=True)
    warns = [l[len("warning: "):] for l in r.stderr.splitlines() if l.startswith("warning: ")]
    if r.returncode != 0: warns.append("the slide maker stopped: " + (r.stderr.strip().splitlines() or ["unknown error"])[-1])
    return warns


BG = "auto"
GENERIC_KICKERS = {"content", "post", "carousel", "topic", "tips", "info", "slide", "cover", "title", "kicker"}


def run_photo(spec, look, out, photo):
    """Cover from carousel_photo.py, inner slides from the engine in a matching look, photo as the avatar."""
    style, _, inner = PHOTO_LOOKS[look]
    sp = copy.deepcopy(spec); sp["theme"]["avatar"] = os.path.abspath(photo)
    warns = run(sp, inner[0], out)
    inner_mode = LOOKS[inner[0]][1]
    # rhythm: slides 3 and 5 are filled with the brand colour so the swipe does not feel flat
    ac = sp["theme"].get("accent", "#D600B4").lstrip("#"); rgb = tuple(int(ac[i:i + 2], 16) for i in (0, 2, 4))
    light = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) > 150
    fgc = "#141212" if light else "#FFFFFF"
    sb = copy.deepcopy(sp); sb["theme"].update({"bg": "#" + ac, "fg": fgc, "muted": fgc, "accent": "#FFE873" if not light else "#FFFFFF"})
    if len(sb["slides"]) >= 5:
        warns_b = run(sb, inner[0], out + "_b")
        import shutil
        for k in (3, 5):
            src = os.path.join(out + "_b", f"slide-{k:02d}.jpg")
            if os.path.exists(src): shutil.copy(src, os.path.join(out, f"slide-{k:02d}.jpg"))
        shutil.rmtree(out + "_b", ignore_errors=True)
    cov = spec["slides"][0]; th = spec["theme"]
    if cov.get("kicker", "").strip().lower() in GENERIC_KICKERS: cov = dict(cov, kicker="")   # a label like CONTENT says nothing: leave it out
    cmd = [sys.executable, os.path.join(HERE, "carousel_photo.py"), style, os.path.abspath(photo), os.path.join(out, "slide-01.jpg"),
           "--title", cov.get("title", ""), "--kicker", cov.get("kicker", ""), "--accent", th.get("accent", "#D600B4"),
           "--name", th.get("name", ""), "--handle", th.get("handle", ""), "--avatar", os.path.abspath(photo), "--bg", BG]
    r = subprocess.run(cmd, capture_output=True, text=True)
    for l in r.stdout.splitlines():
        if l.startswith(" - "): warns.append(l[3:])
    if r.returncode not in (0, 4): warns.append("the photo cover stopped: " + (r.stderr.strip().splitlines() or ["unknown error"])[-1])
    sys.path.insert(0, os.path.join(HERE, "carousel_engine"))
    import render_carousel as rc
    import glob
    paths = sorted(glob.glob(os.path.join(out, "slide-*.jpg")))
    rc.contact_sheet(paths, os.path.join(out, "contact-sheet.png")); rc.cover_tile(paths[0], os.path.join(out, "cover-grid.png"))
    return warns


def main():
    a = sys.argv[1:]; spec = json.load(open(a[0])); out = a[1]
    opt = {}; i = 2
    while i < len(a):
        if a[i] == "--sheet": opt["sheet"] = 1; i += 1
        else: opt[a[i].lstrip("-")] = a[i + 1]; i += 2
    global BG
    BG = opt.get("bg", "auto")
    for key in ("photo", "avatar"):
        if opt.get(key):
            try:
                Image.open(opt[key]).verify()
            except Exception:
                print("LINT FAIL:\n - I cannot open that picture (" + os.path.basename(opt[key]) + "); send a normal photo as JPG or PNG"); sys.exit(4)
    th = spec.setdefault("theme", {})
    for k in ("accent", "name", "handle", "avatar"):
        if k in opt: th[k] = opt[k]
    base = os.path.dirname(os.path.abspath(a[0]))
    if th.get("avatar") and not os.path.isabs(th["avatar"]): th["avatar"] = os.path.join(base, th["avatar"])
    if "sheet" in opt:
        picks = [0, 1, 2] if len(spec["slides"]) >= 3 else list(range(len(spec["slides"])))
        sp = copy.deepcopy(spec); sp["slides"] = [spec["slides"][k] for k in picks]
        rows = []
        order = list(range(1, 6)) + ([6, 7, 8] if opt.get("photo") else [])
        for look in order:
            d = os.path.join(out, f"_look{look}")
            if look >= 6: run_photo(sp, look, d, opt["photo"])
            else: run(sp, look, d)
            ims = [Image.open(os.path.join(d, f"slide-{k + 1:02d}.jpg")).resize((360, 450)) for k in range(len(picks))]
            row = Image.new("RGB", (len(ims) * 380 + 20, 500), (255, 255, 255)); dr = ImageDraw.Draw(row)
            dr.text((10, 8), f"{look}  {(LOOKS[look][3] if look < 6 else PHOTO_LOOKS[look][1])}", fill=(20, 20, 20))
            for k, im in enumerate(ims): row.paste(im, (10 + k * 380, 40))
            rows.append(row)
        sheet = Image.new("RGB", (rows[0].width * 2 + 20, rows[0].height * ((len(rows) + 1) // 2) + 20 * ((len(rows) + 1) // 2)), (235, 235, 235))
        for k, r in enumerate(rows): sheet.paste(r, ((k % 2) * (r.width + 20), (k // 2) * (r.height + 20)))
        os.makedirs(out, exist_ok=True); pth = os.path.join(out, "looks.jpg"); sheet.save(pth, quality=88); print(pth); return
    look = int(opt.get("look", 1))
    if look >= 6 and not opt.get("photo"):
        print("LINT FAIL:\n - this look needs a photo of you (attach one, or pick a look from 1 to 5)"); sys.exit(4)
    warns = run_photo(spec, look, out, opt["photo"]) if look >= 6 else run(spec, look, out)
    try: os.remove(os.path.join(out, "_spec.json"))
    except OSError: pass
    if warns:
        print("LINT FAIL:"); [print(" -", w) for w in warns]; sys.exit(4)
    print(os.path.join(out, "slide-01.jpg")); print("LINT OK")


if __name__ == "__main__":
    main()
