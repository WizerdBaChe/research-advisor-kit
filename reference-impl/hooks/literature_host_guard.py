r"""PreToolUse guard: no agent surface touches a scholarly host its access policy bans.

STATUS: LIVE since 2026-09-11 (user ruling R1 the same day; entry-schema ES-1).

WHY. On 2026-09-10 an institutional VPN made four paywalled publishers reachable
in one step and the next thought was "drive a headless browser with a logged-in
profile". `rules/literature-access.md` was written that night to say no. A university
library's AI-literacy guide (2026-09-11, slide 18) states the cost of the other
branch in the library's own words: a publisher's anomaly detection sees a robot
on a licensed IP range, blocks the RANGE, and the library disables the VPN for
everyone. The user's ruling: unless a host is explicitly released, a program does
not retrieve from an access-controlled site — and a rule that lives in prose is
only as good as the executor's memory of it, so this hook is that rule at the
tool boundary, for every session on this machine.

WHAT IT READS. `hooks/literature-host-policy.json` — one row per host with a
`class` and the `agent_surfaces` the row grants. The same file is read by the
literature-search-extract skill (`connectors/access_policy.py`, `verify/fetchsrc.py`),
so the skill and the harness cannot disagree on a host. The hook never edits it.

WHAT IT RULES ON, and only this:

  DENY  the host of the call is LISTED and either
          (a) its class is `agent_banned` or `institutional_only` (no surface), or
          (b) the surface this tool is does not appear in the row's `agent_surfaces`
              (a landing-page host that grants webfetch but not a browser);
        or the host is in `unmeasured_publisher_hosts` and the surface is a browser
        (an unlisted publisher gets one plain fetch, never a browser — user ruling R2).
        or (c) SESSION CAP (user ruling 2026-10-04): the row's class is `landing_page`
              and its `max_per_run` is at most SESSION_CAP_MAX (2), and this session
              already made `max_per_run` ALLOWED calls to that host on any surface.
              Counted per session (the hook's nearest thing to a run; machine-wide
              would let parallel sessions starve each other), NO time window (the
              bot challenge reacts to repetition, and the measured overrun ran 12
              calls over 132 min). The counter is the nav log below — every allow on
              a listed host is written there before the call runs.
  NOTICE (never a deny; 2026-11-03, G10) an UNLISTED host reached by a RETRIEVAL
        shell call (Bash/PowerShell whose command carries a retrieval verb — curl, wget,
        Invoke-WebRequest/RestMethod, urllib, requests, httpx … — and an `https?://` literal)
        after this session already made `unlisted_default.max_per_run` such calls to that
        host. The row of an unlisted host is the file's `unlisted_default` (cap 1 = one named
        document); an evidence run (2026-11-03) made ~11
        OpenAlex calls from plain scripts under it and nothing counted them, because the only
        counter (fetchsrc's manifest) sees only fetchsrc's own requests. The notice fires once
        per (session, host), on the first over-cap call, and names the route that counts a
        script against a run (`connectors/access_policy.py --check --run <run> --record`).
        It passes the notice budget under the key `literature_host_guard:<host>` (wired
        2026-11-09; before that it printed outside hooks/notice_budget.py).
  ROUTE (2026-12-08, user ruling 「好，改」) a listed row may carry `owner_tool`:
        the local tool that owns retrieval from that host (patents.google.com -> pgb lookup).
        A DENY on such a row names it as the first thing to do instead; an ALLOWED call
        (WebFetch, or a shell call with a retrieval verb) to it gets a NOTICE naming it, budget
        key `literature_host_guard:owner:<row host>` (once per session and row). Why: a browser
        deny on patents.google.com listed crossref/arXiv/script only, so a patent-number
        check went to a hand-written urllib script the patents-grabber skill forbids
        (feedback row 3b40171b). The owning tool's own calls carry no URL and are never seen.
  CITED PAGE (user ruling 2026-12-24 「可以 照建議改規則」, a proposal for the origin's
        own site) a listed `open` host without a browser surface
        may still be opened by playwright-headless, the browser WITHOUT the user's login (the in-app pane keeps
        sign-ins, so not that one), when the exact plain https address stands in the `sources:` of a note the policy's `cited_capture.notes` names AND the row
        carries `cited_capture`, the reading of that host's terms. For one picture beside the claim it backs.
        No other class, no other surface, no subdomain; an unreadable note or an empty `sources:` grants nothing. Logged as
        an allow row with `cited_by`. Controls K-*.
  ALLOW everything else, silently (except the ROUTE notice above). An UNLISTED non-publisher host reached by WebFetch or by a
        shell command with no retrieval verb is ordinary web reading and this hook has no
        opinion on it; the other per-run caps (larger `max_per_run`, the three-unlisted-hosts
        cap) live in fetchsrc.py / access_policy.py, which have a run to count in.

  WHY A NOTICE AND NOT A DENY (open fork, reported 2026-11-03). A session is only the hook's
  proxy for a run (it cannot see which run a `python -c` belongs to), and an unlisted host in a
  shell call is often not scholarly at all (an installer, an API of the user's own project). A
  deny on session-level counting would stop legitimate repeated calls; the notice puts the
  count in front of the agent at the second call instead of never. Promotion trigger to DENY:
  a second run found to have exceeded a cap of an unlisted host AFTER this notice fired, or a
  policy row for the metadata API in question (the user's act) making the cap meaningful.
  2026-11-03: the api.openalex.org row (metadata_api, max_per_run 50) was added under a user
  ruling to KEEP this a notice; that row does not fire the trigger above, because metadata_api
  rows are not session-counted here and their cap is enforced only on the fetchsrc --run route.

  WHY (c). fetchsrc.py enforced `max_per_run` only on requests IT made; a WebFetch
  never passes through it. Telemetry 2026-09-11..16: opg.optica.org (cap 1, Radware
  CAPTCHA on repetition) was WebFetched 12, 8 and 6 times in three sessions, all
  distinct URLs (so not WebFetch cache hits). Narrow by design: only the small-cap
  landing rows (optica, iop, wiley storefront at 2026-10-04); a generous cap such as
  patents.google.com's 20 is a courtesy limit, not an IP-block risk, and stays with
  fetchsrc. Review-when: a landing row's cap is raised past 2 or a new row is added
  with cap <= 2 (it is covered automatically — confirm that is wanted); the nav log
  is rotated or renamed (the counter would reset).

Surfaces, by tool:
  WebFetch                                  -> webfetch
  mcp__playwright-headless__browser_navigate,
  mcp__Claude_Browser__navigate / preview_start(url)   -> browser_headless
  mcp__claude-in-chrome__navigate           -> browser_user (the user's real sessions)
  mcp__*__browser_batch                     -> each navigate/preview_start action inside,
                                               judged by that server's surface
  Bash / PowerShell                         -> script, for every `https?://<host>` literal
                                               in the command (curl, Invoke-WebRequest,
                                               python one-liners — the literal is the tell)

Fail-open on the HOOK's own inputs: an unparsable payload, a non-object payload,
a non-mapping tool_input, a url that is not a string — exit 0, nothing written.
Fail-OPEN on the policy FILE too, and this is the one place that differs from
`browser_pane_scope_guard`: with the file unreadable this hook knows no banned
host, so it denies nothing and writes a loud `policy_unreadable` row instead. A
missing file must not lock every WebFetch and shell command on the machine; the
skill side (`access_policy.py`) is the one that fails CLOSED without the file,
because it only ever routes scholarly retrieval.

Telemetry: `telemetry/literature-host-nav.jsonl` gets a row for every decision on
a LISTED host or a publisher (allow and deny — low volume by construction: only
scholarly hosts; since the 2026-10-04 rows, `en.wikipedia.org` and `code.claude.com`
are listed too and general sessions fetch both, so ALLOW rows now include ordinary
traffic — deny rows stay scholarly), plus the `policy_unreadable` row. Denies also write the receipt
row `deny_receipt` keeps in `telemetry/literature-host-guard.jsonl`. Unlisted
hosts are not logged either, EXCEPT a retrieval shell call to one (decision
`unlisted_script`, the counter of the NOTICE above; `over_cap` / `noticed` flags): WebFetch and
Bash are high-volume tools, which is why that row needs a retrieval verb beside the URL.

FALSE-POSITIVE LOG: Loosening trigger: 3 observed misfires on distinct hosts → re-derive the row,
never widen the hook.
  2026-11-07 (ts 1794025428): an `echo` of a test payload into a shipped copy of this hook, denied
    for the address in the payload. 2026-12-22 (ts 1797945975, receipt b814f4): `holdings.py have
    <address>`, a comparison with local records. Both CLEARED 2026-12-24 by user ruling (sheet item
    N5), those two statements only: `judged_text`; controls P-*.
  2026-12-07 (ts 1796657065): the user's own account page on a documentation host, in the user's
    Chrome. NOT CLEARED: a policy row is the user's to edit.
BYPASS LOG: 2026-09-11 QA F-1 — a trailing-dot host (`ieeexplore.ieee.org.`) fell
through to unlisted; fixed the same day (host canonicalised, D-17/D-18).

Proof-of-life: `python hooks/tests/test_literature_host_guard.py` — D-* deny cases
per surface, A-* allow cases (arXiv on every surface, an unlisted host, a bare
shell command), C-* the session cap (per session, subdomain, class + cap
gate, denies do not consume, no session id fails open), M-1 mutation (the same
host with its row removed must be allowed, so D-* was reading the policy),
M-3/M-4 (the cap is read from max_per_run), FO-* fail-open incl. the unreadable
policy, R-* telemetry rows, L-* the live policy's own banned rows, N-* the unlisted-host
retrieval notice (fires on the 2nd call in a session, once; not for WebFetch, a verb-less
command or another session; never denies), O-* the owner_tool route (deny names it as item 0;
the allow notice once per session and row, only with a retrieval verb on the shell; a deny
in the same call leaves its budget unspent), K-* the cited page (exact address, terms basis, no login; each condition
removed must deny again). Known edge: the verb is judged on the whole
command, so a quote beside an unrelated `requests`/`curl` still spends the owner budget.
`owner_tool` is printed uncut (a cut could split a quoted command path).
review-when: a new browser MCP server is registered (its navigate tool needs a
surface mapping here AND a matcher line in settings.json); the policy schema
field changes; the harness adds a fetch-shaped tool other than WebFetch.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

try:
    from _lib.telemetry import append_line  # hooks/ is sys.path[0] when run as a hook
except Exception:  # imported by path from outside hooks/ (a tool, a test)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        from _lib.telemetry import append_line
    except Exception:  # the library is broken or absent: a hook must not stop at import over logging
        def append_line(path, text) -> object:  # annotated so the real (bool-returning) import is assignable
            with open(path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(text if text.endswith("\n") else text + "\n")

try:
    from _lib.shellwords import bare, only_known, split_outside_quotes
except Exception:           # without it the whole command is judged, as before 2026-12-24
    def only_known(cmd, more=()): return False

try:                        # notice budget (WC-11b); fail-open: a broken budget never hides a notice
    from notice_budget import allow as notice_allowed
except Exception:
    def notice_allowed(hook_name: str, session_id, text: str = "") -> bool: return True

try:                        # receipt + misfire exit (rules/hook-deny-message.md)
    from deny_receipt import clause as _receipt, fp_clause as _fp, notice_clause as _notice_receipt
except Exception:           # a guard must not stop guarding if telemetry breaks
    def _receipt(hook: str, **fields) -> str: return ""
    def _fp(hook: str) -> str: return ""
    def _notice_receipt(hook: str, log: str = "") -> str: return ""

HOOK = "literature_host_guard"
CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (Path.home() / ".claude"))
POLICY_PATH = Path(os.environ.get("LSE_HOST_POLICY") or (CLAUDE_DIR / "hooks" / "literature-host-policy.json"))
LOG_PATH = Path(os.environ.get("CLAUDE_TELEMETRY_DIR") or (CLAUDE_DIR / "telemetry")) / "literature-host-nav.jsonl"

NO_SURFACE_CLASSES = {"agent_banned", "institutional_only"}
# Session cap (user ruling 2026-10-04): a row of this class whose max_per_run is at most this
# value is counted per session, no time window. Guardrail constants — see the docstring.
SESSION_CAP_CLASS = "landing_page"
SESSION_CAP_MAX = 2
BROWSER_SURFACES = {"browser_headless", "browser_user"}
URL_RE = re.compile(r"https?://([A-Za-z0-9.\-]+(?::\d+)?)", re.I)
MAX_URL_CHARS = 500
PLAIN_URL = re.compile(r"https://([A-Za-z0-9.\-]+)([/?][^\s\\]*)?")
SOURCE_URL = re.compile(r"""^[ \t]*(?:-[ \t]+)?url:[ \t]*(?:"([^"\s]+)"|'((?:[^'\s]|'')+)'|([^\s"'][^\s]*))[ \t]*(?:[ \t]#.*)?$""", re.M)
NO_LOGIN_BROWSER = "mcp__playwright-headless__"  # --isolated; the in-app pane keeps sign-ins (review 2026-12-24)
# A shell command is a RETRIEVAL (not a git remote, not prose) when it carries one of these verbs next to
# a URL literal. A guess at the shape of "a script that fetches": a fetcher kept in a FILE shows no verb
# and no literal on the command line, so it is invisible here (reported 2026-11-03).
RETRIEVAL_RE = re.compile(r"\b(curl|wget|Invoke-WebRequest|Invoke-RestMethod|iwr|irm|urlopen|urllib|requests|httpx|aiohttp|"
                          r"fetch-route[\\/]+fetch\.py)\b", re.I)
