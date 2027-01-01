# BUILD SPEC - research-advisor-kit: a research-stage advisor and a citation-checked literature service

Audience: an agent (or a builder) who will install, adapt or rebuild these two capabilities. English.
The normative sources are the two skills under `reference-impl/skills/` and the rule
`reference-impl/rules/literature-access.md`; this spec is their contract summary plus everything that is
about the PACK (layout, environment, acceptance, declared edits). Where this file and a `SKILL.md`
disagree, the `SKILL.md` wins and this file has a defect.

## 0. What it is, in one paragraph

Two Claude Code skills that work as a pair. `scientific-research-guide` is the research ADVISOR: it
locates where the user is on a 7-tier research framework (Tier 0 framing to Tier 7 cross-cutting), runs
five gates (A triage with Step 0 domain routing and Step 0.5 scope check, B verify-before-asserting,
C the user's data, D documents, E iteration feedback), answers the question asked (adding a skipped
prerequisite or a later risk when it matters), and keeps continuity in a user-owned `research-state.md`.
Domain knowledge sits in pluggable "domain profiles" (Layer B) registered in `domains/_routing.md`; this
kit ships the maintenance rules and tools for them but no profile. `literature-search-extract` is the
LIBRARIAN service the advisor delegates to (Mode 2 request/result contract): it finds sources, tags what
was actually read, extracts with locators into a caller-specified format, and refuses to ship a claim whose
support it cannot show. Its gate is a script: every load-bearing claim gets an evidence-ledger row naming
the exact support span, and `verify/citecheck.py` proves the span is verbatim in the retrieved text, that
the numbers in the claim are in the span, that metadata and provenance match, and that the work is not
retracted. A second reader that wrote none of the claims then judges whether each passage carries its claim
(`verify/supportcheck.py`). Both skills also point at a written self-consistency read
(`references/writing-norms/`), which no tool enforces. A host access policy (a JSON file, a PreToolUse hook, and the fetch tool) keeps the agent off
hosts whose terms forbid agents and hands anti-bot challenges to the user.

## 1. Components and who calls whom

| component | path (under `reference-impl/`) | role |
|---|---|---|
| advisor | `skills/scientific-research-guide/` | SKILL.md (gates), `references/` (tier framework, method selection, engineering-measurement rounds, deliverables, user-supplied citations inbox rules), `domains/` (empty manifest, template, expansion guide), `tools/` (profile-lint, routing_sim, eval-impact, profile_frontmatter), `evals/` (five domain-free cases + lint fixtures) |
| librarian | `skills/literature-search-extract/` | SKILL.md (P1-P5), `references/`, `connectors/` (registry, probe, access_policy, local corpus tools), `verify/` (citecheck, supportcheck, fetchsrc, pagestore, spannorm, unitnorm, staleclaim), `loop/` (run store, identity keys, reflux, inbox, holdings, schemas, tests), `consumers/` (caller registry) |
| host access hook | `hooks/literature_host_guard.py`, `hooks/literature-host-policy.json` | PreToolUse deny of agent fetches to `agent_banned` / `institutional_only` hosts and of browser surfaces the policy does not grant |
| secret hook | `hooks/secret_file_guard.py`, `tools/secret-guard-test/` | PreToolUse deny of reads that would print `connectors/.env` values |
| hook support | `hooks/deny_receipt.py`, `hooks/notice_budget.py`, `hooks/_lib/roots.py`, `hooks/_lib/telemetry.py`, `hooks/_lib/shellwords.py` | deny receipts, the once-per-session notice budget (fail-open: without it every notice prints), machine roots from `host.toml`, locked log appends |
| rule | `rules/literature-access.md` | the prose boundary the hook, the policy and `fetchsrc.py` implement |
| written procedures | `references/writing-norms/self-consistency.md`, `claim-reach.md` | whether two places that speak of the same thing agree (seven kinds of question, a reader who did not write it); how far wording may go. No tool enforces either |

Call graph: the user's turn reaches the advisor (Gate A: continuity check, Step 0 routing, Step 0.5 scope
check, tier mapping, answer). A pure retrieval or extraction turn, and any Gate B need for
sources, goes to the librarian with a request contract. The librarian runs P1 targets, P2 search
(connectors, local corpus, WebSearch/WebFetch, recall check), P3 triage and access tags, P4 extraction
with locators, P4.5 evidence ledger and `citecheck.py`, P5 deliverable with gaps, confidence and `run_id`.
Fetched text enters only through `verify/fetchsrc.py` (which consults `connectors/access_policy.py`); the
hook is the same policy at the tool layer for every other fetch path. Evidence runs are persisted by
`loop/runs.py` and are re-usable by later runs (`reuse_check`).

## 2. Advisor contract (normative; source: scientific-research-guide SKILL.md)

