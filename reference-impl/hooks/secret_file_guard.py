r"""PreToolUse guard: a live credential file may never enter the agent's context,
and a credential value may never be printed into the transcript.

STATUS: LIVE since 2026-08-27 (backfilled 2026-09-08 from the first commit; entry-schema ES-1).
Property 2 (whole-environment dumps, credential-key greps over config-shaped
files) LIVE since 2026-10-03 — see the PROPERTY 2 block below; registry key
`SECRET_PRINT_GUARD`.

WHY A HOOK AND NOT A POLICY LINE. The connector layer's whole premise is a
one-way boundary: the agent may RUN a program that holds a key, and may never
READ the key. A prose rule fails at the exact moment it matters — a connector
returns 401 and the single most tempting next move is `cat .env` to "check the
key is there". Same argument as ui_verify_guard (L-011) and
transcript_read_guard: enforce, don't recall.

RULE (asset property, not a path instruction): a file whose name marks it as a
credential store may not be read by any tool, anywhere on this machine, at any
time. Not "in connector directories" — the property belongs to the file.

Covered tools: Read, Grep (content search would print the value), Bash and
PowerShell (cat / Get-Content / sed / findstr / strings / python open()).
Write is deliberately NOT covered: writing a .gitignore line or scaffolding a
.env.example is legitimate and reveals nothing.

TEMPLATES ARE NOT SECRETS: `.env.example` / `.env.sample` / `.env.template`
pass — they are the documented way to learn WHICH variables a connector needs
without learning their values.

CREDENTIAL DROP POINT (design concept, 2026-11-20, member-platform O-1). Every
project on this machine follows one convention for credentials:
- A credential VALUE that a program reads goes into `.env`. A `.env.example` template documents which names are needed.
- A whole credential FILE goes into the project's `.secrets/` folder, as downloaded. Examples: a Google OAuth client download (`client_secret_<id>...json`), a service-account key.
- Both are gitignored. The new-repo template `tools/asset-protection/gitignore.template` carries the `.secrets/` block.
- This guard denies any read of both, and any command that names them.
- The owner places the file. A program that needs it finds the file itself (glob inside the folder) and reports only presence, length or an identity check. The agent never puts the path on a command line.
- Glob stays allowed, so the agent can confirm the file exists by its name.

Why one folder and not more names: each new name shape this guard must
recognise is a new regex edge (four review rounds on 2026-11-20), while a
folder name is one token.

THE COMPLIANT PATH the deny message must always name: run the connector's own
probe (`skills/literature-search-extract/connectors/probe.py`), which loads the
credential itself and reports presence/length/liveness without ever printing a
value. If a key is wrong or missing, the USER edits the .env; the agent never
does.

KNOWN BOUNDARY, accepted deliberately: this matches the TOKEN, not the
OPERATION. A shell command that merely *mentions* a credential filename is
denied even when it reads nothing — writing a commit message about the boundary
is the case that found it (2026-08-26, on this file's own first commit). The
blunt direction is the safe one: narrowing to "a read verb near the token"
means enumerating cat/type/head/sed/strings/Get-Content/open()/curl -T/scp and
losing to the first verb nobody listed. Say "credential file" in prose instead;
that costs a word. PROMOTION TRIGGER, named: if this blocks legitimate work
more than ~3 times, narrow it to read-verb proximity and add each observed false
positive to the must-pass suite first, so the narrowing is measured rather than
guessed.

OBSERVED FALSE POSITIVES (running count — this IS the trigger's evidence; add
to it, do not reset it):
  1. 2026-08-26  a git commit message describing this boundary
  2. 2026-08-26  `git check-ignore -v <path>` — a pure metadata query that
                 reads no content, run to confirm a future key would be ignored
  3. 2026-08-27  the SQL alias `i.key` in a `python -c` query against a Zotero
                 database — not a path at all, and it blocked real work
  4. 2026-10-04  PowerShell, read-only inventory card WC-P1-08 (sonnet
                 work-card executor, row 7f7497): a `-notmatch 'token|secret|
                 \.pem$|…'` EXCLUSION over Get-ChildItem names, plus a never-used
                 `$cred='…'` variable holding the same regex; timestamps only
  5. 2026-10-04  Bash, card WC-P1-09 (row 396444): `find . -type f | grep -i -E
                 '\.env|token|…'` — a names-only listing of which credential-
                 looking files EXIST (the shell twin of Glob, exempt above),
                 printed to the terminal; an inclusion, not an exclusion
                 Both cards said "never open credential-like files (<the name
                 patterns>)" and both executors copied that list into a filter:
                 the card text manufactured the misfire. Card authors say
                 "credential file" in prose instead (work-card template note).
  6. 2026-09-26  a signing tool handed a keystore path it reads itself
                 (reported via report_fp that day; folded here 2026-10-04).
                 NOT CLEARED: by token alone a tool that consumes a key cannot
                 be told from one that prints it — the override marker is the route
  7. 2026-09-27  a TypeScript property access on a `dataset` object inside a
                 python heredoc that wrote a .ts file (reported; folded
                 2026-10-04). NOT CLEARED: a property access and a key file are
                 the same token; the cost is writing the file with Write instead
  8. 2026-10-03  `grep -rln -i "secret\|api.key\|token" <dir>/*.py` — a
                 credential word as a names-only grep PATTERN (reported; folded
                 2026-10-04). CLEARED by narrowing pass 2
  9. 2026-10-04  prose naming FP-7's token inside a `ledger.py add --choice`
                 argument while this entry was being written (row 49c5ea) — the
                 FP-1 class outside `-m`. NOT CLEARED: prose arguments of
                 arbitrary tools are not determinable; say "credential file"
 10. 2026-10-05  FP-7 again: a JS `dataset` property name inside a python
                 heredoc that patched an HTML page (folded 2026-10-06). NOT
                 CLEARED, same reason as FP-7; the route is Write/Edit on the
                 file, never a heredoc carrying JS. Second instance of the
                 class -> a THIRD makes it the next narrowing candidate
                 (property-access form `\.dataset\.key\b` is determinable).
 11. 2026-11-09  a remote URL ending `/.env` in a read-only HTTP probe of the
                 user's own site (report_fp row 7dc612). CLEARED by pass 3: a
                 `<scheme>://` URL other than `file://` is not gated.
 12. 2026-11-09  the third `dataset` property-access instance (feedback pool,
                 trigger of FP-10 met). CLEARED by pass 3: `\.dataset\.key` is
                 excluded; a bare `dataset.key` file name still denies.
                 Pass 3 by user ruling 2026-11-09 (decision sheet B1).
 13. 2026-12-20..23  two names in Python code that are no file (ts 1796494368,
                 1797150768, 1798039309: the path function of pending.py;
                 ts 1798037890: shapely's bounding-polygon attribute). CLEARED
                 2026-12-24 by user ruling (sheet item N4), those two spellings
                 only: `pending.key(` as a call on a name or a string, `.envelope`
                 behind `)` or `]` and alone. The bare `pending.key`, `.envelope`
                 as a file name and every longer name around it still deny.
 14. 2026-12-23  the public licence-id field of a repository search, named in a
                 `gh search ... --jq '...'` filter (row 8ecac5). CLEARED
                 2026-12-25 by user ruling, that spelling only: the field alone,
                 inside the single-quoted filter of a `gh search` statement,
                 where it is a property access. Anywhere else, with a double
                 quote directly beside it, and for every other name inside such
                 a filter it still denies. A search inside `"$(...)"` denies too.
 15. 2026-12-25..29  four `.key` members of program text: the calls
                 `suite_results.key(`, `this.key()`, `top.key(k)` and the field
                 `item.key` in a heredoc (ts 1798180136, 1798384887, 1798523759,
                 1798552597). CLEARED 2026-12-30 by user ruling (weekly sheet
                 20261229 N1) for Python on stdin only (strip_code_fields): the
                 language's own parser separates an attribute from a string. Two
                 drafts that judged by the characters around the name were
                 dropped the same day: their reviews got real reads through
                 (`curl -K -`, a .ps1 file, a one-line triple-quoted string).
                 STILL DENIED on purpose: JavaScript, and program text written
                 to a file by `cat >`, since no parser here reads them; the Write
                 tool is the way for those.
  Numbering is the order of logging: FP-6..8 happened before FP-4/5 but sat
  only in telemetry/hook-false-positives.jsonl until 2026-10-04.

NARROWING PASS DONE 2026-08-27 at FP-3, as promised. Not the read-verb
proximity originally sketched: FP-1's own text contained "cat", so a verb rule
would not have cleared it. What the three FPs actually had in common is that
the credential name was being TALKED ABOUT or RESOLVED, never read — so the
fix strips message bodies and metadata-only git subcommands before scanning,
and requires a 3+ character stem before `.key`. All 12 must-deny cases still
deny; the three FPs are now the must-pass FLOOR in tools/secret-guard-test/
(18 must-pass total), so a later re-tightening cannot silently undo this.

NARROWING PASS 2 DONE 2026-10-04 at FP-5. FP-4, FP-5 and FP-8 share one
shape: the credential name was a PATTERN over names or lines, never a path.
`strip_name_patterns()` (branch list above it) blanks a pattern operand before
scanning ONLY where it cannot name the file the same statement reads: negated
filters (`-notmatch`/`-notlike`, `-Exclude`, find `-not|! -name`, `-name …
-prune -o`, grep `--exclude`), grep patterns in names/count mode, inverted
non-recursive greps, positive greps whose remaining pipeline is stream filters
only, and literal variables nothing else references. Positive selection
feeding a reader (`| xargs cat`, `$( )`, `while read`, `-exec`, `-match … |
Get-Content`, `-Include`, `--include`, `grep -f`, `-prune` without `-o`, a
referenced or `$env:` variable) still denies, each as a must-deny twin.
Evidence 2026-10-04: suite 40 must-deny / 50 must-pass / 0 failures (before
the code change: the 9 new must-pass cases denied, all 14 twins denied);
mutation run — removing any of the 7 restrictions flips its twin (closed tail
14/14 → 11/14 deny), removing any branch re-denies the cases it clears;
backtest over 73,318 unique recorded shell commands: property-1 denies
84 → 75, 0 newly denied, the 9 cleared = FP-4, FP-5, FP-8, two `| grep -v`
stream filters, four code/manifest greps over .js/.toml/.py — every cleared
operand a non-credential file or a stream.
KNOWN BOUNDARY found while writing the twins, PRE-EXISTING and left as is: a
glob such as `*.pem` never matched (`*` is not a boundary char), so a glob of a
credential extension feeding a reader passes; tightening it would also gate
names-only `ls`/`find` listings. User ruling 2026-10-04: left as is until a
glob read of a credential is OBSERVED (review-when below). Not cleared
because not observed: positive `find -name` listings, Select-String patterns.
Next FP: append here, and narrow again only with the whole floor still green.

NAME-ANCHORED MATCH (2026-11-20, after four review rounds in one day on the
path-start boundary set). Before: a match began at a boundary character, ran
through a directory character class and then met the name, so every character
a path can start with or contain (`$ ( ) [ ] @ % { }`, six commits) was one
more edit to the same two sets, and each edit was a deny-direction decision.
Now: a credential name begins where no name character (`[\w.-]`) precedes it,
and that alone denies. Context is read only where something PASSES: the two
exemptions (remote URL fragment, `*` before the name), KEY_BRANCH, and the
strips that run before the scan (message bodies, name patterns) and the closed
whole-command pass for a metadata-only git query (METADATA_ONLY_GIT). A missing fragment-start character over-denies; what a pass
rule can hide is listed as residue below, not claimed to be nothing.
Considered and not used:
splitting the command into shell words with `_lib/shellwords` first — a path
inside a quoted code argument (`python -c "open('…')"`) is not a shell word.
Measured on the build before (0f048c1c): `curl -F f=@<name>`, `Get-Content(<name>)`,
`git show HEAD:<name>`, a folder name holding `#` all passed. Backtest over
223,789 recorded Bash/PowerShell/Read/Grep calls: denied 100 before, 100 after;
4 newly denied (three backticked mentions in heredoc prose, one `dir\\x.key`
path in prose — the blunt mention boundary above), 4 newly passed (grep
patterns holding an escaped `os\.environ`); no recorded read changed verdict.
After the review fixes of the same day (`?` no glob mark, git statement
blanked not skipped, short-stem key after a separator; 223,891 calls): 102
before, 114 after, the same 4 newly passed, 16 newly denied = the 4 above +
11 commands that also ran a metadata-only git statement (one a real read of a
production dotenv file through grep, one a Select-String name pattern over
`git ls-files`, the rest echo labels and prose naming the file) + 1 prose
`F.j4/F.key`. The Grep glob change is not in this figure (the predicate reads
path only).

ACCEPTED RESIDUE (each is decided; a review reports a NEW class, not these):
  R1  a `*` earlier in the same fragment passes the name, even when it feeds
      a reader (user ruling 2026-10-04, review-when below). The mark is the
      character, not a parsed glob, so `${a[*]}/<name>` passes too. `?` is
      NOT a mark since the 2026-11-20 review: `\\?\C:\…` and `${V:?}/…` hold one.
  R2  KEY_BRANCH: a `.key` name led by anything but a fragment start or a path
      separator passes (`@server.key`, `HEAD:server.key`, `$dir.key`): the token is a
      property access far more often than a file. Leak direction, accepted on
      the backtest above; narrow on the first observed read of that shape.
  R3  a `(` straight after punctuation inside a remote URL opens a fragment, so
      `https://h/:(/<name>` denies. Safe direction.
  R4  a credential name mentioned in prose outside `-m` denies (FP-1/FP-9
      class); file content goes through Write.
  R5  obfuscation is outside the model: the guard stops the tempted, direct
      read, not an adversary building the name from pieces.
  R6  a name beginning `.environ` (`.environ`, `.environment`) is not gated:
      it is a code member, and no tool on this machine keeps credentials under
      it. A file so named would pass; add the name when one is observed.
  R7  a Grep content-mode glob broad enough to take ordinary files too
      (`*.json`, `**/*`) is not gated, as a directory `path` is not; only a
      glob aimed at a credential name is (glob_selects_credential).
  R8  a reader inside a double-quoted `-m` body (`$(...)`, backtick) is not
      scanned; never observed as a read (see the note above MESSAGE_BODY).
SEVERITY BY DIRECTION, for a review of this file: a local credential path that
passes and is not R1/R2/R5/R6/R7/R8 is a BLOCKER; a call that reads nothing and is
denied is logged under OBSERVED FALSE POSITIVES and narrowed at its trigger,
never fixed per instance.

Fail-open on malformed input; deny is the only non-silent path.
review-when: a connector is registered whose credential file does not match
these patterns (add it to SECRET_TOKEN below — the single edit point), or
Claude Code adds a file-reading tool not in the matcher list, or a shape that
pass 2 clears is observed feeding a reader (add it to MUST_DENY, then narrow
that branch), or a glob of a credential extension is observed feeding a reader
(the 2026-10-04 ruling's trigger: decide the boundary char then, with the
names-only listings as must-pass cases first).

Proof-of-life: `python tools/secret-guard-test/test_secret_file_guard.py`
(two-sided: 57 must-deny, 57 must-pass — property 2 added 14 and 23, narrowing
pass 2 added 14 and 9, the property-2 masking fix P2-1 added 10 and 3, narrowing
pass 3 added 7 and 4; the main build blocks 3 of pass 3's must-pass cases, and pass 3's
first draft leaked `C://x/.env`, `D://x/.env`, `~/.dataset.key` — review 2026-11-09).
Contract suite: `python hooks/tests/test_secret_file_guard.py` (168 checks; 33
of them fail on 0f048c1c, the scaling check at 14 s against a 5 s limit). Rung 2: `python
hooks/tests/test_secret_file_guard_properties.py` — a local credential path
denies whatever leads it, URL / template / glob pass, and this build denies all
that 0f048c1c denied; its controls run in the same invocation.
"""
import json
import re
import sys
from bisect import bisect_right
from fnmatch import fnmatchcase
from pathlib import Path

