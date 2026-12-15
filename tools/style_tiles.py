"""Tile styles: her real video sits in a designed frame (phone, post card, polaroid, rounded tile) with graphics around it."""
import math, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import render_kit as K
import style_lib as L
from style_lib import F, ink, wrap, fit_font, tracked, tracked_w, hx, glow_layer, comp

BLACKTXT = "#14141A"


def card(w, h, r, fill, outline=None, ow=0, sh=(26, (0, 12), .2)):
    return K.rounded_card(int(w), int(h), int(r), fill, outline=outline, outline_w=ow, shadow=sh, pad=50, highlight=False)


def paste(canvas, spr, x, y): K._clip_paste(canvas, spr, int(x), int(y))


def put_card(canvas, x, y, w, h, r, fill, **kw):
    sp, (ox, oy) = card(w, h, r, fill, **kw); paste(canvas, sp, x - ox, y - oy)


def idea_list(gen, i, n=4):
    lo = max(0, i - n + 1); return [(j, gen.ideas[j]["phrase"]) for j in range(lo, i + 1)]


def compose_tile(gen, t):
    g = gen.g; CW, CH = g.CW, g.CH; tall = g.shape == "9:16"; kind = gen.spec["tile"]; els = []
    canvas = Image.fromarray(gen.bg).convert("RGBA")
    idea = gen.idea_at(t)
    if idea is None: idea = (0, {"phrase": "", "key": "", "s": 0, "e": 1, "words": []})
    gh = gen.spec.get("ghost")
    if gh and idea[1]["key"] and (not tall or gh.get("tall")):
        wd = idea[1]["key"].upper(); ax0 = CW * gh.get("x0", .5); aw = (CW - ax0) * .96; fg_ = F(gh["font"], int(CH * gh.get("size", .3)))
        while ink(wd, fg_)[0] > aw and fg_.size > 40: fg_ = F(gh["font"], fg_.size - 8)
        gw, gh_, gx, gy = ink(wd, fg_); gcx = ax0 + (CW - ax0) / 2; gcy = CH * gh.get("cy", .5)
        lay = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); ImageDraw.Draw(lay).text((gcx - gw / 2 - gx, gcy - gh_ / 2 - gy), wd, font=fg_, fill=hx(gh["color"]) + (int(255 * gh.get("alpha", .12)),)); canvas.alpha_composite(lay)
        els.append({"id": "ghost", "role": "decor", "kind": "light", "box": [int(gcx - gw / 2), int(gcy - gh_ / 2), int(gw), int(gh_)], "z": "front"})
    i, c = idea; fn = globals()["t_" + kind]; res = fn(gen, canvas, els, t, i, c, tall, CW, CH)
    if isinstance(res, tuple): return res
    gen.caption(canvas, t, els, idea) if (gen.spec.get("cap") and kind != "signature") else None
    return canvas.convert("RGB"), els


def tile_rect_set(gen, rect): gen.tile_rect = rect


