"""Two-sided calibration for literature_host_guard.py — stdlib only, hermetic.

Run: python hooks/tests/test_literature_host_guard.py   (exit 0 = all pass)

WHY BOTH SIDES. This guard denies by LIST (a host's policy row), so a version
that denied every WebFetch and every shell command on the machine would still
look correct from the deny side. The A-* cases pin the traffic the hook must
never touch: the public scholarly APIs on every surface, an unlisted host, a
shell command with no URL in it. M-1 is the mutation that keeps the deny side
honest: with the banned host's row REMOVED from the policy the same call must
be allowed, or D-01 was passing on something other than the policy.

EXTENDING: a new denied shape gets a D-* case, a new allowed one an A-* case;
both go through `Box.run()`, so a case is one call.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "literature_host_guard.py"
HOME = Path(__file__).resolve().parents[2]
LIVE_POLICY = HOME / "hooks" / "literature-host-policy.json"
LIVE_LOG = HOME / "telemetry" / "literature-host-nav.jsonl"
LIVE_RECEIPTS = HOME / "telemetry" / "literature-host-guard.jsonl"

spec = importlib.util.spec_from_file_location("literature_host_guard", HOOK)
assert spec is not None and spec.loader is not None   # HOOK exists beside this test
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

WEBFETCH = "WebFetch"
PANE = "mcp__Claude_Browser__navigate"
PANE_PREVIEW = "mcp__Claude_Browser__preview_start"
PANE_BATCH = "mcp__Claude_Browser__browser_batch"
CHROME = "mcp__claude-in-chrome__navigate"
CHROME_BATCH = "mcp__claude-in-chrome__browser_batch"
PW = "mcp__playwright-headless__browser_navigate"

FAILS: list[str] = []


def check_that(name: str, cond: bool, detail: object = "") -> None:
    if not cond:
        FAILS.append(f"{name}: {detail}" if detail else name)
    print(f"{'ok  ' if cond else 'FAIL'} {name}")


POLICY = {
    "schema": "literature-host-policy@1",
    "unlisted_default": {"class": "unlisted", "agent_surfaces": ["script", "webfetch"], "max_per_run": 1},
    "unmeasured_publisher_hosts": ["pubs.acs.example"],
    "hosts": [
        {"host": "arxiv.example", "class": "open", "agent_surfaces": ["script", "webfetch", "browser_headless"],
         "max_per_run": 30},
        {"host": "api.crossref.example", "class": "metadata_api", "agent_surfaces": ["script", "webfetch"], "max_per_run": 300},
        {"host": "landing.example", "class": "landing_page", "agent_surfaces": ["webfetch"], "max_per_run": 1},
        {"host": "banned.example", "class": "agent_banned", "agent_surfaces": [], "max_per_run": 0,
         "licence_basis": "Terms of Use forbid robots or intelligent agents (read 2026-09-10)"},
        {"host": "inst.example", "class": "institutional_only", "agent_surfaces": [], "max_per_run": 0},
        {"host": "landing2.example", "class": "landing_page", "agent_surfaces": ["webfetch"], "max_per_run": 2},
        {"host": "landing5.example", "class": "landing_page", "agent_surfaces": ["webfetch"], "max_per_run": 5},
        {"host": "opencap.example", "class": "open", "agent_surfaces": ["webfetch"], "max_per_run": 1},
        {"host": "owned.example", "class": "landing_page", "agent_surfaces": ["script", "webfetch"], "max_per_run": 20,
         "owner_tool": "python \"X:/owned/tool.py\" get <id> --json"},
        {"host": "owned2.example", "class": "landing_page", "agent_surfaces": ["script", "webfetch"], "max_per_run": 20,
         "owner_tool": "python \"X:/owned2/tool.py\" get <id> --json"},
        {"host": "ownedcap.example", "class": "landing_page", "agent_surfaces": ["webfetch"], "max_per_run": 2,
         "owner_tool": "python \"X:/ownedcap/tool.py\" get <id> --json"},
    ],
}


class Box:
    """One isolated CLAUDE_CONFIG_DIR: its own policy file and telemetry."""

    def __init__(self, policy=POLICY, raw_policy: str | None = None):
        self.dir = Path(tempfile.mkdtemp(prefix="lit-host-guard-"))
        (self.dir / "hooks").mkdir(parents=True, exist_ok=True)
        p = self.dir / "hooks" / "literature-host-policy.json"
        if raw_policy is not None:
            p.write_text(raw_policy, encoding="utf-8")
        elif policy is not None:
            p.write_text(json.dumps(policy), encoding="utf-8")
        self.env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.dir), PYTHONIOENCODING="utf-8")
        self.env.pop("CLAUDE_TELEMETRY_DIR", None)
        self.env.pop("LSE_HOST_POLICY", None)
        self.log = self.dir / "telemetry" / "literature-host-nav.jsonl"
        self.receipts = self.dir / "telemetry" / "literature-host-guard.jsonl"

    def run_raw(self, raw: str):
        return subprocess.run([sys.executable, "-X", "utf8", str(HOOK)], input=raw,
                              capture_output=True, text=True, env=self.env, timeout=60)

    def run(self, tool: str, ti: dict, session: str = "test-session"):
        """-> (denied, reason, returncode)."""
        p = self.run_raw(json.dumps({"tool_name": tool, "tool_input": ti, "session_id": session}))
        out = (p.stdout or "").strip()
        if not out:
            return False, "", p.returncode
        try:
            spec_out = json.loads(out)["hookSpecificOutput"]
        except Exception:
            return False, out, p.returncode
        return (spec_out.get("permissionDecision") == "deny",
                spec_out.get("permissionDecisionReason", ""), p.returncode)

    def notice(self, tool: str, ti: dict, session: str = "test-session"):
        """-> (notice text or "", denied). The additionalContext a call produced (G10 notice)."""
        p = self.run_raw(json.dumps({"tool_name": tool, "tool_input": ti, "session_id": session}))
        out = (p.stdout or "").strip()
        if not out:
            return "", False
        try:
            spec_out = json.loads(out)["hookSpecificOutput"]
        except Exception:
            return out, False
        return spec_out.get("additionalContext", ""), spec_out.get("permissionDecision") == "deny"

    def rows(self):
        if not self.log.is_file():
            return []
        return [json.loads(ln) for ln in self.log.read_text(encoding="utf-8").splitlines() if ln.strip()]


# ------------------------------------------------------------------ deny side
print("-- D: calls that MUST be denied")
box = Box()
for cid, tool, ti, why in [
    ("D-01", WEBFETCH, {"url": "https://banned.example/document/123"}, "WebFetch of an agent_banned host"),
    ("D-02", CHROME, {"url": "https://banned.example/document/123"}, "the user's Chrome driven at a banned host"),
    ("D-03", PANE, {"url": "https://banned.example/x"}, "the in-app pane at a banned host"),
    ("D-04", PW, {"url": "https://banned.example/x"}, "headless Playwright at a banned host"),
    ("D-05", "Bash", {"command": "curl -sL https://banned.example/document/123 -o d.html"},
     "a shell command carrying the banned host's URL literal"),
    ("D-06", "PowerShell", {"command": "Invoke-WebRequest 'https://banned.example/rest/search' -OutFile x"},
     "PowerShell too"),
    ("D-07", PANE_BATCH, {"actions": [{"name": "navigate", "input": {"url": "https://banned.example/x"}},
                                      {"name": "computer", "input": {"action": "screenshot"}}]},
     "a batch whose first action navigates to a banned host"),
    ("D-08", CHROME_BATCH, {"actions": [{"name": "computer", "input": {"action": "screenshot"}},
                                        {"name": "navigate", "input": {"url": "https://banned.example/x"}}]},
     "a batch whose LATER action navigates there"),
    ("D-09", WEBFETCH, {"url": "https://inst.example/search"}, "institutional_only grants no surface either"),
    ("D-10", PW, {"url": "https://landing.example/article/1"},
     "a landing-page row that grants webfetch but no browser"),
    ("D-11", CHROME, {"url": "https://landing.example/article/1"}, "nor the user's Chrome"),
    ("D-12", PANE, {"url": "https://pubs.acs.example/doi/10.1/x"},
     "an unmeasured publisher: a browser surface is not granted without a row"),
    ("D-13", WEBFETCH, {"url": "https://www.banned.example/x"}, "a subdomain of a banned host"),
    ("D-14", WEBFETCH, {"url": "HTTPS://BANNED.EXAMPLE/X"}, "the host compare is case-folded"),
    ("D-15", PANE_PREVIEW, {"url": "https://banned.example"}, "preview_start takes a URL too"),
    ("D-16", "Bash", {"command": "python fetch.py https://api.crossref.example/works/x https://banned.example/y"},
     "one banned literal among allowed ones is enough"),
    ("D-17", WEBFETCH, {"url": "https://banned.example./document/1"},
     "the absolute-FQDN form (trailing dot) is the same host (QA 2026-09-11 F-1)"),
    ("D-18", PW, {"url": "https://www.banned.example.:443/x"}, "trailing dot + port on a subdomain"),
]:
    denied, reason, rc = box.run(tool, ti)
    check_that(f"{cid} deny: {why}", denied and rc == 0, f"rc={rc} denied={denied} reason={reason[:90]!r}")

denied, reason, _ = box.run(WEBFETCH, {"url": "https://banned.example/document/123"})
check_that("D-01b the deny opens by naming the hook as local, names the host, class and basis",
           reason.startswith("Call denied by literature_host_guard (a local PreToolUse hook")
           and "banned.example" in reason and "agent_banned" in reason and "Terms of Use" in reason, reason[:240])
check_that("D-01c and names the hand-to-user route, the metadata APIs and the no-retry rule",
           "hand-to-user" in reason and "api.crossref.org" in reason and "headless browser" in reason, reason[-400:])
check_that("D-01d and carries the receipt nonce sentence + the misfire exit",
           "Recorded as row" in reason and "report_fp.py" in reason, reason[-300:])

# ------------------------------------------------------------------ allow side
print("\n-- A: traffic this hook must NEVER touch")
for cid, tool, ti, why in [
    ("A-01", WEBFETCH, {"url": "https://arxiv.example/abs/2305.14627"}, "an open host, WebFetch"),
    ("A-02", PW, {"url": "https://arxiv.example/abs/2305.14627"}, "an open host that lists browser_headless"),
    ("A-03", "Bash", {"command": "curl -s https://api.crossref.example/works/10.1/x"}, "a metadata API from a script"),
    ("A-04", WEBFETCH, {"url": "https://landing.example/article/1"}, "a landing-page host on its granted surface"),
    ("A-05", WEBFETCH, {"url": "https://example.com/some/page"}, "an unlisted host: ordinary web reading"),
    ("A-06", CHROME, {"url": "https://github.com/x/y"}, "the user's Chrome at an unlisted non-publisher host"),
    ("A-07", WEBFETCH, {"url": "https://pubs.acs.example/doi/10.1/x"}, "an unmeasured publisher gets its one plain fetch"),
    ("A-08", "Bash", {"command": "git status && python runs.py check ."}, "a shell command with no URL"),
    ("A-09", "PowerShell", {"command": "Get-ChildItem -Recurse | Select-Object -First 5"}, "PowerShell, no URL"),
    ("A-10", PANE_PREVIEW, {"name": "dev"}, "a launch.json server: no URL to judge"),
    ("A-11", PANE, {"url": "back"}, "history navigation carries no host"),
    ("A-12", PANE_BATCH, {"actions": [{"name": "computer", "input": {"action": "screenshot"}}]},
     "a batch with no navigation in it"),
    ("A-13", "Bash", {"command": "echo 'see banned.example in the notes'"},
     "a bare host name without a URL scheme is prose, not a fetch"),
    ("A-14", WEBFETCH, {"url": "https://notbanned.example/x"}, "a host that merely CONTAINS a banned name"),
    ("A-15", WEBFETCH, {"url": "https://banned.example.evil/x"}, "a banned host as a PREFIX of someone else's domain"),
]:
    denied, reason, rc = box.run(tool, ti)
    check_that(f"{cid} allow: {why}", not denied and rc == 0, f"rc={rc} reason={reason[:120]!r}")

# ------------------------------------------------------------- session cap
print("\n-- C: the per-session cap on small-cap landing rows (user ruling 2026-10-04)")
cbox = Box()


def WF(url, session="s-cap"):
    return cbox.run(WEBFETCH, {"url": url}, session)


d1, _r, _ = WF("https://landing.example/a/1")
d2, reason, _ = WF("https://landing.example/a/2")
check_that("C-1 cap 1: the first WebFetch of the session is allowed, the second (another URL) denied",
           not d1 and d2, f"{d1} {d2}")
check_that("C-1b the cap deny names the hook, the per-session cap and the count, and carries the receipt",
           reason.startswith("Call denied by literature_host_guard (a local PreToolUse hook")
           and "per session" in reason and "already made 1" in reason and "Recorded as row" in reason
           and "report_fp.py" in reason, reason[:300])
d, _r, _ = WF("https://landing.example/a/3", "s-other")
check_that("C-2 the count is per session: another session still gets its one call", not d)
d, _r, _ = WF("https://www.landing.example/a/4")
check_that("C-3 a subdomain counts against the same row", d)
res = [WF(f"https://landing2.example/p/{i}", "s-two")[0] for i in range(3)]
check_that("C-4 cap 2: two allowed, the third denied", res == [False, False, True], res)
res = [WF(f"https://landing5.example/p/{i}", "s-five")[0] for i in range(7)]
check_that("C-5 a landing row with cap 5 (> SESSION_CAP_MAX) is not session-counted", not any(res), res)
res = [WF(f"https://opencap.example/p/{i}", "s-open")[0] for i in range(3)]
check_that("C-6 an open row with cap 1 is not session-counted (class gate)", not any(res), res)
dsh, _r, _ = cbox.run("Bash", {"command": "curl https://landing.example/x"}, "s-deny-first")
dwf, _r, _ = WF("https://landing.example/x", "s-deny-first")
check_that("C-7 a DENIED call does not consume the cap (only allows are counted)", dsh and not dwf, f"{dsh} {dwf}")
res = [WF(f"https://landing.example/n/{i}", "")[0] for i in range(2)]
check_that("C-8 no session id: nothing to count against, fail-open", not any(res), res)
check_that("C-9 the cap deny is logged as a loud deny row on the capped host",
           any(r["decision"] == "deny" and r.get("loud") and r["host"] == "landing.example"
               and r["session"] == "s-cap" for r in cbox.rows()), cbox.rows()[-3:])

# ------------------------------------------------ the mutation that tests D-01
print("\n-- M: mutations that keep the deny side honest")
mut = Box(policy={**POLICY, "hosts": [r for r in POLICY["hosts"] if r["host"] != "banned.example"]})
denied, _r, _rc = mut.run(WEBFETCH, {"url": "https://banned.example/document/123"})
check_that("M-1 with the banned host's row REMOVED the same WebFetch is allowed "
           "(so D-01 was reading the policy, not a name baked into the hook)", not denied)
mut2 = Box(policy={**POLICY, "hosts": [{**r, "agent_surfaces": ["webfetch", "browser_headless"]}
                                       if r["host"] == "landing.example" else r for r in POLICY["hosts"]]})
denied, _r, _rc = mut2.run(PW, {"url": "https://landing.example/article/1"})
check_that("M-2 granting browser_headless on the landing row flips D-10 to allow "
           "(the surface check reads agent_surfaces)", not denied)
mut3 = Box(policy={**POLICY, "hosts": [{**r, "max_per_run": 3} if r["host"] == "landing.example" else r
                                       for r in POLICY["hosts"]]})
res = [mut3.run(WEBFETCH, {"url": f"https://landing.example/m/{i}"}, "s-m3")[0] for i in range(4)]
check_that("M-3 raising the landing row's cap to 3 (> SESSION_CAP_MAX) leaves it uncounted "
           "(so C-1 was reading max_per_run, not a baked 1)", not any(res), res)
mut4 = Box(policy={**POLICY, "hosts": [{**r, "max_per_run": 2} if r["host"] == "landing.example" else r
                                       for r in POLICY["hosts"]]})
res = [mut4.run(WEBFETCH, {"url": f"https://landing.example/m/{i}"}, "s-m4")[0] for i in range(3)]
check_that("M-4 the same row at cap 2 denies the THIRD call, not the second", res == [False, False, True], res)

# ------------------------------------------- unlisted-host retrieval notice (G10, 2026-11-03)
print("\n-- N: a plain script hammering an UNLISTED host gets a one-time notice at the 2nd call (never a deny)")
nbox = Box()
OA = "https://api.openalex.example/works?search=bi2se3"


def CURL(url=OA, session="s-n", b=None):
    return (b or nbox).notice("Bash", {"command": f"curl -s '{url}'"}, session)


n1, d1 = CURL()
n2, d2 = CURL(OA + "&page=2")
n3, d3 = CURL(OA + "&page=3")
check_that("N-1 the FIRST retrieval of an unlisted host in a session is silent (cap 1 = one named document)",
           n1 == "" and not d1, n1[:80])
check_that("N-2 the SECOND one gets a notice and is NOT denied (positive control: the count fires)",
           n2 != "" and not d2, f"notice={n2[:80]!r} denied={d2}")
check_that("N-2b the notice names the hook as local, the host, the cap and the count, and says nothing is blocked",
           n2.startswith("literature_host_guard (a local PreToolUse hook") and "api.openalex.example" in n2
           and "1 named document(s) per run" in n2 and "already made 1" in n2 and "blocked nothing" in n2, n2[:260])
check_that("N-2c and offers the counted route (absolute forward-slash path, double quotes) and an exit for a non-scholarly call",
           'access_policy.py" --url' in n2 and "--run" in n2 and "--record" in n2 and "\\" not in n2.split("python", 1)[-1][:120]
           and "nothing needs doing" in n2, n2[-420:])
check_that("N-2d and carries the notice receipt (the row it pins is in the nav log)",
           "Recorded as a notice row in telemetry/literature-host-nav.jsonl" in n2
           and any(r["decision"] == "unlisted_script" and r.get("noticed") for r in nbox.rows()), nbox.rows()[-2:])
check_that("N-3 the notice does not repeat for the same host in the session (the 3rd call is silent)",
           n3 == "" and not d3, n3[:80])
n4, d4 = CURL(session="s-n-other")
check_that("N-4 negative control: another session still gets its one silent call (counted per session)",
           n4 == "" and not d4)
wbox = Box()
res = [wbox.notice(WEBFETCH, {"url": f"https://api.openalex.example/w/{i}"}, "s-w") for i in range(4)]
check_that("N-5 WebFetch of an unlisted host stays ordinary web reading: no notice, no rows (A-05 / R-1 hold)",
           all(n == "" and not d for n, d in res) and wbox.rows() == [], wbox.rows())
vbox = Box()
res = [vbox.notice("Bash", {"command": f"git clone https://git.example/r{i}.git"}, "s-v") for i in range(3)]
check_that("N-6 a shell command with a URL but NO retrieval verb is not counted (git remotes, prose)",
           all(n == "" and not d for n, d in res) and vbox.rows() == [], vbox.rows())
gbox = Box()
notes = []
for i in range(11):
    n, d = gbox.notice("Bash", {"command": f"python -c \"import urllib.request as u; u.urlopen('https://api.openalex.example/w?p={i}')\""}, "s-g10")
    notes.append((n != "", d))
rows = [r for r in gbox.rows() if r["decision"] == "unlisted_script"]
check_that("N-7 the G10 shape: 11 urllib calls to one unlisted host -> exactly ONE notice (at the 2nd), no deny",
           [i for i, (fired, _d) in enumerate(notes) if fired] == [1] and not any(d for _f, d in notes), notes)
check_that("N-7b all 11 calls are counted in the nav log, 10 of them flagged over_cap",
           len(rows) == 11 and sum(1 for r in rows if r.get("over_cap")) == 10, len(rows))
cbox2 = Box()
res = [CURL(f"https://api.crossref.example/works/{i}", "s-n-listed", cbox2) for i in range(4)]
check_that("N-8 a LISTED host is not this notice's business (crossref x4: silent, no unlisted rows)",
           all(n == "" and not d for n, d in res) and not [r for r in cbox2.rows() if r["decision"] == "unlisted_script"])
cap3 = Box(policy={**POLICY, "unlisted_default": {**POLICY["unlisted_default"], "max_per_run": 3}})
res = [CURL(f"https://api.openalex.example/c{i}", "s-cap3", cap3)[0] != "" for i in range(5)]
check_that("N-9 mutation: the cap is READ from unlisted_default.max_per_run (3 -> the notice moves to the 4th call)",
           res == [False, False, False, True, False], res)
dbox = Box()
n, d = dbox.notice("Bash", {"command": f"curl '{OA}' '{OA}&page=2'"}, "s-twice")
check_that("N-10 the same unlisted host twice in ONE command counts twice (notice on that call)", n != "" and not d, n[:60])
nosid, d = Box().notice("Bash", {"command": f"curl '{OA}' '{OA}&x'"}, "")
check_that("N-11 no session id: nothing to count against, fail-open silent", nosid == "" and not d)
mix = Box()
p = mix.run_raw(json.dumps({"tool_name": "Bash", "session_id": "s-mix", "tool_input": {
    "command": f"curl '{OA}' '{OA}&x' https://banned.example/doc/1"}}))
objs = [ln for ln in (p.stdout or "").splitlines() if ln.strip()]
check_that("N-12 a deny and a notice in one call: ONE JSON object on stdout, and it is the deny",
           len(objs) == 1 and json.loads(objs[0])["hookSpecificOutput"].get("permissionDecision") == "deny", p.stdout[:200])
# N-13..15 (2026-11-09): notice budget wiring and the deny/notice ordering.
retry_n, retry_d = mix.notice("Bash", {"command": f"curl '{OA}' '{OA}&x'"}, "s-mix")
check_that("N-13 a deny that superseded the notice leaves no count and no `noticed`: the retry gets the notice",
           retry_n != "" and not retry_d and "already made 1" in retry_n, retry_n[:120])
bbox = Box()
(bbox.dir / "cache" / "notice-budget").mkdir(parents=True, exist_ok=True)
(bbox.dir / "cache" / "notice-budget" / "s-budget.json").write_text(
    json.dumps({"keys": {"literature_host_guard:api.openalex.example": int(time.time())}}), encoding="utf-8")
bn, bd = bbox.notice("Bash", {"command": f"curl '{OA}' '{OA}&x'"}, "s-budget")
brows = [r for r in bbox.rows() if r["decision"] == "unlisted_script"]
check_that("N-14 a spent budget key suppresses the notice; both calls are still counted, none marked noticed",
           bn == "" and not bd and len(brows) == 2 and not any(r.get("noticed") for r in brows), (bn[:60], brows))
two = Box()
tn, td = two.notice("Bash", {"command": f"curl '{OA}' '{OA}&x' https://api.other.example/a https://api.other.example/b"}, "s-two")
check_that("N-15 two over-cap unlisted hosts in one call: each gets its own notice (per-host budget key)",
           "api.openalex.example" in tn and "api.other.example" in tn and not td, tn[:120])

# ------------------------------------------------------------------ recording
print("\n-- R: telemetry rows")
rbox = Box()
rbox.run(WEBFETCH, {"url": "https://arxiv.example/abs/1"})
rbox.run(WEBFETCH, {"url": "https://example.com/unlisted"})
rbox.run(WEBFETCH, {"url": "https://banned.example/x"})
rows = rbox.rows()
check_that("R-1 listed-host decisions are recorded (allow + deny), unlisted hosts are NOT",
           len(rows) == 2 and {r["decision"] for r in rows} == {"allow", "deny"}, rows)
check_that("R-2 the deny row is loud and carries the class",
           any(r["decision"] == "deny" and r.get("loud") and r.get("class") == "agent_banned" for r in rows), rows)
check_that("R-3 every row carries ts/session/tool/surface/url/host/decision",
           all({"ts", "session", "tool", "surface", "url", "host", "decision"} <= set(r) for r in rows), rows[:1])
check_that("R-4 the deny wrote a receipt row in the hook's own receipt log",
           rbox.receipts.is_file() and '"kind": "deny"' in rbox.receipts.read_text(encoding="utf-8"),
           str(rbox.receipts))

# ------------------------------------------------------------------ fail-open
print("\n-- FO: the hook's own inputs are broken")
for cid, raw, why in (
    ("FO-1", "not json at all", "unparsable stdin"),
    ("FO-2", '{"tool_name": "WebFetch"}', "no tool_input"),
    ("FO-3", "[1, 2]", "a payload that parses but is not an object"),
    ("FO-4", '{"tool_name": "WebFetch", "tool_input": ["url"]}', "a non-mapping tool_input"),
    ("FO-5", '{"tool_name": "WebFetch", "tool_input": {"url": {"unexpected": "shape"}}}', "a url that is not a string"),
    ("FO-6", '{"tool_name": "Bash", "tool_input": {"command": 42}}', "a command that is not a string"),
    ("FO-7", '{"tool_name": "mcp__Claude_Browser__browser_batch", "tool_input": {"actions": "nope"}}',
     "a batch whose actions is not a list"),
):
    p = box.run_raw(raw)
    check_that(f"{cid} {why}: exits 0 silently", p.returncode == 0 and not (p.stdout or "").strip(),
               f"rc={p.returncode} stdout={(p.stdout or '')[:80]!r}")
ubox = Box()
for raw in ('[1, 2]', '{"tool_name": "WebFetch", "tool_input": {"url": {"unexpected": "shape"}}}'):
    ubox.run_raw(raw)
check_that("FO-8 undetermined input leaves no telemetry row", not ubox.log.exists())

corrupt = Box(raw_policy="{ not json")
denied, _r, rc = corrupt.run(WEBFETCH, {"url": "https://banned.example/x"})
check_that("FO-9 an UNREADABLE policy fails OPEN (no rows = nothing banned; the skill side fails closed)",
           not denied and rc == 0)
check_that("FO-9b and says so loudly in telemetry",
           any(r["decision"] == "policy_unreadable" and r.get("loud") for r in corrupt.rows()), corrupt.rows())
missing = Box(policy=None)
denied, _r, rc = missing.run(WEBFETCH, {"url": "https://banned.example/x"})
check_that("FO-10 a MISSING policy also fails open", not denied and rc == 0)

# ------------------------------------------------------- the live policy file
print("\n-- L: the live policy, and isolation from the live telemetry")
live = guard.load_policy.__globals__["json"].loads(LIVE_POLICY.read_text(encoding="utf-8")) if LIVE_POLICY.exists() else None
check_that("L-1 the LIVE policy parses and carries hosts[]", isinstance(live, dict) and isinstance(live.get("hosts"), list))
if live:
    lbox = Box(policy=live)
    banned = [r["host"] for r in live["hosts"] if r.get("class") in ("agent_banned", "institutional_only")]
    check_that("L-2 the live policy lists at least the measured banned hosts",
               {"ieeexplore.ieee.org", "www.sciencedirect.com", "onlinelibrary.wiley.com"} <= set(banned), banned)
    for h in banned:
        denied, _r, _rc = lbox.run(WEBFETCH, {"url": f"https://{h}/x"})
        check_that(f"L-3 live banned row denies WebFetch: {h}", denied)
    for h in ("arxiv.org", "api.crossref.org", "api.semanticscholar.org"):
        denied, _r, _rc = lbox.run(WEBFETCH, {"url": f"https://{h}/x"})
        check_that(f"L-4 live open/API row allows WebFetch: {h}", not denied)
    # was link.springer.com until that row went agent_banned (user ruling 2026-10-04)
    denied, _r, _rc = lbox.run(CHROME, {"url": "https://www.spiedigitallibrary.org/journals/x"})
    check_that("L-5 live landing row (www.spiedigitallibrary.org) refuses the user's Chrome", denied)
    denied, _r, _rc = lbox.run(WEBFETCH, {"url": "https://www.spiedigitallibrary.org/journals/x"})
    check_that("L-5b but grants WebFetch", not denied)

    # L-6: the rows added by user ruling 2026-10-04 (claude-se-history literature run). Each case
    # asserts the CLASS the hook logged, not only allow/deny: before the edit sebokwiki.org and
    # www.tandfonline.com were allowed as UNLISTED (no row logged) and link.springer.com was
    # allowed as landing_page, so a verdict-only check could not tell the edit happened.
    def logged(tool, ti):
        b = Box(policy=live)
        denied, _r, _rc = b.run(tool, ti)
        rows = b.rows()
        return denied, (rows[-1].get("class") if rows else None)

    for cid, tool, url, want_denied, want_class, why in [
        ("L-6a", WEBFETCH, "https://sebokwiki.org/wiki/Life_Cycle_Stages", False, "open", "a new open row allows WebFetch"),
        ("L-6b", "Bash", "https://www.nasa.gov/reference/4-0/", False, "open", "a new open row allows a script"),
        ("L-6c", CHROME, "https://sebokwiki.org/wiki/x", True, "open", "a new open row grants no browser (R2)"),
        ("L-6d", WEBFETCH, "https://www.wiley.com/x", False, "landing_page", "the storefront row grants WebFetch"),
        ("L-6e", "Bash", "https://www.wiley.com/x", True, "landing_page", "but not a script (unmeasured surface)"),
        ("L-6f", WEBFETCH, "https://link.springer.com/article/10.1007/x", True, "agent_banned",
         "link.springer.com moved landing_page -> agent_banned"),
        ("L-6g", WEBFETCH, "https://www.tandfonline.com/doi/abs/10.1/x", True, "agent_banned",
         "tandfonline promoted from unmeasured to a banned row"),
        ("L-6h", WEBFETCH, "https://platform.claude.com/x", False, None,
         "claude.com stays unlisted: the code.claude.com row does not reach a sibling subdomain"),
        # rows admitted 2026-11-29 under row_admission (official vendor documentation); before the edit both
        # hosts were unlisted (no class logged), so the class assertion is what tells the edit happened
        ("L-6m", WEBFETCH, "https://developers.google.com/search/docs/x", False, "open",
         "developers.google.com is an open row"),
        ("L-6n", "Bash", "https://developers.cloudflare.com/x/", False, "open",
         "developers.cloudflare.com is an open row for a script"),
        ("L-6o", CHROME, "https://developers.google.com/search/docs/x", True, "open",
         "an admitted docs row grants no browser"),
    ]:
        ti = {"command": f"curl -s {url}"} if tool == "Bash" else {"url": url}
        denied, cls = logged(tool, ti)
        check_that(f"{cid} {why}", denied == want_denied and cls == want_class,
                   f"denied={denied} class={cls!r} (want {want_denied}, {want_class!r})")
    for cid, host, cap in (("L-7a", "opg.optica.org", 1), ("L-7b", "iopscience.iop.org", 1),
                           ("L-7c", "www.wiley.com", 2)):
        b = Box(policy=live)
        res = [b.run(WEBFETCH, {"url": f"https://{host}/x/{i}"}, "s-live")[0] for i in range(cap + 1)]
        check_that(f"{cid} live small-cap landing row {host}: {cap} allowed per session, then denied",
                   res == [False] * cap + [True], res)
    b = Box(policy=live)
    res = [b.run(WEBFETCH, {"url": f"https://books.google.com/x/{i}"}, "s-live")[0] for i in range(2)]
    check_that("L-7d a live landing row with a larger cap (books.google.com) is not session-counted", not any(res), res)
    check_that("L-6i a promoted publisher left unmeasured_publisher_hosts (moved, not duplicated)",
               not {"www.tandfonline.com", "journals.sagepub.com"} & set(live.get("unmeasured_publisher_hosts") or []),
               live.get("unmeasured_publisher_hosts"))

# ------------------------------------------------------------------ owner_tool route (2026-12-08)
# rung 0 (example tests). Each pair: a row WITH owner_tool vs the same shape WITHOUT it; the asserted value is
# whether the tool text appears, recorded as a bool on both sides.
print("-- O: owner_tool routing (deny names it first; an allowed call gets a once-per-session notice)")
OWNER = "X:/owned/tool.py"
b = Box()
d, reason, _ = b.run(CHROME, {"url": "https://owned.example/patent/1"})
has_owner, pos_owner, pos_one = OWNER in reason, reason.find("0. this host has an owning tool"), reason.find("1. metadata")
check_that("O-1 a browser deny on an owner row names the tool, as item 0 before item 1",
           d and has_owner and -1 < pos_owner < pos_one, f"denied={d} has_owner={has_owner} pos0={pos_owner} pos1={pos_one}")
d2, reason2, _ = Box().run(CHROME, {"url": "https://landing.example/x"})
check_that("O-2 a deny on a row without owner_tool names no owning tool (negative control)",
           d2 and "owning tool" not in reason2, f"denied={d2} owning_in_text={'owning tool' in reason2}")
b = Box()
n1, dn1 = b.notice(WEBFETCH, {"url": "https://owned.example/patent/1"}, "s-own")
n2, dn2 = b.notice(WEBFETCH, {"url": "https://owned.example/patent/2"}, "s-own")
check_that("O-3 an allowed WebFetch to an owner row gets a notice naming the tool, and is not denied",
           (OWNER in n1) and not dn1, f"tool_in_notice={OWNER in n1} denied={dn1}")
rc2 = b.run_raw(json.dumps({"tool_name": WEBFETCH, "tool_input": {"url": "https://owned.example/patent/9"},
                            "session_id": "s-own"})).returncode
check_that("O-4 the owner notice does not repeat for the same host in the same session (the call still exits 0)",
           OWNER not in n2 and not dn2 and rc2 == 0, f"tool_in_second={OWNER in n2} denied={dn2} rc={rc2}")
n2b, _ = b.notice(WEBFETCH, {"url": "https://owned2.example/p/1"}, "s-own")
check_that("O-4b a SECOND owner host in the same session gets its own notice (budget keyed by host)",
           "X:/owned2/tool.py" in n2b, f"tool2_in_notice={'X:/owned2/tool.py' in n2b}")
n2c, _ = b.notice(WEBFETCH, {"url": "https://owned.example/patent/1"}, "s-own-other")
check_that("O-4c the same host in ANOTHER session is told again (budget keyed by session)",
           OWNER in n2c, f"tool_in_notice={OWNER in n2c}")
n2d, _ = b.notice(WEBFETCH, {"url": "https://sub.owned.example/patent/1"}, "s-own")
check_that("O-4d a subdomain of an already-noticed row shares that row's notice (keyed by the row's host)",
           OWNER not in n2d, f"tool_in_notice={OWNER in n2d}")
bm = Box()
nm, _ = bm.notice("Bash", {"command": "curl -s https://owned.example/a https://owned.example/b"}, "s-multi")
check_that("O-7 two URLs on the same owner host in one call print the notice once",
           nm.count(OWNER) == 1, f"count={nm.count(OWNER)}")
bd = Box()
dd, rdd, _ = bd.run("Bash", {"command": "curl -s https://owned.example/patent/1 https://banned.example/x"}, "s-sup")
nd, _ = bd.notice(WEBFETCH, {"url": "https://owned.example/patent/2"}, "s-sup")
check_that("O-8 a deny in the same call supersedes the owner notice and leaves its budget unspent",
           dd and OWNER in nd, f"denied={dd} later_notice={OWNER in nd}")
bc = Box()
cap_res = [bc.run(WEBFETCH, {"url": f"https://ownedcap.example/p/{i}"}, "s-cap-own") for i in range(3)]
check_that("O-9 small-cap owner row: allowed twice, the third call is denied with the owner tool as item 0",
           [r[0] for r in cap_res] == [False, False, True] and "X:/ownedcap/tool.py" in cap_res[2][1]
           and "0. this host has an owning tool" in cap_res[2][1],
           f"denied={[r[0] for r in cap_res]} item0={'0. this host has an owning tool' in cap_res[2][1]}")
ne, _ = Box().notice("Bash", {"command": "git commit -m \"see https://owned.example/patent/1\""}, "s-echo")
check_that("O-10 a shell call that only quotes an owner URL (no retrieval verb) gets no notice",
           OWNER not in ne, f"tool_in_notice={OWNER in ne}")
n3, _ = Box().notice("Bash", {"command": "python -c \"import urllib.request as u; u.urlopen('https://owned.example/patent/3')\""}, "s-own2")
check_that("O-5 a shell retrieval of an owner host gets the notice too (the surface the 2026-12-08 bypass used)",
           OWNER in n3, f"tool_in_notice={OWNER in n3}")
n4, _ = Box().notice(WEBFETCH, {"url": "https://landing5.example/x"}, "s-own3")
check_that("O-6 an allowed call to a row without owner_tool gets no owner notice (negative control)",
           "owning tool" not in n4, f"owning_in_notice={'owning tool' in n4}")
mutated = json.loads(json.dumps(POLICY))
for r in mutated["hosts"]:
    if r["host"] == "owned.example":
        r.pop("owner_tool")
n5, _ = Box(policy=mutated).notice(WEBFETCH, {"url": "https://owned.example/patent/1"}, "s-own4")
check_that("O-M the same call with owner_tool REMOVED from the row prints no owner notice (O-3 read the field)",
           OWNER not in n5 and "owning tool" not in n5, f"tool_in_notice={OWNER in n5}")
if live is not None:
    prow = guard.row_for("patents.google.com", live) or {}
    otext = guard.owner_tool(prow)
    if "<PATENTS_GRABBER>/pgb.py" in otext:   # public kit: only while the row still carries the shipped placeholder
        check_that("O-L the live patents.google.com row names pgb lookup", "pgb.py\" lookup" in otext,
                   f"owner_tool={otext[:80]!r}")
    else:
        print(f"note O-L skipped: the patents.google.com row no longer carries the shipped placeholder (adapted: owner_tool={otext[:60]!r})")
    # (the origin prints here whether the named tool exists on its machine; the public kit ships no such tool)

before = (LIVE_LOG.stat().st_size if LIVE_LOG.exists() else -1, LIVE_RECEIPTS.stat().st_size if LIVE_RECEIPTS.exists() else -1)
Box().run(WEBFETCH, {"url": "https://banned.example/x"})
after = (LIVE_LOG.stat().st_size if LIVE_LOG.exists() else -1, LIVE_RECEIPTS.stat().st_size if LIVE_RECEIPTS.exists() else -1)
check_that("I-1 the LIVE telemetry files were not written to by this suite", after == before, f"{before} -> {after}")

print()
if FAILS:
    print(f"{len(FAILS)} FAILURE(S):")
    for f in FAILS:
        print("  " + f)
    sys.exit(1)
print("ALL TESTS PASSED")
