# Pipeline rationale & defect catalogue

## How the text is really stored (and why edits fail)

Run `01_analyze.py`. Three cases:

- **Vector outlines** (`>20k` path-items, "text-to-curves"): the visible text is filled paths,
  indistinguishable from artwork paths. You cannot remove "the text" by parsing — you must
  rasterize and cover. This is the common case for Canva/Figma/AI exports.
- **Type3 glyphs**: each glyph is a tiny graphics procedure. `get_text("dict")` often returns
  nothing, but `get_text("words")` still gives boxes. Emptying the glyph procs does NOT change the
  render if the visible text is actually outlines in nested Form XObjects — so don't rely on it.
- **Text baked into raster images**: chart labels, logo wordmarks, product-box text. These are NOT
  in the text layer at all. `01_analyze.py` lists the images; decide per-image whether to translate
  (→ `manual_labels`) or keep (logos, packaging).

**Key enabler:** the hidden searchable word layer (`get_text("words")`) is pixel-aligned with the
visible text. `02_extract.py` turns it into `units.json`. Verify once by overlaying word boxes on
the render if a new document looks unusual.

## Removal strategy (what `03_compose.py` does per text run)

For each unit it samples the local background and the glyph colour, then routes:

| Condition | Method | Why |
|---|---|---|
| density `<0.18` (no visible ink) | **skip entirely** (ghost) | text-layer artefact; drawing it = phantom labels |
| smooth panel (`bgstd<24`, height `<16pt`) | **per-column strip-interpolation fill** | exact colour match, no inpaint patch/blur |
| textured (photo) or large heading | **glyph-shaped cv2.inpaint** | preserves photo texture between strokes |
| `force` (chart manual label on gradient) | full-box inpaint | gradient reconstructs cleanly |

The fill picks the background as the pixel **farthest from the glyph colour** (lightest for dark
text on light panels; darkest for light text on dark panels). This single rule is what makes gold
panels, orange badges and green pills work — see defect #1.

## Defect catalogue (symptom → cause → fix)

1. **Vertical streaks / white blocks behind text on a DARK or coloured panel.**
   Cause: background reconstruction assumed "lightest = background", but the text is the light
   thing. The engine now auto-detects `text_light`; if you see this, confirm `03_compose.py` is
   current (it derives `text_light` from glyph-vs-bg luminance).

2. **Faint source-text residue ("…tion" tails) on a light panel.**
   Cause: low-contrast text under-detected by a glyph mask. Fix: such text should hit the
   per-column **fill** path (height `<16pt`, smooth). If a specific run still leaks, it is usually
   a too-tight word bbox — the fill region already pads ±0.2–0.5 of the height to catch bold cap
   overshoot and descenders.

3. **A thin stroked pill/badge gets a rectangular patch or a smeared/broken stroke.**
   Cause: inpaint pulls the stroke colour inward. Fix: declare it in `solid_fill_labels` — its
   region is hard-filled with a colour sampled OUTSIDE the control, strictly between the strokes
   and clear of rounded caps, then the translation is redrawn. Measure: stroke top/bottom y and
   where the straight edge ends before the cap (see `overrides.md`).

4. **Phantom numbers/labels appear on a chart where the original has none.**
   Cause: ghost text-layer entries whose visible counterpart is rendered elsewhere (or hidden).
   The density gate auto-skips most; for stubborn ones add their ids to `drop_ids`.

5. **A whole paragraph/quote shrinks to tiny garbled text.**
   Cause: the source wrapped a line into a tiny box (e.g. a short last line) but the translation of
   that line is wider, forcing the block down. Fixed by sizing each block to its **whole column
   width**, not each source line's own box. If you still see it, the block's column was mis-detected
   — check that its lines share an x-column (grouping key is `bno` + height + `x0/45`).

6. **A heading drops to body size, or shows the SOURCE word, while body is translated.**
   Cause A (size): heading shared a block with body — grouping by height separates them. Cause B
   (wrong word): the bullet-alignment snap relocated a far-left heading that shares a block with
   indented body; the snap is bounded to small (1.5–9pt) offsets, so a 60pt-left heading is left
   alone. If a heading still misbehaves, give it a one-line `manual_labels` entry.

7. **Bullet "•" overlaps the first list item, or the first item's bullet looks smudged.**
   Cause: the bullet was swallowed into the first row's bbox (its x0 is a few pt left of the
   column). Auto-realigned to the column text-start for both erase and draw.

8. **Centered labels (under icons) drift left.**
   Cause: source labels were centered; default redraw is left-aligned. Add their region to
   `centered_id_ranges`.

9. **Output looks soft / low-res.** Raise `overrides.json` `"scale"` (6 ≈ 432dpi, 8 ≈ 576dpi).
   The embedded photos can't exceed their source resolution; vector art and redrawn text do sharpen.

## Working tips

- Iterate at `scale` 4 for speed; bump to 6–8 for the final.
- After any `overrides.json` edit, only re-run `03_compose.py` + `04_pdf.py`.
- Always close the loop with the reviewer agent at least once — it catches residual source text and
  mis-sized blocks that are easy to miss at full-page zoom.
- Brand wordmarks inside logo images, product-packaging text, trademarks (™), URLs, emails, bare
  numbers and proper names normally stay in the source language; do not flag them as defects.
