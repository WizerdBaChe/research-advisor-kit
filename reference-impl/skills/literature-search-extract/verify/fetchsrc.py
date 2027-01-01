#!/usr/bin/env python3
r"""fetchsrc — the only sanctioned way a run writes sources/<name>.txt.

WHY THIS EXISTS. P4.5's citecheck proves a support span exists verbatim in
`sources/<name>.txt`. It never asked where that file came from — an executor who
typed the "retrieved text" from memory would pass the span check with a text it
wrote itself. That is the fabrication vector a university library's guide's golden rule
(逐一確認資料正確前絕不引用) points at, and no gate in this skill could see it.
This tool closes it by being the instrument that produces the file AND writes a
provenance manifest beside it (`sources/manifest.json`): url or path, host, route,
HTTP status, sha256, bytes, time, tool. citecheck's `provenance` check then rules on
the manifest; a text with no entry is what the check catches.

It is also the "instrument side" of rules/literature-access.md: it consults the
host policy BEFORE it fetches, prints host / route / status per source, treats a
challenge as a routing outcome, and never retries with another costume.

TWO THINGS IT REFUSES TO DO, by design:
  * fetch a host the policy bans, or with a surface the row does not list — it
    prints `HAND-TO-USER: <url>` and exits 3 (a licensed empty answer);
  * keep a licensed full text in the vault. A row with retention `excerpt` sends
    the full text to the SESSION SCRATCH and leaves only a manifest stub in the run;
    `excerpt` later derives sources/<name>.txt from the ledger's support spans
    (±WINDOW chars each). Nothing in the run folder is ever rewritten.

ROUTES (the manifest's `route` field):
  script          this tool fetched it over HTTP                — origin verifiable
  local_pdf       text extracted from a PDF on disk (pymupdf)   — origin = the file's sha256
  user_provided   a passage the USER handed over (`paste`)      — origin NOT verifiable:
                  citecheck WARNs and names it so a Licensed User can refute it;
                  FAIL in Mode 2, where no human is downstream to confirm
  hand_to_user    refused or challenged: a stub only, no text

Usage:
    python fetchsrc.py fetch   --run <dir> --url <u> --name <n> [--oa <licence note>] [--want <what the user should check if blocked>]
    python fetchsrc.py local   --run <dir> --pdf <path> --name <n> [--oa <licence note>] [--key <doi:…>] [--variant vor|preprint|si]
    python fetchsrc.py paste   --run <dir> --from <file> --name <n> [--origin <url>] [--oa <licence note>]
    python fetchsrc.py excerpt --run <dir> [--window 400]
    python fetchsrc.py status  --run <dir>   (also WRITES <run>/待你開啟清單.md: now-banned items, handed-back marks)
    python fetchsrc.py --selftest
`fetch` first prints `ALREADY HELD: ...` when a delivered run or a project table on this machine holds claims from the
same paper or the text of the same address (loop/holdings.py). It is a hint: the fetch goes on, the exit code does not
change, and the ids go into the manifest entry (`already_held`).
Exit: 0 written · 2 usage · 3 refused / challenged (HAND-TO-USER line printed too, because
PowerShell `*>` loses exit codes — ops/lessons.md L-081).
review-when: the policy schema changes; citecheck renames `source_text`; arXiv pacing changes.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                    # spannorm: the shared normal form, imported below
sys.path.insert(0, str(HERE.parent / "connectors"))
import access_policy  # noqa: E402  # pyright: ignore[reportMissingImports]  (resolved via the sys.path.insert above, at runtime)

TOOL = "fetchsrc/1"
TIMEOUT = 25
WINDOW = 400
_BASE_UA = "literature-search-extract-fetchsrc/1 (local, interactive)"
PACING_S = {"arxiv.org": 3.0, "export.arxiv.org": 3.0}
CHALLENGE_STATUS = {202, 401, 403, 407, 418, 429, 503}
CHALLENGE_MARKERS = ("cf-chl", "challenge-platform", "captcha", "just a moment", "radware", "anubis",
                     "proof-of-work", "botstopper", "access denied", "are you a robot", "verify you are human")
MAX_BYTES = 8_000_000
VARIANTS = ("vor", "preprint", "si")     # which version of a work a local PDF is; no field = vor (older entries)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def write_text_lf(p: Path, text: str) -> None:
    """Write a source text so the BYTES ON DISK are the bytes we hashed.

    Every payload this tool stores is hashed in memory (LF) and the manifest's sha256 is what
    citecheck's provenance check later compares the file against. `Path.write_text` opens in
    universal-newline text mode, so on Windows it silently turns every "\\n" into "\\r\\n" AFTER
    the hash was taken: the check then reads bytes nobody hashed and rules "edited after
    retrieval" on every multi-line source. `newline=""` writes the string through unchanged, so
    a run is byte-identical on Windows and POSIX. Never use write_text for a hashed payload.
    (a research round L8, 2026-09-12 — 12 of 12 multi-line sources FAILed provenance.)
    """
    with p.open("w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def scratch_root() -> Path:
    env = os.environ.get("LSE_FETCH_SCRATCH")
    if env:
        return Path(env)
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("TMPDIR") or "/tmp"
    return Path(base) / "Temp" / "lse-fetch"


# ---------------------------------------------------------------- manifest
def manifest_path(run: Path) -> Path:
    return run / "sources" / "manifest.json"


def load_manifest(run: Path) -> dict:
    p = manifest_path(run)
    if p.exists():
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(m, dict) and isinstance(m.get("entries"), dict):
                return m
        except Exception:                                # noqa: BLE001
            pass
    return {"schema": "lse-sources-manifest@1", "tool": TOOL, "entries": {}}


def save_manifest(run: Path, m: dict) -> None:
    (run / "sources").mkdir(parents=True, exist_ok=True)
    manifest_path(run).write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def run_counts(m: dict) -> tuple[dict, set]:
    """What THIS tool retrieved (manifest only). The cap check uses access_policy.run_usage(run) instead,
    which adds the calls any other script surface logged for the run (shared count, 2026-11-03 G10)."""
    return access_policy.manifest_counts(m["entries"])


# ---------------------------------------------------------------- text extraction
def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h[1-6]>|</tr>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    raw = re.sub(r"[ \t\r\f\v]+", " ", raw)
    raw = re.sub(r"\n\s*\n+", "\n\n", raw)
    return raw.strip()


def pdf_bytes_to_text(b: bytes) -> str:
    try:
        import fitz  # type: ignore
        doc = cast(Any, fitz.open(stream=b, filetype="pdf"))
        return "\n".join(p.get_text() for p in doc)
    except ImportError:
        from io import BytesIO
        from pypdf import PdfReader  # type: ignore
        r = PdfReader(BytesIO(b))
        return "\n".join((p.extract_text() or "") for p in r.pages)


def looks_challenged(status: int, body_head: str) -> bool:
    if status in CHALLENGE_STATUS:
        return True
    low = body_head.lower()
    return any(k in low for k in CHALLENGE_MARKERS)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib must not follow a redirect on its own: each hop is judged BEFORE it is requested."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401, ANN001
        return None


REDIRECT_CODES = (301, 302, 303, 307, 308)
MAX_HOPS = 5
CRLF = b"\r\n"  # named so f-string expressions hold no backslash (a SyntaxError before Python 3.12)


def _open_once(req):  # selftest swaps this for a canned opener
    return urllib.request.build_opener(_NoRedirect).open(req, timeout=TIMEOUT)


def _http_get(url: str) -> tuple[int, bytes, str, str]:
    """(status, body, content_type, final_url). Follows at most MAX_HOPS redirects itself and judges
    every hop's host against the policy BEFORE sending it: a DOI resolver that redirects to a banned
    publisher never gets that request sent (review 2026-11-07; before, urllib followed the redirect and
    the host was re-judged only after the bytes arrived). A refused hop returns (status, b"", "", hop url):
    the caller re-judges that url's host (QA 2026-09-11 F-3) and refuses with nothing stored."""
    pol = access_policy.load()
    for _ in range(MAX_HOPS + 1):
        if urllib.parse.urlsplit(url).scheme.lower() not in ("http", "https"):
            return 0, b"", "", url                       # NOT opened: file:, data:, ftp: (first url or any hop)
        host = access_policy.host_of(url)
        contact = access_policy.contact_for(host)   # per-host consent; the address comes from the env
        ua = f"{_BASE_UA} mailto:{contact}" if contact else _BASE_UA
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,application/pdf,application/json,text/plain,*/*"})
        try:
            with _open_once(req) as r:
                return r.status, r.read(MAX_BYTES), (r.headers.get("Content-Type") or ""), (r.url or url)
        except urllib.error.HTTPError as exc:
            loc = (exc.headers.get("Location") if exc.headers else None) if exc.code in REDIRECT_CODES else None
            if loc:
                nxt = urllib.parse.urljoin(url, loc)
                allowed, _, _ = access_policy.decide(access_policy.host_of(nxt), "script", pol)
                if not allowed:
                    return exc.code, b"", "", nxt        # NOT requested: the caller refuses it by host
                url = nxt
                continue
            try:
                body = exc.read(200_000)
            except Exception:                            # noqa: BLE001
                body = b""
            return exc.code, body, ((exc.headers.get("Content-Type") or "") if exc.headers else ""), (getattr(exc, "url", "") or url)
        except Exception as exc:                         # noqa: BLE001
            return 0, str(exc).encode("utf-8", "replace"), "", url
    return 0, f"more than {MAX_HOPS} redirects".encode(), "", url


HTTP_GET = _http_get   # selftest swaps this for a canned responder (3- or 4-tuple accepted)


def _get(url: str) -> tuple[int, bytes, str, str]:
    r = HTTP_GET(url)
    return (r[0], r[1], r[2], r[3]) if len(r) >= 4 else (r[0], r[1], r[2], url)


NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}")


def valid_name(name: str) -> bool:
    """A source name is one path segment: no separators, no `..`, no leading dot (QA 2026-09-11 F-2)."""
    return bool(name) and bool(NAME_RE.fullmatch(name)) and ".." not in name


def _pacing_path() -> Path:
    return scratch_root() / "pacing.json"


def _pace(host: str) -> None:
    """Per-host pacing state lives in scratch, never in the run's manifest (QA F-16)."""
    wait = PACING_S.get(host)
    if not wait:
        return
    p = _pacing_path()
    try:
        state = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:                                    # noqa: BLE001
        state = {}
    last = state.get(host)
    if last:
        delta = time.time() - float(last)
        if delta < wait:
            time.sleep(wait - delta)
    state[host] = time.time()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(state), encoding="utf-8")
    except Exception:                                    # noqa: BLE001
        pass


# ---------------------------------------------------------------- write paths
def _store(run: Path, m: dict, name: str, text: str, entry: dict, retention: str) -> str:
    """Write text per retention. Returns the entry status."""
    if not valid_name(name):
        raise ValueError(f"invalid source name {name!r}: one path segment [A-Za-z0-9._-], no '..'")
    # LF is a PROPERTY of a stored source, not an accident of where the text came from: a PDF
    # extractor that hands back "\r\n" would otherwise give the same document a different sha on a
    # different machine. Normalise at the door, hash after, write through unchanged (write_text_lf).
    # Same shape as tools/archdiag/index.mjs, which normalises at emission because its sha256 is a
    # freeze receipt; ~/.claude/.gitattributes §"receipt-stable regeneration assets" is the ruling.
    text = text.replace("\r\n", "\n")
    full_sha = sha256_bytes(text.encode("utf-8"))
    entry.update({"sha256_full": full_sha, "bytes": len(text.encode("utf-8")), "chars": len(text),
                  "retention_policy": retention, "fetched_at": now_iso(), "tool": TOOL})
    if retention == "full":
        p = run / "sources" / f"{name}.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        write_text_lf(p, text)
        entry.update({"retention_state": "full", "status": "written", "file": f"sources/{name}.txt",
                      "sha256_file": full_sha})
    else:
        # Keyed by the run's full path, not its basename: two runs named alike in different
        # sessions (`fetchrun` is a common pick) would otherwise share one scratch folder and
        # overwrite each other's pending-excerpt text (L-180 class). Readers use `scratch_path`.
        sd = scratch_root() / f"{run.name}-{sha256_bytes(str(run.resolve()).encode('utf-8'))[:10]}"
        sd.mkdir(parents=True, exist_ok=True)
        sp = sd / f"{name}.txt"
        write_text_lf(sp, text)
        entry.update({"retention_state": "pending-excerpt", "status": "scratch", "scratch_path": str(sp),
                      "file": f"sources/{name}.txt"})
    m["entries"][name] = entry
    save_manifest(run, m)
    return entry["status"]


HANDLIST = "待你開啟清單.md"   # the user's own list of blocked sources (user ruling 2026-11-30)
BANNED_CLASSES = ("agent_banned", "institutional_only")
PLACEHOLDER_WANT = "（派工者補上：要確認哪一段、哪個主張）"
OPEN_STATE, DONE_STATE = "狀態：待處理", "狀態：已交回"
# fixed user-facing sentences per refusal kind; the English policy reason is kept only as a quoted detail
KIND_ZH = {
    "policy": "程式依存取政策不能讀這個主機",
    "challenge": "網站回了 HTTP {status}（可能是機器人驗證，也可能是暫時故障或要登入），程式不得繞過；請你用瀏覽器開",
    "now-banned": "抓取當時政策允許，之後該主機被列為禁止；已取得的文字保留，但路徑不合規，承重主張要你開原頁確認",
}


def _md_safe(s: str) -> str:
    """URL/host text from a server or an argument, made inert inside <...> and `...` (review 13735ce0)."""
    return (s or "").replace("<", "%3C").replace(">", "%3E").replace("`", "%60").replace(" ", "%20").replace('"', "%22").replace("$", "%24").replace("\n", "")


def _handlist_head(run: Path) -> str:
    # a valid xi card: a run may live in the vault's literature/EvidenceRuns, where kv-lint KV-2 FAILs a card-less note
    return ("---\nxi: 1\n"
            f'what: "待你開啟清單 (blocked-source hand list) — evidence run {run.name}: sources the program may not read, for the user to open"\n'
            "tags: [literature-search-extract, evidence-run, hand-list]\n"
            f'aliases: ["待你開啟清單 {run.name}", "blocked sources {run.name}"]\n'
            f"date: {now_iso()[:10]}\nstatus: draft\nkind: literature\n"
            f'source: "literature-search-extract run {run.name}"\n'
            'verified: "generated by fetchsrc.py; items are refusals, not verified content"\n'
            'review-when: "-"\npromoted-to: "-"\n---\n\n'
            "# 待你開啟清單（被擋下的來源）\n\n"
            "程式依存取政策不能讀下面這些頁面，但頁面本身是公開或官方資料、內容需要讀。\n"
            "請你自己用瀏覽器開，只把支撐主張的段落逐字複製回來（含數字與單位），不用整頁。\n"
            "交回方式：把段落存成文字檔交給我，我用 `fetchsrc.py paste` 登錄為 user_provided"
            "（來源表會標示 [user-provided passage]）；交回後跑 `fetchsrc.py status`，該項會改成「已交回」。\n")


def handlist_add(run: Path, name: str, entry: dict, kind: str, detail: str = "", want: str = "") -> bool:
    """Add one blocked source to <run>/待你開啟清單.md; return False when its URL is already listed.

    WHY. A refusal used to surface only as a `HAND-TO-USER:` line on stdout, so a blocked official
    page reached the user only if the session remembered to pass it on, and a page fetched before
    its host was banned reached nobody. The list is written by the refusal path itself, so it exists
    whenever something was blocked (rules/capability-default-on.md). It is for the USER (Traditional
    Chinese): what the page is, why the program may not read it, what to look at, how to hand back.
    Only policy / challenge / now-banned refusals are listed; a transport error (404, 5xx, timeout)
    is not a page the user must open. A URL already listed keeps one entry, but a later --want
    replaces the placeholder.
    """
    p = run / HANDLIST
    url = _md_safe(entry.get("url") or entry.get("requested_url") or "")
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    if not old.startswith("---\nxi:"):           # no card (older build, truncated write): re-head, keep items
        old = _handlist_head(run) + ("\n## " + old.split("\n## ", 1)[1] if "\n## " in old else "")
    url_line = f"- 網址：<{url}>\n"
    if url and url_line in old:
        if want:
            i = old.index(url_line)
            j = old.find("\n## ", i)
            j = len(old) if j < 0 else j
            blk = old[i:j]
            if PLACEHOLDER_WANT in blk:
                write_text_lf(p, old[:i] + blk.replace(PLACEHOLDER_WANT, want.replace("\n", " "), 1) + old[j:])
        return False
    cls = entry.get("policy_class") or "-"
    basis = " ".join((entry.get("licence_basis") or "").split())
    if len(basis) > 240:                       # cut at a word boundary, never mid-URL
        basis = basis[:240].rsplit(" ", 1)[0] + " …"
    basis_label = "派工者所述" if entry.get("basis_from_caller") else "政策依據"
    detail = " ".join((detail or "").split())
    for tail in (". Hand the named document", " — a challenge is a routing signal"):
        detail = detail.split(tail, 1)[0]          # agent instructions never reach the user list
    detail = _md_safe(detail).replace("%20", " ")[:300]
    script = Path(__file__).resolve().as_posix()
    block = (f"\n## {name}\n"
             + url_line
             + f"- 為什麼擋：{KIND_ZH.get(kind, KIND_ZH['policy']).format(status=entry.get('http_status', '?'))}（主機 `{_md_safe(entry.get('host', '-'))}`，政策類別 `{cls}`）\n"
             + (f"- {basis_label}：{basis}\n" if basis else "")
             + (f"- 程式訊息（英文原文）：{detail}\n" if detail else "")
             + f"- 要看什麼：{(want or PLACEHOLDER_WANT).replace(chr(10), ' ')}\n"
             + f"- 交回後：`python -X utf8 \"{script}\" paste --run \"{run.as_posix()}\" --from <你的文字檔> --name {name[:115]}-user --origin \"{url}\"`\n"
             + f"- {OPEN_STATE}（{now_iso()[:10]} 列入）\n")
    run.mkdir(parents=True, exist_ok=True)
    write_text_lf(p, old + block)
    return True


def handlist_resolve(run: Path, m: dict) -> list:
    """Mark listed items 已交回 when the manifest holds a user_provided paste (origin_url) or a
    successful fetch from a host that is not banned, for the same URL. Returns the URLs newly marked."""
    p = run / HANDLIST
    if not p.exists():
        return []
    got = set()
    pol = access_policy.load()
    if pol is None:
        return []                                  # unreadable policy: never mark anything handed back
    for e in m["entries"].values():
        if e.get("route") == "user_provided" and e.get("origin_url"):
            got.add(_md_safe(e["origin_url"]))
        elif e.get("route") == "script" and e.get("status") in ("written", "scratch") and e.get("url"):
            row = access_policy.decide(e.get("host", ""), "script", pol, used_on_host=0, distinct_unlisted=0)[2]
            if row.get("class") not in BANNED_CLASSES + ("policy_unreadable",) and not row.get("policy_unreadable"):
                got.add(_md_safe(e["url"]))
    text, marked = p.read_text(encoding="utf-8"), []
    parts = text.split("\n## ")
    for k in range(1, len(parts)):
        blk = parts[k]
        for u in got:
            if f"- 網址：<{u}>\n" in blk and f"\n- {OPEN_STATE}" in blk:
                parts[k] = blk.replace(f"\n- {OPEN_STATE}（", f"\n- {DONE_STATE}（{now_iso()[:10]} 交回；", 1)
                marked.append(u)
                break
    if marked:
        write_text_lf(p, "\n## ".join(parts))
    return marked


def _handlist_try(fn, *args, **kw):
    """The list is a user convenience; a failure to write it never breaks the refusal contract (exit 3)."""
    try:
        return fn(*args, **kw)
    except Exception as exc:                   # encoding changed by an editor, file locked, disk full
        print(f"  user list NOT written: {type(exc).__name__}: {exc}")
        return None


def refuse(run: Path, m: dict, name: str, entry: dict, why: str, target: str, want: str = "",
           kind: str = "policy") -> int:
    """kind: policy | challenge | transport (transport errors are not listed for the user)."""
    entry.update({"route": "hand_to_user", "status": "refused", "reason": why, "fetched_at": now_iso(), "tool": TOOL})
    m["entries"][name] = entry
    save_manifest(run, m)
    print(f"HAND-TO-USER: {target} — {why}")
    print("  (not retrieved; record it in `gaps` as 'not retrieved, hand-to-user', never as 'not found')")
    if kind != "transport" and _handlist_try(handlist_add, run, name, entry, kind, why, want) is not None:
        print(f"  listed for the user in {(run / HANDLIST).as_posix()}")
    return 3


def _bad_name(name: str) -> int:
    print(f"invalid --name {name!r}: one path segment [A-Za-z0-9._-] (max 120 chars), no '..' — nothing written")
    return 2


def _runs_home() -> Path | None:
    """The evidence home as loop/runs.py resolves it; None when this machine names none."""
    env = os.environ.get("LSE_RUN_HOME")
    if env:
        return Path(env)
    try:
        sys.path.insert(0, str(HERE.parents[2] / "hooks" / "_lib"))
        import roots as hkroots  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        p = hkroots.path("NOTES_VAULT", "literature", "EvidenceRuns")
        return Path(p) if p else None
    except Exception:                                       # noqa: BLE001
        return None


def _run_path(name: str) -> Path:
    """`--run`: a path, or the bare id of a registered run, which stands in the evidence home and not in the current folder."""
    run = Path(name)
    if not run.is_absolute() and len(run.parts) == 1 and not run.exists():
        home = _runs_home()
        if home and (home / name).is_dir():
            return (home / name).resolve()
    return run.resolve()


def _no_run(run: Path) -> bool:
    """Said and True when `--run` names no run folder. A worker's brief names a new folder in its output folder
    (ops/20-dispatch.md §4a); in the evidence home, or under a parent that is not there, a new name is a typing error."""
    if run.is_dir() or not run.exists() and run.parent.is_dir() and not (run.parent / "index.json").exists():
        return False
    print(f"no such run folder: {run} — nothing stored (open one with loop/runs.py open)")
    return True


def already_held(url: str, run: Path) -> list[str]:
    """Say what this machine already holds from this address, and return its ids. Never a verdict and never a stop: the
    caller may need another page of the same paper. Whatever goes wrong here costs one stderr line, not the fetch."""
    try:
        folder = HERE.parent / "loop"
        sys.path.insert(0, str(folder))
        try:
            import holdings  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        finally:
            sys.path.remove(str(folder))
        hits, notes = holdings.have([url], exclude_run=run.name)
        if notes["unreadable"]:
            print(f"held check is not complete: {'; '.join(notes['unreadable'])}", file=sys.stderr)
        line = holdings.held_line(hits[0])
        if line:
            print(line)
            if hits[0]["claims"]:
                print(f"  read them first: python {(folder / 'holdings.py').as_posix()} show <claim id>; the word beside each count says how far it was checked")
        return [v["id"] for v in hits[0]["claims"]] or [f"{t['run']}/{t['file']}" for t in hits[0]["texts"]]
    except Exception as e:  # noqa: BLE001
        print(f"held check skipped: {type(e).__name__}: {e}", file=sys.stderr)
        return []


def cmd_fetch(a) -> int:
    if not valid_name(a.name):
        return _bad_name(a.name)
    run = _run_path(a.run)
    if _no_run(run):
        return 2
    held = already_held(a.url, run)          # before the policy: a page this tool may not fetch can still be answered here
    m = load_manifest(run)
    host = access_policy.host_of(a.url)
    pol = access_policy.load()
    per_host, unlisted = access_policy.run_usage(run)       # manifest + the run's host-calls.jsonl
    allowed, reason, row = access_policy.decide(host, "script", pol, used_on_host=per_host.get(host, 0),
                                                distinct_unlisted=len(unlisted - {host}))
    entry = {"name": a.name, "url": a.url, "host": host, "policy_row": "unlisted" if row.get("unlisted") else row.get("host"),
             "policy_class": row.get("class"), "licence_basis": a.oa or row.get("licence_basis", ""),
             "basis_from_caller": bool(a.oa), "policy_verified": row.get("verified", "")}
    if held:
        entry["already_held"] = held
    want = getattr(a, "want", "") or ""
    if not allowed:
        return refuse(run, m, a.name, entry, reason, a.url, want)
    _pace(host)
    status, body, ctype, final_url = _get(a.url)
    final_host = access_policy.host_of(final_url) or host
    if final_host != host:
        # the bytes came from another host: judge THAT host, with the counts it already carries (QA F-3)
        allowed, reason, row = access_policy.decide(final_host, "script", pol, used_on_host=per_host.get(final_host, 0),
                                                    distinct_unlisted=len(unlisted - {final_host}))
        entry.update({"requested_url": a.url, "requested_host": host, "url": final_url, "host": final_host,
                      "redirected": True, "policy_row": "unlisted" if row.get("unlisted") else row.get("host"),
                      "policy_class": row.get("class"), "licence_basis": a.oa or row.get("licence_basis", ""),
                      "policy_verified": row.get("verified", "")})
        if not allowed:
            body = b""       # the bytes are discarded, never stored
            return refuse(run, m, a.name, entry, f"redirected to {final_host}: {reason}", final_url, want)
        host = final_host
    head = body[:4000].decode("utf-8", "replace")
    entry.update({"route": "script", "http_status": status, "content_type": ctype[:80]})
    print(f"fetch {a.name}: host={host} route=script status={status} bytes={len(body)}"
          + (f" (redirected from {entry['requested_host']})" if entry.get("redirected") else ""))
    if status != 200 or looks_challenged(status, head):
        why = (f"HTTP {status}" + (" (challenge / bot management)" if looks_challenged(status, head) else "")
               + " — a challenge is a routing signal, not an obstacle: no retry with another User-Agent, cookie jar, "
                 "headless browser or logged-in profile")
        entry["challenge"] = looks_challenged(status, head)
        return refuse(run, m, a.name, entry, why, a.url, want,
                      kind="challenge" if entry["challenge"] else "transport")
    if "pdf" in ctype.lower() or body[:5] == b"%PDF-":
        text = pdf_bytes_to_text(body)
        entry["kind"] = "pdf"
    elif "html" in ctype.lower() or b"<html" in body[:2000].lower():
        text = html_to_text(body.decode("utf-8", "replace"))
        entry["kind"] = "html"
    else:
        text = body.decode("utf-8", "replace")
        entry["kind"] = "text"
    retention = "full" if a.oa else row.get("retention", "excerpt")
    st = _store(run, m, a.name, text, entry, retention)
    print(f"  {st}: {len(text):,} chars, retention={retention}"
          + (" (full text in scratch; run `fetchsrc.py excerpt` after the ledger exists)" if st == "scratch" else ""))
    return 0


def cmd_local(a) -> int:
    if not valid_name(a.name):
        return _bad_name(a.name)
    run = _run_path(a.run)
    if _no_run(run):
        return 2
    m = load_manifest(run)
    pdf = Path(a.pdf)
    if not pdf.exists():
        print(f"no such file: {pdf}")
        return 2
    b = pdf.read_bytes()
    text = pdf_bytes_to_text(b)
    entry = {"name": a.name, "path": str(pdf), "host": "", "route": "local_pdf", "kind": "pdf",
             "sha256_source_file": sha256_bytes(b), "policy_row": "n/a", "policy_class": "local",
             "licence_basis": a.oa or "user's own copy on disk (Zotero storage / local library); text is a working derivative"}
    if getattr(a, "key", ""):
        # identity key of the work this PDF is (loop/inbox.py ingest passes it): lets the dashboard
        # lift the source out of "missing full text" without re-reading the PDF
        entry["key"] = a.key
    variant = getattr(a, "variant", "") or ""
    if variant:
        # which version of the work this file is: vor (version of record) | preprint | si (supplementary
        # information). Recorded so a preprint or an SI is never read later as the version of record.
        if variant not in VARIANTS:
            print(f"invalid --variant {variant!r}: one of {', '.join(VARIANTS)}")
            return 2
        entry["variant"] = variant
    st = _store(run, m, a.name, text, entry, "full" if a.oa else "excerpt")
    print(f"local {a.name}: route=local_pdf sha256={entry['sha256_source_file'][:12]} chars={len(text):,} {st}")
    return 0


def cmd_paste(a) -> int:
    if not valid_name(a.name):
        return _bad_name(a.name)
    run = _run_path(a.run)
    if _no_run(run):
        return 2
    m = load_manifest(run)
    src = Path(getattr(a, "from"))
    if not src.exists():
        print(f"no such file: {src}")
        return 2
    text = src.read_text(encoding="utf-8", errors="replace")
    entry = {"name": a.name, "path": str(src), "host": access_policy.host_of(a.origin) if a.origin else "",
             "origin_url": a.origin or "", "route": "user_provided", "origin_verifiable": False,
             "policy_row": "n/a", "policy_class": "user_provided",
             "licence_basis": a.oa or "passage handed over by the user (a Licensed User); the agent did not retrieve it",
             "note": "origin is NOT machine-verifiable: citecheck WARNs (FAIL in Mode 2) and the deliverable's source list "
                     "prints [user-provided passage] so the user can refute it"}
    st = _store(run, m, a.name, text, entry, "full" if a.oa else "excerpt")
    print(f"paste {a.name}: route=user_provided (origin unverifiable) chars={len(text):,} {st}")
    return 0


# ---------------------------------------------------------------- excerpt (retention pass)
# The normal form is defined ONCE, in spannorm.py, and this pass imports it rather than
# re-implementing it. It used to be a hand-written char walk that was meant to match
# citecheck.norm() and measurably did not (3171 of 4000 random strings folded differently;
# 247 of those changed a hyphen ruling). What cuts the excerpt and what rules on the span
# must be the same function, or the cutter removes the text the gate then asks for.
from spannorm import norm_span, norm_with_map  # noqa: E402,F401  (re-exported for callers)


def ledger_spans_for(run: Path, name: str) -> list[str]:
    p = run / "ledger.jsonl"
    spans: list[str] = []
    if not p.exists():
        return spans
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        try:
            row = json.loads(line)
        except Exception:                                # noqa: BLE001
            continue
        ref = str(row.get("source_text") or "")
        if Path(ref).name == f"{name}.txt" and row.get("support_span"):
            spans.append(str(row["support_span"]))
    return spans


def excerpt_text(full: str, spans: list[str], window: int) -> tuple[str, int, list[str]]:
    ns, idx = norm_with_map(full)
    ranges: list[tuple[int, int]] = []
    missing: list[str] = []
    for sp in spans:
        q = norm_span(sp)
        pos = ns.find(q) if q else -1
        if pos < 0 or not idx:
            missing.append(sp)
            continue
        raw_a = idx[pos]
        raw_b = idx[min(pos + len(q) - 1, len(idx) - 1)] + 1
        ranges.append((max(0, raw_a - window), min(len(full), raw_b + window)))
    ranges.sort()
    merged: list[list[int]] = []
    for a_, b_ in ranges:
        if merged and a_ <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b_)
        else:
            merged.append([a_, b_])
    parts = [full[a_:b_] for a_, b_ in merged]
    return "\n[…]\n".join(parts), len(spans) - len(missing), missing


def _scratch_text(name: str, e: dict, sp: Path) -> str | None:
    """The scratch full text, or None when its bytes no longer match the sha256 recorded at fetch.
    A scratch folder keyed by run basename (before 2c5a4b9a) could be overwritten by another run of
    the same name; an excerpt cut from that text would carry the wrong document under the old sha."""
    raw = sp.read_bytes()
    want = e.get("sha256_full")
    if want and sha256_bytes(raw) != want:
        print(f"{name}: scratch copy changed since the fetch ({sp}: sha256 differs from the manifest; another "
              f"run may have overwritten it) — re-fetch, then run excerpt again; nothing written")
        return None
    return raw.decode("utf-8", errors="replace")


def cmd_excerpt(a) -> int:
    """Derive excerpt windows from the scratch full text. Re-derives an already-excerpted entry when the
    ledger now cites a different set of spans than the one recorded (`spans_cited`), or with --redo
    (QA 2026-09-11 F-11); the scratch copy must still exist for that."""
    run = _run_path(a.run)
    if _no_run(run):
        return 2
    m = load_manifest(run)
    redo = bool(getattr(a, "redo", False))
    done = 0
    for name, e in list(m["entries"].items()):
        if e.get("retention_policy") != "excerpt":
            continue
        state = e.get("retention_state")
        spans = ledger_spans_for(run, name)
        if state == "excerpt":
            stale = sorted(set(spans)) != sorted(set(e.get("spans_cited") or []))
            if not (redo or stale):
                continue
            sp = Path(e.get("scratch_path", ""))
            if not sp.exists():
                print(f"{name}: ledger spans changed since the excerpt was derived but the scratch copy is gone "
                      f"({sp}) — re-fetch, then run excerpt again; file left as is")
                continue
            full = _scratch_text(name, e, sp)
            if full is None:
                continue
            print(f"{name}: re-deriving ({'--redo' if redo else 'ledger spans changed'})")
        elif state == "pending-excerpt":
            sp = Path(e.get("scratch_path", ""))
            if not sp.exists():
                print(f"{name}: scratch copy missing ({sp}) — re-fetch; nothing written")
                continue
            full = _scratch_text(name, e, sp)
            if full is None:
                continue
        else:
            print(f"{name}: retention_state {state!r} — nothing to do")
            continue
        if not spans:
            print(f"{name}: no ledger row cites sources/{name}.txt yet — write the ledger first; nothing written")
            continue
        text, found, missing = excerpt_text(full, spans, a.window)
        p = run / "sources" / f"{name}.txt"
        write_text_lf(p, text)
        e.update({"retention_state": "excerpt", "status": "written", "spans_found": found, "spans_missing": missing,
                  "spans_cited": sorted(set(spans)), "window": a.window,
                  "sha256_file": sha256_bytes(text.encode("utf-8")), "excerpted_at": now_iso()})
        m["entries"][name] = e
        done += 1
        print(f"{name}: excerpt written — {found}/{len(spans)} spans, {len(text):,} chars"
              + (f"; MISSING spans: {[s[:40] for s in missing]}" if missing else ""))
    save_manifest(run, m)
    print(f"{done} file(s) excerpted")
    return 0


def cmd_status(a) -> int:
    run = _run_path(a.run)
    m = load_manifest(run)
    for name, e in m["entries"].items():
        print(f"{name:24} route={e.get('route', '-'):13} status={e.get('status', '-'):9} host={e.get('host', '-') or '-':28} "
              f"http={e.get('http_status', '-')} retention={e.get('retention_policy', '-')}/{e.get('retention_state', '-')}")
    per_host, unlisted = access_policy.run_usage(run)
    print(f"{len(m['entries'])} entries; per-host {per_host}; distinct unlisted hosts {sorted(unlisted)}")
    # a source fetched BEFORE its host was banned: the text is in hand but its route is now
    # non-compliant (rules/literature-access.md recovery) — it goes on the user's list too.
    # NOTE: status is a writer of the list (adds now-banned items, marks handed-back ones).
    pol = access_policy.load()
    now_banned = []
    for name, e in m["entries"].items():
        if e.get("route") != "script" or not e.get("host"):
            continue
        _ok, why, row = access_policy.decide(e["host"], "script", pol, used_on_host=0, distinct_unlisted=0)
        if row.get("class") in BANNED_CLASSES:
            now_banned.append(name)
            ent = dict(e, policy_class=row.get("class"), licence_basis=row.get("licence_basis", ""), basis_from_caller=False)
            listed = _handlist_try(handlist_add, run, name, ent, "now-banned", "") is not None
            print(f"NOW-BANNED {name:24} host={e['host']} class={row.get('class')}"
                  + (" — listed for the user" if listed else " — NOT listed (write failed)"))
    for u in _handlist_try(handlist_resolve, run, m) or []:
        print(f"HANDED-BACK {u} — marked 已交回 on the user list")
    if now_banned or (run / HANDLIST).exists():
        print(f"user list: {(run / HANDLIST).as_posix()}")
    return 0


# ---------------------------------------------------------------- selftest (two-sided, hermetic)
def selftest() -> int:
    import tempfile
    global HTTP_GET
    bad = 0

    def ok(label: str, cond: object, detail: str = "") -> None:
        nonlocal bad
        bad += 0 if cond else 1
        print(f"{'ok' if cond else 'BROKEN':9} {label}" + ("" if cond else f"   <- {detail}"))

    calls: list[str] = []
    canned = {
        # both bodies carry MORE THAN ONE paragraph on purpose: html_to_text then puts a real "\n" in the
        # stored text, which is what the platform's text-mode newline translation would corrupt. A
        # single-line fixture cannot see that defect (it was blind to it until 2026-09-12).
        "https://open.example/paper": (200, b"<html><body><p>We report a propagation length of 200 um at 780 nm for silver "
                                             b"films.</p><p>A second paragraph, so the stored text contains a newline."
                                             b"</p><script>x</script></body></html>", "text/html"),
        "https://landing.example/a1": (200, b"<html><p>Abstract: the film shows sub-nanometer roughness of 0.4 nm RMS " +
                                            b"in every sample measured.</p><p> " * 40 + b"</p></html>", "text/html"),
        "https://landing.example/a2": (200, b"<html><p>second</p></html>", "text/html"),
        "https://wall.example/x": (403, b"<html>Just a moment... cf-chl challenge-platform</html>", "text/html"),
        "https://nobody1.example/p": (200, b"<html><p>one</p></html>", "text/html"),
        "https://nobody2.example/p": (200, b"<html><p>two</p></html>", "text/html"),
        "https://nobody3.example/p": (200, b"<html><p>three</p></html>", "text/html"),
        "https://nobody4.example/p": (200, b"<html><p>four</p></html>", "text/html"),
        # a redirect the transport followed: the bytes come from the banned host (QA F-3)
        "https://open.example/redirect-me": (200, b"<html><p>licensed body</p></html>", "text/html",
                                             "https://banned.example/after-redirect"),
        "https://open.example/redirect-open": (200, b"<html><p>moved but still open</p></html>", "text/html",
                                               "https://www.open.example/moved"),
    }

    def fake_get(url: str):
        calls.append(url)
        return canned.get(url, (404, b"", "text/html"))

    with tempfile.TemporaryDirectory() as td:
        kept = os.environ.get("LSE_RUN_HOME"), os.getcwd()
        try:
            (Path(td) / "home" / "20260101_run").mkdir(parents=True)
            (Path(td) / "cwd" / "local").mkdir(parents=True)
            os.environ["LSE_RUN_HOME"] = str(Path(td) / "home")
            os.chdir(Path(td) / "cwd")
            ok("a bare run id is found in the evidence home", _run_path("20260101_run") == (Path(td) / "home" / "20260101_run").resolve())
            ok("a folder that stands here wins over the home", _run_path("local") == (Path(td) / "cwd" / "local").resolve())
            ok("an unknown bare name and a path stay relative to the current folder",
               _run_path("nope") == (Path(td) / "cwd" / "nope").resolve() and _run_path("sub/20260101_run") == (Path(td) / "cwd" / "sub" / "20260101_run").resolve())
        finally:
            os.chdir(kept[1])
            if kept[0] is None:
                os.environ.pop("LSE_RUN_HOME", None)
            else:
                os.environ["LSE_RUN_HOME"] = kept[0]

    pol = {"schema": "literature-host-policy@1",
           "unlisted_default": {"class": "unlisted", "agent_surfaces": ["script", "webfetch"], "max_per_run": 1,
                                "retention": "excerpt", "run_cap_distinct_unlisted_hosts": 3},
           "hosts": [{"host": "open.example", "class": "open", "agent_surfaces": ["script", "webfetch"], "max_per_run": 5, "retention": "full"},
                     {"host": "landing.example", "class": "landing_page", "agent_surfaces": ["script", "webfetch"], "max_per_run": 1, "retention": "excerpt"},
                     {"host": "wall.example", "class": "landing_page", "agent_surfaces": ["script", "webfetch"], "max_per_run": 3, "retention": "excerpt"},
                     {"host": "banned.example", "class": "agent_banned", "agent_surfaces": [], "max_per_run": 0, "retention": "excerpt",
                      "licence_basis": "ToU forbids intelligent agents"}]}
    with tempfile.TemporaryDirectory(prefix="fetchsrc-selftest-") as tmp:
        tmpp = Path(tmp)
        (tmpp / "policy.json").write_text(json.dumps(pol), encoding="utf-8")
        os.environ["LSE_HOST_POLICY"] = str(tmpp / "policy.json")
        os.environ["LSE_FETCH_SCRATCH"] = str(tmpp / "scratch")
        real_registry = os.environ.get("LSE_HOLDINGS"), os.environ.pop("LSE_RUN_HOME", None)
        store = tmpp / "held"
        store.mkdir()
        (tmpp / "holdings.json").write_text(json.dumps({"schema": "lse-holdings/1", "stores": [
            {"name": "ev", "adapter": "evidence_runs", "path": str(store), "owner": "selftest"}]}), encoding="utf-8")
        os.environ["LSE_HOLDINGS"] = str(tmpp / "holdings.json")
        run = tmpp / "20260911_selftest"
        (run / "sources").mkdir(parents=True)
        HTTP_GET = fake_get
        try:
            class A:  # minimal argparse stand-in
                def __init__(self, **kw): self.__dict__.update(kw)

            # 1 banned host: refused, no HTTP call
            n0 = len(calls)
            rc = cmd_fetch(A(run=str(run), url="https://banned.example/doc", name="banned", oa=""))
            ok("must-REFUSE banned host (exit 3, zero HTTP calls)", rc == 3 and len(calls) == n0, f"rc={rc} calls={len(calls) - n0}")
            m = load_manifest(run)
            ok("must-RECORD refusal as hand_to_user stub", m["entries"].get("banned", {}).get("route") == "hand_to_user")
            hl = run / HANDLIST
            hl_text = hl.read_text(encoding="utf-8") if hl.exists() else ""
            ok("must-LIST a refused source for the user (待你開啟清單.md, URL + class + paste command)",
               "<https://banned.example/doc>" in hl_text and "`agent_banned`" in hl_text and "fetchsrc.py paste" in hl_text,
               f"exists={hl.exists()} text={hl_text[:120]!r}")
            cmd_fetch(A(run=str(run), url="https://banned.example/doc", name="banned_again", oa="", want="Table 2"))
            hl_text2 = hl.read_text(encoding="utf-8")
            ok("must-NOT duplicate a URL already on the user list",
               hl_text2.count("<https://banned.example/doc>") == 1, f"count={hl_text2.count('<https://banned.example/doc>')}")
            cmd_fetch(A(run=str(run), url="https://banned.example/other", name="banned_want", oa="", want="Table 2 的傳播長度"))
            ok("must-CARRY --want into the list entry", "Table 2 的傳播長度" in hl.read_text(encoding="utf-8"))
            # review 13735ce0: per-entry paste command, card, want-replace, transport not listed, hand-back marked
            blk = hl.read_text(encoding="utf-8").split("\n## banned\n", 1)[-1].split("\n## ", 1)[0]
            ok("must-GIVE each entry its own paste command with --origin",
               "--name banned-user --origin \"https://banned.example/doc\"" in blk, f"blk={blk[:200]!r}")
            ok("must-REPLACE the want placeholder when the same URL is refused again with --want",
               "Table 2" in blk and PLACEHOLDER_WANT not in blk, f"blk={blk[:200]!r}")
            try:
                sys.path.insert(0, str(Path.home() / ".claude" / "tools" / "cross-index"))
                import xi_cards
                card = xi_cards.extract_card(hl.read_text(encoding="utf-8"))
                ok("must-CARRY a valid xi card (kv-lint KV-2 in a vault-homed run)",
                   card.get("kind") == "card", f"card={str(card)[:160]}")
            except ImportError:
                print("skip      xi_cards not importable here: card check not run")
            n_before = hl.read_text(encoding="utf-8").count("\n## ")
            rc404 = cmd_fetch(A(run=str(run), url="https://open.example/missing", name="gone", oa=""))
            ok("must-NOT list a transport error (HTTP 404) for the user",
               rc404 == 3 and hl.read_text(encoding="utf-8").count("\n## ") == n_before)
            src = tmpp / "pasted_banned.txt"
            src.write_text("a passage the user copied", encoding="utf-8")
            cmd_paste(A(run=str(run), name="banned-user", oa="", origin="https://banned.example/doc", **{"from": str(src)}))
            cmd_status(A(run=str(run)))
            blk = hl.read_text(encoding="utf-8").split("\n## banned\n", 1)[-1].split("\n## ", 1)[0]
            other = hl.read_text(encoding="utf-8").split("\n## banned_want\n", 1)[-1].split("\n## ", 1)[0]
            ok("must-MARK an item handed back (paste --origin) and only that item",
               DONE_STATE in blk and OPEN_STATE in other, f"blk={blk[-80:]!r}")
            # 2 open host: full text written + manifest sha
            rc = cmd_fetch(A(run=str(run), url="https://open.example/paper", name="open", oa=""))
            m = load_manifest(run)
            e = m["entries"].get("open", {})
            f = run / "sources" / "open.txt"
            ok("must-WRITE open host full text", rc == 0 and f.exists() and "propagation length of 200 um" in f.read_text(encoding="utf-8"))
            # 2b a source fetched while its host was open, then the host is banned: status lists it
            cmd_status(A(run=str(run)))
            before = hl.read_text(encoding="utf-8").count("\n## open\n")
            pol_banned = json.loads(json.dumps(pol))
            for r in pol_banned["hosts"]:
                if r["host"] == "open.example":
                    r.update({"class": "agent_banned", "agent_surfaces": [], "max_per_run": 0,
                              "licence_basis": "terms read later: no robots"})
            (tmpp / "policy.json").write_text(json.dumps(pol_banned), encoding="utf-8")
            try:
                cmd_status(A(run=str(run)))
                cmd_status(A(run=str(run)))
            finally:
                (tmpp / "policy.json").write_text(json.dumps(pol), encoding="utf-8")
            after = hl.read_text(encoding="utf-8").count("\n## open\n")
            ok("must-LIST a source whose host was banned after the fetch (once), and not while the host is open",
               before == 0 and after == 1, f"before={before} after={after}")
            oblk = hl.read_text(encoding="utf-8").split("\n## open\n", 1)[-1].split("\n## ", 1)[0]
            ok("must-NOT mark a fetch from a now-banned host as handed back",
               f"- {OPEN_STATE}" in oblk and DONE_STATE not in oblk, f"oblk={oblk[-80:]!r}")
            ok("must-STRIP script tags", "x" != f.read_text(encoding="utf-8").strip()[-1] and "<script>" not in f.read_text(encoding="utf-8"))
            ok("must-RECORD sha256 matching the file", e.get("sha256_file") == sha256_bytes(f.read_bytes()) and e.get("route") == "script")
            # the manifest hash is a hash of BYTES ON DISK: assert against read_bytes(), never read_text()
            # (read_text folds CRLF back to LF and would hide the defect). A text with no newline cannot
            # exercise this, hence the multi-paragraph fixture above.
            raw = f.read_bytes()
            n_crlf = raw.count(b"\r\n")
            ok("must-STORE the text with the newline it was hashed with (no platform CRLF translation)",
               b"\n" in raw and n_crlf == 0, f"{n_crlf} CRLF in {f.name}")
            # 3 landing (excerpt) host: scratch only, no file in the run
            rc = cmd_fetch(A(run=str(run), url="https://landing.example/a1", name="landing", oa=""))
            m = load_manifest(run)
            e = m["entries"].get("landing", {})
            ok("must-NOT write licensed full text into the run folder", rc == 0 and not (run / "sources" / "landing.txt").exists())
            ok("must-KEEP full text in scratch with pending-excerpt state",
               e.get("retention_state") == "pending-excerpt" and Path(e.get("scratch_path", "")).exists())
            sraw = Path(e.get("scratch_path", "")).read_bytes()
            ok("must-RECORD sha256_full matching the scratch bytes (feedback-loop.md: sha256_full proves the "
               "excerpt came from that text)", b"\n" in sraw and e.get("sha256_full") == sha256_bytes(sraw),
               f"{sraw.count(CRLF)} CRLF in scratch")
            # 4 max_per_run on landing host
            rc = cmd_fetch(A(run=str(run), url="https://landing.example/a2", name="landing2", oa=""))
            ok("must-REFUSE second document on a max_per_run 1 host", rc == 3)
            # 4b shared count (G10): a call another script surface logged for THIS run counts against fetchsrc
            runx, runy = tmpp / "20261103_shared_x", tmpp / "20261103_shared_y"
            for r_ in (runx, runy):
                (r_ / "sources").mkdir(parents=True)
            access_policy.gate("https://landing.example/other-script", runx, "script", access_policy.load(), record=True)
            n0 = len(calls)
            rc = cmd_fetch(A(run=str(runx), url="https://landing.example/a2", name="shared", oa=""))
            ok("must-REFUSE a fetch when a plain script already used the host's cap in the same run (shared count; "
               "zero HTTP calls)", rc == 3 and len(calls) == n0, f"rc={rc} calls={len(calls) - n0}")
            rc = cmd_fetch(A(run=str(runy), url="https://landing.example/a2", name="shared", oa=""))
            ok("must-ALLOW the same fetch in a run with no logged script call (negative control)", rc == 0, f"rc={rc}")
            # 4c two runs with the same folder name in different parents: separate scratch files
            runp, runq = tmpp / "p" / "fetchrun", tmpp / "q" / "fetchrun"
            for r_ in (runp, runq):
                (r_ / "sources").mkdir(parents=True)
            cmd_fetch(A(run=str(runp), url="https://landing.example/a1", name="same", oa=""))
            cmd_fetch(A(run=str(runq), url="https://landing.example/a1", name="same", oa=""))
            sp_p = load_manifest(runp)["entries"]["same"].get("scratch_path", "")
            sp_q = load_manifest(runq)["entries"]["same"].get("scratch_path", "")
            ok("must-SEPARATE scratch text of two runs that share a folder name",
               bool(sp_p) and bool(sp_q) and sp_p != sp_q and Path(sp_p).exists() and Path(sp_q).exists(),
               f"{sp_p} | {sp_q}")
            # 4d a scratch copy overwritten after the fetch is refused by excerpt; an intact one is excerpted
            for r_ in (runp, runq):
                (r_ / "ledger.jsonl").write_text(json.dumps({"claim_id": "C1", "claim": "roughness", "source_id": "x",
                    "cite_as": "x", "locator": "p.1", "access_tag": "partial",
                    "support_span": "sub-nanometer roughness of 0.4 nm RMS", "source_text": "sources/same.txt"}) + "\n",
                    encoding="utf-8")
            if sp_p:
                Path(sp_p).write_text("another run's document with sub-nanometer roughness of 0.4 nm RMS\n", encoding="utf-8")
            cmd_excerpt(A(run=str(runp), window=30))
            cmd_excerpt(A(run=str(runq), window=30))
            st_p = load_manifest(runp)["entries"]["same"].get("retention_state")
            st_q = load_manifest(runq)["entries"]["same"].get("retention_state")
            ok("must-REFUSE to excerpt a scratch copy whose bytes changed since the fetch",
               st_p == "pending-excerpt" and not (runp / "sources" / "same.txt").exists(), f"state={st_p}")
            ok("must-EXCERPT an intact scratch copy (negative control)", st_q == "excerpt", f"state={st_q}")
            # 5 challenge: exit 3, exactly one call, no retry
            n0 = len(calls)
            rc = cmd_fetch(A(run=str(run), url="https://wall.example/x", name="wall", oa=""))
            m = load_manifest(run)
            ok("must-STOP on a challenge (exit 3, ONE call, no retry)", rc == 3 and len(calls) - n0 == 1
               and m["entries"]["wall"].get("challenge") is True, f"rc={rc} calls={len(calls) - n0}")
            # 6 unlisted cap: 3 distinct allowed, 4th refused
            rcs = [cmd_fetch(A(run=str(run), url=f"https://nobody{i}.example/p", name=f"nb{i}", oa="")) for i in (1, 2, 3)]
            rc4 = cmd_fetch(A(run=str(run), url="https://nobody4.example/p", name="nb4", oa=""))
            ok("must-ALLOW three distinct unlisted hosts, REFUSE the fourth", rcs == [0, 0, 0] and rc4 == 3, f"{rcs} {rc4}")
            # 6b QA F-2: a --name that is not one path segment is refused before anything is written
            outside = tmpp / "outside_run_marker.txt"
            rc = cmd_fetch(A(run=str(run), url="https://open.example/paper", name="../../outside_run_marker", oa=""))
            ok("must-REFUSE a traversal --name (exit 2, nothing written outside the run)", rc == 2 and not outside.exists(), f"rc={rc}")
            rc = cmd_fetch(A(run=str(run), url="https://open.example/paper", name="a/b", oa=""))
            ok("must-REFUSE a --name with a separator", rc == 2)
            # 6c QA F-3: a redirect onto a banned host is judged on the FINAL host; the bytes are not stored
            rc = cmd_fetch(A(run=str(run), url="https://open.example/redirect-me", name="redir", oa=""))
            m = load_manifest(run)
            e = m["entries"].get("redir", {})
            ok("must-REFUSE bytes that arrived from a banned host after a redirect (final host judged)",
               rc == 3 and e.get("route") == "hand_to_user" and e.get("host") == "banned.example"
               and e.get("redirected") is True and not (run / "sources" / "redir.txt").exists(), f"rc={rc} host={e.get('host')}")
            rc = cmd_fetch(A(run=str(run), url="https://open.example/redirect-open", name="redir2", oa=""))
            m = load_manifest(run)
            e = m["entries"].get("redir2", {})
            ok("must-ALLOW a redirect that stays on an open host and record the final URL",
               rc == 0 and e.get("host") == "www.open.example" and e.get("url") == "https://www.open.example/moved", f"rc={rc} {e.get('url')}")
            ok("must-KEEP pacing state out of the manifest (QA F-16)", "_last_fetch" not in m)
            # 6d review 2026-11-07: the TRANSPORT judges each redirect hop before sending it
            global _open_once
            opened: list[str] = []

            class _Resp:
                def __init__(self, u): self.status, self.url, self.headers = 200, u, {"Content-Type": "text/html"}
                def read(self, n=-1): return b"<html><p>open body</p></html>"
                def __enter__(self): return self
                def __exit__(self, *e): return False

            hops = {"https://doi.example/a": "https://banned.example/paper", "https://doi.example/b": "/moved",
                    "https://open.example/moved": None, "https://doi.example/c": "file:///etc/hosts"}

            def fake_open(req):
                u = req.full_url
                opened.append(u)
                to = hops.get(u.replace("https://open.example/b", "https://doi.example/b"))
                if u == "https://doi.example/b":
                    raise urllib.error.HTTPError(u, 302, "Found", cast(Any, {"Location": "https://open.example/moved"}), None)
                if to:
                    raise urllib.error.HTTPError(u, 302, "Found", cast(Any, {"Location": to}), None)
                return _Resp(u)

            prev_open = _open_once
            _open_once = fake_open
            try:
                st, body, _, fin = _http_get("https://doi.example/a")
                ok("must-NOT-SEND a redirect hop to a banned host (resolver -> publisher)",
                   "https://banned.example/paper" not in opened and fin == "https://banned.example/paper" and body == b"",
                   f"opened={opened} final={fin}")
                opened.clear()
                st, body, _, fin = _http_get("https://doi.example/b")
                ok("must-FOLLOW a redirect hop to an open host and return its bytes",
                   opened == ["https://doi.example/b", "https://open.example/moved"] and st == 200 and b"open body" in body,
                   f"opened={opened} status={st}")
                opened.clear()
                st, body, _, fin = _http_get("https://doi.example/c")
                ok("must-NOT-OPEN a redirect hop to a non-http scheme (file:, data:)",
                   opened == ["https://doi.example/c"] and fin == "file:///etc/hosts" and body == b"",
                   f"opened={opened} final={fin}")
                opened.clear()
                st, body, _, fin = _http_get("file:///etc/hosts")
                ok("must-NOT-OPEN a first url with a non-http scheme", opened == [] and st == 0 and body == b"",
                   f"opened={opened} status={st}")
            finally:
                _open_once = prev_open
            # 7 excerpt: ledger span -> window; full text gone from the run, span present
            ledger = run / "ledger.jsonl"
            ledger.write_text(json.dumps({"claim_id": "C1", "claim": "roughness 0.4 nm RMS", "source_id": "10.1000/x",
                                          "cite_as": "Park 2022", "locator": "p.2", "access_tag": "partial",
                                          "support_span": "sub-nanometer roughness of 0.4 nm RMS",
                                          "source_text": "sources/landing.txt"}) + "\n", encoding="utf-8")
            rc = cmd_excerpt(A(run=str(run), window=30))
            m = load_manifest(run)
            e = m["entries"]["landing"]
            txt = (run / "sources" / "landing.txt").read_text(encoding="utf-8")
            ok("must-DERIVE excerpt containing the span", rc == 0 and "sub-nanometer roughness of 0.4 nm RMS" in txt)
            ok("must-SHRINK to windows (not the full text)", len(txt) < len(Path(e["scratch_path"]).read_text(encoding="utf-8")) // 2,
               f"{len(txt)} chars")
            xraw = (run / "sources" / "landing.txt").read_bytes()
            ok("must-RECORD excerpt state + sha", e.get("retention_state") == "excerpt" and e.get("sha256_file") == sha256_bytes(xraw))
            ok("must-WRITE the excerpt with the newline it was hashed with (no CRLF translation)",
               b"\n" in xraw and xraw.count(b"\r\n") == 0, f"{xraw.count(CRLF)} CRLF in landing.txt")
            # 7b QA F-11: a second ledger row citing a new span in the same source re-derives the excerpt
            rc = cmd_excerpt(A(run=str(run), window=30))
            ok("must-SKIP an excerpt whose ledger spans are unchanged", rc == 0 and
               (run / "sources" / "landing.txt").read_text(encoding="utf-8") == txt)
            with ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"claim_id": "C2", "claim": "every sample", "source_id": "10.1000/x", "cite_as": "Park 2022",
                                     "locator": "p.2", "access_tag": "partial", "support_span": "in every sample measured",
                                     "source_text": "sources/landing.txt"}) + "\n")
            rc = cmd_excerpt(A(run=str(run), window=30))
            m = load_manifest(run)
            txt2 = (run / "sources" / "landing.txt").read_text(encoding="utf-8")
            ok("must-RE-DERIVE when the ledger cites a new span in an already-excerpted source",
               rc == 0 and "in every sample measured" in txt2 and len(m["entries"]["landing"].get("spans_cited") or []) == 2, f"rc={rc}")
            # 8 excerpt map correctness on hyphenation / whitespace
            full = "The propa-\n  gation   length\nwas 200 um. " + "pad " * 50
            text, found, missing = excerpt_text(full, ["propagation length was 200 um"], 5)
            ok("must-LOCATE a span across hyphenation + collapsed whitespace", found == 1 and "200 um" in text, f"{found} {missing}")
            text, found, missing = excerpt_text(full, ["propagation length was 900 um"], 5)
            ok("must-REPORT a span the text does not contain", found == 0 and missing, f"{found}")
            # 8b a research round 2026-09-12: a lone "-" cell means "not reported" — it is data, not
            # hyphenation. Dropping it wherever it preceded a newline cut an excerpt that no
            # longer carried the span citecheck then demanded to find in it.
            tbl = ("Current work\nMeasured Multi-tip taper\n1550 nm\n-1.50 dB \n- \n- \nCurrent work\n" + "pad " * 50)
            text, found, missing = excerpt_text(tbl, ["Measured Multi-tip taper 1550 nm -1.50 dB - -"], 5)
            ok("must-LOCATE a span ending in two '- -' not-reported cells", found == 1 and not missing, f"{found} {missing}")
            text, found, missing = excerpt_text(tbl, ["-1.50 dB - x"], 5)
            ok("must-REPORT a '- -' span the text does not carry (the rule stayed narrow)", found == 0 and missing, f"{found}")
            import citecheck as _cc
            import spannorm
            # The cutter and the gate must not merely agree — they must BE the same function.
            # Equality over fixtures is what used to be asserted here, and it passed while the two
            # implementations disagreed on 3171 of 4000 random strings (spannorm.py header).
            ok("must-USE the one shared normal form, not a copy that agrees on the fixtures",
               norm_with_map is spannorm.norm_with_map and _cc.norm is spannorm.norm,
               "fetchsrc or citecheck has its own normalizer again")
            _rule = spannorm.selfcheck()
            ok("must-HOLD the normal form's own properties (spannorm.selfcheck)", not _rule, f"{_rule}")
            text, found, missing = excerpt_text("on wafer-\nscale high-density arrays here " + "pad " * 50,
                                                ["wafer-scale high-density arrays"], 5)
            ok("must-LOCATE a span whose compound was split at its own hyphen", found == 1 and not missing,
               f"{found} {missing}")
            # 9 paste: origin unverifiable flagged
            (tmpp / "p.txt").write_text("the user pasted this passage " * 30, encoding="utf-8")
            a = A(run=str(run), name="pasted", oa="", origin="")
            setattr(a, "from", str(tmpp / "p.txt"))
            rc = cmd_paste(a)
            m = load_manifest(run)
            ok("must-MARK paste as user_provided / origin_verifiable false",
               rc == 0 and m["entries"]["pasted"].get("route") == "user_provided" and m["entries"]["pasted"].get("origin_verifiable") is False)
            # 9b a producer that hands back CRLF (a PDF extractor on Windows) must not change the
            # document's identity: the store normalises at the door, so the sha is platform-free
            crlf_entry = {"name": "crlfsrc", "route": "local_pdf", "host": "", "policy_row": "n/a"}
            _store(run, m, "crlfsrc", "line one\r\nline two\r\n", crlf_entry, "full")
            m = load_manifest(run)
            craw = (run / "sources" / "crlfsrc.txt").read_bytes()
            ok("must-NORMALISE a CRLF-bearing producer text to LF before hashing it",
               craw == b"line one\nline two\n" and m["entries"]["crlfsrc"]["sha256_file"] == sha256_bytes(craw),
               f"{craw!r}")
            # 10 local pdf (only if a PDF library is present)
            try:
                import fitz  # type: ignore
                doc = fitz.open()
                page = doc.new_page()
                page.insert_text((72, 72), "A tiny PDF with a value of 42 nm here.")
                pdfp = tmpp / "t.pdf"
                doc.save(str(pdfp))
                rc = cmd_local(A(run=str(run), pdf=str(pdfp), name="tiny", oa="yes"))
                m = load_manifest(run)
                ok("must-EXTRACT a local PDF and record its sha256", rc == 0 and (run / "sources" / "tiny.txt").exists()
                   and "42 nm" in (run / "sources" / "tiny.txt").read_text(encoding="utf-8")
                   and m["entries"]["tiny"].get("sha256_source_file") == sha256_bytes(pdfp.read_bytes()))
                ok("must-NOT invent a variant when none is passed (older callers; absent = version of record)",
                   "variant" not in m["entries"]["tiny"])
                rc = cmd_local(A(run=str(run), pdf=str(pdfp), name="tiny_pre", oa="yes", variant="preprint"))
                rc_bad = cmd_local(A(run=str(run), pdf=str(pdfp), name="tiny_bad", oa="yes", variant="postprint"))
                m = load_manifest(run)
                ok("must-RECORD the variant of a local PDF (preprint) and refuse an unknown one",
                   rc == 0 and m["entries"]["tiny_pre"].get("variant") == "preprint" and rc_bad == 2
                   and "tiny_bad" not in m["entries"], f"rc={rc} bad={rc_bad}")
            except ImportError:
                print("skip      local-pdf case (pymupdf not installed)")
            # 11 a run folder without sources/ is a run; a path without a run folder is a typing error
            bare = tmpp / "20260912_bare"
            bare.mkdir()
            rc = cmd_fetch(A(run=str(bare), url="https://open.example/paper", name="first", oa=""))
            ok("must-FETCH into a run that has no sources/ folder yet", rc == 0 and (bare / "sources" / "first.txt").exists(), f"rc={rc}")
            n0 = len(calls)
            home = tmpp / "home"
            home.mkdir()
            (home / "index.json").write_text("{}", encoding="utf-8")
            (tmpp / "a_file").write_text("x", encoding="utf-8")
            rc = cmd_fetch(A(run=str(tmpp / "a_file"), url="https://open.example/paper", name="first", oa=""))
            ok("must-REFUSE a file given as the run folder (exit 2, no HTTP call)", rc == 2 and len(calls) == n0, f"rc={rc}")
            for where, gone in (("in the evidence home", home / "no-such-run"), ("under a folder that does not exist", tmpp / "nowhere" / "run")):
                rc = cmd_fetch(A(run=str(gone), url="https://open.example/paper", name="first", oa=""))
                ok(f"must-REFUSE a new run folder {where} (exit 2, no HTTP call, nothing made)",
                   rc == 2 and len(calls) == n0 and not gone.exists(), f"rc={rc}")
            worker = tmpp / "fetchrun"
            rc = cmd_fetch(A(run=str(worker), url="https://open.example/paper", name="first", oa=""))
            ok("must-MAKE the run folder a worker's brief names in its own output folder", rc == 0 and (worker / "sources" / "first.txt").exists(), f"rc={rc}")
            handed = tmpp / "20260912_handed"
            handed.mkdir()
            (tmpp / "passage.txt").write_text("a passage " * 30, encoding="utf-8")
            rc = cmd_paste(A(run=str(handed), **{"from": str(tmpp / "passage.txt")}, name="p", origin="", oa="CC BY"))
            gone = tmpp / "nowhere" / "run"
            said = [cmd_paste(A(run=str(gone), **{"from": str(tmpp / "passage.txt")}, name="p", origin="", oa="CC BY")),
                    cmd_local(A(run=str(gone), pdf=str(tmpp / "passage.txt"), name="p", oa="CC BY", key="", variant="")), cmd_excerpt(A(run=str(gone), window=0, redo=False))]
            ok("must-REFUSE a mistyped run folder in paste, local and excerpt too (exit 2, nothing made)", said == [2, 2, 2] and not gone.parent.exists(), f"rc={said}")
            ok("must-STORE a whole open passage in a run that has no sources/ folder yet", rc == 0 and (handed / "sources" / "p.txt").exists(), f"rc={rc}")

            # 12 a paper already held is named, and nothing else about the fetch changes
            import contextlib
            import io

            def said_by(url: str, name: str, into: Path) -> tuple[int, str, str, dict]:
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = cmd_fetch(A(run=str(into), url=url, name=name, oa=""))
                return rc, out.getvalue(), err.getvalue(), load_manifest(into)["entries"][name]

            page = "https://open.example/doi/10.1364/oe.25.013035"
            canned[page] = canned["https://open.example/paper"]
            into = tmpp / "20261222_held"
            into.mkdir()
            rc0, out0, err0, e0 = said_by(page, "before", into)
            ok("must-NOT say a word about a paper nobody holds", rc0 == 0 and "HELD" not in out0 and not err0 and "already_held" not in e0, f"{out0!r} {err0!r}")
            d = store / "20260101_old"
            d.mkdir()
            row = {"claim_id": "C1", "claim": "The loss is 1.4 dB.", "source_id": "10.1364/oe.25.013035", "cite_as": "Xu 2023", "access_tag": "full"}
            (d / "run.json").write_text(json.dumps({"run": {"state": "delivered"}}), encoding="utf-8")
            (d / "ledger.jsonl").write_text(json.dumps(row), encoding="utf-8")
            (d / "citecheck.json").write_text(json.dumps([{**row, "checks": [["support", "OK", ""]]}]), encoding="utf-8")
            n0 = len(calls)
            rc1, out1, err1, e1 = said_by(page, "after", into)
            ok("must-NAME the claims already held, and still fetch and store the page",
               rc1 == 0 and "ALREADY HELD" in out1 and "20260101_old#C1" in out1 and len(calls) == n0 + 1 and (into / "sources" / "after.txt").exists()
               and e1.get("already_held") == ["20260101_old#C1"], f"{out1!r} {err1!r}")
            ok("must-ADD lines only: what the fetch itself prints is unchanged",
               out1.replace("after", "before").endswith(out0), f"{out0!r} / {out1!r}")
            rc2, out2, _, e2 = said_by("https://banned.example/doi/full/10.1364/oe.25.013035", "walled", into)
            ok("must-NAME them for a page this tool may not fetch, and still refuse it",
               rc2 == 3 and "20260101_old#C1" in out2 and e2.get("route") == "hand_to_user" and e2.get("already_held") == ["20260101_old#C1"], f"rc={rc2} {out2!r}")
            _, out3, _, _ = said_by(page, "mine", d)
            ok("must-NOT count the run being filled as a holder of its own paper", "HELD" not in out3, out3)
            (tmpp / "holdings.json").write_text("{", encoding="utf-8")
            rc4, out4, err4, e4 = said_by(page, "broken", into)
            ok("must-FETCH when the held check itself is broken, and say so on stderr",
               rc4 == 0 and (into / "sources" / "broken.txt").exists() and "held check skipped" in err4 and "HELD" not in out4 and "already_held" not in e4, f"{out4!r} {err4!r}")
        finally:
            HTTP_GET = _http_get
            for k, v in zip(("LSE_HOLDINGS", "LSE_RUN_HOME"), real_registry):
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            os.environ.pop("LSE_HOST_POLICY", None)
            os.environ.pop("LSE_FETCH_SCRATCH", None)
    print("-" * 72)
    print(f"{bad} broken — {'calibrated' if not bad else 'NOT TRUSTWORTHY'}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=cast(str, __doc__).split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    f = sub.add_parser("fetch"); f.add_argument("--run", required=True); f.add_argument("--url", required=True); f.add_argument("--name", required=True); f.add_argument("--oa", default="")
    f.add_argument("--want", default="", help="what the user should look at if this page is blocked (goes on 待你開啟清單.md)")
    l = sub.add_parser("local"); l.add_argument("--run", required=True); l.add_argument("--pdf", required=True); l.add_argument("--name", required=True); l.add_argument("--oa", default="")
    l.add_argument("--key", default="", help="identity key of the work (doi:… / arxiv:…), recorded in the manifest entry")
    l.add_argument("--variant", default="", choices=("",) + VARIANTS,
                   help="which version of the work this PDF is (vor | preprint | si), recorded in the manifest entry")
    p = sub.add_parser("paste"); p.add_argument("--run", required=True); p.add_argument("--from", required=True); p.add_argument("--name", required=True); p.add_argument("--origin", default=""); p.add_argument("--oa", default="")
    e = sub.add_parser("excerpt"); e.add_argument("--run", required=True); e.add_argument("--window", type=int, default=WINDOW)
    e.add_argument("--redo", action="store_true", help="re-derive every excerpt from scratch even if the ledger spans are unchanged")
    s = sub.add_parser("status"); s.add_argument("--run", required=True)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.cmd:
        ap.print_help()
        return 2
    return {"fetch": cmd_fetch, "local": cmd_local, "paste": cmd_paste, "excerpt": cmd_excerpt, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    cast(Any, sys.stdout).reconfigure(encoding="utf-8")
    raise SystemExit(main())
