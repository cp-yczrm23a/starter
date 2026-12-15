#!/usr/bin/env python3
"""Rebuild tools/rubrics/styles/<style>.json from .claude/skills/edit-video/styles.md.
Run it whenever styles.md changes:  python3 tools/rubrics/build_style_rubrics.py"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
MD = os.path.join(KIT, ".claude/skills/edit-video/styles.md")
OUT = os.path.join(HERE, "styles"); os.makedirs(OUT, exist_ok=True)
TILE = {"App World", "Bento Grid", "Inside the Post", "Podcast Clip", "Tutorial Split", "Pink Frame", "Sticky Diary", "Ink Notebook"}
FONTS = ["Inter", "Instrument Serif", "Playfair Display", "Poppins", "Montserrat", "Bricolage Grotesque", "Caveat", "JetBrains Mono"]
slug = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
text = open(MD).read()
parts = re.split(r"\n### ", text)[1:]
count = 0
for part in parts:
    name, body = part.split("\n", 1)
    name = name.strip()
    lines = [l.strip() for l in body.split("\n") if l.strip()]
    cut = "Needs cutout" in body
    fields = {}
    notes = []
    for l in lines:
        m = re.match(r"- (Background and light|Text and graphics|Captions|16:9 and 4:3|Layout|Look): (.*)", l)
        if m: fields[m.group(1)] = m.group(2)
        elif l.startswith("- **House notes") or l.startswith("- **Test round") or l.startswith("- **Owner"):
            notes.append(re.sub(r"^- \*\*[^*]+\*\*:?\s*", "", l))
    allt = body
    palette = sorted({h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", allt)})
    cap = fields.get("Captions", "")
    box = None
    low = cap.lower()
    if low.startswith("black box") or "black pill" in low: box = "black"
    elif low.startswith("white pill") or low.startswith("white box"): box = "white"
    elif low.startswith("dark"): box = "dark"
    for n in notes:
        nl = n.lower()
        if "caption box is black" in nl or "black box" in nl and "caption" in nl: box = "black"
        elif "charcoal" in nl and "caption" in nl: box = "dark"
    fonts = [f for f in FONTS if f.lower() in allt.lower()]
    R = []
    def add(rule, auto=None, shapes=None, how="look at real frames of this style and compare to the recipe"):
        r = {"id": f"S{len(R) + 1:02d}", "rule": rule, "how": how}
        if auto: r["auto"] = auto
        if shapes: r["shapes"] = shapes
        R.append(r)
    add(f"Background and light match the recipe: {fields.get('Background and light', 'as in the recipe')}")
    add(f"Signature graphics are present and built as the recipe says: {fields.get('Text and graphics', 'as in the recipe')}")
    add(f"Captions follow the recipe: {cap or 'as in the recipe'}")
    if box: add(f"Caption box colour is {box} in this shape (the same in all three shapes)", auto="caption_colour", how="caption box fill in every layout file")
    else: add("Caption box colour and text colour are exactly the recipe's and the same in all three shapes")
    if fields.get("16:9 and 4:3"):
        add(f"4:3 and 16:9 layout follows the recipe: {fields['16:9 and 4:3']}", shapes=["4:3", "16:9"])
    add("9:16 layout follows the recipe above, with her at her natural filmed framing and the 9:16 safe zones kept", shapes=["9:16"])
    add("Only the recipe's colours appear (plus the buyer's brand colours, black, white and greys)", auto="palette", how="element colours in every layout file")
    add(("Only these fonts appear: " + ", ".join(fonts)) if fonts else "Only fonts from tools/fonts/ appear")
    add(f"Matches previews/{slug(name)}.jpg in background, layout and kind of pop-up; the blue silhouette is never copied, resized to or repositioned for")
    add("Background is changed to the style's own (cutout used) and the cutout is clean" if cut else "Her real background stays (no cutout); no cutout artefacts anywhere")
    add("The style's signature element is visible at least once in every 5 seconds and never idle or frozen")
    add("The look is the same from the first frame to the last (no style drift, no changed colours or fonts half-way)")
    for n in notes: add("House rule: " + n)
    json.dump({"name": name, "slug": slug(name), "cutout": cut, "tile": name in TILE, "caption_box": box, "palette": palette,
               "needs_graphics": True, "rubrics": R}, open(os.path.join(OUT, slug(name) + ".json"), "w"), indent=1)
    count += 1
print(count, "styles written")
