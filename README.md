# localize-infographic-pdf

**Translate a design-exported infographic / one-pager / poster PDF into another language while
keeping the artwork pixel-identical.** A [Claude Code](https://claude.com/claude-code) /
Claude Agent skill.

> 把设计稿 PDF 信息图本地化（如英→中），**背景图片、图表、Logo、排版一模一样**，只替换文字。

![pipeline: analyze → extract → translate → compose → review](https://img.shields.io/badge/pipeline-analyze%20%E2%86%92%20extract%20%E2%86%92%20translate%20%E2%86%92%20compose%20%E2%86%92%20review-blue)

---

## The problem

Marketing one-pagers and infographics exported from Canva / Figma / Illustrator store their
**visible text as vector outlines or Type3 glyphs** — it is *not* editable text. You cannot
"find and replace" the words, and repainting the background with a generative image model
alters the artwork and can never be pixel-faithful.

## The approach

These PDFs almost always carry a **hidden, searchable text layer** whose word boxes are
pixel-aligned with the visible text. This skill uses it to **surgically erase each source-text
run and redraw the translation in the exact same position, colour, weight and size** — the
photos, charts, gradients, icons and logos are never regenerated, so the background stays
byte-faithful.

```
01 analyze  →  02 extract  →  03 compose  →  04 pdf
                   │              ▲
              translator      reviewer        (two AI sub-agents close the loop)
                 agent          agent
```

## What the engine handles automatically

- **Light-text-on-dark *and* dark-text-on-light** panels — reconstructs the background by picking
  the colour *farthest* from the glyph, so gold panels, orange badges and green pills all work.
- **Flat panels, smooth gradients, and photo backgrounds** — chooses per-region fill vs inpaint.
- **"Ghost" text-layer entries** with no visible glyphs are auto-skipped (no phantom labels).
- **Bulleted lists** where the bullet was swallowed into the first row are auto-realigned.
- **Font size** — original size, *unified per block*, so wrapped paragraphs/quotes never go ragged
  or collapse into tiny garbled text.

Per-document tuning (charts with baked-in text, pill/badge controls, centered labels) is a small
optional `overrides.json`. Most simple flyers need none.

## Install

**One file:** download `localize-infographic-pdf.skill` from the
[latest release](https://github.com/sulipapa/localize-infographic-pdf/releases/latest) and add it
through your Claude skills UI.

**From source:** clone into your Claude skills directory:

```bash
git clone https://github.com/sulipapa/localize-infographic-pdf \
  ~/.claude/skills/localize-infographic-pdf
```

Then in Claude Code just ask: *"localize this PDF to Chinese, keep the layout"* and attach the file.

**Using OpenAI Codex or another agent?** The scripts are plain Python and work anywhere — see
[`AGENTS.md`](AGENTS.md) for the Codex entry point and the Claude→Codex tool mapping.

Python deps: `pymupdf`, `numpy`, `opencv-python`, `Pillow`.
A CJK font is required for Chinese output (default: macOS `Hiragino Sans GB`; configurable).

## Use the scripts directly

```bash
S=~/.claude/skills/localize-infographic-pdf/scripts
python3 $S/01_analyze.py  poster.pdf work      # inspect: vector text? baked-in image text?
python3 $S/02_extract.py  poster.pdf work      # -> work/units.json + translator_source.txt
#   ... a translator produces work/translation.json = {"<id>":"译文", ...} ...
#   ... (optional) write work/overrides.json for chart/pill/centered tuning ...
python3 $S/03_compose.py  poster.pdf work       # -> work/final_zh.png  (the engine)
python3 $S/04_pdf.py      poster.pdf work out.pdf
```

See [`SKILL.md`](SKILL.md) for the full workflow, [`references/pipeline.md`](references/pipeline.md)
for the defect→fix catalogue, [`references/overrides.md`](references/overrides.md) for the config
schema, and [`references/agent-prompts.md`](references/agent-prompts.md) for the translator/reviewer
prompts.

## How well does it work

On a dense, two-page biological-age test one-pager (photos, two gauge charts, organ diagram, badge
chips, gradient panels, ~200 text lines), an independent reviewer pass scored the localized output
**96/100** — remaining points were inherent re-wrapping differences, with no residual source text,
artwork damage, or mis-sized blocks.

## License

[MIT](LICENSE)
