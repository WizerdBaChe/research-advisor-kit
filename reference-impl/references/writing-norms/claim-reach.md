---
xi: 1
what: "主張觸及範圍與限制／缺陷之分 — claim reach axes and limitation-vs-defect, the one canonical copy every evidence-bearing skill points at"
tags: [writing-norm, claim-reach, limitations, evidence]
aliases: ["主張觸及範圍", "限制與缺陷", "claim reach", "limitation vs defect", "overclaim"]
date: 2026-11-01
status: live
review-when: "a consumer listed in §4 renames the vocabulary it maps (E1-E4, verdict ladder, 〔推論〕, comsol labels, story verdict status); or a second canonical copy of these axes appears"
---

# Claim reach and limitation-vs-defect

One copy. Skills, rules and specs POINT here (§4) and keep their own field
names; this file maps them, it never renames them. Provenance and the borrow
ledger: a record kept at the origin, not shipped.

## 1. Reach: what a claim asserts, axis by axis

A claim can assert several things at once. Each asserted axis needs its own
support; support for one axis never carries another. Before a load-bearing
claim ships, name the axes it asserts and check each.

| axis code | the claim says… | minimum support | downgrade wording when support is short |
|---|---|---|---|
| `occurrence` | X happens / exists | one locatable observation under stated conditions | 「在 <條件> 下觀察到」 |
| `direction` | X goes up / down, A beats B | a comparison against a named baseline, same conditions | 「在這組比較裡 A 較高」 |
| `magnitude` | by how much | value + unit + uncertainty + denominator + comparison set | give the direction only |
| `significance` | the difference is not noise | a stated test or interval, n, and what was compared | 「差異方向一致，未做檢定」 |
| `practical` | the difference matters | a threshold that matters to the use (spec, budget, tolerance) | 「統計上可分辨，實用上是否足夠未定」 |
| `equivalence` | A and B are the same | a pre-stated margin and evidence inside it | 「沒有偵測到差異」 — never 「兩者相同」 |
| `association` | X moves with Y / predicts Y | co-variation over enough cases | — |
| `causation` | X causes Y | intervention or a design that isolates X (a control that SHOULD fail) | 「X 與 Y 同時出現」 |
| `mechanism` | Y happens because of M | evidence that discriminates M from rival mechanisms; a model fit alone is not it | 「與 M 的模型一致」 |
| `whole-system` | the assembly behaves so | a test of the assembly, not of each part | 「各元件分別符合」 |
| `real-device` | the physical thing behaves so | measurement on the physical thing | 「在模擬中」 (simulation corroborates, never verifies) |
| `generality` | holds beyond the tested set | tests spanning the claimed range (devices, wafers, temperatures, groups) | 「在測過的 <範圍> 內」 |

Rules that bind every axis:
- **Conditions travel with magnitude and generality.** A number without its
  denominator, comparison set, population, time, place or operating point is
  a different claim.
- **A request for "why" licenses no mechanism.** An untested mechanism is
  written as a possible reading, labelled as ours, with the test that would
  decide it.
- **Model levels stay apart:** the rule a model encodes · what the model
  output shows · what an analysis of that output supports · a plausible
  untested story. Only the third may be stated as a finding.
- **Calling something validated, equivalent or consistent** needs a stated
  criterion; otherwise use the downgrade wording.

`io` example:
```io
in:  "The 2-stage taper converts TE0 adiabatically with 0.2 dB loss." (FDE sweep only)
reach asserted: magnitude + mechanism + real-device
out: "In FDE simulation the 2-stage taper shows 0.2 dB TE0 loss at 1550 nm;
      adiabatic conversion is consistent with the mode-overlap trace (simulation, not measured)."
```

## 2. Limitation vs defect

- **A limitation is a boundary of inference that stays after the work is
  done right.** Write it as: the concrete constraint (data · design ·
  measurement · model · validation) → which claim it bounds → what a reader
  may not conclude or use because of it. The record shape is the
  `limitation_record` in `skills/audience-fit/references/honest-data-readability.md`
  (not shipped in this kit; the fields are the ones listed next)
  (limitation / reason / affected claim / reader impact / status / trace);
  do not invent a second shape.
- **A defect is something that could be fixed with the means at hand.** It is
  fixed, or listed as an open defect with its fix, never written into a
  limitations list. Test: *could we remove it with the tools, data and time
  this work already has?* Yes ⇒ defect.
