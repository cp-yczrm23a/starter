#!/usr/bin/env python3
"""Write references/rubrics.md from the rubric data (so the document never drifts from the code)."""
import glob, importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
def load(n):
    s = importlib.util.spec_from_file_location(n, os.path.join(HERE, n + ".py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
U = load("universal").U; C = load("commands").KINDS
o = []
o.append("""# Rubrics: the pass/fail gate for every result (read before ANY video, clip, script or post)

**One failed rubric = NON-VIABLE.** A result that fails any rubric is never shown or sent. Fix it and run the gate again (up to 3 times). If it still fails, tell the buyer in one plain sentence and give 2 or 3 choices. The buyer never sees rubric ids, scores or tool words.

## How the gate works
- **AUTO** rubrics are measured by code from the real file (`tools/rubric_check.py`, `tools/visual_qa.py`). A check that cannot be proven (no layout file, no transcript) FAILS.
- **LOOK** rubrics need you to look at real frames (or read the real text) and write the answer with evidence into the answers file. A missing answer, an empty note or `"pass": false` fails. Never answer without looking.
- Every render writes a layout file for each sampled frame (every 0.5 s) with `tools/cplayout.py`, so captions, cards and pop-ups can be measured.
- The final render is re-transcribed and checked, not just the plan.

## Commands
```
python3 tools/rubric_check.py video <out.mp4> --style "<Style>" --shape 9:16 --source <original.mp4> --transcript work/t.json --output-transcript work/out_t.json --layouts work/layouts_916 --answers work/answers_916.json --storyboard-layouts work/sb_layouts_916 --masks work/masks_916 [--small-copy <name-small.mp4>] [--brand "#hex,#hex"]
python3 tools/rubric_check.py video <out.mp4> --kind clean|clip|cutout|blur|background --shape 9:16 --source <original.mp4> --answers work/answers.json
python3 tools/rubric_check.py text <draft.txt> --skill script|repurpose|ideas|brand|optimize-x-profile --answers work/text_answers.json
python3 tools/rubric_check.py list "<Style>"
```
Answers file: `{"U07": {"pass": true, "evidence": "0:00 first word 'So' starts the sentence"}, "_unconfirmed_words": [], "_colours": "brand", "_storyboard_approved": {"shown": true, "approved": true}, "_graphic_words": [{"word": "EASY", "shown_at": 4.1, "said_at": 4.0}], "_measured": {"9:16": {"person_height": 0.62, "face_height": 0.27, "caption_width": 0.41, "caption_contrast": 9.3}}}`

Every styled video is checked in all 3 shapes it was made in. **Per style and shape: 67 universal + 11 to 14 style rubrics = 78 to 81 rubrics** (the minimum is 50).

## A. Universal rubrics (every style, every shape)
| ID | Group | Rule | Checked by |
|---|---|---|---|""")
for rid, grp, rule, how, auto, shapes in U:
    sh = "" if len(shapes) == 3 else " (" + ", ".join(shapes) + " only)"
    o.append(f"| {rid} | {grp} | {rule}{sh} | {'LOOK' if auto == 'visual' else 'AUTO'}: {how} |")
o.append("\n## B. Style rubrics (per style, built from the recipe in styles.md)\nEvery style gets S01 to S12+ rubrics: background and light, signature graphics, captions, caption box colour (code-checked), 4:3 and 16:9 layout, 9:16 layout, palette (code-checked), fonts, match to its preview image, cutout rule, signature element every 5 seconds, no style drift, and every house rule written by the owner. Rebuild them after any change to styles.md with `python3 tools/rubrics/build_style_rubrics.py`. See each style with `python3 tools/rubric_check.py list \"<Style>\"`.\n")
o.append("| Style | Cutout | Tile | Caption box | Style rubrics |\n|---|---|---|---|---|")
for f in sorted(glob.glob(os.path.join(HERE, "styles", "*.json"))):
    d = json.load(open(f)); o.append(f"| {d['name']} | {'yes' if d['cutout'] else 'no'} | {'yes' if d['tile'] else 'no'} | {d['caption_box'] or 'recipe'} | {len(d['rubrics'])} |")
o.append("\n## C. Command rubrics (no style)")
for k, v in C.items():
    o.append(f"\n### /{k if k in ('clean', 'clip') else 'edit-video ' + k}  (universal: {', '.join(v['universal'][:3])} and {len(v['universal'])} more, plus these)")
    for rid, rule, auto in v["extra"]: o.append(f"- **{rid}** {rule}")
o.append("\n## D. Writing rubrics (/script, /repurpose and /post, /ideas, /brand, /optimize-x-profile)\nCommon T01 to T07 and T20 to T24 for every writing command, plus the command's own T30+ (measured by code) and T40+ (looked at). See `tools/text_rubrics.py`. Run `python3 tools/rubric_check.py text <draft> --skill <name>`.\n")
open(os.path.join(KIT, "references", "rubrics.md"), "w").write("\n".join(o) + "\n")
print("rubrics.md written")