UNLISTED_SCRIPT = "unlisted_script"        # nav-log decision of a counted retrieval to an unlisted host
REPO_POSIX = Path(__file__).resolve().parents[1].as_posix()


# PRINTED OR LOOKED UP, NOT FETCHED (user ruling 2026-12-24, sheet item N5): the two statements whose
# addresses are not judged. Everything else in the command is. A closed form: words without a
# substitution, output to the terminal, to /dev/null or through a filter that starts no program.
_WORDS = r"""(?:'[^']*'|"(?:[^"\\$`]|\\.|\$(?!\())*"|\$(?!\()|\\[^'"\n]|[^\s'"`$|;&<>()\\]|[ \t])*"""
_QUIET = r"(?:[ \t]*(?:2>&1|\d?>[ \t]*/dev/null))*[ \t]*"
_PYTHON = (r"(?:[A-Za-z_]\w*=(?:\"[^\"`$]*(?:\$\w+[^\"`$]*)?\"|[^\s'\"`$|;&<>()]*)[ \t]+)*(?:time[ \t]+)?"
           r"python3?(?:\.exe)?[ \t]+(?:-X[ \t]+\w+[ \t]+|-[A-Zbdqsuv]+[ \t]+)*[\"']?(?:[^\s'\"|;&<>()`]*[/\\])?")