- **A step that was skipped is neither until classified:** an unrun mesh
  convergence, an unchecked unit, a missing control is a defect while it is
  runnable; it becomes a limitation only with the reason it cannot be run
  and its consequence stated.
- **A recorded limit of a platform, tool or service carries its probe set:**
  each way round it that was tried with its result, and the ones not tried
  marked 「未試」 (another entry to the same service, such as its web page beside
  its CLI, counts as one). Without it the record is a hypothesis, however exact
  its wording. A limit that names its mechanism (「只認 X」) names its first
  probe: supply X. One reading of something still starting or loading is not a
  limit. (L-055, two hits: a 17-day wall that a shortcut file removed; "no L4
  free" read off CLI 503s and published, while the web page was never tried.)
- **Generic caution is deleted, not softened:** 「結果僅供參考」「請謹慎解讀」
  「仍需更多研究」「interpret with caution」 say nothing a reader can act on.
  Replace with the boundary, or remove.
- **Future work extends along a stated boundary; it never replaces stating it.**
  A finding is not a limitation of method.

`io` example:
```io
in:  "限制：網格可能不夠細。"   (convergence never run; COMSOL available)
out: defect -> run the convergence sweep. If it truly cannot run:
     "未驗證：網格收斂（<原因>）。影響：絕對損耗值不可引用，只可比較趨勢。"
```

## 3. Where our existing vocabularies sit on these axes

| existing vocabulary (owner) | what it already answers | what reach adds |
|---|---|---|
| evidence kind E1–E4 + verdict ladder (paper-distill `claim-audit.md`) | what KIND of backing, how far wording may go | which AXIS the verdict applies to (`reach[]` column) |
| `[author]/[verified]/[inferred]/[assumed]`, `[synthesis]`, 〔推論〕, 〔推導〕 | who is speaking | nothing; reach is orthogonal to origin |
| 可描述／可比較／可推論因果／尚不可判定 (audience-fit guide) | reader-facing strength ladder | the ladder is `occurrence`→`direction`→`causation`; keep it for rewrites |
| comsol labels reproduces-paper / calibrated-to-paper / design-study, tags [L]/[D]/[E]/[X?] | how a simulated number may be cited | no comsol finding may assert `real-device` |
| paper-story verdict status achieved / partly / simulated-only / not-shown | deck verdict page | `simulated-only` = `real-device` unsupported |
| ops `30-judgment.md` R2 claim-calibration corollary | claims about OUR work (done, complete, refuted) | this file is the same rule for claims about the WORLD |

## 4. Consumers (each points here; a new consumer adds a row)

Rows that name files this kit does not ship are the origin's own mounting points.

| consumer | uses § | how |
|---|---|---|
| `skills/paper-distill/references/claim-audit.md`, `skills/paper-distill/assets/cards.schema.json`, `skills/paper-distill/assets/reading-record-template.md`, `skills/paper-distill/references/writing-craft.md` | 1, 2 | `reach[]` column on claims; limitations_writing checks defect-vs-limit |
| `skills/paper-distill/references/output-spec.md` | 1 | field-to-consumer row names `reach[]` |
| `skills/paper-story/references/talk-conventions.md`, `skills/paper-story/references/narrative-axis.md` (`over-claim` drift) | 1 | measured-vs-simulated line points to `real-device`; drift names the axis crossed |
| `skills/literature-search-extract/references/extraction-playbook.md` | 1, 2 | `[synthesis]` sentences state their reach; stated-vs-inferred limits |
| `skills/scientific-research-guide/references/tier-framework.md`, `skills/scientific-research-guide/references/deliverables.md` | 1, 2 | V&V / discussion / limitations templates |
| `skills/comsol-agent-pipeline/SKILL.md` | 1, 2 | report prose reach; correction history = defects, Untested = limits |
| `skills/audience-fit/SKILL.md` | 1, 2 | truth-before-simplicity ladder maps to §3 |
| `skills/project-retrospective/references/output-templates.md` | 2 | open problems split defect / limitation |
| `references/writing-norms/self-consistency.md` kind 5 | 1 | the reader of a finished document judges wording by these axes |
| `ops/30-judgment.md` R2, `ops/60-record-templates.md` §4 | 1, 2 | world-claim twin; 沒做的 classified |
| `tools/carriers/schema/explainer-1.schema.json` (`para` description; the authoring contract `rules/explainer-deliverables.md` points to) | 1 | `para` blocks stay in reach |
