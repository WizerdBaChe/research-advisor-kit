# Third-party notices

Checked on 2027-01-01 (v1.3.0; v1.2.0 on 2026-12-10; v1.1.0 on 2026-11-18; first written 2026-11-07). Everything else in this repository is the author's own work (see `LICENSE`,
`LICENSE-DOCS`). Facts below were checked against the shipped files of `reference-impl/` and against the
installed package metadata on the machine that produced `verify/controls_run.txt`.

## Vendored code and copied text

None found. A search of `reference-impl/` for licence headers, SPDX identifiers, "vendor", "adapted from"
and "copied from" returned no vendored library and no code copied from another project. The only
imports outside the Python standard library are the optional or test-time packages in the table below,
which you install yourself and which are not included here.

## One short quotation from a publisher's terms of use

`reference-impl/hooks/literature-host-policy.json` (the `ieeexplore.ieee.org` row and the
`agent_banned` class description) quotes one sentence of the IEEE Xplore Terms of Use, Institutional
Subscribers, list of prohibited uses: using robots or intelligent agents to "access, search and/or
systematically download" any portion of IEEE Xplore. It is quoted as the licence basis for denying agent
access to that host; the file records that the terms were read on 2026-09-10. The wording belongs to
IEEE; check the current terms before relying on the quotation (the policy's `review_when` line lists "IEEE
changes its Terms of Use"). `reference-impl/rules/literature-access.md` paraphrases the same term and
quotes only the three verbs.

## One short quotation from a second publisher's terms (added v1.2.0)

The `builder.aws.com` and `aws.amazon.com` rows of the same policy file quote one phrase of the AWS Site
Terms (LICENSE AND SITE ACCESS): the personal-use licence excludes "any use of data mining, robots, or similar
data gathering and extraction tools" (the second row carries the shorter form "data mining, robots, or similar
data gathering and extraction tools"). It is quoted as the licence basis for banning agent access to those hosts;
the file records that the terms were read on 2026-11-30. The wording belongs to Amazon Web Services; check the
current terms before relying on it.

## Licences named as facts about hosts

The same policy file names the content licence of some open hosts (for example CC BY-SA 4.0 for an online
encyclopedia, CC BY-NC-SA 3.0 and CC BY-NC-ND 4.0 for two web-edition handbooks, CC0 for an open scholarly
index) as the `licence_basis` of a row. Rows added in v1.2.0 follow the same pattern: `api.datacite.org` (DataCite
states its public DOI metadata is available under a CC0 waiver; applying that waiver to API responses is the
policy row's own stated judgment), `developers.google.com` (page footer: content CC BY 4.0, code samples
Apache 2.0, "a page that notes otherwise is excerpt only") and `developers.cloudflare.com` (its documentation
source repository is licensed CC-BY-4.0; the served pages carry no licence footer, and the terms-of-use page was
not read, hence excerpt-only). These are facts recorded so the agent knows what it may retain; no
content from those hosts is included in this repository.

## arXiv abstracts in the support-reading calibration set (added v1.3.0)

`reference-impl/skills/literature-search-extract/evals/support-calibration.json` holds 18 abstracts of arXiv
e-prints, each with its arXiv id, title and short citation, as the passages `supportcheck.py` calibrates a
reader on. The arXiv API terms of use (https://info.arxiv.org/help/api/tou.html, read 2027-01-01) let
descriptive metadata, which by their definition includes title, abstract and authors, be used under CC0 1.0.
The claims and labels in the set are the origin author's own; `support-calibration-results.json` holds the
measured scores.

## Test fixtures

- `reference-impl/skills/literature-search-extract/loop/tests/fixtures/good-run/` and `bad-run/`: the
  retrieved text ("Park 2022"), the DOI (`10.0000/fake.2022.234`, a reserved non-existent prefix) and the
  ledger rows are fictional, written for this kit.
- `reference-impl/skills/scientific-research-guide/evals/fixtures/`: the `routing-collision` and
  `frontmatter-drift` domain trees describe fictional apparatus ("the delta rig is a fictional apparatus");
  `research-state.example.md` is an example tracker written by the author.
- Bibliographic strings in the identifier-normalisation tests and selftests (for example real DOI strings,
  a 1997 paper title, a manufacturer datasheet number) are citations used as
  parser inputs. A bibliographic citation is a fact, not the cited work's expression; no licence is claimed
  for them, and none of the cited works is reproduced. The retraction control in `verify/citecheck.py`
  uses the identifier of a well-known retracted article against offline stub data; no network response is
  stored.
- `reference-impl/skills/literature-search-extract/connectors/textbook_ocr.py` (`selftest`, the CJK token-count
  control) holds one Chinese sentence of about 40 characters taken from a published book, used only as a
  tokenisation input (spaced and unspaced forms must count the same). It is one fact-sized line, not a
  reproduction of the work, and no licence is claimed for it; replace it with your own sentence if that matters to you.

## Runtime dependencies (installed by you, not shipped)

| package | used by | licence (from its installed metadata, 2026-11-18; rows added in v1.1.0 follow the table) |
|---|---|---|
| idutils 1.7.0 | `loop/idkey.py` identifier validation (required by K1e and K2) | BSD-3-Clause (Invenio project) |
| jsonschema 4.26 | `loop/runs.py` run-record validation (required by K2) | MIT |
| pytest 9.1 | `loop/tests/` (K2) | MIT |
| PyMuPDF 1.26 | PDF text in normal use (`fetchsrc.py`, `pagestore.py`, `citecheck.py` page pointers); no acceptance control needs it | **GNU AGPL-3.0 or Artifex commercial licence** - read it before you distribute anything built on it |
| Pillow 12.3 | `connectors/textbook_ocr.py` page images for OCR (optional tool) | MIT-CMU (HPND) |
| pypdf | `verify/fetchsrc.py` fallback PDF text when PyMuPDF is absent (guarded import, optional) | BSD-3-Clause |
| PyYAML | `loop/tests/test_runs.py` one test (guarded import, skipped without it) | MIT |
| numpy 2.2.6 | `connectors/textbook_index.py` figure extraction (imports inside functions; optional) | BSD (the package's licence classifier; its licence file also carries notices of bundled parts) |
| opencv-python-headless 4.12.0.88 (`import cv2`) | `connectors/textbook_index.py` figure extraction (optional) | Apache-2.0 (its metadata); the wheel bundles other libraries under their own licences, not checked here |
| rapidocr 3.10.0 | `connectors/textbook_ocr.py` `--engine rapidocr` (optional; its selftest skips when absent) | Apache-2.0 (its metadata); the OCR model files it downloads or bundles carry their own licences, **not checked here** |
| onnxruntime 1.24.4 | runs the rapidocr models (optional, installed with rapidocr) | MIT |
| Node.js (runtime, not a package; tested with 24) | `docs/assets/flow.build.mjs` only (the README flow diagram; standard library only, no npm install) | MIT (Node.js) |
| Playwright + Chromium | `docs/assets/build_assets.py` only (regenerating the README images; not needed to use the kit) | Apache-2.0 (Playwright); Chromium BSD-3-Clause and others |

Most call sites import PyMuPDF lazily inside functions (as `fitz`); the two textbook tools
(`connectors/textbook_index.py`, `connectors/textbook_ocr.py`) import it at module level and require it. The
repository does not include or modify PyMuPDF. `connectors/textbook_ocr.py` also calls the Windows
`Windows.Media.Ocr` system API (Windows only). The README images are rendered with system fonts by family
name (Noto Serif TC, Cascadia Mono, Consolas); no font file is shipped. The kit also calls public metadata APIs (Crossref, Semantic Scholar, arXiv, NCBI, and since v1.1.0
DataCite at `api.datacite.org` and the DOI registration-agency lookup at `doi.org/ra`, both from `verify/apabib.py`) at
run time under their own terms; `reference-impl/hooks/literature-host-policy.json` records the basis and
the per-host caps for each.

## Not shipped, installed by the user (optional)

`connectors/textbook_ocr.py --engine vlm` talks to a local llama.cpp `llama-server` that serves a
PaddleOCR-VL GGUF model file (the licences of both are not checked here). Neither is included in this
repository, nothing here downloads them, and no control uses them.
