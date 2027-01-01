# Changelog

All notable changes to this repository. Versions follow semantic versioning: minor = new capability,
patch = fix. Format after Keep a Changelog.

## [1.3.1] - 2027-01-02

One method rule added; every program is that of v1.3.0. New declared edit E34.

### Changed

- `engineering-measurement.md`, the one-page preregistration (§1): a row for measurements whose instrument is a person's eye or taste.
  The question is that person's own complaint, in their words; they answer about five pairs, one of them repeated,
  before pages are made in bulk; a difference they call meaningless, answer differently on the repeat, or answer
  against a model judge is not handed to a model judge. It is a written procedure; no tool enforces it.

## [1.3.0] - 2027-01-01

New capability, refreshed from the origin (commit `1f4715b393`, 2027-01-01): 24 of the 102 files shipped in
v1.2.0 changed and 10 are added, 112 in all. New declared edits E26-E33 and D4, see `docs/BUILD-SPEC.md` §9.

### Added

- Self-consistency read (`references/writing-norms/self-consistency.md`, with `claim-reach.md`): for content
  that carries numbers, figures, a comparison or a citation, before it leaves or before it becomes a baseline,
  a reader who did not write it checks whether the numbers, figures and citations agree with each other and with
  their sources. Seven kinds of question. The advisor's submission checklist, its step for taking over someone
  else's data or number (new trigger phrase 「接手別人的數據當基準」) and the librarian's reports delivered as
  files point to it. It is a written procedure; no tool enforces it.
- Support reading (`verify/supportcheck.py`, with a calibration set of 52 items over 18 arXiv abstracts): a
  reader that wrote none of the claims judges whether each cited passage carries its claim (runs past `quick`,
  and any number somebody will act on). `runs.py check` gains V10, which only warns.
- `loop/holdings.py`: which claims this machine already holds about a paper. `fetchsrc.py` prints
  `ALREADY HELD` before a fetch and fetches anyway. The shipped registry names the evidence runs only.
- `hooks/literature_host_guard.py`: the background browser without a login may open a page that a note of your
  own site cites, on an `open` row whose terms were read (`cited_capture`). The note path ships as a
  placeholder, so nothing is granted until you set it.
- Host policy: 64 -> 70 rows (four university repositories as `open`, two as `agent_banned` after a measured
  challenge).

### Changed

- The advisor's instructions are much shorter. It no longer returns a fixed six-part diagnosis: it answers the
  question asked and adds a skipped prerequisite or a later risk when it matters. Gates C, D and E are three
  short rules; an analysis you asked for runs without a second question. It asks instead of assuming only when
  the answer would change the study and the material does not say. A domain profile may carry a "Local
  material" section that is run before advising.
- The librarian: an inline `quick` answer no longer ends with the gaps/confidence block and loop footer; claims
  already held are looked up before a search; the failure-mode list keeps #1 and #8-#11.
- `verify/citecheck.py`: a number quoted with another unit of the same kind is a FAIL (outside the quoted span, or
  a unit a PDF text layer tends to lose, a WARN); a patent number, a standard or a page address is admitted only
  in a known form with its stored text (WARN); a registry that gives no answer is reported as not confirmed, not
  as nonexistent (still FAIL); an arXiv outage falls back to DataCite; authors match on whole words; a stored
  text that names neither the title nor the identifier is a WARN.
- `verify/fetchsrc.py` takes a bare run id for `--run` and refuses a mistyped run folder (exit 2). `runs.py`
  mentions runs left open for more than 7 days.
- `hooks/literature_host_guard.py`: a browser address is read as a browser reads a backslash; an address that a
  shell command only prints or looks up locally is no longer judged.
- `hooks/secret_file_guard.py`: a few code spellings that are no key file are no longer denied (a key attribute in
  Python fed on stdin, the licence-id filter of a `gh search`, a geometry's bounding-polygon attribute, one
  function call of an origin tool). K4 is now 130 must-deny / 66 must-pass.
- `connectors/textbook_index.py --search` says what it read when nothing matches. Hook messages are shorter.

### Fixed

- `verify/citecheck.py --selftest` fails one case from 2027-01-01 on (a fixed year in the test fixture). v1.2.0
  does too; checked against its tag. Ledger checks were not affected, only the self-test.