try:                       # receipt + misfire exit (rules/hook-deny-message.md)
    from deny_receipt import clause as _receipt, fp_clause as _fp
except Exception:           # a guard must not stop guarding if telemetry breaks
    def _receipt(hook, **fields): return ""
    def _fp(hook): return ""

# --- CONFIG: single edit point ---------------------------------------------
# A filename shape that means "this file holds a live credential".
# Anchored so it only fires on path-like occurrences, never on `$env:TEMP`,
# `conda env`, or `dict.keys()`.
#
# NAME-ANCHORED since 2026-11-20 (see NAME-ANCHORED MATCH in the docstring). The
# deny rests on one fact: a credential name begins where no name character
# (`[\w.-]`) precedes it. Which character that is (`/`, `$`, `(`, `@`, `:`, a
# quote, a space) no longer matters, so there is no directory character class
# to keep complete. The lookahead makes every name start a candidate, even one
# inside a longer match.
SECRET_TOKEN = re.compile(
    r"""(?<![\w.-])(?=(
            # `.environ` / `.environment` are code members (`__import__('os').environ`,
            # a jq `.environment` field), never a credential convention; left out
            # 2026-11-20 at 7 backtest hits once `)` and `+` could precede a name.
            # `.envelope` of a call or an index (`Polygon(p).envelope`, a geometry's bounding
            # polygon) is one too, FP-13, 2026-12-24; a file of that name follows neither bracket.
            \.env(?!iron)(?!(?<=[)\]]\.env)elope(?![\w.-]))(?!\.(?:example|sample|template)\b)[\w.-]*
          | [\w.-]*\.(?:pem|p12|pfx|jks|keystore)
          # `.key` needs a stem of 3+ chars OR a path separator before it.
          # Narrowed 2026-08-27 (FP-3): a bare `[\w.-]*\.key` matched the SQL
          # alias `i.key` and blocked a database query. Real key files are
          # `server.key` / `client.key` / `certs/x.key`, never one letter.
          # Narrowed 2026-11-09 (FP-7/10/12, pass 3): the JS property access
          # `<obj>.dataset.key` is not a file; a bare `dataset.key` still is.
          # KEY_BRANCH: `.key` is also the commonest property name in code, so
          # this one branch keeps a context condition (see credential_name).
          # The "OR a path separator" half was in this comment but not in the
          # pattern until 2026-11-20: `pki/ca.key` passed.
          # Narrowed 2026-12-24 (FP-13): the call `pending.key(<name or string>` is the path
          # function of tools/pending-items; the bare name, one behind a folder, a numbered copy
          # `pending.key(1)`, and any other `<name>.key(` outside strip_code_fields, still denies.
          | (?P<key>(?!(?<![\\/])pending\.key\(['"A-Za-z_])(?:[\w.-]{3,}|(?<=[\\/])[\w.-]{1,2})(?<!\w\.dataset)\.key)
          | credentials?\.json
          | secrets?\.json
          | token\.json
          # Google Cloud's OAuth client download is named
          # client_secret_<id>.apps.googleusercontent.com.json (added 2026-11-20).
          # A stem prefix (`prod-client_secret.json`) and the duplicate suffixes
          # of Chrome (` (1)`) and Explorer (` - Copy`, ` - Copy (2)`) are
          # allowed; the name never crosses other whitespace, so prose naming
          # client_secret and a later x.json passes. macOS's bare ` 2` suffix is
          # left out: it would also catch `grep client_secret 2.json`.
          # The lookahead plus backreference commits to the FIRST `client_secret`
          # in the name (a `.json` after a later one is after the first too), so
          # a long run of the stem is scanned once, not once per repeat.
          | (?=(?P<oauth>[\w.-]*?client_secret))(?P=oauth)
            [\w.-]*(?:[ ]\(\d+\)|[ ]-[ ]Copy(?:[ ]\(\d+\))?)?\.json
          # A project-local `.secrets/` folder holds files the owner drops in
          # for programs to use; the folder name itself is the credential mark.
          # Templates and detect-secrets' `.secrets.baseline` are not secrets.
          | \.secrets(?!\.(?:example|sample|template|baseline)(?![\w.-]))
          | id_rsa[\w.]*
          | id_ed25519[\w.]*
        )\b)""",
    re.VERBOSE | re.IGNORECASE,
)