- The study is the user's (Gate C): data and results are never fabricated; without their yes no dataset is
  overwritten, deleted or changed in place and no model is swapped; an analysis they asked for runs without a
  second question, one they did not ask for is offered.
- Gate A order: continuity check (`research-state.md` if present), Step 0 domain routing through
  `domains/_routing.md` (four-rung ladder: literal anchor, scope match with stated basis, two-plus
  candidates then ONE routing question, none then generic framework and say so), Step 0.5 scope check,
  tier mapping, then the answer to what was asked (a test, design or metric named with its judgement criterion).
- Step 0.5: a turn with no research-stage question (find papers, make an evidence table) skips tier
  mapping, hands the search to the librarian, and treats any loaded profile as search context
  only.
- Gate B: method canon, reporting standards and tool facts are verified against a current source before
  being asserted; the sourcing sub-task is delegated to the librarian, the judgement stays with the advisor.
- Gate D: documents are new files, never overwriting a research document. Updating `research-state.md` is
  offered when a stage closes or a key decision settles and written only on the user's yes (Gate A).
- Gate E: a downstream failure names the upstream tier to revisit; a symptom that recurs a second time
  triggers a current-versus-canonical comparison plus one diagnostic question before any further advice.
- With no profile loaded the advisor answers from the generic tier framework and says so.

## 3. Librarian contract (normative; source: literature-search-extract SKILL.md and references)

- Request contract fields: `purpose`, `question`, `source_types`, `scope`, `output_format`, `depth`,
  `language`. Result contract (always returned, also on partial failure): `findings`, `sources`, `gaps`,
  `confidence`, `search_trail`, `run_id`.
- Zero fabrication: no invented citation, identifier, locator, number or quotation; an honest gap is a valid
  deliverable. "Not found in searched sources" ships only after the P2 recall check (a withheld known item
  must be surfaced by the queries as run).
- Access tags on every source: `[full]`, `[partial]`, `[abstract]`, `[secondary]`; the tag follows the source
  into the deliverable.
- Every extracted item carries a locator; quantitative items keep value, unit, uncertainty and conditions;
  conflicts between sources are recorded with both positions and go to `confidence`, never averaged.
- Copyright boundary: short quotations with locator, paraphrase by default, never full sections.
- P4.5: one JSONL ledger row per load-bearing claim (claim, identifier, locator, access tag, exact support
  span, path to the retrieved text, access route); every numeric or disputed claim gets a row at every depth.
- After P4.5, every run past `quick` (and any number somebody will act on) has its claims read against their
  passages: `supportcheck.py packet`, a fresh reader that wrote none of them, `collect`. A source nobody could
  read is `not-checked`, never support.
- Before a search or a fetch, claims already held are looked up (`loop/holdings.py`; the shipped registry
  names the evidence runs).
- Output formats (v1.1.0): twelve; the last four (assumption census, method census, concept lineage, researcher
  genealogy) are cross-corpus: they need a gathered run corpus of at least five sources and describe that corpus,
  never the field. Researcher genealogy draws an `advisor` edge only from a stated source; the origin's
  research-graph tool is not shipped, the table is built by hand.
- Published reference lists come from `verify/apabib.py` (registry records fetched through the same host policy
  as `fetchsrc.py`), never from typing; an id whose record cannot be fetched is printed as needs-manual-check with
  no entry body.
- Host access: paywalled or agent-banned hosts are handed to the user as a named DOI/URL plus query pack;
  a challenge is a routing signal, never retried with another User-Agent, browser or profile.

## 4. Run folder contract