- The advisor's evals no longer describe the removed six-part diagnosis (the cases were not re-run), and the
  verification gate states the self-test's current count, 217 cases.

### Measured

- 20 / 20 controls, 2 undetermined (no textbook library); new K1l (`supportcheck.py --selftest`). K1k 217
  cases, 195 without PyMuPDF; K2 132 passed, 3 skipped. Fresh clone under an empty home, plus runs with
  PyMuPDF, PyYAML and the OCR packages blocked (`verify/fresh_clone_run.txt`). The support reading's accuracy
  figures are the origin's (2026-12-22) and were not re-measured here.

## [1.2.0] - 2026-12-10

New capability in the hooks and the librarian, refreshed from the origin (commit `cfaf0a2ec9`, 2026-12-10):
27 of the 101 files shipped in v1.1.0 changed and 1 file is added (`references/engineering-measurement.md`), 102 in
all. Declared edits E1a/E1b are retired (the origin no longer holds an address in those files) and E17-E21 are
new, see `docs/BUILD-SPEC.md` §9. The origin's own working-document paths and session ids stay out of the kit.

### Added

- `scientific-research-guide`: engineering measurement rounds (a benchmark, tuning, a configuration comparison, a
  hands-on model or engine choice) now route to `references/engineering-measurement.md`: a one-page
  preregistration before the first counted run, run discipline, a review against predictions, and the `prereg:`
  line. The description also tells a model to read the advisor BEFORE the first run of such a round. Tier 4-5
  routing gains a row for few-data model choice. The "local stats hub" it points at is the owner's own vault note
  and is not shipped (E17): without one, skip that step.
- `hooks/literature_host_guard.py`: a listed policy row may carry `owner_tool`, the local tool that owns retrieval
  from that host. A deny on such a row names it first; an allowed WebFetch or shell retrieval to it gets one notice
  per session and row. The shipped patents.google.com row names an origin tool that is not in the kit, so its
  `owner_tool` is a placeholder (`<PATENTS_GRABBER>/pgb.py`, E19): point it at your own tool or delete the field.
  New tests O-1 to O-10, O-L and O-M (K3).
- `hooks/literature-host-policy.json`: 59 -> 64 host rows: `api.datacite.org` (metadata API); the official Google and
  Cloudflare developer-documentation hosts (class `open`) admitted under the new `row_admission` block, which lets
  the main loop add a vendor-documentation host with an open licence without asking; `builder.aws.com` and
  `aws.amazon.com` as `agent_banned` after their site terms were read. `row_admission` records the ORIGIN owner's
  standing ruling (2026-11-29): a reader's agent needs the reader's own ruling before using it.
- `verify/fetchsrc.py` writes `待你開啟清單.md` (a Traditional Chinese list for the user) into each run: every source
  the program was refused (policy, challenge, host banned after the fetch) with why and how to hand it back; a
  banned fetch is never marked handed back.
- `verify/citecheck.py` falls back to DataCite after a clean Crossref 404 (Zenodo and other DataCite-registered DOIs),
  keeps arXiv DOIs on the arXiv branch, and its identifier messages list the registries it actually asked.
- `connectors/access_policy.py` is the one place that decides a contact address: `contact_for(host)` returns the
  value of `LSE_CONTACT_EMAIL` for `arxiv.org` and `export.arxiv.org` only, and nothing for any other host.

### Changed

- The contact variable is now `LSE_CONTACT_EMAIL` (v1.1.0 and earlier: `LSE_ARXIV_CONTACT`, set by a declared edit).
  Still opt-in, still arXiv only, still empty by default. The controls clear both names.
- `hooks/secret_file_guard.py`: matching is anchored on the credential name; Google OAuth client files and a project
  `secrets` folder are gated, a Grep glob is judged by what it selects, a metadata-only `git` statement no longer
  switches off the check for the whole command. K4 is unchanged at 57 / 57.
- `hooks/notice_budget.py`: the budget table names more origin hooks and their keys (per rule, per routed project, per
  warning set), and two origin reminders are declared telemetry-only. Those hooks are not shipped; the table is the
  one place a hook's notice count is set. `hooks/_lib/roots.py`: a host file that lists its own roles no longer falls
  back to a data-root folder per role.
