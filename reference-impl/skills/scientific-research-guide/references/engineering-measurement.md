# Engineering measurement rounds: benchmark, tuning, configuration comparison

Load when the round's deliverable is NUMBERS OBTAINED BY RUNNING A SYSTEM: a speed or
quality benchmark, parameter tuning, comparing configurations, a capacity estimate, a
hands-on model or engine selection. The user calls this 「科研模式」. It is the same
research loop as Tier 2 (design) to Tier 5 (analysis) of `tier-framework.md`, run on an
engineering system instead of a sample.

Not covered: a smoke test that only asks whether the service came up (no number is
compared, so nothing is predicted).

Role split (Gate C): running a measurement round the user asked for is green. This file
supplies the method; the project's own measurement tools do the running. Writing or
changing those tools is green only when the user asks for that change; otherwise offer it.

## 1. Before the first counted run: the preregistration page

One page, committed before any counted data exists. A run made before that commit is a
smoke run and its numbers are not reported as results.

| Part | What it holds | The failure it answers |
|---|---|---|
| Prior records | The project's own experiment plans and reviews, named by path, or the word "none". A registry hit on the project is not this read | The method already existed in the project and was not read |
| Arms and their sources | Each arm names where its setting comes from (model card, engine README, a PR, an earlier measured run). A value carried over states the task and conditions it was measured under | Guessed parameter combinations; an optimum moved from another task |
| Theory and official values | Computed before measuring: resource budget from the artifact itself (file headers, sizes), upper bounds (bandwidth, capacity), a per-unit time budget split into its stages, the official recommended values | No way to tell which stage limits the result |
| Predictions | A numeric range per arm or per comparison, written before the run | Any result reads as a success afterwards |
| Overturn conditions | The result that would refute each prediction, and the conditions the conclusion holds under | A conclusion nobody could have contradicted |
| Detectable difference | Run-to-run spread from a previous round or a pilot, and the smallest difference this many runs can show | An effect smaller than the noise reported as a finding |
| Instrument checks | Each metric proven to measure something: a positive control taken from THIS build's real output, and a mutation control showing the checked VALUE changes, not only pass or fail. When and how each statistic is emitted | A counter that always reads 0; a parser tested on a documentation example |
| A person's eye or taste as the measure | The question is that person's own complaint or goal, in their words, one per question; a goal the session supplies is put to them first. What they have said they do not notice (keep a note of it per person) is not an arm. Before pages are made in bulk they answer about five pairs, the smallest planned difference and one repeated pair among them; a model judge, where one is planned, answers the same pairs first. A size they call meaningless, answer differently on the repeat, or answer against that judge is not handed to a model judge | 176 pages for four model judges on a goal the session had set and differences the user called meaningless (the origin's record, not shipped); the second case after L-385, where the judge also picked against the user |
| Time budget and drop order | Estimated duration, and what is dropped first when time runs out | Every arm run at reduced quality |

## 2. Run discipline

- Discard one warm-up run of the same length as a counted run; keep the arm order fixed.
- Change one variable per step. A change that must ship as a package records each
  part's intermediate result so it can be separated offline.
- Screen with one run per arm; confirm the best candidates with three runs and report
  the median.
- The harness starts and stops the system under test, and only the process it started.
  A statistic that prints at shutdown needs a clean shutdown.
- Keep the full log of every run and parse the numbers from that log.
- Record the variables that are not controlled, per run (link speed, available memory,
  temperature). Compare only runs of one round in one such state.
- One job on a shared resource at a time.
- Read 5 to 10 raw outputs of each failure class before naming its cause.

## 3. After the runs: the review against predictions

- One table: prediction, measured value, verdict. Ranges are not adjusted afterwards.
- Each surprise is explained with evidence or listed as open.
- Every reported number carries its provenance tag (`measured-here`, `estimated`, …:
  `ops/30-judgment.md` R2, numbers) and how it was obtained: runs, median or single,
  warm-up discarded, the state it was measured in.
- State what was not measured and which instrument is still unproven.
- A default that ships is the control arm until a new arm is confirmed.

## 4. Deliverable shape

preregistration page → run records → review against predictions. The review, and any
record that reports the numbers, carries one line naming its preregistration:

    prereg: <path>@<commit>
    prereg: none (<why: smoke test, exploratory pilot, inherited data>)

The line makes a preregistration findable when it is written; nothing enforces it yet,
so a record with no `prereg:` line at all is found only by reading. A number reported under
`prereg: none` is a pilot value: it may choose what to measure next, never rank arms.

Human-read pages are Traditional Chinese; the prediction file and run records are
machine-read (`deliverables.md` T2 study design and SAP gives the section list).

## 5. Worked instances

The origin install keeps five worked instances of this protocol (a preregistration page, a review that names
recurring oversights, a conclusion with its holding conditions, a check that passed while checking the wrong
thing, and a round run without the protocol). They are private working documents and are not shipped; the
tables in §1 and §3 carry the content they taught.
