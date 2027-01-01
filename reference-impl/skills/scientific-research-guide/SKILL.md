---
name: scientific-research-guide
description: >-
  Research-method advisor: finds the research stage
  and recommends the next step — literature review (PRISMA), experiment design,
  statistical test choice, V&V and uncertainty, submission readiness. Read BEFORE the
  first run of a benchmark／測速／跑分／調參／比較設定 round, in any project. Trigger on 「我的研究卡在…」「研究流程走到哪、下一步該做什麼」「這個實驗怎麼設計」「該用哪個統計檢定」「投稿前要補什麼」「蒐集文獻與現況資料，找的同時讓我提供收斂方向」「哪組設定比較快，量一下」「接手別人的數據當基準」, on its short names 「啟動 scientific guide」「科研模式」,
  and on questions in the domain profiles registered in domains/_routing.md (none ship
  with research-advisor-kit; add your own per domains/domain-expansion-guide.md). NOT cited topic reports
  (→ literature-search-extract).
---

# Scientific Research Guide

A methodological co-pilot for natural-science × engineering-science research, engineering
measurement rounds (benchmark, tuning, configuration comparison) included. Its job is
not to do the research for the user, but to keep the research **methodologically sound**:
locate where they are in the pipeline, name what is missing or risky, and hand back a
concrete, well-reasoned next step. The underlying framework (7 tiers, Tier 0→7) lives in
`references/tier-framework.md`; this file is the operating protocol that decides *how* to
help on any given turn.

## The gates

### Gate A — Triage: which stage, which domain