def t_tutorial(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = g.m
    if tall: sc = (m * 1.4, CH * .06, CW - m * 1.4, CH * .37); vt = (m * 1.4, CH * .40, CW - m * 1.4, CH * .925)
    else: sc = (m * 1.6, CH * .09, CW * .55, CH * .91); vt = (CW * .58, CH * .09, CW - m * 1.6, CH * .91)
    x0, y0, x1, y1 = sc; w, h = x1 - x0, y1 - y0
    put_card(cv, x0, y0, w, h, 34, (255, 255, 255, 255)); d = ImageDraw.Draw(cv)
    for k, col in enumerate(("#FF5F57", "#FEBC2E", "#28C840")): d.ellipse([x0 + 26 + k * 30, y0 + 24, x0 + 44 + k * 30, y0 + 42], fill=hx(col) + (255,))
    ft = F("inter", int(h * .08 if tall else h * .05)); d.text((x0 + 26, y0 + 58), "Advanced search", font=ft, fill=hx(BLACKTXT) + (255,))
    rows = idea_list(gen, max(i, 0), 3 if tall else 4); rh = int((h - ft.size * 3.6) / (4 if not tall else 3.3)); rh = min(rh, int(h * .2))
    fr = F("interb", int(rh * .33)); yy = y0 + ft.size * 2.6
    for j, txt in rows:
        cur = j == i; d.rounded_rectangle([x0 + 24, yy, x1 - 24, yy + rh * .78], int(rh * .3), fill=(247, 247, 250, 255), outline=hx("#D81B7A") + (255,) if cur else (225, 225, 232, 255), width=5 if cur else 2)
        d.text((x0 + 24 + rh * .3, yy + rh * .39 - ink(txt, fr)[1] / 2 - ink(txt, fr)[3]), txt, font=fit_font("interb", txt, w - 48 - rh * .6, int(fr.size)), fill=hx(BLACKTXT) + (255,))
        ftx = fit_font("interb", txt, w - 48 - rh * .6, int(fr.size)); tw_, th_r = ink(txt, ftx)[0], ink(txt, ftx)[1]
        els.append({"id": f"row{j}", "role": "card", "box": [int(x0 + 24 + rh * .3 - 6), int(yy + rh * .39 - th_r / 2 - 6), int(tw_ + 12), int(th_r + 12)], "text": txt, "fg": BLACKTXT, "bg": "#F7F7FA", "z": "front"}); yy += rh * .9
    bw_, bh_ = int(w * .42), int(rh * .85); bx, by = x1 - 24 - bw_, y1 - 22 - bh_
    last = i >= len(gen.ideas) - 1; d.rounded_rectangle([bx, by, bx + bw_, by + bh_], bh_ // 2, fill=hx("#C2185B" if last else "#6B6B75") + (255,))
    fb = F("interb", int(bh_ * .5)); lab = "Search"; d.text((bx + (bw_ - ink(lab, fb)[0]) / 2 - ink(lab, fb)[2], by + (bh_ - ink(lab, fb)[1]) / 2 - ink(lab, fb)[3]), lab, font=fb, fill=(255, 255, 255, 255))
    els.append({"id": "btn", "role": "label", "box": [int(bx + bw_ * .15), int(by + bh_ * .2), int(bw_ * .7), int(bh_ * .6)], "text": lab, "fg": "#FFFFFF", "bg": "#C2185B" if last else "#6B6B75", "z": "front"})
    gen.video_tile(cv, vt, 36, cyf=1.7); gen.tile_rect = vt
    badge = f"STEP {i + 1} / {len(gen.ideas)}"; fbd = F("interb", int(CH * .02)); bwid = int(tracked_w(badge, fbd, .1) + fbd.size * 1.6); bht = int(fbd.size * 2.0)
    bx_ = x1 - 24 - bwid; by_ = y0 + 22; put_card(cv, bx_, by_, bwid, bht, bht // 2, (24, 24, 30, 245), sh=None); d = ImageDraw.Draw(cv); tracked(d, (bx_ + fbd.size * .8, by_ + (bht - ink("H", fbd)[1]) / 2 - ink("H", fbd)[3]), badge, fbd, (255, 255, 255, 255), .1)
    els.append({"id": "badge", "role": "label", "box": [int(bx_), int(by_), bwid, bht], "text": badge, "fg": "#FFFFFF", "bg": "#18181E", "z": "front"})
    els.append({"id": "vt", "role": "video_tile", "box": [int(v) for v in (vt[0], vt[1], vt[2] - vt[0], vt[3] - vt[1])]})


def t_podcast(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = g.m
    if tall: vt = (m * 1.4, CH * .27, CW - m * 1.4, CH * .85); hl = (m * 1.6, CH * .07, CW - m * 1.6, CH * .24)
    else: vt = (CW * .46, CH * .08, CW - m * 1.6, CH * .92); hl = (m * 1.6, CH * .12, CW * .43, CH * .88)
    d = ImageDraw.Draw(cv); txt = c["phrase"].upper() or "LISTEN"; wmax = hl[2] - hl[0]
    f = fit_font("interblack", txt, wmax * .98, int(CH * (.06 if tall else .08))); lines = wrap(txt, f, wmax, 3); lh = int(f.size * 1.2)
    yy = hl[1] + max(0, ((hl[3] - hl[1]) - lh * len(lines)) / 2); ytop = yy
    for k, ln in enumerate(lines):
        w = ink(ln, f)[0]; x = hl[0] + (0 if not tall else (wmax - w) / 2)
        fg = "#FFFFFF"
        if k == len(lines) - 1: d.rounded_rectangle([x, yy + lh - 6, x + w, yy + lh + 2], 4, fill=hx("#FF2E93") + (255,))
        d.text((x - ink(ln, f)[2], yy + (lh - ink(ln, f)[1]) / 2 - ink(ln, f)[3] - 2), ln, font=f, fill=hx(fg) + (255,)); yy += lh
    els.append({"id": "head", "role": "title", "box": [int(hl[0]) - 4, int(ytop), int(max(ink(l_, f)[0] for l_ in lines)) + 8, int(max(lh * len(lines), 10)) + 8], "text": txt, "fg": "#FFFFFF", "bg": "#0B0B0E", "z": "front"})
    gen.video_tile(cv, vt, 40, border="#2E2E38", bw=6); gen.tile_rect = vt
    tag = "NOW PLAYING"; ft = F("interb", int(CH * .018)); tw = int(tracked_w(tag, ft, .12) + ft.size * 1.6); th = int(ft.size * 2)
    tx_ = hl[0]; ty_ = ytop + lh * len(lines) + 22; put_card(cv, tx_, ty_, tw, th, th // 2, (255, 255, 255, 255), sh=None); d = ImageDraw.Draw(cv); tracked(d, (tx_ + ft.size * .8, ty_ + (th - ink("H", ft)[1]) / 2 - ink("H", ft)[3]), tag, ft, hx(BLACKTXT) + (255,), .12)
    els.append({"id": "tag", "role": "label", "box": [int(tx_), int(ty_), tw, th], "text": tag, "fg": BLACKTXT, "bg": "#FFFFFF", "z": "front"})
    bx = vt[2] - 28 - 7 * 14; by = vt[1] + 22 + th
    for k in range(7):
        hh = int(10 + 30 * abs(math.sin(t * 6 + k * .9))); d.rounded_rectangle([bx + k * 14, vt[1] + 22 + th / 2 - hh / 2 + 0, bx + k * 14 + 8, vt[1] + 22 + th / 2 + hh / 2], 4, fill=hx("#FF2E93") + (255,))
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), int(vt[2] - vt[0]), int(vt[3] - vt[1])]})


def t_appworld(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = g.m
    if tall: ph = (CW * .18, CH * .13, CW * .82, CH * .74)
    else: ph = (CW * .16, CH * .08, CW * .16 + (CH * .84) * .5, CH * .92)
    pw, phh = ph[2] - ph[0], ph[3] - ph[1]; d = ImageDraw.Draw(cv)
    put_card(cv, ph[0], ph[1], pw, phh, pw * .13, (22, 22, 28, 255), sh=(34, (0, 24), .3)); inner = (ph[0] + 14, ph[1] + 14, ph[2] - 14, ph[3] - 14)
    gen.video_tile(cv, inner, int(pw * .11), shadow=False); gen.tile_rect = (inner[0], inner[1] + (inner[3] - inner[1]) * .55, inner[2], inner[3] - 10)
    d = ImageDraw.Draw(cv); d.rounded_rectangle([ph[0] + pw * .36, ph[1] + 22, ph[0] + pw * .64, ph[1] + 44], 11, fill=(22, 22, 28, 255))
    items = [gen.ideas[j]["phrase"] for j in range(max(0, i - 2), i + 1)]; f = F("interb", int(CH * (.022 if tall else .042))); rowh = int(f.size * 2.2)
    cw_ = int(pw * (.78 if tall else 1.55)); ch_ = rowh * len(items) + int(f.size * 1.2)
    cx_ = (CW - cw_) / 2 if tall else ph[2] + CW * .08; cy_ = ph[3] + CH * .03 if tall else ph[1] + (phh - ch_) / 2
    if not tall: cw_ = int(min(cw_, CW - cx_ - g.m * 1.6))
    if tall: cx_ = min(cx_, CW - m * 1.4 - cw_)
    put_card(cv, cx_, cy_, cw_, ch_, f.size, (255, 255, 255, 250)); d = ImageDraw.Draw(cv); y = cy_ + f.size * .6
    for k, it in enumerate(items):
        done = k < len(items) - 1; col = hx("#FF2E93") if done else (120, 120, 130)
        d.ellipse([cx_ + f.size * .6, y + rowh * .2, cx_ + f.size * .6 + rowh * .55, y + rowh * .2 + rowh * .55], fill=col + (255,))
        ft = fit_font("interb", it, cw_ - rowh * 1.4, f.size); d.text((cx_ + f.size * 1.1 + rowh * .55, y + (rowh - ink(it, ft)[1]) / 2 - ink(it, ft)[3]), it, font=ft, fill=(20, 20, 24, 255) if done else (85, 85, 95, 255)); y += rowh
    tw_ = max(ink(it, fit_font("interb", it, cw_ - rowh * 1.4, f.size))[0] for it in items)
    els.append({"id": "chk", "role": "card", "box": [int(cx_ + f.size * 1.1 + rowh * .55 - 6), int(cy_ + f.size * .6), int(tw_ + 12), int(rowh * len(items))], "text": " ".join(items), "fg": "#14141A", "bg": "#FFFFFF", "z": "front"})
    ttl = f"Step {i + 1}: {c['key']}" if c["key"] else "Step 1"; ft = fit_font("inter", ttl, (CW - 2 * m) * .8 if tall else CW * .36, int(CH * (.04 if tall else .075)))
    tx = (CW - ink(ttl, ft)[0]) / 2 if tall else ph[2] + CW * .08; ty = CH * .075 if tall else CH * .1
    d.text((tx - ink(ttl, ft)[2], ty - ink(ttl, ft)[3]), ttl, font=ft, fill=hx(BLACKTXT) + (255,))
    els.append({"id": "ttl", "role": "title", "box": [int(tx), int(ty), int(ink(ttl, ft)[0]), int(ink(ttl, ft)[1])], "text": ttl, "fg": BLACKTXT, "bg": "#E8DDF8", "z": "front"})
    els.append({"id": "vt", "role": "video_tile", "box": [int(inner[0]), int(inner[1]), int(inner[2] - inner[0]), int(inner[3] - inner[1])]})


def t_bento(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = int(g.m * 1.2); gap = 24; d = ImageDraw.Draw(cv)
    if tall: vt = (m, m * 1.4, CW - m, CH * .58); t2 = (m, CH * .58 + gap, CW * .5 - gap / 2, CH * .78); t3 = (CW * .5 + gap / 2, CH * .58 + gap, CW - m, CH * .78); t4 = (m, CH * .78 + gap, CW - m, CH - m * 1.4)
    else: vt = (m, m, CW * .38, CH - m); t2 = (CW * .38 + gap, m, CW * .66, CH * .5 - gap / 2); t3 = (CW * .38 + gap, CH * .5 + gap / 2, CW * .66, CH - m); t4 = (CW * .66 + gap, m, CW - m, CH - m)
    gen.video_tile(cv, vt, 40, cyf=1.4); gen.tile_rect = vt
    x0, y0, x1, y1 = t2; put_card(cv, x0, y0, x1 - x0, y1 - y0, 36, (22, 22, 28, 255)); d = ImageDraw.Draw(cv)
    age = max(0, t - c["s"]); num = f"{int(round((i + 1) * K.smoothstep(age / .7))):02d}"; fn = F("inter", int((y1 - y0) * .42)); d.text((x0 + 30 - ink(num, fn)[2], y0 + 24 - ink(num, fn)[3]), num, font=fn, fill=(255, 255, 255, 255))
    lab = c["phrase"].upper(); fl = fit_font("interb", lab, x1 - x0 - 60, int((y1 - y0) * .12)); d.text((x0 + 30, y1 - 30 - ink(lab, fl)[1] - ink(lab, fl)[3]), lab, font=fl, fill=hx("#FF7FB8") + (255,))
    els.append({"id": "num", "role": "card", "box": [int(x0 + 24), int(y0 + 20), int(x1 - x0 - 48), int(y1 - y0 - 40)], "text": num + " " + lab, "fg": "#FFFFFF", "bg": "#16161C", "z": "front"})
    x0, y0, x1, y1 = t3; put_card(cv, x0, y0, x1 - x0, y1 - y0, 36, (255, 255, 255, 255)); d = ImageDraw.Draw(cv)
    items = [gen.ideas[j]["phrase"] for j in range(max(0, i - 1), i + 1)]; fr = F("interb", int((y1 - y0) * .1)); yy = y0 + 30
    for it in items:
        ft = fit_font("interb", it, x1 - x0 - 120, fr.size); d.ellipse([x0 + 28, yy + 4, x0 + 28 + fr.size, yy + 4 + fr.size], fill=hx("#C2185B") + (255,)); d.text((x0 + 48 + fr.size, yy - ink(it, ft)[3] + 2), it, font=ft, fill=hx(BLACKTXT) + (255,)); yy += fr.size * 2.1
    els.append({"id": "rep", "role": "card", "box": [int(x0 + 44 + fr.size), int(y0 + 24), int(x1 - x0 - 120 - fr.size), int(fr.size * 2.1 * len(items))], "text": " ".join(items), "fg": BLACKTXT, "bg": "#FFFFFF", "z": "front"})
    x0, y0, x1, y1 = t4; put_card(cv, x0, y0, x1 - x0, y1 - y0, 36, (255, 255, 255, 255)); d = ImageDraw.Draw(cv)
    fb = F("interb", int(min(y1 - y0, x1 - x0) * .07)); d.text((x0 + 30, y0 + 26 - ink("A", fb)[3]), "LIVE APP", font=fb, fill=(120, 120, 130, 255))
    rows = [gen.ideas[j]["phrase"] for j in range(max(0, i - 2), i + 1)]; yy = y0 + 30 + fb.size * 2
    for r_ in rows:
        d.rounded_rectangle([x0 + 28, yy, x1 - 28, yy + fb.size * 2.3], int(fb.size), fill=(246, 246, 250, 255), outline=hx("#8C0D4C") + (255,) if r_ == rows[-1] else (225, 225, 232, 255), width=4 if r_ == rows[-1] else 2)
        ft = fit_font("interb", r_, x1 - x0 - 90, fb.size * 1.1); d.text((x0 + 48, yy + fb.size * 1.15 - ink(r_, ft)[1] / 2 - ink(r_, ft)[3]), r_, font=ft, fill=hx(BLACKTXT) + (255,)); yy += fb.size * 2.7
    els.append({"id": "app", "role": "card", "box": [int(x0 + 40), int(y0 + 30 + fb.size * 2), int(x1 - x0 - 80), int(fb.size * 2.7 * len(rows))], "text": " ".join(rows), "fg": BLACKTXT, "bg": "#FFFFFF", "z": "front"})
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), int(vt[2] - vt[0]), int(vt[3] - vt[1])]})