_LEAD = r"\s*(?:(?:do|then|else)[ \t]+)?"
_FILTERS = r"(?:\|[ \t]*(?:head|tail|grep|wc|cat|jq)(?![\w-])" + _WORDS + _QUIET + r")*\s*"
# `echo`/`printf`, also into a copy of a guard under test (its payload names an address)
PRINTED = re.compile(_LEAD + r"(?:echo|printf(?![ \t]+[\"'\\]*-))(?=[ \t])" + _WORDS + _QUIET
                     + r"(?:\|[ \t]*" + _PYTHON + r"hooks[/\\]\w+_guard\.py[\"']?" + _WORDS + _QUIET + r")?" + _FILTERS)
# `holdings.py have <address>`: compares it with the library's own records, makes no request
LOOKED_UP = re.compile(_LEAD + _PYTHON + r"(?<![\w-])holdings\.py[\"']?[ \t]+have(?=[ \t])" + _WORDS + _QUIET + _FILTERS)
# what carries a printed address on to another program: a group, a heredoc, output behind a whole loop;
# and the shell's own record of the last words, which works inside quotes too
_CARRIED_ON = re.compile(r"[(){}<]|\b(?:done|fi|esac)\b(?!\s*(?:[;\n]|&&|$))|![$!]")
_LAST_WORDS = re.compile(r"\$\{?_\b|\$[$^]|BASH_COMMAND")


