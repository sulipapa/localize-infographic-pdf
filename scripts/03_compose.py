#!/usr/bin/env python3
"""Compose the localized page: render the original, surgically remove every English
text run, and draw the Chinese translation back in the SAME position / colour / size.

Engine (all auto, document-independent):
  * smooth panels  -> per-column strip-interpolation fill (picks the bg colour FARTHEST
                      from the text, so dark-text-on-light AND light-text-on-dark both work)
  * textured bg    -> glyph-shaped cv2.inpaint (keeps photo texture under headlines)
  * ghost units    -> auto-skipped (text-layer entries with no visible glyphs)
  * bulleted lists -> small left-outlier rows snapped to the column text-start
  * font size      -> ORIGINAL size, unified per (block, height, column), fitted to the
                      whole COLUMN width (short wrap-lines never force the block to shrink)

Per-document tuning comes only from overrides.json (all keys optional):
  { "scale": 6.0,
    "font": "/path/to/CJK.ttc", "font_bold_index": 2, "font_regular_index": 0,
    "drop_ids": [12, 34],
    "centered_id_ranges": [ {"x":[890,1230], "y":[294,313]} ],
    "manual_labels": [ {"bbox":[x0,y0,x1,y1], "zh":"…", "color":[r,g,b],
                        "bold":false, "anchor":"mm", "vertical":false} ],
    "solid_fill_labels": [ {"draw_box":[x0,y0,x1,y1], "fill_box":[x0,y0,x1,y1],
                            "sample":[x,y], "zh":"…", "color":[r,g,b],
                            "bold":false, "anchor":"lm"} ] }
  - manual_labels  : text BAKED INTO a chart/logo image (not in the text layer).
  - solid_fill_labels: text inside a thin stroked control (pill/badge) that inpaint would
                       smear — its region is hard-filled with a sampled colour, stroke kept.

Usage: 03_compose.py SOURCE.pdf [OUTDIR] [PAGE]
Reads OUTDIR/{units.json, translation.json, overrides.json?}; writes OUTDIR/final_zh.png
"""
import sys, os, json
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
import fitz

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "loc_work"
pageno = int(sys.argv[3]) if len(sys.argv) > 3 else 0

units = json.load(open(os.path.join(out, "units.json")))
trans = json.load(open(os.path.join(out, "translation.json")))
ovp = os.path.join(out, "overrides.json")
OV = json.load(open(ovp)) if os.path.exists(ovp) else {}

SC = float(OV.get("scale", 6.0))
FP = OV.get("font", "/System/Library/Fonts/Hiragino Sans GB.ttc")
IDX_B = int(OV.get("font_bold_index", 2)); IDX_R = int(OV.get("font_regular_index", 0))
MANUAL = OV.get("manual_labels", [])
SOLID = OV.get("solid_fill_labels", [])
DROP = set(OV.get("drop_ids", []))
CENTER = OV.get("centered_id_ranges", [])

_fc = {}
def font(sz, bold):
    sz = max(6, int(round(sz))); k = (sz, bold)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FP, sz, index=(IDX_B if bold else IDX_R))
    return _fc[k]

doc = fitz.open(src); pg = doc[pageno]
pix = pg.get_pixmap(matrix=fitz.Matrix(SC, SC))
base = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()
H, W = base.shape[:2]
umap = {u["id"]: u for u in units}

def px(b):
    return [int(round(b[0]*SC)), int(round(b[1]*SC)), int(round(b[2]*SC)), int(round(b[3]*SC))]

# ---------------- text removal ----------------
work = base.copy(); mask = np.zeros((H, W), np.uint8); gcol = {}; GHOST = set()

def strips_bg(x0, y0, x1, y1, h):
    s = max(2, int(h*0.35))
    top = base[max(0, y0-s):y0, x0:x1]; bot = base[y1:min(H, y1+s), x0:x1]
    pool = [a.reshape(-1, 3) for a in (top, bot) if a.size]
    sp = np.concatenate(pool) if pool else base[y0:y1, x0:x1].reshape(-1, 3)
    return np.median(sp, 0), float(sp.std(0).mean())