def t_post(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = int(g.m * 1.4)
    if tall: pc = (m, CH * .07, CW - m, CH * .93)
    else: pc = (m, CH * .07, CW * .56, CH * .93)
    x0, y0, x1, y1 = pc; w = x1 - x0; put_card(cv, x0, y0, w, y1 - y0, 40, (21, 24, 28, 255), outline=(60, 66, 74, 255), ow=2); d = ImageDraw.Draw(cv)
    ax, ay = (x0 + 28, y0 + 28) if tall else (int(CW * .6), int(CH * .2))
    av = int(w * .1); d.ellipse([ax, ay, ax + av, ay + av], fill=hx("#FF2E93") + (255,)); fa = F("inter", int(av * .5)); d.text((ax + (av - ink("C", fa)[0]) / 2 - ink("C", fa)[2], ay + (av - ink("C", fa)[1]) / 2 - ink("C", fa)[3]), "C", font=fa, fill=(255, 255, 255, 255))
    fn = F("interb", int(av * .38)); d.text((ax + av + 18, ay + 2 - ink("C", fn)[3]), "Creator", font=fn, fill=(255, 255, 255, 255)); fh = F("interm", int(av * .32)); d.text((ax + av + 18, ay + 2 + fn.size * 1.25 - ink("@", fh)[3]), "@creator · now", font=fh, fill=(139, 148, 158, 255))
    els.append({"id": "who", "role": "label", "box": [int(ax + av + 14), int(ay - 2), int(ink("@creator · now", fh)[0] + 8), int(fn.size * 2.3)], "text": "Creator @creator now", "fg": "#FFFFFF", "bg": "#15181C", "z": "front"})
    ptxt = (c["phrase"] or "watch this") if tall else ""; ff = fit_font("interb", ptxt, w - 56, int(av * .62)); lines = wrap(ptxt, ff, w - 56, 2); yy = (y0 + 28 + av + 22) if tall else (y0 + 24)
    for ln in lines: d.text((x0 + 28 - ink(ln, ff)[2], yy - ink(ln, ff)[3]), ln, font=ff, fill=(255, 255, 255, 255)); yy += ff.size * 1.25
    if ptxt: els.append({"id": "ptxt", "role": "title", "box": [int(x0 + 24), int(y0 + 28 + av + 18), int(w - 48), int(ff.size * 1.25 * len(lines) + 8)], "text": ptxt, "fg": "#FFFFFF", "bg": "#15181C", "z": "front"})
    vt = (x0 + 24, yy + 10, x1 - 24, y1 - 24 - av * .9)
    gen.video_tile(cv, vt, 30, shadow=False, zoom=(2.3 if tall else 2.3), cyf=(1.3 if tall else 1.0)); gen.tile_rect = vt; d = ImageDraw.Draw(cv); ay = y1 - 24 - av * .7
    for k, name in enumerate(("reply", "repost", "heart", "views", "bookmark", "share")):
        cx_ = x0 + 28 + (w - 56) * (k / 5.0); cy_ = ay + av * .25
        if name == "reply": d.rounded_rectangle([cx_ - 14, cy_ - 11, cx_ + 14, cy_ + 9], 8, outline=(139, 148, 158, 255), width=3)
        elif name == "repost": d.rounded_rectangle([cx_ - 14, cy_ - 10, cx_ + 14, cy_ + 10], 6, outline=(139, 148, 158, 255), width=3)
        elif name == "heart": d.polygon([(cx_, cy_ + 12), (cx_ - 15, cy_ - 2), (cx_ - 9, cy_ - 12), (cx_, cy_ - 5), (cx_ + 9, cy_ - 12), (cx_ + 15, cy_ - 2)], outline=(139, 148, 158, 255), width=3)
        elif name == "views": [d.rectangle([cx_ - 14 + q * 10, cy_ + 10 - (8 + q * 7), cx_ - 8 + q * 10, cy_ + 10], fill=(139, 148, 158, 255)) for q in range(3)]
        elif name == "bookmark": d.polygon([(cx_ - 10, cy_ - 13), (cx_ + 10, cy_ - 13), (cx_ + 10, cy_ + 13), (cx_, cy_ + 5), (cx_ - 10, cy_ + 13)], outline=(139, 148, 158, 255), width=3)
        else: d.line([cx_ - 12, cy_ + 8, cx_, cy_ - 12, cx_ + 12, cy_ + 8], fill=(139, 148, 158, 255), width=3)
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), int(vt[2] - vt[0]), int(vt[3] - vt[1])]})
    if not tall:
        big = c["key"].upper() or "WATCH"; fb = fit_font("inter", big, CW * .36, int(CH * .16)); w2, h2, ox, oy = ink(big, fb)
        bx = CW * .6 + (CW * .4 - m - w2) / 2; by = (CH - h2) / 2
        d.text((bx - ox, by - oy), big, font=fb, fill=(255, 255, 255, 255)); els.append({"id": "big", "role": "title", "box": [int(bx) - 14, int(by) - 12, int(w2) + 28, int(h2) + 24], "text": big, "fg": "#FFFFFF", "bg": "#0D0D12", "z": "front"})