# Context for the PASS exemptions. A character missing from FRAGMENT_START
# makes a fragment longer, so a scheme or `*` at its head covers more: see R1
# and R5 in the docstring for what that can pass.
# A fragment starts after one of these. `(` counts only when no word char, slash
# or `(` precedes it: the `(` inside `https://h/a(v1)/.env` stays in its URL.
FRAGMENT_START = re.compile(r"""[\s"'=<>|,;&]|(?<![\w/\\(])\(""")
# A remote URL path (`https://host/.env`) names a page, not a local file (FP-11,
# narrowing pass 3, user ruling 2026-11-09). `file://` stays gated: curl reads a
# local file through it. A scheme has 2+ chars: `C://x/.env` is a drive path.
REMOTE_URL = re.compile(r"(?!file:)[A-Za-z][\w+.-]+://", re.IGNORECASE)
# A glob before the name (`*.pem`, `**/.env`) names no one file; left ungated by
# user ruling 2026-10-04 (names-only listings), residue R1. Not `?`: it also
# sits in `\\?\C:\…` and `${V:?}`, neither a glob (review 2026-11-20).
GLOB_CHARS = "*"

# Escape hatch, same contract as dangerous_command_guard / model_cap_guard: the
# orchestrator may add this marker ONLY after the user approved that specific
# read in conversation. Reading a credential is never routine.
OVERRIDE = "[user-approved-secret-read]"
# ---------------------------------------------------------------------------