def fill_panel(b, text_light):
    x0, y0, x1, y1 = px(b); h = y1-y0
    if h < 2 or x1-x0 < 2:
        return
    fpx = max(2, int(h*0.20)); fpy = max(1, int(h*0.22)); vpad = max(3, int(h*0.5))
    rx0 = max(0, x0-fpx); rx1 = min(W, x1+fpx)
    fy0 = max(0, y0-fpy); fy1 = min(H, y1+fpy)
    ty0 = max(0, fy0-vpad); by1 = min(H, fy1+vpad)
    top = work[ty0:fy0, rx0:rx1]; bot = work[fy1:by1, rx0:rx1]
    if top.shape[0] < 1 or bot.shape[0] < 1:
        ref = work[ty0:by1, rx0:rx1].reshape(-1, 3)
        if ref.size:
            l = ref.sum(1)
            c = ref[l <= np.percentile(l, 40)] if text_light else ref[l >= np.percentile(l, 60)]
            work[fy0:fy1, rx0:rx1] = np.median(c, 0).astype(np.uint8)
        return
    def edge(band):
        k = min(3, band.shape[0]); s = band.sum(2)
        idx = np.argsort(s, axis=0)[:k] if text_light else np.argsort(-s, axis=0)[:k]
        sel = np.take_along_axis(band, idx[:, :, None], 0)
        return np.median(sel, 0).astype(np.float32)
    def hsmooth(a):
        return a if a.shape[0] < 9 else cv2.blur(a.reshape(1, -1, 3), (9, 1)).reshape(-1, 3)
    tbg = hsmooth(edge(top)); bbg = hsmooth(edge(bot))
    n = fy1-fy0; tt = np.linspace(0, 1, n, dtype=np.float32)[:, None, None]
    work[fy0:fy1, rx0:rx1] = np.clip(tbg[None]*(1-tt)+bbg[None]*tt, 0, 255).astype(np.uint8)

def add_mask(b, idkey, force=False):
    x0, y0, x1, y1 = px(b); h = y1-y0; hpt = b[3]-b[1]
    if h <= 0 or x1 <= x0:
        return
    bg, bgstd = strips_bg(x0, y0, x1, y1, h)
    box = base[y0:y1, x0:x1].astype(np.int16)
    dist0 = np.sqrt(((box-bg)**2).sum(2))
    density = float((dist0 > 22).mean())
    contrast = float(np.percentile(dist0, 99)) if dist0.size else 0
    if not force and density < 0.18:
        GHOST.add(idkey); return
    flat = box.reshape(-1, 3); dd = np.sqrt(((flat-bg)**2).sum(1))
    thr = max(16, contrast*0.35); tp = flat[dd > thr]
    glyph = np.median(tp, 0) if len(tp) > 5 else bg
    if len(tp) > 5:
        gcol[idkey] = [int(v) for v in glyph]
    text_light = float(np.sum(glyph)) > float(np.sum(bg))
    smooth = bgstd < 24 and hpt < 16
    py = max(2, int(h*0.22)); pxd = max(2, int(h*0.12))
    rx0 = max(0, x0-pxd); rx1 = min(W, x1+pxd); ry0 = max(0, y0-py); ry1 = min(H, y1+py)
    if force:
        mask[ry0:ry1, rx0:rx1] = 255
    elif smooth:
        fill_panel(b, text_light)
    else:
        reg = base[ry0:ry1, rx0:rx1].astype(np.int16)
        d = np.sqrt(((reg-bg)**2).sum(2))
        tm = (d > max(14, contrast*0.30)).astype(np.uint8)
        k = max(2, int(round(h*0.12))); tm = cv2.dilate(tm, np.ones((k, k), np.uint8))
        mask[ry0:ry1, rx0:rx1] = np.maximum(mask[ry0:ry1, rx0:rx1], tm*255)

# bulleted-list left-outlier alignment (snap a swallowed bullet's ~4-8pt offset only)
from collections import defaultdict
_bx = defaultdict(list)
for u in units:
    if not u["keep"]:
        _bx[u["bno"]].append(u["bbox"][0])
