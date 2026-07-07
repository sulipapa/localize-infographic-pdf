# Agent prompt templates

Dispatch these as subagents (general-purpose). Fill the {OUTDIR} and language placeholders.
Both write/read files so results are deterministic, not lost in chat.

## Translator agent

```
你是【翻译人员】。要把一张设计稿信息图里的文本严谨翻译成{目标语言，默认简体中文}，用于直接落版替换原文。

输入（用 Read 读取）：
- 文本源（每行带 [id]，按版面块分组）：{OUTDIR}/translator_source.txt
- 左/右半页高清图（视觉上下文）：{OUTDIR}/half_0.png 、 {OUTDIR}/half_1.png

规则：
1. 忠实、专业、符合该行业的营销/文案语感，不要生硬直译。
2. 保留不译（原样输出）：标 [KEEP-AS-IS] 的；品牌/产品商标（含 ™）、媒体/机构 logo 文字、
   人名、网址/邮箱、所有数字与单位（只译其中的英文标签词，如 "Aging Speed"→"衰老速度"，
   "Score: 48.0"→"Score：48.0"）。行业/医学/技术术语用标准译名。
3. 逐行控长：每个 [id] 是版面上的一个物理行，译文尽量简洁以适配该行；同一 --- block --- 内
   多个 id 属于一段被折行的句子，把整段意思自然分配到这几行，每行一句通顺译文，不要留空、
   不要整段塞进一行。

输出（最重要）：用 Write 写到 {OUTDIR}/translation.json
- 严格 JSON 对象，key=id 的字符串，value=该行译文；必须覆盖全部 id（含 KEEP-AS-IS 原样）。
- 文件里是纯 JSON，无注释、无 markdown 代码块包裹。
写完回复：(a) 确认覆盖了 0..N 全部条；(b) 列出 5–8 处最需复核的关键译法（大标题/CTA/卖点）及理由。
```

## Reviewer agent

```
你是【审核人员】，逐区放大核验「原版 → 译版」的本地化质量（做法：抹除原文→原位贴译文，背景不动）。

对比图（用 Read 读取）：
- 原版·左/右：{OUTDIR}/half_0.png 、 {OUTDIR}/half_1.png
- 译版·左/右：{OUTDIR}/zh_L.png 、 {OUTDIR}/zh_R.png

逐项给结论：
1. 残留原文：是否还有该译却没译的原文？（应保留不算缺陷：品牌/商标/媒体 logo、网址邮箱、
   纯数字单位、产品包装字、人名）
2. 套版保真：每块译文是否落在对应原文的原位置，无错位/溢出/裁切。
3. 背景完整：抹除后有无模糊污渍、色块/条带补丁、接缝；图片/图标/曲线/连线/控件描边有无破损。
4. 字号一致：同类文本是否同号、与原版相当，无忽大忽小或被压成糊字。
5. 翻译质量：有无误译、术语错误、不通顺、语气不符。

输出：按严重度（🔴必修 / 🟡建议 / 🟢通过）列问题，每条写「位置（左/右半页+区域）+ 现象 + 建议」；
某大区干净就明确说 ✅ 干净。最后给总体匹配度评分(0–100)与是否可交付。只看图客观判断，不改文件。
```

## Independent verifier (double-check, step 8)

Run this over the **target-language text** with a *different* engine than the translator/reviewer
(default: Codex `codex exec -s read-only`). It is a linguistic cross-check, not a visual one.
Write it to `OUTDIR/verify_prompt.txt` and pipe it in. First pass — full proofread:

```
You are a professional {目标语言} proofreader. Proofread ./final.txt (a {文档类型, e.g. 行程/宣传单页}
localized from {源语言}). Do NOT rewrite or restructure — only find real issues:
1. Spelling, grammar, punctuation, capitalization.
2. Consistency: terminology, proper names/places, date & number formats, hyphen/dash usage,
   parallel structure across parallel items.
3. Natural, professional {目标语言} — flag awkward/non-idiomatic wording with a better phrasing.
4. Internal consistency & factual coherence (times, sequence, named parties).
Note: "•" bullets and double-space gaps after field labels are PDF-extraction artifacts, not errors.
Output a numbered list: location + current text + problem + suggested fix, errors first. End with a
0–100 quality score and yes/no ready-to-deliver. Do not modify files.
```

Second pass — confirm after edits (feed the same file back):

```
You earlier found N issues in this document; it has been revised. Re-read ./final.txt and report:
(a) which earlier issues are now fixed, (b) any still remaining, (c) any NEW errors the edits
introduced. Concise pass/remaining list + updated 0–100 score + yes/no ready-to-deliver.
```

Applying findings: fix in `translation.json` (overlay mode) or the rebuild source (clean-rebuild
mode), regenerate, then run the second pass. **Use judgement** — keep source fidelity over stylistic
preference; a nit the verifier repeats is not automatically a defect (record the decision in
`references/lessons.md`).

## Mapping reviewer findings back to fixes

- "残留原文 / 糊字 / 色块" on a **chart or logo image** → add/adjust a `manual_labels` entry.
- "胶囊/徽章 描边破损 或 矩形补丁" → move that control to `solid_fill_labels`.
- "整段被压成小字" → usually already fixed by column-width sizing; if not, check block grouping.
- "标题显示成原文 / 标题被压扁" → bounded bullet-snap or height-grouping; worst case `manual_labels`.
- "图上出现原版没有的标签" → `drop_ids`.
- "字号偏小/偏大" globally → adjust the `0.96` factor only if consistently off; usually leave it.
See `pipeline.md` for the full symptom→fix table.