`$LSE_RUN_HOME/<run>/` (default `${NOTES_VAULT}/literature/EvidenceRuns`): `run.json` (schema
`loop/schemas/run.schema.json`, including `reuse_check`), `ledger.jsonl`, `citecheck.json` (the gate's
output), `record.md` (the human record; the index is built from it), `sources/manifest.json` (written by
`fetchsrc.py`: per text the URL, host, route, status, sha256, retention state) and `sources/<name>.txt`.
Retention follows the host policy row: `full` for open hosts, `excerpt` for landing pages and unlisted
hosts (the full text stays in scratch, `fetchsrc.py excerpt` derives windows around the ledger's spans).
Worked fixtures: `skills/literature-search-extract/loop/tests/fixtures/good-run/` (must pass) and
`bad-run/` (must fail). Since v1.2.0 `fetchsrc.py` also writes `待你開啟清單.md` into the run folder when a
fetch is refused (policy, challenge, host banned after the fetch): a Traditional Chinese list for the user with
each blocked URL, why a program may not read it and how to hand it back; a URL already listed keeps one entry,
and a transport error (404, 5xx, timeout) is not listed. Since v1.3.0 the folder may also hold
`support.json` (every support reading with the hashes it was given on) and `--run` accepts a bare run id.

## 5. Gate design (applies to every gate here)

- A gate rules only on what it can determine; anything else is a WARN with its reason, never a veto
  (citecheck proves a span is present, not that it supports the claim; the offline mode skips identifier
  resolution and says so).
- Two-sided calibration: each gate family has a selftest or test with a known-good input that must pass and
  a known-bad input that must fail, and the run prints both asserted values.
- Provenance is checked against the instrument's own record (`sources/manifest.json` sha256), not against
  the model's report of it.
- Domain-profile maintenance is gated by script: manifest closure, register closure, keyword overlap and
  weak-anchor warnings, generated front-matter closure (`profile-lint.py`), and re-run selection by declared
  dependency (`eval-impact.py`).

## 6. Build order that worked

Install roots and hooks first (section 8), then run the acceptance controls on the untouched tree
(section 7), then register the hooks, then author your first domain profile (section 8) and re-run K7-K9
style checks on it. Register the hooks before the first literature wave: the rule's own origin record
(`rules/literature-access.md`, 2026-09-10) is a wave in which a VPN made paywalled publishers reachable and
the next thought was a headless browser with a logged-in profile; the prose rule alone had not stopped that
intent, hence the tool-layer deny.

## 7. Acceptance (`verify/run_controls.py`; every line prints both asserted values)

Run `python -X utf8 verify/run_controls.py <new-scratch-dir>` from the repo root. It copies
`reference-impl/` to the scratch folder, sets `HK_HOST_TOML=verify/host.toml`, `LSE_RUN_HOME`, `LSE_INBOX`,
`LSE_BIB_HOME` and `CLAUDE_TELEMETRY_DIR` inside it, clears `LSE_CONTACT_EMAIL`, mutates the copy and
deletes it. No control touches the network. A control that reports `MISMATCH` makes the exit code 1.
Machine tolerance: Python 3.12 or newer (tested on 3.12.7; 3.11 not tested), pytest, and the packages in section 8 (`idutils`,
`jsonschema`) must be importable.

| id | what | must pass (expected value) | must fail (expected value) |
|---|---|---|---|
| K1a | `connectors/access_policy.py --selftest` | exit 0, output matches "refused at the same count" | an unlisted host is still refused at the same count (inside) |
| K1b | `connectors/pdf_index.py --selftest` | exit 0, "6 cases (4 must-parse / 2 must-degrade-without-inventing), 0 broken" | the 2 must-degrade cases (inside) |
| K1c | `connectors/probe.py --selftest` | exit 0, "5 cases, 0 broken - scanner is two-sided" | (inside) |
| K1d | `connectors/zotero_local.py --selftest` | exit 0, prints the NOTE that it calibrates citation shaping and mark provenance on a fixture | (inside) |
| K1e | `loop/idkey.py --selftest` | exit 0, "17 cases (12 must-parse / 4 must-unresolve / 1 must-differ), 0 broken" | the 4 must-unresolve and 1 must-differ cases (inside) |
| K1f | `loop/inbox.py --selftest` | exit 0, "selftest: PASS" | (inside) |
| K1g | `loop/reflux.py --selftest` | exit 0, "5 cases (2 must-reject / 3 must-accept), 0 broken" | the 2 must-reject cases (inside) |
| K1h | `loop/runs.py --selftest` | exit 0, output contains "calibrated" | (inside) |
| K1i | `verify/fetchsrc.py --selftest` | exit 0, "0 broken - calibrated" | refused host, challenge, per-host cap (inside, stub transport) |
| K1j | `verify/staleclaim.py --selftest` | exit 0, "8 cases (5 must-pass / 3 must-fail), 0 broken" | the 3 must-fail cases (inside) |
| K1k | `verify/citecheck.py --selftest --offline` | exit 0, "217 cases (108 must-pass / 109 must-fail), 0 broken" (without PyMuPDF: 195 cases and "[page-pointer cases skipped: no PyMuPDF]") | the 109 must-fail cases (inside) |
| K1l | `verify/supportcheck.py --selftest` | exit 0, "calibrated: 0 failed" (no model is called) | stale, unread and wrong-answer cases are refused (inside) |
| K2 | `pytest loop/tests` | exit 0, "132 passed, 3 skipped", or "131 passed, 4 skipped" when PyYAML is not installed (K2 asserts exactly that skip count and no failure; two of the skipped are the live-registry tests of `test_apabib.py`, which `LSE_LIVE_TESTS=1` runs, and then they send two requests to Crossref; the third needs the origin's `tools/copy-census`, which is not shipped, and is always skipped) | (assertions inside, incl. register refusing a FAIL citecheck.json) |
| K3 | `hooks/tests/test_literature_host_guard.py` | exit 0 and "ALL TESTS PASSED" | the D-* deny cases (inside) |
| K4 | `tools/secret-guard-test/test_secret_file_guard.py` | exit 0 and "failures: 0"; must-deny 130, must-pass 66 | the 130 must-deny shapes; 3 undetermined and 3 unclassifiable-shape (fail-open) are reported, not counted |
| K5 | citecheck support check on `good-run` | support verdict `OK` (span found verbatim) | the same row with "22 um" changed to "48 um" in span and "= 22 μm" to "= 48 μm" in claim: support verdict `FAIL` |
| K6 | `literature_host_guard.py` fed a WebFetch payload | arXiv URL: silent allow (exit 0, no output) | the IEEE Xplore document URL: `permissionDecision` = `deny` |
| K7 | `profile-lint.py --root` on three trees | shipped skill root: (0 FAIL, 0 WARN) | `evals/fixtures/routing-collision`: (2, 6); `evals/fixtures/frontmatter-drift`: (2, 0) |
| K8 | `eval-impact.py --files` against the shipped (empty) manifest | `references/method-selection.md`: RE-RUN 3 of 5 cases (2, 3, 5) | `references/deliverables.md`: 0 cases |
| K9 | add one manifest row to `_routing.md` | row with no file: 1 FAIL, output contains "missing file: demo_domain.md" | same row plus an unfilled copy of `_template.md`: closure message gone, FAIL count 11 (template placeholders) |

Not counted (reported as `UNDT`): `connectors/local_find.py --selftest` and `connectors/textbook_ocr.py
--selftest` need a local textbook library; on a machine without one they exit non-zero and the transcript
says so. The expected final line on a clean machine is `20/20 controls ok, 2 undetermined (not counted)` (recorded with the build machine's packages; no minimal-venv run at v1.3.0).
Every control reads the repo's files only: `run_controls.py` sets `CLAUDE_CONFIG_DIR` to an empty scratch
folder and `LSE_HOST_POLICY` to the shipped policy file, so an installed `~/.claude` cannot change a verdict.
Packages: `verify/requirements.txt`.

Visual or judgement acceptance (whether the advisor's diagnosis is useful, whether an extraction is the
right one) is a human check; the controls prove the gates, not the judgement.

## 8. Adapt to your environment (re-check before trusting)

- **Layout.** `reference-impl/` is laid out like a Claude Code config home (`CLAUDE_HOME` in
  `hooks/_lib/roots.py` is the parent of `hooks/`). Copy `skills/*`, `hooks/*`, `rules/*`, `tools/*` into
  your config home, keeping relative paths. `connectors/access_policy.py` finds the policy at
  `$LSE_HOST_POLICY`, else `<CLAUDE_CONFIG_DIR or ~/.claude>/hooks/literature-host-policy.json`.
- **Machine roots (`host.toml`).** `roots.py` raises `HostFileMissing` when no host file exists (a guard that
  silently lost its settings would fail open). Copy `verify/host.toml` to `<config home>/adapt/host.toml`
  or point `HK_HOST_TOML` at it. Keys (schema `hk-host/1`): `WORK_ROOT`, `SHARE_ROOT`, `DATA_ROOT`,
  `NOTES_VAULT` (evidence runs, bibliography and inbox default under `${NOTES_VAULT}/literature/`),
  `TEXTBOOKS` (local textbook library for `local_find.py` / `textbook_index.py`). A value of `none`, empty
  or a relative path counts as unset; every optional root may be unset and the controls need none.
  A data-folder role not set on its own falls back to `DATA_ROOT/<role>`.
- **Environment variables.**

  | variable | effect |
  |---|---|
  | `LSE_RUN_HOME` | folder of evidence runs; overrides `${NOTES_VAULT}/literature/EvidenceRuns`; `runs.py` exits with a message when neither is set |
  | `LSE_INBOX` | the hand-to-user inbox (missing full texts and where found PDFs wait) |
  | `LSE_BIB_HOME` | the project bibliography folder (Zotero close-out) |
  | `LSE_CONTACT_EMAIL` | OPT-IN. Your own address, sent in the polite User-Agent to arXiv hosts only (`arxiv.org`, `export.arxiv.org`). Empty or unset means no contact string is sent at all. The kit never ships anyone's address; consent is per service and per user |
  | `LSE_HOST_POLICY` | alternative path of the host policy file |
  | `LSE_HOLDINGS` | alternative registry of held-claim stores for `loop/holdings.py` |
  | `LSE_FETCH_SCRATCH` | scratch folder for non-open full texts before excerpting |
  | `HK_HOST_TOML` | location of `host.toml` (tests, or a config home without `adapt/`) |
  | `CLAUDE_TELEMETRY_DIR` | redirects hook logs and deny receipts (default `<config home>/telemetry`) |

- **Python packages.** Python 3.12 or newer. Required by the controls and the run store: `pytest`,
  `idutils==1.7.0` (`loop/idkey.py` refuses to guess identifiers without it), `jsonschema` (`loop/runs.py`
  validates run records; without it validation reports an error instead of running). Optional: `pymupdf`
  (PDF text in normal use; no control needs it; AGPL, see `THIRD_PARTY_NOTICES.md`).
- **Hook registration (`settings.json`, `hooks.PreToolUse`).** Two entries, each a `command` hook with
  `timeout` 30, command `python -X utf8 "<config home>/hooks/<file>"`. Both read the tool-call JSON on stdin
  and write a `permissionDecision` JSON on a deny.

  | hook file | matcher |
  |---|---|
  | `literature_host_guard.py` | `WebFetch\|Bash\|PowerShell\|mcp__(Claude_Browser\|claude-in-chrome)__(navigate\|preview_start\|browser_batch)\|mcp__playwright-headless__browser_navigate` |
  | `secret_file_guard.py` | `Read\|Grep\|Bash\|PowerShell` |

  Shape of one entry:
  `{"hooks": {"PreToolUse": [{"matcher": "<matcher>", "hooks": [{"type": "command", "command": "python -X utf8 \"<config home>/hooks/<file>\"", "timeout": 30}]}]}}`.
  When your environment names its browser tools differently, extend the matcher AND the surface mapping in
  `literature_host_guard.py` (`surface_for`); the guard only judges tool names it maps. The hook fails OPEN
  on an unreadable or missing policy file (it then denies nothing and logs a loud `policy_unreadable` row),
  while `access_policy.py` on the skill side fails CLOSED; keep the policy file next to the hook and watch
  for that log row. Check with K3 and K6 after registering, then make one real WebFetch of an `agent_banned`
  host from a session and see the deny.
- **Connectors and credentials.** `connectors/.env.example` is the template; copy it to
  `connectors/.env` and fill only the connectors you want (OpenAlex key, Unpaywall email, Crossref mailto,
  Semantic Scholar key, ...). Once the file is named `.env`, `secret_file_guard` denies the agent reading it
  in every permission mode; debugging a 401 is `python connectors/probe.py --id <name>`, which loads the
  key itself and reports only presence. `connectors/registry.json` paths are `${NAME}/rest` tokens resolved
  through `roots.py`. The contact addresses in the template (Unpaywall, Crossref) are privacy choices: the
  address is sent with every request, so leave them empty unless your user decides otherwise.
- **The host policy is the user's file.** Rows describe one deployment's measured facts (an institutional
  subscription, a measured challenge). The institution field ships as `<your institution>`; with a different
  institution every institutional row is void until re-checked. Propose row changes to your user; never
  edit a row to get past a deny. One shipped exception, still proposed first: the patents.google.com row's
  `owner_tool` is a placeholder for a tool of the origin install that is not shipped (E19); point it at your
  user's own tool or delete the field once they agree (the guard test O-L runs only while the placeholder is
  present, so K3 does not fail afterwards). The `row_admission` block records the origin owner's standing ruling
  (2026-11-29), not your user's: do not use it to add a row without their own ruling.
- **Domain routing starts empty.** `domains/_routing.md` ships with the rules (How Gate A uses this
  manifest, Clusters, Known keyword overlaps, Maintenance) and an empty manifest table. To add the first
  profile: (1) read `domains/domain-expansion-guide.md` (when a profile is warranted, the 7-node structure,
  the quality checklist); (2) copy `domains/_template.md` to `domains/<domain>.md` and fill it; (3) add one
  manifest row to `domains/_routing.md` using the row templates in the HTML comment (types `base`,
  `sub-profile`, `reference`, `boundary`; only list files that exist); (4) run
  `python tools/profile-lint.py` from the skill root until 0 FAIL (the unfilled template alone gives FAIL,
  K9); (5) if your vault wants generated cards, `python tools/profile_frontmatter.py --sync`; (6) run
  `python tools/eval-impact.py --update-baseline` so the routing baseline reflects the new row set, and
  re-run the cases it lists. Add a `## Disambiguation: <cluster>` section when two rows share a keyword on
  purpose, and register the overlap in the table.
- **Language.** Human deliverables are Traditional Chinese with English terms inline; code, config and
  machine-read returns are English. Changing language is a content decision, not a code change.
- **Not shipped, referenced by provenance lines.** The origin's `ops/` files, design records under
  `references/`, `rules/hook-deny-message.md`, the browser-pane hook and its allowlist. They explain where
  rules came from; nothing runs through them. The full list is `verify/unshipped_paths.txt`.

## 9. Declared edits relative to the origin (everything else is byte-identical)

Origin = the author's config home at the release date. `reference-impl/` keeps the origin's layout and is
rebuilt by the maintainer's refresh script from an explicit file list (107 files, plus 4 derived and 1
overlay). Each edit below must hit its stated count or the build stops before writing. Not shipped: see
`verify/unshipped_paths.txt`.

| id | where | what changed |
|---|---|---|
| E1a | `skills/literature-search-extract/verify/citecheck.py` | RETIRED in v1.2.0 (was: the owner's e-mail address in the arXiv polite User-Agent table became an environment variable). The origin now holds no address in this file: the contact lives in `connectors/access_policy.py` (`contact_for`), read from `LSE_CONTACT_EMAIL`, for the two arXiv hosts only, empty when the variable is unset. The screen still fails the build on the owner's address |
| E1b | `skills/literature-search-extract/verify/fetchsrc.py` | RETIRED in v1.2.0, same reason: the second copy of the table is gone at the origin and both scripts call `access_policy.contact_for` |
| E2 | `hooks/literature-host-policy.json` (rule R1 below) | the institution's own library discovery-layer host row is removed (it names the institution); the JSON array stays valid |
| E3a | `hooks/_lib/roots.py` | an example folder in a docstring generalised to "a share folder" |
| E3b | `skills/scientific-research-guide/references/tier-framework.md` | the path of a private post-analysis note is replaced by a parenthetical saying the note is not shipped |
| E3c | `skills/scientific-research-guide/tools/profile_frontmatter.py` | the vault design name in a docstring generalised to "notes-vault" |
| E3d | `skills/literature-search-extract/references/feedback-loop.md` | a private vault file path replaced by "the vault's own AGENTS.md" |
| E3e | `skills/literature-search-extract/references/connectors.md` | a private Zotero storage path replaced by `~/Zotero/storage` |
| E4a | `rules/literature-access.md` | three provenance edits: the origin line names "a research-project literature wave" instead of the lab's wave id; the VPN review-when clause names "the one this policy was written under" instead of the school; the ToU argument cites "library argument" |
| E4b | `skills/literature-search-extract/literature-search-extract-FUTURE-WORK.md` | three phrases that named the lab's round, its vocabulary and the school's guide are generalised ("research project round", "research project", "library guide") |
| E4c | `skills/literature-search-extract/references/search-sources.md` | the lab class and the lab measurement named in two provenance parentheses become "the research-project class" and "a research project"; the school's library guide becomes "a university library's guide" |
| E4d | `skills/scientific-research-guide/references/tier-framework.md` | the lab case label becomes "research project case" |
| E4e | `skills/literature-search-extract/connectors/registry.json` | "(school or similar)" becomes "(a university's or similar)" |
| E4f | `hooks/literature-host-policy.json` | the `institution` field starts `<your institution>` instead of the school's name |
| E4g | `hooks/literature_host_guard.py` | the docstring's school-library mention, split across a line break, becomes "A university library's AI-literacy guide" |
| E5a | `skills/scientific-research-guide/SKILL.md` | the description no longer lists the origin's domains; it points at the profiles registered in `domains/_routing.md` (none ship) |
| E5b | `skills/scientific-research-guide/SKILL.md` | the Step 0 example row points at `domains/<domain>.md` and says the public kit ships the manifest empty |
| E5c | `skills/scientific-research-guide/SKILL.md` | the reference-map line about Layer B base profiles says none ship and points at the expansion guide |
| E6 | `skills/literature-search-extract/SKILL.md` | the description's routing line for uncited broad sweeps no longer points at an unshipped dispatch file; it names the task class and says the kit ships no such agent |
| E7 | `skills/scientific-research-guide/references/tier-framework.md` | where §5 routes researcher-genealogy questions to the origin's research-graph tool, a parenthetical says the public kit does not ship that tool and the table is always built by hand (added v1.1.0) |
| E8 | `skills/literature-search-extract/loop/tests/test_bib_stale.py` | `setUp` remembers the values of the five `LSE_*` variables it overwrites and `tearDown` puts them back; before, `tearDown` removed `LSE_RUN_HOME` and `LSE_BIB_HOME` even when the caller had set them, so the suites after it lost their run home (3 failures when the variables are preset, as `run_controls.py` sets them) (added v1.1.0) |
| E9 | `skills/literature-search-extract/loop/tests/test_ris_fill.py` | the `BibIds` case sets its own scratch `LSE_RUN_HOME` for the one `build_bib` call; before, it passed only on a machine whose host file names a notes vault or after another suite left the variable set (added v1.1.0) |
| E10 | `skills/literature-search-extract/loop/tests/test_apabib.py` | the `LiveRegistry` class (two requests to Crossref) runs only when `LSE_LIVE_TESTS=1` is set and the registry answers; before, it ran whenever the machine was online, so K2's count depended on connectivity (added v1.1.0) |
| E11 | `skills/literature-search-extract/references/output-format-catalog.md` | a third party's Threads handle and Instagram post shortcode in an origin line become "a Threads 9-prompt post" and "an Instagram academic-genealogy carousel" (added v1.1.0, owner ruling: third-party social handles are not shipped) |
| E12 | `skills/literature-search-extract/literature-search-extract-FUTURE-WORK.md` | the source-post URL (a third party's handle and post id) becomes "a Threads post (2026-09-22)" (added v1.1.0) |
| E13 | `skills/literature-search-extract/literature-search-extract-FUTURE-WORK.md` | in the OCR row (B13): a private report path becomes "an OCR-engine measurement report (not shipped)", a local-LLM report name and a handbook name become unnamed descriptions (added v1.1.0) |
| E14 | `tools/secret-guard-test/test_secret_file_guard.py` | a private drive folder name in one must-deny input becomes `D://work/proj/.env`, and the author's own domain in one must-pass input becomes `example.org`; K4's 57 / 57 are unchanged (added v1.1.0) |
| E15 | `skills/literature-search-extract/references/output-templates.md` | §12 "Query the research graph first" gains "not shipped in the public kit: with no graph, build every row by hand" (added v1.1.0) |
| E16 | `skills/literature-search-extract/references/verification-gate.md` | the "unknown proper nouns" step gains a sentence saying the term-log tool is not shipped and the names are looked up by hand and reported as checked or "not queried" (added v1.1.0) |
| E17 | `skills/scientific-research-guide/SKILL.md` | the reference-map line for the "local stats hub" no longer names a private vault note by path; it says the hub is a note in the owner's own vault, is not shipped, and the step is skipped when the reader has none (added v1.2.0) |
| E18a | `hooks/literature-host-policy.json` | the dated user ruling in the `row_admission` block keeps its date and quoted words; the session id that followed is removed (added v1.2.0) |
| E18b | `hooks/notice_budget.py`, `hooks/literature_host_guard.py`, `skills/literature-search-extract/verify/fetchsrc.py`, `hooks/literature-host-policy.json` | four short session-id fragments in dated ruling notes are removed; dates and the quoted rulings stay (added v1.2.0) |
| E19 | `hooks/literature-host-policy.json` | the patents.google.com row's `owner_tool` text names a private tool path: the path becomes the token `<PATENTS_GRABBER>/pgb.py` and the row says the tool is an origin tool that is not shipped, to be pointed at the reader's own tool or deleted. The guard's own test O-L reads the `pgb.py" lookup` shape; since E20b it runs only while that placeholder is present (added v1.2.0) |
| E20b | `hooks/tests/test_literature_host_guard.py` | O-L (the owner_tool existence check) sits under a condition on the shipped placeholder and prints a "skipped" note otherwise, so deleting or repointing the placeholder (the reader's own adaptation) does not fail the guard test; K3 is recorded both ways in `verify/k3_owner_tool_run.txt` (added v1.2.0) |
| E22 | `hooks/secret_file_guard.py` | a comment cited the owner's private criterion note by path and a count of recorded shell calls: it becomes a sentence that the note is the owner's own and not shipped, and a rounded "many thousands" (added v1.2.0) |
| E23 | `hooks/notice_budget.py` | transcript-derived telemetry figures are rounded (about a month, roughly 2,300 notices over roughly 390 sessions, mean near 6, p90 16, max near 40) and a function name that carried a lab project label is renamed neutrally (`skill_sync_notice`); nothing else in the kit referenced the old name (added v1.2.0) |
| E24 | `hooks/literature-host-policy.json` | two AWS-row notes pointed at private working-file paths: they say the files are working files of the origin install and not shipped (added v1.2.0) |
| E25 | `hooks/literature_host_guard.py`, `skills/literature-search-extract/connectors/access_policy.py` | a run id carrying a topic word in two comments becomes a neutral run id (added v1.2.0) |
| E20 | `hooks/tests/test_literature_host_guard.py` | a two-line machine-specific note that printed whether the private tool exists on the origin machine becomes a comment (added v1.2.0) |
| E21 | `skills/scientific-research-guide/references/engineering-measurement.md` | newly shipped (the advisor's Gate A routes measurement rounds to it); its closing section listed five private working documents by path and becomes a paragraph saying they are not shipped; the method text above it is unchanged (added v1.2.0) |
| R2 | all text files (8 hits) | the lab's round identifier in provenance lines becomes "a research round" (dates and lesson ids kept) |
| R3 | all text files (11 + 7 + 1 + 0 hits) | the school's library, its guide and its subscription wording become "a university library's", "the library guide", "an institutional subscription"; a fourth rule (a bare school name becomes "the university") is kept as a guard and now hits 0, since E4g handles the one remaining mention |
| R4 | all text files (6 + 6 hits) | the private notes-vault folder and the private textbook folder become the tokens `<NOTES_VAULT>` and `<TEXTBOOKS>` |
| E26 | `references/writing-norms/self-consistency.md` | newly shipped (v1.3.0): the path of the origin's design record becomes a sentence saying it is not shipped and that no tool enforces the read; a sentence giving counts from an early run becomes a general one; the unshipped claim-audit file is marked; a note on origin mounting points is added; two table rows (a course folder, routing indexes) are removed |
| E27 | `references/writing-norms/claim-reach.md` | newly shipped (v1.3.0): the borrow record is marked as not shipped; the same note is added; three table rows (the owner's vault specs and course pages, routing indexes) are removed |
| E28 | `hooks/literature-host-policy.json`, `hooks/literature_host_guard.py` | the `cited_capture` block: the owner's site path becomes `<YOUR_SITE>/content/notes/*/index.md`, its proposal file name and session id are removed; the quoted ruling stays (v1.3.0) |
| E29 | `hooks/notice_budget.py`, `verify/unitnorm.py`, `loop/holdings.py` | a short session-id fragment, a private run id, a work-card path, an unshipped tool path and the description of a private chat are removed or neutralised in comments and docstrings (v1.3.0) |
| E30 | `skills/literature-search-extract/SKILL.md`, `references/feedback-loop.md`, `skills/scientific-research-guide/domains/domain-expansion-guide.md` | where the text says to run the origin's `recall.py`, it says the tool is not shipped and names what to use (v1.3.0) |
| E31 | `hooks/_lib/shellwords.py` | a drive-folder name in a docstring example becomes `shared` (v1.3.0) |
| E32 | `skills/literature-search-extract/loop/tests/test_holdings.py` | test data only: a research-round id, the origin's chat door names and topic wording become neutral made-up values; the same chat door name in `loop/holdings.py` (E29) follows. The screen gains a round-id pattern with its own positive and negative control (v1.3.0) |
| E33 | `references/writing-norms/claim-reach.md` | says `honest-data-readability.md` is not shipped; drops the consumer row that names a vault spec (v1.3.0) |
| E34 | `skills/scientific-research-guide/references/engineering-measurement.md` | the row on a person's eye: two origin files that are not shipped become "keep a note of it per person"; the path of a private trial becomes "the origin's record, not shipped", and a lesson number "an earlier case" (v1.3.1) |
| D4 | `skills/literature-search-extract/loop/holdings.json` (DERIVED) | built from the origin registry: only the evidence-runs store is kept (the other names a private project table); the private door and its session id leave the description (v1.3.0) |
| D1 | `skills/scientific-research-guide/domains/_routing.md` (DERIVED) | built from the origin routing manifest: the title, intro and "How Gate A uses this manifest" section are kept verbatim; a public-kit note is added; the manifest table keeps its header and holds only an HTML comment with one row template per content type; the Clusters table keeps its header and no rows; the two origin Disambiguation sections are replaced by a paragraph on when to add one; the Known keyword overlaps table keeps its header and no rows; the Maintenance section is kept with a sentence saying its examples name unshipped profiles |
| D2 | `skills/scientific-research-guide/references/user-supplied-citations.md` (DERIVED) | the origin's citation sets are dropped: the title, a status block, the "Storage and triage rules" section and the "Maintenance" section are kept, and empty skeletons stand in for the candidates table, the duplicate groups and the inbox |
| D3 | `skills/scientific-research-guide/evals/evals.json` (DERIVED) | keeps the five domain-free cases (ids 1, 2, 3, 5, 11); the `run` block is replaced by a note saying why, keeping date, model and method; case 11 (the negative control) stays because it checks the Step 0.5 hand-off with no profile loaded |
| O1 | `skills/scientific-research-guide/evals/routing-baseline.json` (OVERLAY) | NEW, recomputed by `eval-impact.py --update-baseline` on the built kit (empty manifest, five cases, no row set) and stored by the maintainer; the origin file lists the origin's profiles |

The edits are applied by the maintainer's refresh script, which rebuilds `reference-impl/` into a scratch
folder, compares it byte-for-byte with the repo copy, and screens every shipped text file against a private
names list with planted positives; that script, the original strings and the list are not shipped.
Allowances in the screen: four are synthetic drive-path strings that tests need as input (the guard
test uses a made-up `X:` drive; v1.3.0 adds one holdings test); two synthetic strings in
`connectors/access_policy.py` (a reserved-TLD probe address and the policy schema id `name@1`) and one in the
guard test (a URL with a user name on a reserved `.example` domain) are removed from that file's text before the
address detector runs, so a real address in it would still hit; the last is the generic Chinese field label for "thesis supervisor" as an NDLTD thesis record lists it, which appears
twice in the researcher-genealogy template (`output-templates.md`) and is read by the screen's school heuristic (added
v1.1.0). It is a field label, not a person or an institution, so it stays.