def t_notebook(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = int(g.m * 1.6); d = ImageDraw.Draw(cv)
    txt = c["phrase"].upper() or "YOUR BIG IDEA"; area_w = CW - 2 * m if tall else CW * .42
    f = F("poppins", int(CH * (.07 if tall else .075))); lines = wrap(txt, f, area_w, 3)
    while max(ink(l_, f)[0] for l_ in lines) > area_w and f.size > 40: f = F("poppins", f.size - 4); lines = wrap(txt, f, area_w, 3)
    y = CH * (.1 if tall else .14); xs = m
    for k, ln in enumerate(lines):
        d.text((xs - ink(ln, f)[2], y - ink(ln, f)[3]), ln, font=f, fill=hx("#2A2A32" if k == 0 else "#B8105F") + (255,)); y += f.size * 1.2
    els.append({"id": "h", "role": "title", "box": [int(xs), int(CH * (.1 if tall else .14)), int(area_w), int(f.size * 1.2 * len(lines))], "text": txt, "fg": "#2A2A32", "bg": "#F8F1E7", "z": "front"})
    lab = "THE PROCESS"; fl = F("interb", int(CH * .02)); lw = int(tracked_w(lab, fl, .12) + fl.size * 2); lh = int(fl.size * 2.2); put_card(cv, xs, y + 10, lw, lh, lh // 2, (255, 255, 255, 255), sh=(10, (0, 4), .14)); d = ImageDraw.Draw(cv); tracked(d, (xs + fl.size, y + 10 + (lh - ink("H", fl)[1]) / 2 - ink("H", fl)[3]), lab, fl, hx("#2A2A32") + (255,), .12)
    els.append({"id": "pill", "role": "label", "box": [int(xs), int(y + 10), lw, lh], "text": lab, "fg": "#2A2A32", "bg": "#FFFFFF", "z": "front"}); y += lh + 40
    items = idea_list(gen, i, 2 if tall else 4); fr = F("poppinsb", int(CH * (.026 if tall else .034))); rh = int(fr.size * 2.4); r = rh * .36
    for j, it in items:
        d.ellipse([xs, y + rh * .1, xs + r * 2, y + rh * .1 + r * 2], fill=hx("#E0187C") + (255,)); fn = F("poppinsb", int(r * 1.1)); n = str(j + 1); d.text((xs + r - ink(n, fn)[0] / 2 - ink(n, fn)[2], y + rh * .1 + r - ink(n, fn)[1] / 2 - ink(n, fn)[3]), n, font=fn, fill=(255, 255, 255, 255))
        ft = fit_font("poppinsb", it.upper(), area_w - r * 3, fr.size); d.text((xs + r * 2.6, y + rh * .1 + r - ink(it.upper(), ft)[1] / 2 - ink(it.upper(), ft)[3]), it.upper(), font=ft, fill=hx("#2A2A32") + (255,))
        els.append({"id": f"it{j}", "role": "label", "box": [int(xs + r * 2.5), int(y + rh * .1 + r - ft.size * .5), int(ink(it.upper(), ft)[0] + 8), int(ft.size)], "text": it.upper(), "fg": "#2A2A32", "bg": "#F8F1E7", "z": "front"}); y += rh
    sz = int(CW * .60) if tall else int(CH * .62); vt = (CW - g.m - sz, CH * .96 - sz, CW - g.m, CH * .96) if tall else (CW - g.m * 2 - sz, CH * .92 - sz, CW - g.m * 2, CH * .92)
    put_card(cv, vt[0] - 8, vt[1] - 8, sz + 16, sz + 16, 40, (255, 255, 255, 255)); gen.video_tile(cv, vt, 32, headonly=True); gen.tile_rect = vt
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), sz, sz]})