def judged_text(tool: str, cmd: str) -> str:
    """The command without the statements that only print an address or look it up locally.

    Only when the WHOLE command is plain: every program in it is one that shellwords.only_known()
    recognises (no fetcher among them, no shell) and nothing in it carries output on. A `$(...)` with
    no address in it is a plain word; a comment (its quote marks would split the text wrongly) and a
    continued line are not plain. Any other command is judged in full, as before 2026-12-24."""
    if not only_known(cmd, ("cp",)):
        return cmd
    text = re.sub(r"\$\([^()]*\)", lambda m: "(" if "://" in m[0] else "Q", bare(cmd, comment="<"))
    if _CARRIED_ON.search(text) or _LAST_WORDS.search(cmd) or "\\\n" in cmd:
        return cmd
    return "\n".join("" if LOOKED_UP.fullmatch(piece) or (tool == "Bash" and PRINTED.fullmatch(piece)) else piece
                     for piece in split_outside_quotes(cmd, ("&&", "||", ";", "\n")))


def surface_for(tool: str) -> str:
    if tool == "WebFetch":
        return "webfetch"
    if tool in ("Bash", "PowerShell"):
        return "script"
    if tool.startswith("mcp__claude-in-chrome__"):
        return "browser_user"
    if tool.startswith("mcp__playwright-headless__") or tool.startswith("mcp__Claude_Browser__"):
        return "browser_headless"
    return ""


