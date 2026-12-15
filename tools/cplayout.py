"""Tiny helper so every render writes the layout file the rubric gate needs.
Usage in a render script:
    from cplayout import Layout
    L = Layout(shape="9:16", person_mask="work/mask.png", creator_layout="cutout", unconfirmed=["Grog"], decor=["tape"])
    L.add("cap1", "caption", (x, y, w, h), "made it fast", fg="#FFFFFF", bg="#111111")
    L.add("pop1", "popup", (x, y, w, h), "EASY", fg="#111111", z="behind")
    L.save("work/layouts_916", t_ms=2500)      # writes layout_002500.json (use every 500 ms of the video)
Boxes are pixels in the final frame: x, y, width, height."""
import json, os

class Layout:
    def __init__(self, shape, person_mask=None, creator_layout="cutout", unconfirmed=None, decor=None, face_box=None):
        self.d = {"shape": shape, "person_mask": person_mask, "creator_layout": creator_layout,
                  "unconfirmed_words": unconfirmed or [], "allowed_decor": decor or [], "elements": []}
        if face_box: self.d["face_box"] = list(face_box)

    def add(self, id, role, box, text="", fg=None, bg=None, z="front", kind=None):
        e = {"id": id, "role": role, "box": [int(v) for v in box], "text": text, "z": z}
        if fg: e["fg"] = fg
        if bg: e["bg"] = bg
        if kind: e["kind"] = kind
        self.d["elements"].append(e)
        return self

    def save(self, folder, t_ms):
        os.makedirs(folder, exist_ok=True)
        p = os.path.join(folder, f"layout_{int(t_ms):06d}.json")
        json.dump(self.d, open(p, "w"), indent=1)
        return p