- `verify/fetchsrc.py`: the excerpt scratch folder is keyed by the run's full path, and a scratch copy changed since
  the fetch is refused. The `loop/` modules reconfigure stdout only when the stream supports it.

### Verification

- `verify/run_controls.py`: 19 / 19 (K1k 112 cases, 92 without PyMuPDF; K2 78 passed, 3 skipped, 77 / 4 without
  PyYAML: the third skip is a test that needs the origin's unshipped `tools/copy-census`). K2 now expects those counts.
- Fresh clone under an empty home and with each optional dependency blocked: `verify/fresh_clone_run.txt`
  (with the build machine's packages; no minimal-venv run at v1.2.0).
- K3 run two ways for the `owner_tool` placeholder (O-L runs while it is present, skips after it is adapted or the
  field is deleted): `verify/k3_owner_tool_run.txt`.
- `verify/unshipped_paths.txt`: 29 paths added (origin files and runtime logs the shipped text cites and the
  kit does not ship); the path census reports 0 unlisted.
- The routing baseline (`evals/routing-baseline.json`) was recomputed on the built kit: byte-identical apart from the date,
  so the overlay file is unchanged.

## [1.1.0] - 2026-11-18

New capability in the librarian and two hook changes, refreshed from the origin: 19 of the 96 files shipped in
v1.0.2 changed (77 are byte-identical) and 5 files are added (`apabib.py`, `notice_budget.py`, three test files),
101 in all. Declared edits E7-E16 and one screen allowance are new, see `docs/BUILD-SPEC.md` §9. A third party's
social handle or post id is not shipped (E11, E12); the origin's own guard of the ingest notice (below) is in the refresh.

### Added

- Four whole-corpus output formats in `output-format-catalog.md` / `output-templates.md` (twelve in all):
  assumption census, method census, concept lineage, researcher genealogy. They need a gathered corpus of at
  least 5 sources and describe that corpus, never the field. `tier-framework.md` §5 points at them.
- `verify/apabib.py` (+ `loop/tests/test_apabib.py`): APA 7 reference entries generated from DOIs / arXiv ids
  from registry records (Crossref, DataCite, arXiv API) through the shipped host policy; an id whose record
  cannot be fetched is printed as needs-manual-check with no entry body (exit 3); `--run` diffs the records
  against a run's ledger (author order, year, title).
- `loop/runs.py register` / `inbox.py ingest --apply`: a measured stderr notice when the central bibliography lacks
  the run's sources, with the refresh command; `register --export-bib` runs it at once (networked, slow).
  `scripts/zotero_ris_export.py` fills a missing RIS author or year from the registries and keeps both papers
  when two sources share a cite id (`loop/tests/test_bib_stale.py`, `test_ris_fill.py`).
- `connectors/textbook_index.py`: cleaner exports, a table-of-contents page check, a typed `toc.json` sidecar,
  figure extraction with captions read from the figure's bottom edge. `connectors/textbook_ocr.py`: rapidocr and
  VLM engines next to the Windows engine, chosen per page class, and a per-page text-layer decision. Not
  exercised here (they need a textbook library); `ocr_bench.py` and its answer file are not shipped.
- `hooks/notice_budget.py`: once-per-session budget for `literature_host_guard.py` notices; fail-open (a missing
  or broken budget prints every notice, as before).
- `verification-gate.md`: set-level check "unknown proper nouns queried, not forwarded" (names the origin's term-log
  tool, not shipped), and the reference-list tool section.

### Changed

- `secret_file_guard.py` no longer gates a remote URL path (`curl https://host/.env`; `file://` and `C://x/.env` still
  deny) nor the JS property access `el.dataset.key` (a bare `dataset.key` still denies). Two-sided cases:
  must-deny 50 -> 57, must-pass 53 -> 57.
- `literature_host_guard.py`: its notices pass the notice budget (one per host per session); an unlisted-script row is
  written only when the call runs (a later deny in the same call leaves no row and no count), and `noticed` is set
  only for a notice that printed. Tests N-13 to N-15.
- `literature-search-extract` SKILL.md: four detail blocks moved to `references/` (host access policy, central
  bibliography freshness, reference-list tool, recall-check rationale); line references in `docs/DEVELOPER.md` and the
  flow diagram's source map re-pointed (several were already two lines off in v1.0.2).
- `loop/tests`: 54 -> 77 passing, 2 skipped (76 passing, 3 skipped without PyYAML; K2 now asserts exactly the expected
  skip count and no failure). `docs/EVIDENCE.md` gains four enforcement-map rows; its line numbers are
  refreshed (14 moved, 0 lost).

### Fixed

- `test_bib_stale.py` removed `LSE_RUN_HOME` / `LSE_BIB_HOME` after each case even when the caller had set them, and
  `test_ris_fill.py` needed a run home it did not set: with the variables preset (as `verify/run_controls.py` sets
  them) 3 cases failed. Declared edits E8, E9 (the origin keeps the defect until its own fix lands).
- `test_apabib.py`'s two live-registry cases ran whenever the machine was online, so K2's count depended on
  connectivity and a control touched the network; they now need `LSE_LIVE_TESTS=1` (E10).

- `loop/inbox.py ingest --apply` called the stale-bibliography notice unguarded, so a host with neither `LSE_BIB_HOME`
  nor `NOTES_VAULT` ended in SystemExit after the files had moved; it now prints one "not checked" line, as `register`
  does (`runs.py` also catches any exception there). Fixed at the origin with a new test (K2 +1).
- `verify/run_controls.py` K2 now asserts the exact skip count (2, or 3 without PyYAML) and no failure.

### Limits (new)

- `runs.py register` calls the origin's research-graph tool (`tools/research-graph/rg.py`) after a register when it is
  present; it is not shipped, so here the call returns at once and the genealogy table is built by hand. E7 says so in
  `tier-framework.md`; E15 does the same in `output-templates.md` §12. The origin's term-log tool
  (`tools/term-log/termlog.py`, the P4 "query each undefined name" step) is not shipped either: the step is done by hand
  and reported as checked or "not queried" (E16). The unshipped paths the text cites are listed in `verify/unshipped_paths.txt` (class `origin-tool`).

## [1.0.2] - 2026-11-07

Fixes found by four outside agents' reviews of v1.0.1 (one ran the controls on macOS).

### Fixed

- `verify/citecheck.py`: a whitespace-only `support_span` was "found" in every text; unreadable ledger
  lines and an empty ledger exited 0; a run folder without `run.json` was judged as a legacy run (WARN
  instead of FAIL on provenance). Each now fails; four selftest cases cover them.
- `verify/citecheck.py --selftest` no longer needs PyMuPDF: without it the 20 page-pointer cases are
  skipped and the tally line says so (before, K1k crashed on `import fitz`).
- `verify/citecheck.py --json` keeps stdout pure JSON (diagnostics go to stderr), so `--json > citecheck.json`
  parses; a ledger with a UTF-8 BOM (PowerShell) no longer makes row 1 unreadable. Selftest: 107 cases, 53/54.
- `verify/fetchsrc.py` never opens a url whose scheme is not http or https (`file:`, `data:`), neither the
  first one nor a redirect hop; `loop/runs.py check` reads a BOM ledger like citecheck does.
- Python 3.12 or newer is stated (only 3.12.7 was run); three f-strings that 3.11 cannot parse are rewritten.
- `loop/runs.py register` refuses a run whose `citecheck.json` carries a FAIL (before, only the later
  `check` V8 reported it, after the run was already marked delivered).
- `verify/fetchsrc.py` follows redirects itself and checks every hop's scheme and banned hosts before sending it (per-run caps still
  count only the final host): a DOI
  resolver that redirects to a banned publisher no longer gets that request sent.
- `connectors/access_policy.py --selftest` restores `LSE_HOST_POLICY` instead of dropping it.
- `verify/run_controls.py` points `CLAUDE_CONFIG_DIR` at an empty scratch folder and `LSE_HOST_POLICY` at
  the shipped policy: K1a and K6 had read an installed `~/.claude`, so a fresh machine got 17/19 (16/19
  without PyMuPDF). The `good-run` fixture claim no longer carries a "± 3" its source does not have.
- Advisor statistics (`method-selection.md`, `tier-framework.md` §5.6): bootstrap is no longer the
  small-sample default (Hesterberg 2015); Welch by default, post-hoc tests (Tukey, Dunnett, Dunn + Holm),
  trend tests and mixed models added; AUC-PR no longer called better than AUC-ROC under imbalance
  (McDermott et al. 2024); Games-Howell after a Welch ANOVA; sources listed in the file. Eval case 2's third assertion now requires a
  design-fitted follow-up test.
- `literature-search-extract` SKILL.md: P4.5 "narrows" failure mode #8 (it was "catches"); its
  description no longer routes to an unshipped dispatch file (declared edit E6). `verification-gate.md`
  case count updated.
- `docs/EVIDENCE.md`: the ALCE figure carries its ELI5 condition; PyMuPDF and isolation facts corrected;
  the threat model (careless agent, not an evasive one) stated; new enforcement rows; line refs remapped.
- `verify/unshipped_paths.txt`: five cited origin paths that were missing (`report_fp.py`,
  `exit_route.py`, `ops_health_nudge.py`, two paper-story files).

### Added

- `docs/DESIGN-IDS.md`: the INV-n and D-Ln ids the run-store code cites, defined in place (their design
  file is not shipped). Eval case 2 also fails an answer that offers a bootstrap as the small-n first choice.
- `verify/requirements.txt`; README "try the citation check in 30 seconds" with no agent, no key, no
  network; the agent install prompt pins the release tag.

## [1.0.1] - 2026-11-07

### Added

- `docs/assets/flow.build.mjs`: the README flow diagram as a rendered reader figure (`flow.zh-TW.png`,
  `flow.en.png` and their SVGs). Every node and line maps to a SKILL.md passage (`--mapping`, copied into
  `docs/DEVELOPER.md`); model asserts for endpoints, diagonals, arrowhead run, edges through nodes or group
  labels, crossings, parallel or overlapping runs and chip placement, with seven deliberately broken controls
  per language (`--selftest`, each control matched only by its own failure message). A papers-only request is
  drawn with its own exit (the booklist goes to you without a stage diagnosis).
- `docs/assets/build_assets.py --only flow`: renders the two SVGs to PNG and checks in the browser that
  every text sits inside its node, with a known-bad control.

### Changed

- README.md and README.en.md show the rendered flow; the mermaid flow moves into a collapsed text version.

## [1.0.0] - 2026-11-07

First public release.

### Added

- `reference-impl/skills/scientific-research-guide/`: the research advisor (7-tier framework, gates A-E,
  six-part diagnosis, method-selection aids, deliverable templates, `research-state.md` continuity) with
  its domain-maintenance tools (`profile-lint.py`, `routing_sim.py`, `eval-impact.py`,
  `profile_frontmatter.py`), `domains/_template.md`, `domains/domain-expansion-guide.md` and an empty
  `domains/_routing.md`.
- `reference-impl/skills/literature-search-extract/`: the literature service (P1-P5 pipeline, request and
  result contract, evidence ledger, `verify/citecheck.py`, `verify/fetchsrc.py`, run store under `loop/`,
  connectors, references).
- `reference-impl/hooks/`: `literature_host_guard.py` with `literature-host-policy.json`,
  `secret_file_guard.py`, `deny_receipt.py`, `_lib/roots.py`, `_lib/telemetry.py` and their tests;
  `reference-impl/rules/literature-access.md`.
- `verify/run_controls.py`: acceptance controls K1-K9 (19 checks), each two-sided with both asserted
  values printed; `verify/controls_run.txt` is the transcript of the release run.
- `docs/BUILD-SPEC.md`, `docs/EVIDENCE.md` (measured results, origin records, enforcement map),
  `THIRD_PARTY_NOTICES.md`, `verify/unshipped_paths.txt`.

### Changed relative to the origin (declared edits, see `docs/BUILD-SPEC.md` section 9)

- The arXiv polite User-Agent contact address is read from `LSE_ARXIV_CONTACT` (opt-in, empty means no
  contact string is sent at all).
- Lab, institution and library names in provenance lines and in the host policy are generalised; private
  folders become `<NOTES_VAULT>`, `<TEXTBOOKS>` and `~/Zotero/storage`; dates and lesson ids are kept.
- Not shipped: every domain profile, the citation inbox data, the domain evaluation cases (the five
  domain-free cases 1, 2, 3, 5, 11 stay), `STATUS.md`, the personal PDF index and caches.