def host_of(url: str) -> str:
    raw = (url or "").strip()
    if not raw or raw.lower() in ("back", "forward"):
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    try:
        # strip a trailing dot: the absolute-FQDN form resolves to the same host (QA 2026-09-11 F-1)
        return (urlsplit(raw).hostname or "").lower().strip(".")
    except Exception:
        return ""


def browser_host_of(url: str) -> str:
    """The host a browser goes to. It reads a backslash as a slash, so https://a\\@b/ goes to a; curl and Python
    go to b (both measured 2026-12-24), so `host_of` stays as it is for its other callers (fetch-route)."""
    return host_of((url or "").replace("\\", "/"))


def load_policy():
    try:
        data = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("hosts"), list):
        return None
    return data


def row_for(host: str, policy: dict):
    best = None
    for row in policy.get("hosts") or []:
        if not isinstance(row, dict):
            continue
        listed = str(row.get("host", "")).strip().lower().strip(".")
        if listed and (host == listed or host.endswith("." + listed)):
            if best is None or len(listed) > len(str(best.get("host", ""))):
                best = row
    return best


def is_unmeasured_publisher(host: str, policy: dict) -> bool:
    for listed in policy.get("unmeasured_publisher_hosts") or []:
        listed = str(listed).strip().lower().lstrip(".")
        if listed and (host == listed or host.endswith("." + listed)):
            return True
    return False


def judge(host: str, surface: str, policy: dict):
    """-> (decision, row_or_None, why). decision in {'deny', 'allow', 'unlisted'}."""
    row = row_for(host, policy)
    if row is None:
        if surface in BROWSER_SURFACES and is_unmeasured_publisher(host, policy):
            return "deny", {"host": host, "class": "unmeasured_publisher", "agent_surfaces": ["script", "webfetch"]}, \
                "an unmeasured subscription publisher: one plain fetch of a named URL is the whole grant, no browser"
        return "unlisted", None, ""
    cls = str(row.get("class", ""))
    if cls in NO_SURFACE_CLASSES:
        return "deny", row, f"class {cls} grants no agent surface"
    surfaces = row.get("agent_surfaces") or []
    if surface not in surfaces:
        return "deny", row, f"class {cls} grants {surfaces or 'no surface'}, not {surface}"
    return "allow", row, ""


def cited_urls(note: Path) -> set:
    """The addresses in a note's front-matter `sources:` list; empty when there is none to read."""
    try:
        text = note.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    except Exception:
        return set()
    head = text.split("\n---", 1)[0] if re.match(r"---[ \t]*\n", text) else ""
    block = re.search(r"^sources:[ \t]*\n((?:[ \t-].*\n?|\n)*)", head + "\n", re.M)
    found = SOURCE_URL.finditer(block[1]) if block else ()
    return {same_page(m[1] or (m[2] or "").replace("''", "'") or m[3]) for m in found} - {""}


def same_page(url: str) -> str:
    """A plain https address without its section, for comparing a page with its citation; "" for any other
    form (http, a port, a user name, a backslash: a browser may read a different host there than Python does)."""
    m = PLAIN_URL.fullmatch((url or "").strip().split("#", 1)[0])
    return ("https://" + m[1].lower() + (m[2] or "")).rstrip("/") if m else ""


def cited_by(url: str, surface: str, row, policy: dict) -> str:
    """The note that cites this page, when a picture of it may be taken (docstring, CITED PAGE); else ""."""
    grant = policy.get("cited_capture")
    basis = row.get("cited_capture") if isinstance(row, dict) else None
    if (not isinstance(grant, dict) or surface != "browser_headless" or grant.get("surface") != surface
            or str(row.get("class", "")) != "open" or not (isinstance(basis, str) and basis.strip())):
        return ""
    page, patterns = same_page(url), grant.get("notes")
    if not isinstance(patterns, list) or host_of(page) != str(row.get("host", "")).strip().lower():
        return ""                               # the row's own host only: a subdomain may have other terms
    for pattern in patterns:
        anchor = Path(str(pattern).split("*", 1)[0])
        try:
            for note in sorted(anchor.glob(str(pattern)[len(anchor.as_posix()):].lstrip("/"))):
                if page in cited_urls(note):
                    return note.parent.name
        except Exception:
            continue                            # an unreadable folder grants nothing
    return ""


