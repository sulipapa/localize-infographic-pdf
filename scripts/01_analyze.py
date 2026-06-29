#!/usr/bin/env python3
"""Analyze a one-page (or few-page) infographic PDF before localizing.

Reports: page size, how the visible TEXT is stored (real text / Type3 / vector
outlines), and a list of embedded raster images (logos, photos, charts) whose
baked-in text will NOT be in the text layer.

Usage: 01_analyze.py SOURCE.pdf [OUTDIR]
Outputs into OUTDIR (default ./loc_work): render_<scale>.png, images/ contact sheet hints.
"""
import sys, os, json
import fitz

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "loc_work"
os.makedirs(out, exist_ok=True)
os.makedirs(os.path.join(out, "images"), exist_ok=True)

doc = fitz.open(src)
print(f"pages: {len(doc)}")
for pno, page in enumerate(doc):
    r = page.rect
    print(f"\n=== page {pno} : {r.width:.1f} x {r.height:.1f} pt ===")
    words = page.get_text("words")
    fonts = page.get_fonts(full=True)
    drawings = page.get_drawings()
    items = sum(len(d["items"]) for d in drawings)
    print(f"  searchable words: {len(words)}")
    print(f"  fonts: {[ (f[3] or f[4], f[2]) for f in fonts ][:8]}")
    print(f"  vector drawings: {len(drawings)} paths / {items} path-items")
    # heuristic on how visible text is stored
    type3 = any(f[2] == "Type3" for f in fonts)
    if items > 20000:
        print("  => VISIBLE TEXT is almost certainly VECTOR OUTLINES (text-to-curves).")
        print("     It cannot be edited/removed as text. Use the raster cover-and-overlay pipeline.")
    elif type3:
        print("  => Type3 fonts present. Visible text may be Type3 glyphs; verify by rendering.")
    else:
        print("  => Real text fonts; in-place text edit MIGHT be possible (rare for design exports).")
    # embedded images (their internal text is baked in -> needs manual_labels)
    info = page.get_image_info(xrefs=True)
    big = [im for im in info if (im["bbox"][2]-im["bbox"][0])*(im["bbox"][3]-im["bbox"][1]) > 400]
    print(f"  embedded images (>400pt^2): {len(big)}  (charts/logos/photos -> baked-in text not in text layer)")
    for im in sorted(big, key=lambda i: -(i["width"]*i["height"]))[:12]:
        x0,y0,x1,y1 = im["bbox"]
        print(f"     xref{im.get('xref')} @({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f}) px {im['width']}x{im['height']}")

# render full page for visual inspection
SC = float(os.environ.get("LOC_SCALE", "4"))
page = doc[0]
pix = page.get_pixmap(matrix=fitz.Matrix(SC, SC))
rp = os.path.join(out, f"render_{int(SC)}x.png")
pix.save(rp)
print(f"\nrendered: {rp}  ({pix.width}x{pix.height})")
print("\nNEXT: visually inspect the render. Note any text baked into chart/logo IMAGES")
print("      (those become manual_labels in overrides.json). Then run 02_extract.py.")