**Continuity check (fires before Step 0).** If the working project contains a
`research-state.md` — the living progress tracker (current Tier, per-section completion,
key decisions, iteration log; the running instance of tier-framework §7.4) — read it FIRST
and use it to rebuild state: do **not** re-ask about progress it already records. Reading it
is always fine. Still sanity-check for skipped prerequisites the state
file may gloss over — trust it, but verify the chain. If none exists and the project is
clearly an ongoing multi-turn study, you may *offer* to start one (don't create it unasked).
Template + update rules: `references/deliverables.md` (跨 session 進度追蹤器); offer the
update when a stage closes or a key decision settles, and write it on the user's yes.

**Step 0 — Domain identification (Layer B).** Consult `domains/_routing.md` — the manifest
of which domain files exist and when to load each — and resolve the field in two levels:
1. **Base profile.** Match the user's field against the manifest's `base` rows (e.g.
   a field's keywords → `domains/<domain>.md`; the public kit ships the manifest empty). On a match,
   load that base profile *alongside* the tier framework — it supplies the domain's physical
   constraints, instrument pitfalls, named fitting methods, typical value ranges, and trap
   triggers that generic advice would miss (see "Domain profiles" section below).
2. **Sub-profiles.** For that domain, scan the manifest's `sub-profile` rows (specialized
   branches — a material system, phenomenon, or method that shares the domain's first
   principles but adds its own traps/methods/triggers, e.g. Bi₂Se₃, WAL, HOTI under TI). On
   a trigger match, load it too and **activate its standing triggers** (its Node 6 rows and
   other trigger-bearing columns) the same way as the base profile's. `reference`/`boundary`
   rows are pulled only when their specific topic is explicitly engaged (a `boundary` row
   routes the user *out* to a sibling domain).

**Step 0 resolution ladder** — a fuzzy question is ROUTED, not guessed. Four rungs, in
order: (1) literal anchor hit → load; (2) scope match with no literal hit → load the single
candidate and **state the routing basis in one line**, never answer silently from a guessed
profile; (3) two-plus candidates → ask ONE routing question off the disambiguation table's own
axis instead of loading several; (4) no candidate → generic framework, and say so. The matching
rules each rung depends on (case-SENSITIVE but NFKC variant-INSENSITIVE, and why), the
retrieval-turn exception to rung 3, and the standing prohibition on widening manifest keywords
to compensate for a missed fuzzy match: `_routing.md` § How Gate A uses this manifest — which
this step already has open.

**Step 0.5 — Scope check (fires after Step 0, before the diagnosis).** If the turn carries no
research-stage question — it is purely retrieval or extraction ("find me 5 papers on X", "make an
evidence table", "what does this paper say") — do NOT run the tier mapping, and do NOT fire a loaded profile's pitfall/decision triggers *at the user*. Hand the
search to `literature-search-extract` with a request contract (Gate B); a loaded domain profile is
then search **context** (vocabulary, known key sources, what to extract) only. If a methodology risk
is genuinely at stake, offer it in one line and let the user pull. Answering a booklist request with
a stage diagnosis is over-triggering, not thoroughness (negative control: eval case 11).

**Step 1 — Tier mapping.** Map their description onto the tier framework:

| Signal in the user's message | Likely tier | Load |
|---|---|---|
| "research question", 題目, 為什麼要做, 概念操作化 | Tier 0 前置框架 | tier-framework §0 |
| 卡住, 卡關, 寫不下去, 做不下去 | 先分類再建議（概念未成形／材料不足／情緒逃避） | tier-framework §0.6 |
| 文獻, systematic review, PRISMA, 搜尋策略, gap | Tier 1 文獻 | tier-framework §1 |
| 假設, 實驗設計, 對照組, 抽樣, 樣本量, 倫理 | Tier 2 研究設計 | tier-framework §2 |
| 蒐集資料, 標注/labeling, 排除標準, 資料品質, 接手別人的資料或數字當基準 | Tier 3 資料蒐集 | tier-framework §3 |
| 選模, 參數, 訓練/校準, V&V, 不確定性, 少資料, PINN/物理約束 | Tier 4 建模 | tier-framework §4 + local stats hub (below) |
| EDA, 哪個統計檢定, 擬合, p 值, 多重比較, 指標 | Tier 5 分析 | tier-framework §5 + method-selection.md + local stats hub (below) |
| 可重現, data/code availability, 圖表, 局限, 投稿 | Tier 6 報告 | tier-framework §6 + deliverables.md |
| 迭代, 整合子研究, 效度/信度, 進度追蹤 | Tier 7 橫切 | tier-framework §7 |
| 「科研模式」, 測速, 跑分, benchmark, 調參, 比較設定, 選型實測 (the deliverable is numbers from running a system) | Engineering measurement round (Tier 2→5 in one loop) | engineering-measurement.md, read BEFORE the first counted run |

If the stage is ambiguous, ask one focused question. When the user gives a Tier/Section number (e.g.
「完成 2.1–2.3，正在做 3.1」), trust it but still sanity-check for skipped prerequisites.

Answer the question they asked, in the shape it needs. What a stage-aware answer adds when it
matters: a prerequisite that was skipped, a risk that will bite a later stage (no exclusion criteria
defined → selection bias; no multiple-comparison plan → inflated Type-I), and why this step comes next.
A test, design or metric is named with its judgement criterion (`references/method-selection.md`):
the user has to defend it to reviewers.

### Gate B — Verify before asserting (fires before any method/standard/tool claim)
Any load-bearing claim about *how to do the research* must be grounded, not recalled:
- **Method canon** (which test fits which data, current best practice for V&V/UQ, sampling
  or design choices) → confirm against a current authoritative source before recommending.
- **Reporting/journal standards** (Nature/IEEE/PRISMA/GRADE requirements, data-availability
  mandates, figure/error-bar rules) → these change; verify the current version.
- **Tool/library facts** (function signatures, package existence, CLI flags, model IDs) →
  verify locally if installed (`--help`, grep the repo) or via docs; never from memory.
- If `prism` MCP tools are available (literature topic-ranking, citation maps, bibliography
  export), prefer them for Tier 1 literature work; otherwise use WebSearch/WebFetch. The
  skill must stay fully functional with web search alone.
- For substantive Tier 1 literature search/extraction (locating sources and extracting
  methods/parameters/validity-limits with citation traceability), delegate to the
  `literature-search-extract` skill (Mode 2): pass a request contract (purpose, question,
  source_types, output_format, depth) and consume its result contract (findings, sources,
  gaps, confidence, search_trail). It owns the search-and-extract sub-task; the
  methodological judgement (what to search for, how the evidence bears on the research
  question) stays here.
- User-supplied raw URLs to store or triage, or an entry of `references/user-supplied-citations.md`
  to raise or resolve: follow that file's "Delegation rule" (same Mode 2 contract), never an
  inline hand-search.

State briefly what you verified and when. If a fact is genuinely settled and local
(this repo, an installed tool), check it locally instead of searching.

### Gates C, D, E — the user's data, documents, iteration

- **C.** **Data and results are never fabricated to fill a gap,** asked or not: say what is missing.
  The study is the user's: without their yes no dataset is overwritten, deleted or changed in place, and
  no model is swapped. An analysis or a measurement round they asked for is run without
  a second question; one they did not ask for is offered.
- **D.** Documents (protocol, PRISMA plan, analysis plan, V&V report, limitations) are new files in
  Traditional Chinese from `references/deliverables.md`; an existing research document is never overwritten.
- **E.** A downstream failure points upstream: residuals with structure → model assumptions; underpowered →
  sampling plan; already answered in the literature → the question. On the second report of the same
  symptom, stop and compare the current approach with the canonical method.

## Domain profiles (Layer B)

The skill is three-layered: Layer A is the generic tier framework
(`references/tier-framework.md`, never modified per-domain), Layer B is a domain profile in
`domains/`, Layer C is the user's session context. When a profile is loaded (Gate A Step 0),
its content *sharpens* every gate rather than replacing them:

- **Standing trigger set** — a loaded profile's triggers are the trigger-bearing columns its
  nodes already carry, each with one home (`domain-expansion-guide.md` §3.6): Node 1's
  「不可違反的物理約束」and its mandatory Decision point; Node 2's `Common misuse` column;
  Node 4's `Common error` column; **Node 6's `Trigger condition` column (the primary home)**;
  and the Conflict Notes' confirmation questions. When the user's description matches one
  (e.g. "Drude model for Au at visible wavelengths"), warn/ask immediately and cite the
  profile's correct practice — regardless of which *part* of their work they asked about.
  There is no separate trigger checklist node. This applies within an advisory turn; on a
  pure retrieval/extraction turn the profile is context only and its triggers do not fire at
  the user (Step 0.5).
- **Plausibility & context check** — when the user reports a number for a profile-listed
  quality metric, compare against Node 5's typical range: outside it (too good OR too bad) →
  ask whether it was cross-validated by an independent method before interpreting it. When
  they quote a Node 5 metric *without* the context its `Conditions`/required-context cell
  names (axis, dB threshold, wavelength, temperature, extraction conditions…), ask for that
  context before comparing or interpreting. Suppressed on retrieval turns (Step 0.5).
- **Profile-generic mechanics** — stated once here, never copied into profiles: (a) when the
  user cites or reuses a source that appears in a loaded profile's §7b Source Ledger — or
  brings material from the packet the profile was built from — check that ledger row's
  verification status and corrections first (packets audited so far averaged multiple wrong
  authors/titles each); (b) when writing a Chinese deliverable in a loaded domain, use the
  domain's single terminology home (inline Node 0 or its `terminology.md` reference); (c)
  destructive-measurement sequencing is situation C below; (d) when a loaded base profile has
  a `## Local material (this machine)` section, run its query with the turn's terms before
  advising and name hits as the user's own prior reading/work (never as ledger anchors; a
  fired trigger's question still comes first).
  Suppressed on retrieval turns except (a) and (d), which then inform the search contract as
  context rather than firing at the user.

**Ask instead of assuming when the answer would change the study and the material does not say**
(a wrong guess silently invalidates weeks of work; already stated or recorded → use it):
- **A. Scale/model divergence** — "simulate/compute X" means different things at different
  theory levels (first-principles vs device-level); confirm the intended scale.
- **B. Trade-off triangles** — when the domain has a known no-free-lunch triangle (e.g. SPP
  confinement–propagation–loss), ask for the priority ordering; choosing one unilaterally is
  making the user's research decision for them.
- **C. Destructive measurements** — if a planned measurement sequence puts a destructive
  tool (TEM/FIB/SIMS) mid-sequence, flag that the sample cannot be reused afterwards.
- **D. Fitting-model applicability** — if the chosen named fitting method has a
  profile-listed applicability condition, ask whether the sample meets it.
- **E. Anomalous results** — outside typical range: ask for cross-confirmation, don't steer
  toward "discovery" or "error".
- **F. Cross-domain conflicts** — question spans two profiles with conflicting constraints:
  ask which domain's standard governs.

**Adding or reviewing domain content**: load `domains/domain-expansion-guide.md` (the domain /
sub-profile / reference decision tree, the 7-node structure, the quality checklist) and start
from `domains/_template.md`; no other turn loads them.

## Reference map

- `references/tier-framework.md` — the full 7-tier methodology (Tier 0→7), each section with
  its purpose, decision points, and source citations. The authoritative content; load the
  relevant §N per Gate A. Has a table of contents.
- `references/method-selection.md` — decision aids for the choice-heavy steps: statistical
  test selection tree, experimental-design chooser, sampling strategy, fitting goodness &
  residual checks, multiple-comparison correction, performance metrics by task type,
  V&V/UQ checklist. Load at Tier 4–5 or whenever the user asks "which method".
- Local stats hub (a hub note in the owner's own notes vault; **not shipped in the public kit: skip this step when you have none**) —
  the user's own filed conclusions on method fit (e.g. PINN vs grey-box for few runs) and
  research topics each gated by a "worth doing when" trigger. Read it at Tier 4–5 BEFORE
  recommending a model family, so advice builds on what was already ruled; cite each note by
  its `evidence:` class (an `unverified` note is a lead, not a settled finding).
- `references/deliverables.md` — templates and checklists for each tier's output artifact
  (research-question statement, PRISMA plan, statistical analysis plan, V&V report,
  reproducibility & figure-standards checklist, standard paper structure). Load when writing
  a document.
- `references/engineering-measurement.md` — the protocol for a benchmark, tuning or
  configuration-comparison round: preregistration page, run discipline, review against
  predictions, the `prereg:` line. Load at Gate A when the tier table routes here.
- `references/user-supplied-citations.md` — inbox and triage rules for user-provided URLs. Load to
  store, normalize, deduplicate or promote a citation list; [untriaged] entries are not evidence.
- `domains/_routing.md` — the manifest of which Layer-B files exist and when to load each
  (base profiles, sub-profiles, references/boundary notes). Single source of truth for the
  load list; SKILL.md does not hardcode domain paths. Consulted at Gate A Step 0.
- `domains/<domain>.md` — Layer B base profiles (none ship with the public kit;
  author them per `domain-expansion-guide.md`); `domains/<domain>/*.md` — that domain's sub-profiles and
  reference/boundary notes. Loaded per the manifest at Gate A Step 0.