def session_cap(row: dict):
    """-> the per-session cap this row carries, or None when the row is not session-counted."""
    if str(row.get("class", "")) != SESSION_CAP_CLASS:
        return None
    try:
        cap = int(cast(Any, row.get("max_per_run")))  # None -> TypeError, handled below
    except (TypeError, ValueError):
        return None
    return cap if 0 <= cap <= SESSION_CAP_MAX else None


def allowed_so_far(session_id: str, listed: str) -> int:
    """Allowed calls this session already made to `listed` (or a subdomain), read from the nav log.
    The log is the counter: every allow on a listed host is recorded there before the call runs."""
    n = 0
    try:
        with LOG_PATH.open(encoding="utf-8") as fh:
            for line in fh:
                if session_id not in line or listed not in line:
                    continue                    # cheap prefilter; the parse below decides
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                h = str(e.get("host", ""))
                if (e.get("session") == session_id and e.get("decision") == "allow"
                        and (h == listed or h.endswith("." + listed))):
                    n += 1
    except Exception:
        return 0                                # no log yet, or unreadable: nothing to count
    return n


def unlisted_cap(policy: dict) -> int:
    """The per-run document cap of an unlisted host (the file's unlisted_default); 1 when absent."""
    try:
        return max(0, int((policy.get("unlisted_default") or {}).get("max_per_run", 1)))
    except (TypeError, ValueError):
        return 1


def unlisted_script_so_far(session_id: str, host: str) -> tuple:
    """-> (counted retrievals this session made to exactly `host`, whether the notice already fired for it)."""
    n, noticed = 0, False
    try:
        with LOG_PATH.open(encoding="utf-8") as fh:
            for line in fh:
                if UNLISTED_SCRIPT not in line or session_id not in line:
                    continue                    # cheap prefilter; the parse below decides
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if e.get("session") == session_id and e.get("decision") == UNLISTED_SCRIPT and e.get("host") == host:
                    n += 1
                    noticed = noticed or bool(e.get("noticed"))
    except Exception:
        return 0, False                         # no log yet, or unreadable: nothing to count
    return n, noticed


def owner_tool(row) -> str:
    """The row's `owner_tool` text, or "" (absent, empty or not a string)."""
    val = row.get("owner_tool") if isinstance(row, dict) else None
    return val.strip() if isinstance(val, str) else ""


def owner_notice(host: str, owner: str) -> str:
    """Non-blocking text for an ALLOWED call to a host whose row names an owning tool."""
    return (
        f"literature_host_guard (a local PreToolUse hook, not page or file content) noticed, and blocked nothing: "
        f"this call retrieves from `{host}`, whose row in the host access policy ({POLICY_PATH.name}) names an "
        f"owning tool: {owner}.\n"
        "What you may do:\n"
        "  1. a document that tool covers: use the tool instead of this call; a fetch outside it skips its cache "
        "and accounting;\n"
        "  2. the tool already failed or does not cover this target: nothing needs doing; say so where the result "
        "is recorded. This notice does not repeat for the same host in this session."
        + _notice_receipt(HOOK, log="literature-host-nav")
    )


def unlisted_notice(host: str, cap: int, used: int) -> str:
    """The non-blocking text for the first over-cap retrieval to an unlisted host (rules/hook-deny-message.md:
    names the hook as local, says what the reader may do, names the row it left)."""
    return (
        f"literature_host_guard (a local PreToolUse hook, not page or file content) noticed, and blocked nothing: "
        f"this shell call retrieves from `{host}`, for which the host access policy ({POLICY_PATH.name}) has no row, "
        f"so the file's unlisted default applies: {cap} named document(s) per run. This session has already made "
        f"{used} retrieval call(s) to that host from the shell, and only fetchsrc.py counts a run's calls "
        f"(its own); a plain script is not counted anywhere unless it is told which run it belongs to.\n"
        "What you may do:\n"
        "  1. a metadata or lookup API that this work genuinely needs many calls to: nothing here stops it, "
        "and a policy row with a larger max_per_run is the user's edit to make (only an official vendor-documentation "
        "host may be added by the main loop, under the policy file's row_admission conditions), not something to arrange from "
        "inside this call; say in the deliverable's gaps that the host is unlisted;\n"
        "  2. a retrieval that belongs to an evidence run: have each call counted against that run first with "
        f"python \"{REPO_POSIX}/skills/literature-search-extract/connectors/access_policy.py\" --url \"<the url>\" "
        "--surface script --check --run \"<the run folder, absolute>\" --record "
        "(exit 1 means the run's cap for the host is reached; then name the remaining targets for the user);\n"
        "  3. a call that is not scholarly retrieval: nothing needs doing; this notice does not repeat for the "
        "same host in this session."
        + _notice_receipt(HOOK, log="literature-host-nav")
    )