# Command-text form: absolute, forward slashes, quoted. PowerShell 5.1 passes
# `~` literally to a native exe (measured 2026-10-11).
PROBE_PY = (Path(__file__).resolve().parents[1] / "skills" / "literature-search-extract"
            / "connectors" / "probe.py").as_posix()
COMPLIANT_PATH = (
    "Run the connector's probe instead — it loads the credential itself and "
    "reports presence, length and liveness without printing a value: "
    f"python \"{PROBE_PY}\" "
    "--id <connector>. Variable NAMES are not gated, only values, so a "
    "connector's own .env.example stays available. A wrong or missing key is "
    "fixed by the USER editing the .env, never by the agent."
)


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


# Narrowing pass 2026-08-27, at the third observed false positive exactly as
# the promotion trigger promised. Two shapes are stripped BEFORE scanning,
# because in both the credential name is being TALKED ABOUT, not read:
#   FP-1  a commit/tag message body — prose about the boundary is not a read
#   FP-2  git subcommands that resolve names and cannot print file contents
#         (since 2026-11-20 a closed whole-command pass, nothing stripped)
# ACCEPTED RESIDUE R8 (final review 2026-11-20, older than that round):
# a double-quoted body is blanked even when it holds `$(...)` or a backtick,
# which the shell RUNS, so a reader inside a message body is not scanned. The
# closed git form is tested after this blanking and inherits it. Refusing such
# bodies would also deny the common `-m "$(cat <<'EOF' ... EOF)"` commit form
# whenever its text names a credential file. Accepted 2026-11-20 on the user's
# benefit-against-cost criterion (the owner's own criterion note, not shipped): over
# many thousands of recorded shell calls the shape occurred once, a prose mention, never
# a read. Reopen on the first observed read through a message body.
# Everything else still denies. The three FPs are now the must-pass floor in
# tools/secret-guard-test/, so a future re-tightening cannot silently undo this.
MESSAGE_BODY = re.compile(r"""(-m|--message)\s+("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
# A CLOSED form: the whole command is one such statement and holds no character
# that chains, nests, substitutes or redirects. Nothing is ever blanked. Until
# 2026-11-20 one such subcommand anywhere switched property 1 off for the whole
# command (`git ls-files | head; cat <name>` passed); two attempts that blanked
# only "the statement's span" each left a reader inside the span (`$(cat <name>)`
# as an operand, `< <name>`), because where a statement ends is a parse this
# guard does not have. A query chained to anything else is scanned whole, and
# denies if it names a credential file: run the query as its own call.
METADATA_ONLY_GIT = re.compile(r"\s*git\s+(?:check-ignore|check-attr|ls-files)\b[^|;&\n<>$`(){}]*")

# Narrowing pass 2026-10-04, at FP-5. FP-4, FP-5 and FP-8 shared one shape:
# the credential name was a PATTERN over names or lines (a -notmatch exclusion
# and a dead regex variable; a names-only `find | grep` listing; a `grep -l`),
# never a path. A pattern operand is blanked before scanning ONLY where it
# cannot name the file the same statement reads; every branch has a must-deny
# twin in tools/secret-guard-test/ that turns its shape into a read.
#   negated filters  drop what matches, so a reader downstream reads the rest:
#                    `$x -notmatch 'p'`, `-Exclude a,b`, find `-not|! -name p`,
#                    find `-name p -prune -o`, grep `--exclude[-dir]=p`
#   grep patterns    names/count mode (-l -L -c -q); inverted and not
#                    recursive; positive only when every later stage of the
#                    pipeline is a stream filter that cannot open a name it is
#                    handed (head/sort/wc/...), so `| xargs cat`, `$( )`,
#                    `while read` keep denying. -f (pattern FILE) never strips.
#   dead literals    `$v = 'p'` / `v='p'` whose name appears nowhere else once
#                    the negated operands above are gone; `$env:` and
#                    `V='p' cmd` reach a child process and never strip.
_QUOTED = r"'[^']*'" + "|" + r'"(?:[^"\\]|\\.)*"'
_OPERAND = "(?:" + _QUOTED + r"""|[^\s'"|;&()<>,]+)"""
NEGATED_FILTERS = (
    re.compile(r"(?i)(?:\$[\w:.]+|\))\s+-[ci]?not(?:match|like)\s+(?P<op>" + _QUOTED + r"|\$\{?[\w:]+\}?)"),
    re.compile(r"(?i)(?<![\w-])-Exclude\s+(?P<op>" + _OPERAND + r"(?:\s*,\s*" + _OPERAND + ")*)"),
    re.compile(r"(?:(?<=\s)-not|(?<=\s)\\?!)\s+-i?(?:name|path|wholename|regex)\s+(?P<op>" + _OPERAND + ")"),
    re.compile(r"-i?(?:name|path|wholename)\s+(?P<op>" + _OPERAND + r")\s+-prune\s+-o(?=\s)"),
    re.compile(r"--exclude(?:-dir)?(?:=|\s+)(?P<op>" + _OPERAND + ")"),
)
GREP_STAGE = re.compile(r"(?:^|(?<=[\s|;&(]))[ef]?grep(?P<flags>(?:\s+(?:-[A-Za-z]+|--[\w-]+(?:=\S+)?))*)"
                        r"\s+(?P<op>" + _OPERAND + ")")
_ARGS = r"(?:[^|;&()<>`$\n]|\d?>\s*/dev/null|2>&1)*"
CLOSED_TAIL = re.compile(_ARGS + r"(?:\|\s*(?:head|tail|sort|uniq|wc|cut|tr|nl|[ef]?grep)(?![\w-])"
                         + _ARGS + r")*(?:$|;|&&|\|\||\n)")
DEAD_LITERAL = (
    re.compile(r"\$(?P<name>[A-Za-z_]\w*)(?!:)\s*=\s*(?P<op>" + _QUOTED + ")"),
    re.compile(r"(?:^|(?<=[;&\n]))\s*(?P<name>[A-Za-z_]\w*)=(?P<op>" + _QUOTED + r")(?=\s*(?:;|&&|\n|$))"),
)


def _blank(text: str, spans: list) -> str:
    for s, e in sorted(spans, reverse=True):
        text = text[:s] + " " + text[e:]
    return text


def _grep_pattern_strippable(text: str, m: re.Match) -> bool:
    rest = re.match(r"[^|;&\n)]*", text[m.end():]).group(0)
    words = re.findall(r"(?:^|\s)(--?[\w-]+)", m.group("flags") + " " + rest)
    shorts = "".join(w[1:] for w in words if not w.startswith("--"))
    longs = {w for w in words if w.startswith("--")}
    if "f" in shorts or "--file" in longs:
        return False                       # the operand is a pattern FILE: a read
    if set(shorts) & set("lLcq") or longs & {"--files-with-matches", "--files-without-match",
                                              "--count", "--quiet", "--silent"}:
        return True                        # prints names or a count, never a line
    if set(shorts) & set("rRd") or longs & {"--recursive", "--dereference-recursive", "--directories"}:
        return False                       # recursive content mode reads every file
    if "v" in shorts or "--invert-match" in longs:
        return True
    return CLOSED_TAIL.match(text, m.end()) is not None


def strip_name_patterns(text: str) -> str:
    """Blank the pattern operands that cannot name the file read (see above)."""
    for rx in NEGATED_FILTERS:
        text = _blank(text, [m.span("op") for m in rx.finditer(text)])
    text = _blank(text, [m.span("op") for m in GREP_STAGE.finditer(text)
                         if _grep_pattern_strippable(text, m)])
    for rx in DEAD_LITERAL:
        dead = []
        for m in rx.finditer(text):
            elsewhere = text[:m.start()] + " " + text[m.end():]
            if not re.search(r"(?i)(?<!\w)" + re.escape(m.group("name")) + r"(?!\w)", elsewhere):
                dead.append(m.span("op"))
        text = _blank(text, dead)
    return text

# --- PROPERTY 2 (born 2026-10-03): a credential VALUE may not be PRINTED -----
# Property 1 gates reading a file NAMED as a credential store. The R05 B1 sweep
# of 4,719 transcript files found two live values that got in another way, both
# printed by the agent itself: a whole-process environment dump (psutil
# `Process.environ()` inside a PowerShell python block, 2026-10-02, put the
# Claude Code OAuth token in the transcript) and a content grep for
# `password` over an application preferences file (2026-09-17). Transcripts are
# kept 3650 days and mirrored twice, so a printed value is a leaked value.
# Two determinable FORMS are gated; the undeterminable half (is this particular
# value secret?) is forwarded to the compliant rewrite, which costs nothing:
#   (a) a WHOLE-environment dump. One named variable passes ($env:TEMP,
#       printenv HOME, os.environ["X"]); so does a names-only listing.
#   (b) a content search whose pattern names a credential key and whose target
#       is a config-shaped file, printing matching lines. -l / -c / -q pass.
# KNOWN BOUNDARY: Read of a config-shaped file is NOT gated (it is the normal
# way to inspect configuration); neither is an unlabelled secret.
#
# PROPERTY-2 MISFIRES (running count, separate from property 1's log above;
# the SECRET_PRINT_GUARD review-when narrows at 3 — add, do not reset):
#   P2-1  2026-10-04  a value-MASKING grep, `grep … | sed 's/=.*/=<REDACTED>/'`
#         (a real call in that day's backtest), denied although GREP_PATH
#         names exactly that rewrite. A DEFECT IN THE RETRY TEXT, not a
#         narrowing of the gate's object: the deny message's third route
#         (R2, rules/hook-deny-message.md) led to the same deny, because
#         cred_grep_command honoured COUNT_ONLY only and the masking projection
#         was consulted by env_dump alone. Measured before the fix: the -c form
#         passed, GREP_PATH's own example denied. FIXED: MASK_SED below — a
#         masking sed AFTER the search in the same pipeline clears it, every
#         searching statement must be masked; must-pass 50 → 53, ten must-deny
#         twins (selecting/editing sed, `&`, `-e p`, tee, `>&2`, a second raw
#         search, the mask in another statement, sed reading a file). Mutation
#         run: dropping any one restriction flips at least one twin. The change
#         only adds a pass path, so nothing is newly denied. Counted as 1 of 3
#         toward the review-when, though the trigger condition was NOT loosened
#         beyond what the deny text already promised.
ENV_DUMP = re.compile(r"""
      \.environ\(\)                                        # psutil Process.environ()
    | /proc/[\w$*{}]+/environ
    | \b(?:print|pprint|json\.dumps)\s*\(\s*(?:dict\(\s*)?os\.environ\s*\)
    | console\.log\(\s*process\.env\s*\)
    | \[(?:System\.)?Environment\]::GetEnvironmentVariables\(
    | (?:^|;|&&|\|\|)[ \t]*(?:printenv|env|export\s+-p)[ \t]*(?:$|\|(?!\|)|>|;|&&)
    | \b(?:Get-ChildItem|gci|ls|dir|Get-Item|gi)\s+(?:-Path\s+)?env:[\\/]?\*?[ \t]*(?:$|[|;)])
    """, re.VERBOSE | re.IGNORECASE | re.MULTILINE)
NAMES_ONLY = re.compile(r"""
      cut\s+-d\s*['"]?=['"]?\s+-f\s*1\b
    | awk\s+-F\s*['"]?=['"]?\s+['"]\{\s*print\s+\$1\s*\}
    | \)\.(?:Name|Key)s?\b
    | Select-Object\s+(?:-ExpandProperty\s+)?(?:Name|Key)\b
    | \{\s*\$_\.(?:Name|Key)\s*\}
    | sed\s+(?:-E\s+)?['"]s[/|]=\.\*                       # value masked: s/=.*/=<set>/
    | \b(?:sorted|list)\(\s*os\.environ\s*\)
    | os\.environ\.keys\(\)
    """, re.VERBOSE | re.IGNORECASE)
# Narrowed before birth (backtest 2026-10-03, 78,635 recorded calls): bare
# `secret` / `credential` matched tool and file NAMES (secret_file_guard,
# dpapi-secret-store) in code greps, and bare words like `settings` matched
# prose. A key needs its compound form; a target needs a config extension.
CRED_KEY = re.compile(r"(?i)pass(?:word|wd)|api[_.-]?key|(?:client|secret)[_.-]?(?:secret|key)\b"
                      r"|(?:access|auth|bot|refresh)[_.-]?token")
CONFIG_SHAPED = re.compile(
    r"(?i)[\w*-]\.(?:prefs|ini|conf|cfg|config|properties|ya?ml|toml|json|xml|plist|npmrc|netrc|pgpass)\b")
SEARCH_VERB = re.compile(r"(?i)(?:^|[\s;&|(])(?:grep|egrep|fgrep|rg|ag|findstr|Select-String|sls)\b")
COUNT_ONLY = re.compile(
    r"(?:^|\s)-[a-zA-Z]*[lLcq][a-zA-Z]*(?=\s|$)|--(?:files-with-matches|files-without-match|count|quiet)\b"
    r"|\s-List\b|\.Count\b|Measure-Object")

ENV_PATH = (
    "List variable NAMES instead — PowerShell `(Get-ChildItem env:).Name`, "
    "Bash `env | cut -d= -f1`, Python `sorted(os.environ)` — or read one named "
    "variable that is not a credential. To check that a credential is set, print "
    "its length, never its value."
)
GREP_PATH = (
    "Ask for presence or count instead: add -l (which files match) or -c (how "
    "many lines), or mask the value before it prints, e.g. "
    "`... | sed -E 's/([=:]).*/\\1 <masked>/'`. Reading the value is the "
    "user's step, not the agent's."
)


def env_dump(text: str) -> str | None:
    m = ENV_DUMP.search(text)
    if not m or NAMES_ONLY.search(text):
        return None
    return m.group(0).strip(" ;&|()")


# Masking route (2026-10-04, misfire P2-1): GREP_PATH's third rewrite, a sed
# that masks the value AFTER the search in the same pipeline. Tighter than
# NAMES_ONLY's sed branch, which env_dump still uses unchanged: the stage is
# exactly one substitution whose pattern runs from the `=`/`:` separator to the
# end of the line, whose replacement holds no `&` and no backreference beyond
# \1 (the separator), with no file operand, no -n/-e/p, nothing after it.
MASK_SED = re.compile(r"""sed(?:\s+-[Er])?\s+(?P<q>['"])s(?P<d>[/|#])
    (?:\(\[[=:]{1,2}\]\)|\[[=:]{1,2}\]|=|:)(?:\\s\*|[ ]\*)?\.\*\$?(?P=d)
    (?:(?!(?P=d))[^'"\n&\\]|\\1)*(?P=d)g?(?P=q)\s*$""", re.VERBOSE)
STREAM_STAGE = re.compile(r"(?:head|tail|sort|uniq|wc|cut|tr|nl|[ef]?grep)(?![\w-])"
                          r"(?:[^|;&()<>`$\n]|\d?>\s*/dev/null|2>&1)*$")


def _split_shell(text: str) -> list[list[str]]:
    """Statements (on ; && || newline) of pipeline stages (on |), quote-aware."""
    stmts, stages, cur, q, i = [], [], "", None, 0
    while i < len(text):
        c = text[i]
        if q:
            q = None if c == q else q
        elif c in "'\"":
            q = c
        elif text.startswith(("&&", "||"), i) or c in ";\n":
            stages.append(cur); stmts.append(stages); stages, cur = [], ""
            i += 2 if c in "&|" else 1
            continue
        elif c == "|":
            stages.append(cur); cur = ""
            i += 1
            continue
        cur += c
        i += 1
    stages.append(cur); stmts.append(stages)
    return [[s.strip() for s in st] for st in stmts]


def _masked(stages: list[str]) -> bool:
    """The search stage's output reaches the transcript only through MASK_SED."""
    first = next(i for i, s in enumerate(stages) if SEARCH_VERB.search(" " + s))
    tail = stages[first + 1:]
    if re.search(r"[>`]|\$\(|\btee\b", re.sub(r"\d?>\s*/dev/null|2>&1", "", stages[first])):
        return False
    j = next((k for k, s in enumerate(tail) if MASK_SED.match(s)), None)
    return j is not None and all(STREAM_STAGE.match(s) for k, s in enumerate(tail) if k != j)


def cred_grep_command(text: str) -> str | None:
    if not (SEARCH_VERB.search(text) and CRED_KEY.search(text)):
        return None
    m = CONFIG_SHAPED.search(text)
    if not m or COUNT_ONLY.search(text):
        return None
    searching = [st for st in _split_shell(text) if any(SEARCH_VERB.search(" " + s) for s in st)]
    if searching and all(_masked(st) for st in searching):
        return None
    return m.group(0)


# The filter operand of `gh search` (FP-14). The scan runs left to right and takes every other
# quoted word and escaped character whole (the last three branches), so a `gh search` that is
# itself text inside quotes is not seen as a statement as long as the quotes before it pair up
# (a lone apostrophe in a comment shifts them: residue R5). Inside the statement a backslash ends
# the match: it could shift the quote pairing against the shell's. The filter is single-quoted
# only: a double-quoted word can hold `$(...)`.
GH_SEARCH_FILTER = re.compile(
    r"""(?P<gh>(?:^|[;&|\n(])\s{0,20}gh\ +search\ (?:'[^'\n]*'|"[^"\\\n]*"|[^'"\\|;&<>()`\n]){0,400}?
        (?<=\ )(?:--jq|-q)[ =]'[^'\n]*')
      | '[^']*' | "(?:[^"\\]|\\.)*" | \\.""",
    re.VERBOSE | re.DOTALL,
)
# The field, not a path part, and not with a jq string's quote directly beside it.
LICENCE_FIELD = re.compile(r"""(?<![\w./\\"-])\.license\.key(?![\w./\\"-])""")


def strip_licence_field(command: str) -> str:
    """`command` with the licence-id field blanked inside the jq filter of a `gh search`."""
    def blank(m):
        if m.group("gh") is None:
            return m.group(0)
        cut = m.group(0).rindex("'", 0, -1)            # the filter is the last quoted word
        return m.group(0)[:cut] + LICENCE_FIELD.sub(" ", m.group(0)[cut:])
    return GH_SEARCH_FILTER.sub(blank, command)


# A `.key` attribute in a Python program (FP-15, user ruling 2026-12-30, sheet item N1). Python's own parser
# says what is code and what is a string, so nothing here guesses from the characters around a name. It is an
# allowlist: the command's FIRST heredoc, quoted, fed to a `python -` that starts its own statement and ends
# the line, with a body that parses; the attribute accesses of that body are blanked, all else is read as before.
_PYTHON_STDIN = re.compile(
    r"""(?P<before>[^<#`\\]*(?:\n|;|&&))?\ *
        python(?:3|\.exe)?(?:\ +-(?:X\ *utf8|[BIu]))*\ +-\ *<<\ *'(?P<end>\w+)'\ *\r?\n(?P<body>.*?\n)(?P=end)\r?(?:\n|\Z)""",
    re.VERBOSE | re.DOTALL,
)


def strip_code_fields(command: str) -> str:
    """`command` with the `.key` attribute accesses of a Python program on stdin blanked."""
    m = _PYTHON_STDIN.match(command) if ".key" in command else None
    if not m or any((m["before"] or "").count(q) % 2 for q in "\"'"):
        return command
    import ast
    try:
        nodes = [n for n in ast.walk(ast.parse(m["body"])) if isinstance(n, ast.Attribute) and n.attr == "key"]
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return command                                 # no program this parser reads: all of it is judged as text
    lines = [ln.encode("utf-8") for ln in m["body"].split("\n")]
    for n in nodes:                                    # offsets are bytes of the UTF-8 line; same length kept
        ln, end = lines[n.end_lineno - 1], n.end_col_offset
        if ln[end - 4:end] == b".key":
            lines[n.end_lineno - 1] = ln[:end - 4] + b"    " + ln[end:]
    return command[:m.start("body")] + b"\n".join(lines).decode("utf-8") + command[m.end("body"):]


def hit(text: str) -> str | None:
    if not text:
        return None
    scanned = MESSAGE_BODY.sub(" ", text)
    if METADATA_ONLY_GIT.fullmatch(scanned):
        return None
    return credential_name(scanned)


# A glob is judged by what it can SELECT, never by one rewrite of its wildcards
# (the first draft replaced `*` with `/` and missed `*.key`, `token*.json` and
# `*.{pem,key}`; delta review 2026-11-20). One name per gated class stands for
# the class; the contract suite checks each witness denies and each ordinary
# name passes, so neither list can drift from SECRET_TOKEN unseen.
CREDENTIAL_WITNESSES = (
    ".env", ".env.local", ".envrc", "server.pem", "store.p12", "store.pfx", "release.jks",
    "debug.keystore", "server.key", "credentials.json", "credential.json", "secrets.json",
    "secret.json", "token.json", "client_secret.json", "client_secret_1.apps.googleusercontent.com.json",
    ".secrets", "id_rsa", "id_rsa.pub", "id_ed25519", "id_ed25519.pub",
)
ORDINARY_WITNESSES = (
    "package.json", "data.json", "settings.json", "main.py", "index.ts", "app.js", "README.md",
    "notes.txt", "config.yaml", "page.html", "Makefile", ".gitignore", ".editorconfig",
)   # no template name here: `.en*` would then count as broad and pass (second review)
_BRACES = re.compile(r"\{([^{}]*)\}")
# A glob past these bounds is denied, not judged in part: a cap that stopped
# expanding and judged what it had would pass the unexpanded rest.
GLOB_JUDGE_MAX_CHARS = 2000
GLOB_JUDGE_MAX_FORMS = 256
UNJUDGED_GLOB = "more brace forms than this guard judges"


def glob_selects_credential(glob: str) -> str | None:
    """The credential name a file-selecting glob is aimed at, else None.

    The value is split into its patterns as the tool splits it, exclusions
    (`!…`) dropped, brace lists expanded. A pattern is aimed at a credential
    when (a) with its wildcards removed it still spells a credential name
    (`.env`, `**/.env*`, `.secrets/**`), or (b) one of its path parts holding
    a wildcard matches a credential witness and no ordinary witness (`*.key`,
    `token*.json`, `id_rs?`, `.en*`, `.secre*/**`). A selector broad enough to
    take ordinary files too (`*.json`, `.*`, `**/*`) is not gated, as a
    directory `path` is not: residue R7. A glob too large to expand is denied.
    """
    if len(glob) > GLOB_JUDGE_MAX_CHARS:
        return UNJUDGED_GLOB
    # The Grep tool takes several patterns in one value: split on whitespace,
    # then on commas outside braces (probed 2026-11-20). A `!` piece excludes;
    # alone it selects nothing, so it is never what the glob is aimed at.
    pieces = []
    for word in glob.split():
        depth, cur = 0, ""
        for ch in word:
            depth += (ch == "{") - (ch == "}" and depth > 0)
            if ch == "," and depth == 0:
                pieces.append(cur)
                cur = ""
            else:
                cur += ch
        pieces.append(cur)
    todo, done = [p for p in pieces if p and not p.startswith("!")], []
    while todo:                                        # brace lists, innermost first
        if len(todo) + len(done) > GLOB_JUDGE_MAX_FORMS:
            return UNJUDGED_GLOB                       # never judged in part
        g = todo.pop()
        m = _BRACES.search(g)
        if not m:
            done.append(g)
            continue
        todo.extend(g[:m.start()] + alt + g[m.end():] for alt in m.group(1).split(","))
    for g in done:
        literal = credential_name(" " + g.replace("*", "").replace("?", ""))
        if literal:
            return literal
        for part in re.split(r"[\\/]", g.lower()):     # a wildcard may sit in a folder name
            if not part or not any(c in part for c in "*?["):
                continue
            hits = [w for w in CREDENTIAL_WITNESSES if fnmatchcase(w.lower(), part)]
            if hits and not any(fnmatchcase(w.lower(), part) for w in ORDINARY_WITNESSES):
                return hits[0]
    return None


def credential_name(text: str) -> str | None:
    """The first credential name in `text` that no exemption covers, else None."""
    starts, verdicts = None, {}
    for m in SECRET_TOKEN.finditer(text):
        if starts is None:                 # built once, and only when a name is present
            starts = [0] + [f.end() for f in FRAGMENT_START.finditer(text)]
        i = bisect_right(starts, m.start()) - 1
        if i not in verdicts:              # one scan per fragment: linear on any input
            s = starts[i]
            frag = text[s:starts[i + 1]] if i + 1 < len(starts) else text[s:]
            globs = [g for g in (frag.find(c) for c in GLOB_CHARS) if g >= 0]
            verdicts[i] = (REMOTE_URL.match(frag) is not None,
                           s + min(globs) if globs else len(text))
        remote, first_glob = verdicts[i]
        if remote or first_glob < m.start():
            continue
        # KEY_BRANCH: `(item.key)`, `{side.key}`, `:.info.key`, `$e.Key` are
        # member accesses (8 of 21 newly denied calls in the 2026-11-20 backtest,
        # no real read among them). A `.key` name counts only as a whole
        # fragment or after a path separator: residue R2.
        if m.group("key") and m.start() != starts[i] and text[m.start() - 1] not in "/\\":
            continue
        return m.group(1)
    return None


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)      # undetermined: parses, but is not a payload object (AP-62)

    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        sys.exit(0)

    if tool in ("Read", "Grep", "Glob"):
        # Glob returns names only, never content — listing a directory that
        # happens to contain a .env leaks nothing. Only Read/Grep can print it.
        if tool == "Glob":
            sys.exit(0)
        target = tool_input.get("file_path") or tool_input.get("path") or ""
        name = hit(" " + str(target))
        if name:
            deny(f"{tool} denied by secret_file_guard, a local PreToolUse hook "
                 f"(not file or page content). The target {name} matches the "
                 f"credential-name pattern this guard gates, and {tool} would "
                 f"put its contents in context. {COMPLIANT_PATH}"
                 + _receipt("secret_file_guard", tool=tool, matched=name)
                 + _fp("secret_file_guard"))
        if tool == "Grep" and tool_input.get("output_mode") == "content":
            # The `glob` parameter selects the files whose lines content mode
            # prints, so it is a read operand like `path` (unscanned until
            # 2026-11-20). Here a glob feeds a reader by construction, which
            # residue R1 (names-only listings) is not about.
            selected = glob_selects_credential(str(tool_input.get("glob") or ""))
            if selected:
                deny(f"Grep denied by secret_file_guard, a local PreToolUse hook "
                     f"(not file or page content). Its glob selects {selected}, "
                     f"which matches the credential-name pattern this guard "
                     f"gates, and content mode would print the matching lines. "
                     f"Use output_mode files_with_matches or count instead. "
                     f"{COMPLIANT_PATH}"
                     + _receipt("secret_file_guard", tool=tool, matched=selected)
                     + _fp("secret_file_guard"))
            where = " ".join(str(tool_input.get(k) or "") for k in ("path", "glob", "type"))
            if CRED_KEY.search(str(tool_input.get("pattern") or "")):
                m = CONFIG_SHAPED.search(where)
                if m:
                    deny(f"Grep denied by secret_file_guard, a local PreToolUse "
                         f"hook (not file or page content). Its pattern names a "
                         f"credential key and its target matches the config-file "
                         f"shape {m.group(0)}, so content mode would print any "
                         f"stored value into the transcript, which is kept for "
                         f"years. Use output_mode files_with_matches or count "
                         f"instead. {GREP_PATH}"
                         + _receipt("secret_file_guard", tool=tool, matched="cred-grep")
                         + _fp("secret_file_guard"))
        sys.exit(0)

    if tool in ("Bash", "PowerShell"):
        command = str(tool_input.get("command") or "")
        if OVERRIDE in command:
            sys.exit(0)
        name = hit(" " + strip_name_patterns(strip_licence_field(strip_code_fields(command))))
        if name:
            deny(f"Command denied by secret_file_guard, a local PreToolUse hook "
                 f"(not file or page content). It references {name}, which "
                 f"matches the credential-name pattern this guard gates. The "
                 f"connector boundary is one-way: the agent may RUN a program "
                 f"that holds a key and may never see the key itself. "
                 f"{COMPLIANT_PATH}"
                 + _receipt("secret_file_guard", tool=tool, matched=name)
                 + _fp("secret_file_guard"))
        scanned = MESSAGE_BODY.sub(" ", command)
        what = env_dump(scanned)
        if what:
            deny(f"Command denied by secret_file_guard, a local PreToolUse hook "
                 f"(not file or page content). The fragment `{what[:40]}` "
                 f"matches the whole-environment-dump pattern this guard gates: "
                 f"an environment carries live tokens, and printed ones would "
                 f"sit in the transcript, which is kept for years. {ENV_PATH}"
                 + _receipt("secret_file_guard", tool=tool, matched="env-dump")
                 + _fp("secret_file_guard"))
        shape = cred_grep_command(scanned)
        if shape:
            deny(f"Command denied by secret_file_guard, a local PreToolUse hook "
                 f"(not file or page content). It searches for a credential key "
                 f"in a file matching the config-file shape {shape} and would "
                 f"print the matching lines, values included, into the "
                 f"transcript, which is kept for years. {GREP_PATH}"
                 + _receipt("secret_file_guard", tool=tool, matched="cred-grep")
                 + _fp("secret_file_guard"))
        sys.exit(0)

    sys.exit(0)


if __name__ == "__main__":
    if {"-h", "--help"} & set(__import__("sys").argv[1:]):  # cli-help-guard: help never runs the tool
        print(__doc__ or 'hooks/secret_file_guard.py: no module docstring'); raise SystemExit(0)
    main()