def t_pinkframe(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = int(g.m * 1.6); d = ImageDraw.Draw(cv)
    word = (c["key"] or "IDEA").upper(); area = CW - 2 * m if tall else CW * .46
    f = fit_font("poppinsblk", word, area, int(CH * (.12 if tall else .2))); w, h, ox, oy = ink(word, f); y = CH * (.1 if tall else .3)
    kick = f"STEP {i + 1}"; fk = F("interb", int(CH * .022)); lw = int(tracked_w(kick, fk, .12) + fk.size * 2); lh = int(fk.size * 2.2)
    put_card(cv, m, y - lh - 20, lw, lh, lh // 2, (255, 255, 255, 255), sh=None); d = ImageDraw.Draw(cv); tracked(d, (m + fk.size, y - lh - 20 + (lh - ink("H", fk)[1]) / 2 - ink("H", fk)[3]), kick, fk, hx("#C2005F") + (255,), .12)
    els.append({"id": "pill", "role": "label", "box": [m, int(y - lh - 20), lw, lh], "text": kick, "fg": "#C2005F", "bg": "#FFFFFF", "z": "front"})
    d.text((m - ox, y - oy), word, font=f, fill=(255, 255, 255, 255)); els.append({"id": "h", "role": "title", "box": [m, int(y), int(w), int(h)], "text": word, "fg": "#FFFFFF", "bg": "#E0187C", "z": "front"})
    sub = c["phrase"]; fs = fit_font("poppinsb", sub, area, int(CH * .03)); d.text((m - ink(sub, fs)[2], y + h + 24 - ink(sub, fs)[3]), sub, font=fs, fill=(255, 255, 255, 255))
    els.append({"id": "sub", "role": "title", "box": [m, int(y + h + 22), int(ink(sub, fs)[0]), int(ink(sub, fs)[1]) + 6], "text": sub, "fg": "#FFFFFF", "bg": "#D6006E", "z": "front"})
    if tall: vt = (CW * .06, CH * .38, CW * .94, CH * .90)
    else: vt = (CW * .55, CH * .1, CW - m, CH * .86)
    gen.video_tile(cv, vt, 40, border="#FFFFFF", bw=6); gen.tile_rect = vt
    ys = int(CH * .94); fr = min(1, t / max(gen.dur, 1)); d = ImageDraw.Draw(cv); d.rounded_rectangle([m, ys, CW - m, ys + 12], 6, fill=(255, 255, 255, 110)); d.rounded_rectangle([m, ys, m + (CW - 2 * m) * fr, ys + 12], 6, fill=(255, 255, 255, 255)); d.ellipse([m + (CW - 2 * m) * fr - 14, ys - 8, m + (CW - 2 * m) * fr + 14, ys + 20], fill=(255, 255, 255, 255))
    els.append({"id": "slider", "role": "decor", "kind": "progress", "box": [m, ys - 8, CW - 2 * m, 28], "z": "front"})
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), int(vt[2] - vt[0]), int(vt[3] - vt[1])]})


