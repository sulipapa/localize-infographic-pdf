# overrides.json — per-document tuning

All keys optional. Coordinates are in **PDF points** (same units as `units.json` bboxes), origin
top-left. Omit the file entirely for simple flyers.

```jsonc
{
  "scale": 6.0,                       // render scale; 6≈432dpi, 4 for fast iteration, 8 for print
  "font": "/System/Library/Fonts/Hiragino Sans GB.ttc",
  "font_regular_index": 0,           // TTC face index for regular
  "font_bold_index": 2,              // TTC face index for bold/heavy
  "drop_ids": [],                    // unit ids to force-skip (phantom labels the density gate missed)
  "centered_id_ranges": [            // zones where source labels were centered (e.g. under icons)
    { "x": [890, 1230], "y": [294, 313] }
  ],
  "manual_labels": [                 // text BAKED INTO an image (chart/logo) — not in the text layer
    { "bbox": [1518, 83.5, 1550, 93], "zh": "平台期",
      "color": [120, 150, 70], "bold": true, "anchor": "mm", "vertical": false }
  ],
  "solid_fill_labels": [             // text inside a thin stroked control (pill/badge)
    { "ids": [101, 124], "draw_box": [1348, 441, 1369, 446.5],
      "fill_box": [1347.6, 440.2, 1369, 447.2], "sample": [1387, 443.5],
      "zh": "需关注", "color": [216, 104, 50], "anchor": "lm" }
  ]
}
```

## manual_labels — text baked into images

Use for chart axis labels, gauge captions, callouts inside a chart/photo. The engine
force-removes the `bbox` region (inpaint, good on gradients) and draws `zh` there.

Fields: `bbox`[x0,y0,x1,y1], `zh`, `color`[r,g,b] (match the original ink — white on a dark
gradient, grey for a muted axis label, etc.), `bold`, `anchor` (`"lm"` left or `"mm"` center),
`vertical` (true for rotated y-axis labels, drawn bottom-to-top).

**Measuring:** crop the image region at high zoom with PyMuPDF
(`page.get_pixmap(clip=fitz.Rect(x0,y0,x1,y1), matrix=fitz.Matrix(N,N))`), read the pixel
extents of each label, convert back: `pt = clip_origin + pixel / N`. Set the `bbox` to cover the
**full source string** (so the longer source text is fully erased) even if the translation is
shorter. Keep the source label's colour and alignment.

## solid_fill_labels — text inside a thin stroked control

Inpaint smears a thin pill/badge stroke. Instead, sample a clean background colour and hard-fill
the interior, preserving the stroke, then redraw.

Fields: `ids` (unit ids to exclude from auto-removal — the source text inside the control),
`draw_box` (where to place the translation, usually the source text bbox), `fill_box` (the
rectangle to hard-fill — **strictly between the top/bottom strokes and clear of the rounded
caps**, leaving any leading icon/dot), `sample` [x,y] (a point of clean panel colour OUTSIDE the
control), `zh`, `color`, `anchor`.

**Measuring the safe fill_box:** scan a vertical pixel slice through the control to find the
stroke rows (run a colour test for the stroke hue) and the straight-edge end before the cap; set
`fill_box` a hair inside those. For a row of identical controls, list all their ids in one entry
only if they share geometry; otherwise one entry per control with its own `draw_box`/`fill_box`.

## centered_id_ranges

A list of `{ "x":[min,max], "y":[min,max] }` (pt). Any unit whose bbox center falls inside is
drawn center-anchored instead of left. Use for step/feature labels centered under icons. Multi-line
labels in the same block share a center, so both lines align.

## drop_ids

Unit ids to never draw (and not erase from a wrong spot). For phantom text-layer entries that the
automatic density gate (`<0.18`) did not catch — confirm against the original that the spot is
genuinely blank before dropping.