_bmed = {b: sorted(v)[len(v)//2] for b, v in _bx.items() if len(v) >= 4}
def eff_bbox(u):
    bb = u["bbox"]; m = _bmed.get(u["bno"])
    if m is not None and (m-9) < bb[0] < (m-1.5):
        return [m, bb[1], bb[2], bb[3]]
    return bb

SOLID_IDS = set()
for sl in SOLID:
    SOLID_IDS.update(sl.get("ids", []))

for u in units:
    if u["keep"] or u["id"] in DROP or u["id"] in SOLID_IDS:
        continue
    add_mask(eff_bbox(u), str(u["id"]))
for m in MANUAL:
    add_mask(m["bbox"], "M", force=True)
inp = cv2.inpaint(work, mask, max(3, int(SC*1.0)), cv2.INPAINT_TELEA)

# ---------------- draw Chinese ----------------
img = Image.fromarray(inp); dr = ImageDraw.Draw(img)
def fit_fs(text, bw, bh, bold):
    fs = bh*0.96; f = font(fs, bold); w = dr.textbbox((0, 0), text, font=f)[2]
    if w > bw*1.30 and w > 0:
        fs = fs*bw*1.30/w
    return fs
def draw_unit(b, zh, col, bold, anchor="lm", vert=False, force_fs=None):
    x0, y0, x1, y1 = [v*SC for v in b]; bw = x1-x0; bh = y1-y0
    col = tuple(int(c) for c in col)
    if vert:
        fs = bw*0.95; f = font(fs, bold)
        tw0 = dr.textbbox((0, 0), zh, font=f)[2]
        if tw0 > bh*1.1 and tw0 > 0:
            fs = fs*bh*1.1/tw0; f = font(fs, bold)
        l, t, r, bb = dr.textbbox((0, 0), zh, font=f); tw = r-l; th = bb-t
        tmp = Image.new("RGBA", (tw+8, th+8), (0, 0, 0, 0)); ImageDraw.Draw(tmp).text((4-l, 4-t), zh, font=f, fill=col+(255,))
        tmp = tmp.rotate(90, expand=True)
        img.paste(tmp, (int((x0+x1)/2-tmp.width/2), int((y0+y1)/2-tmp.height/2)), tmp)
    else:
        f = font(force_fs, bold) if force_fs else font(fit_fs(zh, bw, bh, bold), bold)
        pos = ((x0+x1)/2, (y0+y1)/2) if anchor == "mm" else (x0, (y0+y1)/2)
        dr.text(pos, zh, font=f, fill=col, anchor=anchor)

def centered(u):
    cy = (u["bbox"][1]+u["bbox"][3])/2; cx = (u["bbox"][0]+u["bbox"][2])/2
    for r in CENTER:
        if r["x"][0] <= cx <= r["x"][1] and r["y"][0] <= cy <= r["y"][1]:
            return True
    return False

_draw = [(int(s), umap[int(s)], z) for s, z in trans.items()
         if not (umap[int(s)]["keep"] or not z.strip() or s in GHOST
                 or int(s) in DROP or int(s) in SOLID_IDS)]
def grpkey(u):
    bb = eff_bbox(u); return (u["bno"], round(bb[3]-bb[1]), round(bb[0]/45))
_g = defaultdict(list)
for i, u, z in _draw:
    _g[grpkey(u)].append((i, u, z))
_gfs = {}
for k, items in _g.items():
    x0g = min(eff_bbox(u)[0] for i, u, z in items); x1g = max(eff_bbox(u)[2] for i, u, z in items)
    colW = (x1g-x0g)*SC
    _gfs[k] = min(fit_fs(z, colW, (eff_bbox(u)[3]-eff_bbox(u)[1])*SC, u["size"] >= 9.0) for i, u, z in items)
for i, u, z in _draw:
    col = gcol.get(str(i)) or u.get("textcol") or [90, 60, 20]
    anc = "mm" if centered(u) else "lm"
    draw_unit(eff_bbox(u), z, col, u["size"] >= 9.0, anc, force_fs=_gfs[grpkey(u)])

# manual labels (text baked into images, e.g. charts)
for m in MANUAL:
    draw_unit(m["bbox"], m["zh"], m.get("color", [255, 255, 255]), m.get("bold", False),
              m.get("anchor", "lm"), m.get("vertical", False))

# solid-fill controls (pills/badges): hard-fill interior with sampled colour, keep stroke, redraw
for sl in SOLID:
    sx, sy = px([sl["sample"][0], sl["sample"][1], 0, 0])[:2]
    patch = base[max(0, sy-2):sy+3, max(0, sx-3):sx+4].reshape(-1, 3)
    bg = tuple(int(v) for v in np.median(patch, 0)) if patch.size else (245, 241, 234)
    fb = px(sl["fill_box"]); dr.rectangle(fb, fill=bg)
    b = sl["draw_box"]
    f = font(fit_fs(sl["zh"], (b[2]-b[0])*SC, (b[3]-b[1])*SC, sl.get("bold", False)), sl.get("bold", False))
    pos = (((b[0]+b[2])/2*SC, (b[1]+b[3])/2*SC) if sl.get("anchor") == "mm" else (b[0]*SC, (b[1]+b[3])/2*SC))
    dr.text(pos, sl["zh"], font=f, fill=tuple(sl.get("color", [216, 104, 50])), anchor=sl.get("anchor", "lm"))

img.save(os.path.join(out, "final_zh.png"))
print("built final_zh.png", img.size, "| ghosts:", sorted(GHOST, key=int), "| manual:", len(MANUAL), "| solid:", len(SOLID))
print("NEXT: 04_pdf.py to wrap into a PDF, then send half-crops to the reviewer agent.")
