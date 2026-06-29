#!/usr/bin/env python3
"""Wrap the composited PNG into a PDF at the original page size, and emit reviewer crops.

Usage: 04_pdf.py SOURCE.pdf [OUTDIR] [OUT.pdf] [PAGE]
Reads OUTDIR/final_zh.png; writes the PDF and OUTDIR/{zh_L.png, zh_R.png} for QA.
"""
import sys, os
from PIL import Image
import fitz

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "loc_work"
outpdf = sys.argv[3] if len(sys.argv) > 3 else os.path.join(out, "localized.pdf")
pageno = int(sys.argv[4]) if len(sys.argv) > 4 else 0

doc = fitz.open(src); r = doc[pageno].rect
PW, PH = r.width, r.height
img = Image.open(os.path.join(out, "final_zh.png"))
jpg = os.path.join(out, "final_zh.jpg"); img.save(jpg, "JPEG", quality=95)

d = fitz.open(); page = d.new_page(width=PW, height=PH)
page.insert_image(fitz.Rect(0, 0, PW, PH), filename=jpg)
d.save(outpdf, deflate=True)
print("PDF:", outpdf, f"({img.width}x{img.height})")

# reviewer halves (downscaled to a readable, API-safe size)
def half(a, b, name):
    c = img.crop((int(a/PW*img.width), 0, int(b/PW*img.width), img.height))
    sc = min(1.0, 2526/c.width)
    c.resize((int(c.width*sc), int(c.height*sc))).save(os.path.join(out, name))
half(0, PW/2, "zh_L.png"); half(PW/2, PW, "zh_R.png")
print("reviewer crops: zh_L.png zh_R.png  (compare against half_0.png / half_1.png)")