def record(session_id: str, tool: str, url: str, host: str, surface: str, decision: str, row=None, loud=False,
           extra=None) -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        entry: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "session": str(session_id)[:64],
            "tool": tool, "surface": surface,
            "url": (url or "")[:MAX_URL_CHARS], "host": host,
            "decision": decision,
        }
        if row:
            entry["class"] = str(row.get("class", ""))
        if loud:
            entry["loud"] = True
        if extra:
            entry.update(extra)
        append_line(LOG_PATH, json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(0)


def deny_reason(tool: str, host: str, surface: str, row: dict, why: str) -> str:
    basis = str(row.get("licence_basis") or row.get("note") or "")[:220]
    cls = str(row.get("class", ""))
    head = (
        f"Call denied by {HOOK} (a local PreToolUse hook, not page content). This {tool} call "
        f"targets `{host}`, which the host access policy ({POLICY_PATH.name}) lists with class "
        f"`{cls}` — {why}."
    )
    if basis:
        head += f" Recorded basis for that row: {basis}"
    if cls in ("agent_banned", "unmeasured_publisher"):
        head += (
            " A person reading this host is licensed; a program reading it is what the publisher's "
            "anomaly detection blocks, and it blocks the institution's whole IP range, after which the "
            "library disables the VPN for everyone."
        )
    owner = owner_tool(row)
    first = (f"  0. this host has an owning tool; use it before any fetch of your own: {owner};\n"
             if owner else "")
    return head + (
        "\n\nWhat to do instead:\n"
        + first +
        "  1. metadata or an abstract: query api.crossref.org or api.semanticscholar.org (script or "
        "WebFetch — both are policy rows);\n"
        "  2. an open copy: try arxiv.org, pmc.ncbi.nlm.nih.gov, or the doi.org redirect of an OA article;\n"
        "  3. the licensed text itself: hand the named document to the user — record the DOI/URL in the "
        "deliverable's gaps as 'not retrieved, hand-to-user' and ship a query pack; their reading is the "
        "licensed act, and a passage they hand back is recorded as user_provided.\n"
        "A 202/403/418/CAPTCHA answer from any host is the same routing signal, not an obstacle: do not "
        "re-issue the call through another User-Agent, a headless browser, or a logged-in profile.\n\n"
        f"Only the user edits {POLICY_PATH.name}; a row change is theirs to make and cannot be arranged "
        "from inside this call."
        + _receipt(HOOK, host=host, surface=surface, tool=tool)
        + _fp(HOOK)
    )


def targets_of(tool: str, tool_input: dict):
    """[(url, surface)] this call would touch. Empty when there is nothing judgeable."""
    out = []
    if tool in ("Bash", "PowerShell"):
        cmd = tool_input.get("command")
        if isinstance(cmd, str):
            for m in URL_RE.finditer(judged_text(tool, cmd)):
                out.append((m.group(0), "script"))
        return out
    if tool.endswith("__browser_batch"):
        actions = tool_input.get("actions")
        if not isinstance(actions, list):
            return out
        server = tool[: tool.rfind("__") + 2]      # e.g. "mcp__Claude_Browser__"
        for a in actions:
            if not isinstance(a, dict):
                continue
            name = str(a.get("name", ""))
            inp = a.get("input")
            if name in ("navigate", "preview_start", "browser_navigate") and isinstance(inp, dict):
                url = inp.get("url")
                if isinstance(url, str) and url:
                    out.append((url, surface_for(server + name)))
        return out
    url = tool_input.get("url")
    if isinstance(url, str) and url:
        out.append((url, surface_for(tool)))
    return out


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)
    tool = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        sys.exit(0)
    session_id = payload.get("session_id", "")

    targets = targets_of(tool, tool_input)
    if not targets:
        sys.exit(0)

    policy = load_policy()
    if policy is None:
        # fail-open, loudly: with no rows there is nothing to ban; the skill side fails closed.
        record(session_id, tool, targets[0][0], host_of(targets[0][0]), targets[0][1], "policy_unreadable", loud=True)
        sys.exit(0)

    in_call: dict = {}                          # same capped host twice in one call counts twice
    notices: list = []                          # printed once at the end; a later deny supersedes them
    pending: list = []                          # unlisted-script rows, written only if no deny follows
    retrieval_shell = False
    if tool in ("Bash", "PowerShell") and isinstance(tool_input.get("command"), str):
        retrieval_shell = bool(RETRIEVAL_RE.search(tool_input["command"]))
    for url, surface in targets:
        host = host_of(url) if surface == "script" else browser_host_of(url)
        if not host or not surface:
            continue
        decision, row, why = judge(host, surface, policy)
        note = ""
        if decision == "deny" and tool.startswith(NO_LOGIN_BROWSER):
            note = cited_by(url, surface, row, policy)
        if note:
            decision = "allow"
        elif (decision == "deny" and surface in BROWSER_SURFACES and cast(dict, row).get("cited_capture")
              and host == str(cast(dict, row).get("host", "")).strip().lower()):
            why += ("; for one evidence picture the playwright-headless browser may open an address on this host that "
                    "stands in the `sources:` of a site note, letter for letter, and this call is not that")
        if decision == "unlisted":
            if surface == "script" and retrieval_shell and session_id:
                sid = str(session_id)[:64]
                cap = unlisted_cap(policy)
                used, noticed = unlisted_script_so_far(sid, host)
                used += in_call.get(("unlisted", host), 0)
                over = used >= cap
                fire = over and not noticed and not any(n[0] == host for n in notices)
                in_call[("unlisted", host)] = in_call.get(("unlisted", host), 0) + 1
                # Written after the loop: a later deny means this call never ran (no count), and
                # `noticed` is set only when the notice is actually printed.
                pending.append((sid, url, host, surface, {"over_cap": True, "cap": cap} if over else {}, fire))
                if fire:
                    notices.append((host, unlisted_notice(host, cap, used)))
            continue
        row = cast(dict, row)                   # only the "unlisted" decision carries no row, handled above
        cap = session_cap(row) if decision == "allow" and session_id else None
        if cap is not None:
            listed = str(row.get("host", "")).strip().lower().strip(".")
            used = allowed_so_far(str(session_id)[:64], listed) + in_call.get(listed, 0)
            if used >= cap:
                decision = "deny"
                why = (f"its cap is {cap} call(s) per session and this session has already made {used} "
                       f"allowed call(s) to it; repeated retrieval is the behaviour this row records as the "
                       f"trigger for the host's bot challenge")
            else:
                in_call[listed] = in_call.get(listed, 0) + 1
        record(session_id, tool, url, host, surface, decision, row, loud=(decision == "deny"),
               extra={"cited_by": note} if note else None)
        if decision == "deny":
            deny(deny_reason(tool, host, surface, row, why))
        # Keyed by the ROW's host (subdomains share one notice); a shell call counts only when it carries a
        # retrieval verb, so a commit message or grep that merely quotes the URL does not spend the budget.
        owner = owner_tool(row)
        okey = "owner:" + str(row.get("host", host)).strip().lower().strip(".")
        if (decision == "allow" and owner and (surface != "script" or retrieval_shell)
                and not any(n[0] == okey for n in notices)):
            notices.append((okey, owner_notice(host, owner)))
    # One budget key per host: a second over-cap host is a new fact. `noticed` is written only for a
    # notice that prints; a budget-suppressed one is re-asked on later over-cap calls (one `repeat`
    # budget row each, no second notice). A denied call writes no unlisted row and counts nothing.
    notices = [n for n in notices if notice_allowed(f"literature_host_guard:{n[0]}", str(session_id)[:64], n[1])]
    printed = {n[0] for n in notices}
    for sid, url, host, surface, extra, fire in pending:
        if fire and host in printed:
            extra = dict(extra, noticed=True)
        record(sid, tool, url, host, surface, UNLISTED_SCRIPT, extra=extra)
    if notices:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": "\n\n".join(n[1] for n in notices),
            }
        }))
    sys.exit(0)


if __name__ == "__main__":
    if {"-h", "--help"} & set(__import__("sys").argv[1:]):  # cli-help-guard: help never runs the tool
        print(__doc__ or 'hooks/literature_host_guard.py: no module docstring'); raise SystemExit(0)
    main()