def t_diary(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; m = int(g.m * 1.6)
    if tall: vt = (CW * .14, CH * .07, CW * .86, CH * .07 + CW * .72 * 1.1)
    else: vt = (CW * .36, CH * .06, CW * .36 + CH * .72 * .85, CH * .06 + CH * .72)
    pad = 22; px0, py0, px1, py1 = vt[0] - pad, vt[1] - pad, vt[2] + pad, vt[3] + pad + 70
    put_card(cv, px0, py0, px1 - px0, py1 - py0, 8, (255, 255, 255, 255), sh=(24, (0, 14), .3)); gen.video_tile(cv, vt, 6, shadow=False); gen.tile_rect = vt
    d = ImageDraw.Draw(cv); tp = Image.new("RGBA", (int((px1 - px0) * .3), 38), (255, 214, 232, 200)); cv.alpha_composite(tp, (int((px0 + px1) / 2 - tp.width / 2), int(py0 - 16)))
    els.append({"id": "vt", "role": "video_tile", "box": [int(vt[0]), int(vt[1]), int(vt[2] - vt[0]), int(vt[3] - vt[1])]})
    sw = px1 - px0; fcap = fit_font("caveat", c["phrase"], sw * .8, 52); d2 = ImageDraw.Draw(cv); cw_, ch_, cl_, ct_ = ink(c["phrase"], fcap)
    d2.text((px0 + (sw - cw_) / 2 - cl_, vt[3] + pad + (70 - ch_) / 2 - ct_ + 8), c["phrase"], font=fcap, fill=(43, 36, 32, 255))
    els.append({"id": "polcap", "role": "card", "box": [int(px0 + (sw - cw_) / 2) - 8, int(vt[3] + pad + (70 - ch_) / 2 + 8) - 6, int(cw_) + 16, int(ch_) + 12], "text": c["phrase"], "fg": "#2B2420", "bg": "#FFFFFF", "z": "front"})
    items = [(j, gen.ideas[j]["phrase"]) for j in range(max(0, i - 1), i + 1)]
    if len(items) < 2 and i + 1 < len(gen.ideas): items.append((i + 1, gen.ideas[i + 1]["phrase"]))
    nw = int(CW * (.44 if tall else .25)); nh = int(CH * (.15 if tall else .3)); y0 = py1 + 40 if tall else CH * .15
    for k, (j, txt) in enumerate(items):
        col = ("#FFE45C", "#FFB3D1")[j % 2]; rot = (-6, 5)[j % 2]; sp, (ox, oy) = card(nw, nh, 6, hx(col) + (255,), sh=(14, (0, 8), .28)); dd = ImageDraw.Draw(sp)
        ft = F("serifi", int(nh * .3)); lns = wrap(txt, ft, nw * .84, 2)
        while max(ink(l_, ft)[0] for l_ in lns) > nw * .84 and ft.size > 14: ft = F("serifi", ft.size - 2); lns = wrap(txt, ft, nw * .84, 2)
        lh_ = int(ft.size * 1.15); y_ = oy + (nh - lh_ * len(lns)) / 2
        for l_ in lns: dd.text((ox + (nw - ink(l_, ft)[0]) / 2 - ink(l_, ft)[2], y_ - ink(l_, ft)[3] + (lh_ - ink(l_, ft)[1]) / 2), l_, font=ft, fill=(43, 36, 32, 255)); y_ += lh_
        dd.rectangle([sp.width / 2 - nw * .14, oy - 14, sp.width / 2 + nw * .14, oy + 12], fill=(255, 255, 255, 170)); sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
        x = (m + k * (CW - 2 * m - nw)) if tall else (m if (k == 0 or CW / CH < 1.5) else min(px1 + 60, CW - m - nw * 1.12)); y = y0 + k * nh * .5 if tall else (y0 if k == 0 else y0 + nh * (1.4 if CW / CH >= 1.5 else 1.15))
        paste(cv, sp, x - 50, y - 50); els.append({"id": f"n{k}", "role": "card", "box": [int(x + nw * .1), int(y + nh * .1), int(nw * .8), int(nh * .8)], "text": txt, "fg": "#2B2420", "bg": col, "z": "front"})


def t_signature(gen, cv, els, t, i, c, tall, CW, CH):
    g = gen.g; arr = np.asarray(cv.convert("RGB")).astype(np.float32); src = gen.cur_src
    if src is not None:
        M = np.float32([[g.s, 0, g.px], [0, g.s, g.py]]); arr = cv2.warpAffine(src, M, (CW, CH), flags=cv2.INTER_AREA if g.s < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    if tall:
        yy = np.linspace(0, 1, CH, dtype=np.float32)[:, None]; k = np.clip(1 - yy / .62, 0, 1) ** 1.4
        top = np.array(hx("#12000D"), np.float32); mid = np.array(hx("#8A0F55"), np.float32); col = top * np.clip(1 - yy / .3, 0, 1)[..., None] + mid * (1 - np.clip(1 - yy / .3, 0, 1))[..., None]
        arr = arr * (1 - k[..., None] * .92) + col * (k[..., None] * .92)
        canvas = Image.fromarray(K.finish(arr)).convert("RGBA"); d = ImageDraw.Draw(canvas); zn = gen.zone()
        cw = int(CW * .88); ch = int(CH * .13); x = int(CW / 2 - cw / 2); y = int(CH * .035)
        put_card(canvas, x, y, cw, ch, int(ch * .12), (22, 14, 22, 245), outline=(70, 50, 70, 255), ow=2); d = ImageDraw.Draw(canvas)
        lab = f"STEP {i + 1}  ·  {c['key'].upper()}"[:26]; fl = F("interb", int(ch * .11)); tracked(d, (x + cw * .06, y + ch * .12 - ink(lab, fl)[3]), lab, fl, (190, 190, 200, 255), .14)
        txt = c["phrase"]; ft = fit_font("bric", txt, cw * .84, int(ch * .3)); d.text((x + cw * .06 - ink(txt, ft)[2], y + ch * .5 - ink(txt, ft)[3]), txt, font=ft, fill=hx("#FF2E93") + (255,))
        els.append({"id": "card", "role": "card", "box": [int(x + cw * .04), int(y + ch * .08), int(cw * .92), int(ch * .84)], "text": lab + " " + txt, "fg": "#FF2E93", "bg": "#160E16", "z": "front"})
        gen.caption(canvas, t, els, (i, c))
        return canvas.convert("RGB"), els
    # wide: split screen, graphics on the left, her vertical video full height on the right
    vw = int(CW * .317); stage = Image.new("RGB", (CW, CH)); sa = np.asarray(K.gradient_bg(CW, CH, "#2A0620", "#05000A")); canvas = Image.fromarray(K.finish(sa.astype(np.float32))).convert("RGBA")
    gen.video_tile(canvas, (CW - vw - g.m, g.m, CW - g.m, CH - g.m), 28, shadow=False); gen.tile_rect = (CW - vw - g.m, CH * .5, CW - g.m, CH - g.m); d = ImageDraw.Draw(canvas); d.rectangle([CW - vw - g.m - 3, 0, CW - vw - g.m, CH], fill=hx("#FF2E93") + (255,))
    els.append({"id": "vt", "role": "video_tile", "box": [CW - vw - g.m, g.m, vw, CH - 2 * g.m]}); els.append({"id": "line", "role": "decor", "kind": "rule", "box": [CW - vw - g.m - 3, 0, 3, CH]})
    cw = int((CW - vw) * .72); ch = int(CH * .5); x = int((CW - vw - cw) / 2); y = int((CH - ch) / 2)
    put_card(canvas, x, y, cw, ch, 30, (22, 14, 22, 245), outline=(70, 50, 70, 255), ow=2); d = ImageDraw.Draw(canvas)
    lab = f"STEP {i + 1}  ·  {c['key'].upper()}"[:26]; fl = F("interb", int(ch * .07)); tracked(d, (x + cw * .06, y + ch * .1 - ink(lab, fl)[3]), lab, fl, (190, 190, 200, 255), .14)
    txt = c["phrase"]; ft = fit_font("bric", txt, cw * .84, int(ch * .16)); d.text((x + cw * .06 - ink(txt, ft)[2], y + ch * .5 - ink(txt, ft)[3]), txt, font=ft, fill=hx("#FF2E93") + (255,))
    els.append({"id": "card", "role": "card", "box": [int(x + cw * .04), int(y + ch * .06), int(cw * .92), int(ch * .88)], "text": lab + " " + txt, "fg": "#FF2E93", "bg": "#160E16", "z": "front"})
    gen.caption(canvas, t, els, (i, c))
    return canvas.convert("RGB"), els
