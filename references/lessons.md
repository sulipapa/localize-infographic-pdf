# Lessons & edge-cases (running log)

Read this at the **start** of a run (avoid re-discovering known traps) and **append** to it at the
end (step 9). Newest entries on top. Each entry: symptom → what to do. Turn recurring ones into
real changes in SKILL.md / scripts, not just notes here.

## 2026-07 — bilingual & text-heavy sources; direction; double-check

- **Already-bilingual source → overlay duplicates content.** A source where every item already
  carries both languages (e.g. `行程內容 Activity：…` immediately followed by `Activity (EN)：…`)
  cannot be handled by 1:1 overlay: translating the source line produces a second line nearly
  identical to the existing target line. **Fix:** switch to *clean-rebuild mode* — extract content,
  drop the redundant source lines, rebuild a clean target-only PDF. Confirm mode with the user.

- **Text document, not artwork.** When `01_analyze` shows a real searchable text layer, few images,
  and the "design" is basically a formatted text doc, pixel-overlay is overkill and its inability to
  reflow/delete lines becomes a liability. Prefer clean-rebuild (ReportLab / HTML→PDF) — it also lets
  you drop conversational artifacts and reflow paragraphs.

- **Conversational artifacts in AI-generated PDFs.** Perplexity/ChatGPT-exported docs often carry a
  chat intro ("以下是…，中英對照，已套用你的修改："), a closing how-to note ("你可以複製到 Word…"),
  and a working title ("目前最終更新版全文"). For a clean deliverable, drop/adapt these — they are not
  document content. Tell the user what you removed.

- **Direction is arbitrary; prompts were ZH-default.** Skill was written EN→ZH but works any
  direction (this run was ZH→EN). Set the translator/verifier prompt language and the font to the
  actual target; the engine itself is language-agnostic.

- **Logo extraction flattens transparency to black.** `fitz.Pixmap(doc, xref)` on an image with a
  soft mask (SMask) yields the wordmark on a **black** background. **Fix:** re-render the logo's clip
  region from the page instead (`page.get_pixmap(clip=…, matrix=Matrix(N,N))`) so it composites on
  white, then trim margins.

- **Double-check (step 8) earns its keep.** An independent engine (Codex) on ZH→EN text caught
  compound-modifier hyphens ("60–80 minutes drive" → "60–80-minute drive"), terminology drift
  (Walkerhill / Incheon / IDC naming), and a redundant clause — none of which the visual reviewer
  flags. Second confirm-pass verified fixes and no regressions. Keep judgement: some repeated nits
  (e.g. "our side" vs "our team") are fidelity choices, not defects.
