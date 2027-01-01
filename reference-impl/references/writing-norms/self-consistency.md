---
xi: 1
what: "自我對帳：一份有數字、圖或引用的內容，送出前或拿來當基準前，拿它和自己、和它引用的原文對一次 — self-consistency read, the one canonical copy every producing and reading flow points at"
tags: [writing-norm, self-consistency, verification, evidence]
aliases: ["自我對帳", "七種不好的內容", "缺口檢查", "self-consistency read", "does it disagree with itself"]
date: 2027-01-01
status: live
review-when: "three reads in a row on real deliverables return only slips (then the mounts are trimmed to submissions and decks); a consumer in §6 is renamed; or a second canonical copy of the seven kinds appears"
---

# Self-consistency read

One copy. Skills, rules and project procedures POINT here (§6). Its design record is a
working file of the origin install, not shipped. No tool enforces this read: it is a written procedure.

It answers one question no other read asks: **do two places that speak of the same
thing agree?** A cold read asks whether a reader can follow; `claim-reach.md` asks
whether the wording exceeds the evidence; a claim audit asks whether each claim's
evidence is enough. None of them lays two figures of one document side by side.

## 1. When

| occasion | object | kinds (§2) to ask |
|---|---|---|
| before it leaves, or a published piece re-read: article, deck, research report, manuscript, reply letter | our own text | all seven; 2 only when it reports data of its own |
| taking over: another person's data, report or number becomes our baseline | theirs, plus its raw files | 1, 2, 3, then §5 |
| reading: a paper audited at full depth, or whose numbers we will use | the paper | 1, 2, 4 |

- It applies when the content carries numbers, figures, a comparison or a citation.
  Text with none of them is skipped, and no record is owed.
- "Data of its own" includes counts from our own records, not only measurements; a
  talk or article built only on cited papers has none.
- An edition in another language is a separate text: name it as read or not read.
- **Never used to judge a person.** It shows that two things do not match, not why.

## 2. The seven kinds

Each is asked of the whole document, not of one sentence.

1. **It disagrees with itself.** The same quantity in two places (abstract, body,
   table, figure, conclusion, speaker notes) matches; a derived number recomputes
   from its stated inputs; text matches its own figure; a quantity is used as it was
   defined; values under one law obey it (dB add, parts sum, flux = luminance ×
   étendue). Cells of one table row or column that come from different samples are
   the usual hiding place: recompute one cell from its neighbour.
2. **It is too clean, or it repeats.** Curves, noise or values identical where the
   samples differ; a series with no exception; no spread reported anywhere.
3. **You cannot tell what was done.** A condition a second person needs is missing:
   operating point, peak or average, sample count, normalisation, fit method,
   simulation set-up, whose estimate it is.
4. **Nothing in it could have failed.** No control, repeat or reverse; two things
   changed at once in a comparison. Test: read both items at the SAME operating
   point (same current, same flux, same bias) and see whether the difference stays.
5. **The wording goes further than the evidence.** `claim-reach.md` §1.
6. **The drawing misleads, or helps the claim.** Axis, zero, unit, scale, offset,
   smoothing, a legend that does not match the plot, unlabelled parts, an incomplete
   last period drawn like the others, one range bar made of two definitions.
7. **Borrowed support does not hold.** The cited source does not say it, says it of
   something else, or said it years ago and the text uses the present tense.

## 3. Procedure

1. **A reader that did not write it** (a `sonnet` subagent) gets the content as its
   audience gets it (text plus every figure as an image), the kinds of its row in §1,
   and `claim-reach.md` §1 (beside this file) when kind 5 is among them. It is not told
   what is already doubted. Each finding: place · what is shown · why it does not fit ·
   an ordinary explanation · what would settle it · one label. The label says what is
   needed to SETTLE it: the content alone / the source / a judgement call. Order: by how
   much a reader would conclude wrongly. Slips (wording or typing that changes no
   conclusion) go in one short list. It also lists what it recomputed that agrees.
   A short internal piece may be read by its author, and the record then says so.
2. **The main loop opens the source** for every finding that needs it, and for each
   citation that carries a conclusion, before anything is changed.
3. **Compare with earlier reads** of the same content, if any, and say which are new.
4. **Settle every finding before delivery:** fixed, or answered with its reason; a
   doubt that cannot be settled is stated in the text itself. This is what "passes"
   means at a mounting point. What this session built or wrote for the user is fixed
   here. A file the user or someone else wrote, and anything already published, is
   reported with a replacement wording, and its owner decides.

Never fix straight from step 1: a finding that needs the source may turn out to be no
error at all, or to lack only its condition.

**Reading a paper** (row 3) has no separate reader and no note of its own: the audit does
it, and `skills/paper-distill/references/claim-audit.md` says where a mismatch goes (not shipped
in this kit; without it, write each mismatch into your own reading note).

## 4. Record

One short note beside the content: what was read and which version, findings ranked,
which were new, what was not checked. A piece with nothing found gets one line saying
how much was read and recomputed (silence is not a pass).

## 5. What the document alone cannot show

Many doubts about a data set are visible only in its raw files. When the content
becomes a baseline, also look at: files identical or proportional across
samples, one background under different samples, integration time and range settings,
file dates against the described order, whether the printed figure reproduces from its
file. With no raw files at hand, the record says 「只看文件，原始檔沒看」.

## 6. Consumers (each points here; a new consumer adds a row)

Rows that name files this kit does not ship are the origin's own mounting points.

| consumer | moment |
|---|---|
| `rules/reader-cold-read.md` | site articles, explainers (page or deck), packs, letters: with the cold read, before delivery |
| `rules/office-deck-build.md` | a PPTX deck built by a script; a deck edited by hand has no rule that loads, its project procedure names the read |
| `skills/literature-search-extract/references/output-templates.md` | a cited topic report delivered as a file |
| `skills/paper-story/references/talk-conventions.md` | the finished paper talk against the paper |
| `skills/scientific-research-guide/references/deliverables.md` T6 | research report, manuscript, reply letter: before sending |
| `skills/scientific-research-guide/references/tier-framework.md` §3.2, `skills/scientific-research-guide/SKILL.md` Tier 3 row | taking over data or a number as baseline |
| `skills/paper-distill/references/claim-audit.md` | reading a paper whose numbers will be used |
