#!/usr/bin/env python3
"""Extract the text layer of the PDF into per-line UNITS with geometry + sampled colours.

Each unit = one physical line: {id, bno, text, bbox(pt), size, textcol, bgcol, half, keep}.
Geometry comes from the (often invisible) searchable word layer, which is pixel-aligned
with the visible vector-outline text. Colours are sampled from a high-res render.

Also writes a human-readable translator payload grouped by block.

Usage: 02_extract.py SOURCE.pdf [OUTDIR] [PAGE]
Env: LOC_SCALE (sample render scale, default 4)
     LOC_KEEP  (extra regex, '|'-joined, of text to keep in English e.g. URLs/emails/brands)
Outputs: OUTDIR/units.json, OUTDIR/translator_source.txt, OUTDIR/half images for context.
"""
import sys, os, json, re
from collections import defaultdict
import numpy as np
import fitz

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "loc_work"
pageno = int(sys.argv[3]) if len(sys.argv) > 3 else 0
os.makedirs(out, exist_ok=True)
SC = float(os.environ.get("LOC_SCALE", "4"))

# what to keep in English (brand/URL/email by default; extend via LOC_KEEP)
KEEP = r'^(www\.|info@|http)|\.com|\.ai|\.cn'
if os.environ.get("LOC_KEEP"):
    KEEP += "|" + os.environ["LOC_KEEP"]
KEEP_RE = re.compile(KEEP, re.I)

doc = fitz.open(src)
pg = doc[pageno]
W_pt = pg.rect.width
pix = pg.get_pixmap(matrix=fitz.Matrix(SC, SC))
img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
H, W = img.shape[:2]

def sample(x0, y0, x1, y1):
    X0, Y0, X1, Y1 = [int(round(v*SC)) for v in (x0, y0, x1, y1)]
    X0 = max(0, X0); Y0 = max(0, Y0); X1 = min(W, max(X0+1, X1)); Y1 = min(H, max(Y0+1, Y1))
    p = img[Y0:Y1, X0:X1].reshape(-1, 3)
    if len(p) == 0:
        return [60, 40, 10], [245, 240, 233]
    lum = p.astype(int).sum(1); o = np.argsort(lum)
    dark = p[o[:max(1, len(o)//5)]]; light = p[o[-max(1, len(o)//2):]]
    return [int(v) for v in np.median(dark, 0)], [int(v) for v in np.median(light, 0)]

words = pg.get_text("words")  # x0,y0,x1,y1,word,block,line,wordno
blk = defaultdict(lambda: defaultdict(list))
for w in words:
    blk[w[5]][w[6]].append(w)

units = []
for bno, lines in blk.items():
    for lno, ws in lines.items():
        ws.sort(key=lambda w: w[7])
        t = " ".join(w[4] for w in ws).strip()
        if not t:
            continue
        x0 = min(w[0] for w in ws); y0 = min(w[1] for w in ws)
        x1 = max(w[2] for w in ws); y1 = max(w[3] for w in ws)
        tc, bg = sample(x0, y0, x1, y1)
        units.append({"bno": bno, "lno": lno, "text": t,
                      "bbox": [round(x0,1), round(y0,1), round(x1,1), round(y1,1)],
                      "size": round(y1-y0, 1), "textcol": tc, "bgcol": bg,
                      "half": 0 if x0 < W_pt/2 else 1, "keep": bool(KEEP_RE.search(t))})

units.sort(key=lambda u: (u["half"], round(u["bbox"][1]/5), u["bbox"][0]))
for i, u in enumerate(units):
    u["id"] = i
json.dump(units, open(os.path.join(out, "units.json"), "w"), ensure_ascii=False, indent=1)
print("units:", len(units))

# readable translator payload, grouped by block
byb = defaultdict(list)
for u in units:
    byb[u["bno"]].append(u)
order = sorted(byb.keys(), key=lambda b: (byb[b][0]["half"], round(byb[b][0]["bbox"][1]/5), byb[b][0]["bbox"][0]))
lines = ["# Infographic text — translate EN->ZH faithfully.",
         "# Keep brand/trademark/URL/email/numbers/proper-names in English.",
         "# Each [id] is one physical line; keep each line concise to fit; spread a wrapped",
         "# sentence naturally across its lines (same block = consecutive ids).", ""]
half = -1
for b in order:
    us = sorted(byb[b], key=lambda u: u["id"])
    if us[0]["half"] != half:
        half = us[0]["half"]
        lines.append(f"\n===== {'LEFT/PAGE-A' if half==0 else 'RIGHT/PAGE-B'} =====")
    lines.append("--- block ---")
    for u in us:
        tag = " [KEEP-AS-IS]" if u["keep"] else ""
        lines.append(f"[{u['id']}]{tag} {u['text']}")
open(os.path.join(out, "translator_source.txt"), "w").write("\n".join(lines))
print("wrote translator_source.txt")

# half-page renders for visual context (handy for the translator/reviewer agents)
for h, (a, b) in enumerate([(0, W_pt/2), (W_pt/2, W_pt)]):
    p = pg.get_pixmap(clip=fitz.Rect(a, 0, b, pg.rect.height), matrix=fitz.Matrix(3, 3))
    p.save(os.path.join(out, f"half_{h}.png"))
print("saved half_0.png half_1.png")
print("\nNEXT: send translator_source.txt (+ half_*.png) to the translator agent;")
print("      it must write OUTDIR/translation.json = {\"<id>\":\"中文\", ...} covering every id.")
