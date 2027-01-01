#!/usr/bin/env python3
r"""holdings — what this machine already holds about a paper: one read-only reader over the registered stores.

The stores stay where they
are and as they are; `holdings.json` names each one (one row per store, one adapter per format). Nothing here writes, and nothing here blocks: it answers, the caller decides.

  python holdings.py have <identifier or url>... [--exclude-run ID] [--json]    is this paper already held?
  python holdings.py show <claim id>...                                         the whole record behind an id, with the
                                                                                passage its quoted words stand in
  python holdings.py drift                                                      what the stores hold and what was left out
Exit: 0 found (drift: every store read) · 1 nothing held · 2 usage · 3 a store or a run could not be read (named on
stderr; what could be read is still answered).

TRUST is a closed set and speaks for one thing: what the claim says, against its own quoted words. Whatever else is shown
beside it names its own origin: a check that only warned is named in the label (`label`), so is a caveat its writer left
(`noted`, 45 rows on 2026-12-22, such as "the text does not say whether that is a full width"), and a project table's row is
never put into words here: an answer names the quantities it holds, `show` prints the row as it stands. (Three reviews of
2026-12-22 each found a field whose loss changed what a restated value meant: a condition from the design card, a one-sided
range, a `plus_minus` flag. The table's meaning is the project's to state.)
A case no rule names is `unchecked`, never `checked`:
  checked/full, checked/partial, checked/abstract   the claim is in the ledger of a DELIVERED run, its citecheck row
                       judged this very text, FOUND the quoted words in the stored source, has no FAIL, and no counted
                       reader refused it or read an older form of it. That is not "somebody read it again": `reading` says whether somebody did
  number-open          the same, but the claim's number is not in the quoted words as it stands: the run computed it, it
                       stands elsewhere in the text, or with another unit. A counted reader's `supports` settles the
                       last two, never a computed one
  partly-supported     a counted reader said the passage carries only part of the claim
  second-hand          the run only saw the source cited in another one: its words and numbers were matched against no text
  check-failed         a FAIL, or a counted reader said the passage does not support the claim
  unchecked            no citecheck row, a row for another text, no stored source to find the words in, or a verdict or
                       access tag outside the known ones
  project-noted        a project table states it and no delivered claim stands behind it
A ledger more than a minute newer than its citecheck.json takes `checked` from its whole run (the check file keeps the
claim's text only, so an edited quote or source could not be told); `drift` names the run, 0 of 32 on 2026-12-22. Not
seen: an edit inside that minute, and a stored source text changed after the check (supportcheck sees both where it read).

A store marked `local_only` stays on this machine except for a door its `open_to` names. A door is a caller that hands the
answer to a service outside (`chat-owner-1to1` here: a private one-to-one chat); it asks with its own name
(`readable`), and gets the stores that list it, plus any store marked `local_only: false` (none is).

Callers: the origin's recall tool (not shipped; it uses `views` and `passage`) and verify/fetchsrc.py (before a fetch:
`have`). `views` must stay cheap to import and run, so `idkey` (its idutils import costs half a second) is loaded by `have` only.
Environment: LSE_HOLDINGS (another registry), LSE_RUN_HOME (another evidence home, as in runs.py).
review-when: citecheck's verdict words or run.json's states change; a third adapter is needed; another door is opened.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

HERE = Path(__file__).resolve().parent
SKILL_DIR = HERE.parent
REGISTRY = HERE / "holdings.json"
SCHEMA = "lse-holdings/1"
VERDICTS = {"OK", "WARN", "FAIL"}                 # citecheck's words; another word is a case no rule names
READABLE = {"full", "partial", "abstract"}        # access tags whose text the run itself held
SAME_WRITE_S = 60                                 # a copy or a sync may write the two files in either order


class StoreError(Exception):
    """A registered store could not be read. The other stores still answer."""


# ---------------------------------------------------------------- small readers

def _json(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _module(name: str, folder: Path):
    """A sibling module by its own name, leaving sys.path as it was (recall.py imports this file into its process)."""
    sys.path.insert(0, str(folder))
    try:
        return __import__(name)
    finally:
        sys.path.remove(str(folder))


def _expand(p: str) -> Path:
    spec = importlib.util.spec_from_file_location("_holdings_roots", SKILL_DIR.parents[1] / "hooks" / "_lib" / "roots.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = mod.expand(p)
    if not out:
        raise StoreError(f"{p}: this machine names no such folder (adapt/host.toml)")
    return Path(out)


def _ledger(p: Path) -> list[dict]:
    rows = [json.loads(line) for line in p.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if not all(isinstance(r, dict) and r.get("claim_id") for r in rows):
        raise ValueError(f"{p.name}: a row is not a claim")
    return rows


# ---------------------------------------------------------------- adapters: (store, claims so far, notes) -> views

def _trust(row: dict, check: dict | None, reading: str) -> str:
    said = {(c[0], c[1]) for c in (check or {}).get("checks") or []}
    words = [w for _name, w in said]
    if "FAIL" in words or reading == "does-not-support":
        return "check-failed"
    if not words or not set(words) <= VERDICTS or check.get("claim") != row.get("claim"):
        return "unchecked"
    tag = row.get("access_tag")
    if tag == "secondary":
        return "second-hand"
    if tag not in READABLE or ("support", "OK") not in said or reading in ("cannot", "stale"):
        return "unchecked"
    if reading == "partly":
        return "partly-supported"
    markers = _module("citecheck", SKILL_DIR / "verify").DERIVED_MARKERS
    computed = row.get("derived") or any(m in row["claim"].lower() for m in markers)
    open_number = said & {("numeric", "WARN"), ("unit", "WARN")} and reading != "supports"
    return "number-open" if computed or open_number else f"checked/{tag}"


def _readings(run_dir: Path) -> dict[str, str]:
    """claim id -> what the counted readers said, by supportcheck's own rule (`cannot` = its words or its text are no
    longer there to be read, `stale` = one of them changed since); empty when nobody read the run."""
    if not (run_dir / "support.json").is_file():
        return {}
    s = _module("supportcheck", SKILL_DIR / "verify").survey(run_dir)
    return {cid: word for word, ids in (*s["by"].items(), ("cannot", s["cannot"]), ("stale", s["stale"])) for cid in ids}


def label(v: dict, names: bool = True) -> str:
    """The trust word and what only warned. Never the word alone: `checked/full` over a source whose identity, origin or
    correction notices nobody could look up must not read like one where everything passed."""
    said = {"number-open": ("numeric", "unit"), "second-hand": ("support",)}.get(v["trust"], ())     # the word says it already
    warns = [w for w in v["warns"] if w not in said] if v["trust"] != "project-noted" else []
    return v["trust"] + (", noted" if v["note"] else "") + ((f", warned: {', '.join(warns)}" if names else ", warned") if warns else "")


def readable(v: dict, door: str = "") -> bool:
    """May this claim, or this store, be handed to `door`? No door = the caller keeps the answer on this machine."""
    return not door or not v["local_only"] or door in v["open_to"]


def _access(store: dict) -> dict:
    """Closed unless the row says `false` in so many words: a missing or empty value never opens a store."""
    return {"local_only": store.get("local_only") is not False, "open_to": list(store.get("open_to") or [])}


def opened(notes: dict, door: str = "") -> bool:
    """Is any registered store open to `door`, whether or not it could be read just now?"""
    return any(readable(_access(s), door) for s in notes["stores"])


def gaps(notes: dict, door: str = "") -> list[str]:
    """What could not be read of the stores `door` may see. Through a door only the store's name: a message holds a path."""
    return list(dict.fromkeys(s["name"] if door else n for s, n in notes["gaps"] if readable(_access(s), door)))


_UNSEEN = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\U000e0000-\U000e007f]")


def _decoded(s) -> str:
    """An API answer's \\u escapes read, a pair of them as the one character it stands for, half a pair as U+FFFD."""
    s = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), str(s or ""))
    return s.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def shown(s) -> str:
    """Stored text as one printable line: escapes read, characters nobody sees taken out, line breaks and controls closed up."""
    return " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", _UNSEEN.sub("", _decoded(s))).split())


def _cut_from(before: str, words: str, after: str) -> bool:
    """Do the words begin or end inside a longer word or number (`5 dB` in `1.5 dB`)?"""
    def joined(a: str, b: str, c: str) -> bool:     # b beside a; c = the character behind b
        return bool(a and b) and a.isalnum() and (b.isalnum() or (a.isdigit() and b in ".," and c.isdigit()))
    return joined(words[:1], before[-1:], before[-2:-1]) or joined(words[-1:], after[:1], after[1:2])


def passage(v: dict, around: int = 240) -> dict:
    """The quoted words where they stand in the stored source: {before, words, after, file, why, note}. `words` is the source's
    own text, found by the gate's own folding rule (spannorm: case, spaces, dashes, ligatures), then made printable (`shown`);
    up to `around` characters on each side, cut at a word. Words that stand there more than once are shown at the first place where
    they are not part of a longer word or number, and `note` says so; it says too when there is no such place. `why` is set, and the
    three texts are empty, when there is nothing to show: said, never guessed. `file` alone names a path: the file the words stand
    in, or the one that could not be read, with its cause; the other texts may leave by a door. A text file outside the run's own
    folder is not read. A `pages:` pointer may name a PDF anywhere (that is its form); what is read is the page store made of it."""
    out = {"before": "", "words": "", "after": "", "file": "", "why": "", "note": ""}
    ref, base = v["text"], Path(v["where"]).parent
    norm_with_map = _module("spannorm", SKILL_DIR / "verify").norm_with_map
    span = norm_with_map(v["span"])[0].strip()
    if not ref or not span:
        return {**out, "why": "no source text is stored for it" if not ref else "it quotes no words"}
    pages = _module("pagestore", SKILL_DIR / "verify")
    try:
        if pages.is_pointer(ref):
            got = pages.resolve(ref, base, v.get("pdf_sha256") or None)
            if got.error or not got.text:
                return {**out, "why": "the stored page of its source could not be read", "file": got.error or f"{ref}: no text on that page"}
            raw, out["file"] = got.text, f"{got.pdf}#{ref.rpartition('#')[2]}"
        else:
            if not (base / ref).resolve().is_relative_to(base.resolve()):
                return {**out, "why": "its source file is outside the run's folder"}
            raw, out["file"] = (base / ref).read_text(encoding="utf-8", errors="replace"), str(base / ref)
    except (OSError, ValueError) as e:
        return {**out, "why": "its stored source file could not be read", "file": f"{ref}: {type(e).__name__}"}
    text, at = norm_with_map(raw)
    places = [(at[m.start()], at[m.end()] if m.end() < len(at) else len(raw)) for m in re.finditer(re.escape(span), text)]
    if not places:
        return {**out, "why": "the quoted words are not in the stored text"}
    whole = [(a, b) for a, b in places if not _cut_from(_decoded(raw[max(0, a - 14):a]), _decoded(raw[a:b]), _decoded(raw[b:b + 14]))]
    start, end = (whole or places)[0]
    if not whole:
        out["note"] = "they begin or end inside a longer word or number " + ("there" if len(places) == 1 else f"in each of the {len(places)} places")
    elif len(whole) > 1:
        out["note"] = f"the first of {len(whole)} places where they stand"
    before, after = shown(raw[max(0, start - around):start]), shown(raw[end:end + around])
    if start > around:
        before = before.partition(" ")[2] or before
    if end + around < len(raw):
        after = after.rpartition(" ")[0] or after
    return {**out, "before": before, "words": shown(raw[start:end]), "after": after}


def _evidence_home(store: dict) -> Path:
    return Path(os.environ["LSE_RUN_HOME"]) if os.environ.get("LSE_RUN_HOME") else _expand(store["path"])


def _evidence_runs(store: dict, claims: dict, notes: dict) -> list[dict]:
    home = _evidence_home(store)
    if not home.is_dir():
        raise StoreError(f"{home} is not there")
    out = []
    for led in sorted(home.glob("*/ledger.jsonl")):
        d = led.parent
        try:
            run = _json(d / "run.json")
            state = run["run"]["state"]
            if state != "delivered":
                notes["left out"].append(f"{d.name}: {state}")
                continue
            rows = _ledger(led)
            cc = d / "citecheck.json"
            checks = {c["claim_id"]: c for c in _json(cc)} if cc.is_file() else {}
            late = bool(checks) and led.stat().st_mtime > cc.stat().st_mtime + SAME_WRITE_S
            said = _readings(d)
            withdrawn = set((run.get("invalidation") or {}).get("claims") or [])
            sources = {s.get("identifier"): s for s in (run.get("result") or {}).get("sources") or []}
            ids = collections.Counter(r["claim_id"] for r in rows)
            got = []
            for r in (r for r in rows if r["claim_id"] not in withdrawn):
                cid = r["claim_id"]
                check, src = checks.get(cid) if ids[cid] == 1 else None, sources.get(r.get("source_id")) or {}
                got.append({
                    "id": f"{d.name}#{cid}", "says": r.get("claim") or "", "cite": r.get("cite_as") or "",
                    "title": r.get("expect_title") or src.get("citation") or "", "source": str(r.get("source_id") or ""),
                    "aliases": [str(a) for a in [src.get("key"), *(src.get("aliases") or [])] if a],
                    "trust": _trust(r, check, "stale" if late and said.get(cid) != "does-not-support" else said.get(cid, "")), "reading": said.get(cid, "unread"),
                    "warns": sorted({c[0] for c in (check or {}).get("checks") or [] if c[1] == "WARN"}),
                    "locator": r.get("locator") or "", "span": str(r.get("support_span") or ""), "text": str(r.get("source_text") or ""), "pdf_sha256": str(r.get("pdf_sha256") or ""),
                    "note": str(r.get("note") or ""), "where": str(led), "store": store["name"], "owner": store["owner"], "date": str(run["run"].get("created") or "")[:10],
                    **_access(store), "rows": []})
        except Exception as e:  # noqa: BLE001 — one broken run is named and skipped, the others still answer
            notes["unreadable"].append(f"{d.name}: {type(e).__name__}: {e}")
            continue
        out += got
        if late:
            notes["late"].append(d.name)
        notes["left out"] += [f"{d.name}#{cid}: withdrawn" for cid in sorted(withdrawn & set(ids))]
    return out


def _claim_rows(store: dict, claims: dict, notes: dict) -> list[dict]:
    """A project table whose rows point back at ledger claims by id. A row the table marks valid joins its claim (one
    result, not two). An invalid one says nothing new when its claim stands by itself; without a claim it is shown for
    what it is."""
    path = _expand(store["path"])
    try:
        rows = _json(path)
        rows = rows["rows"] if isinstance(rows, dict) else rows
        out = []
        for r in rows:
            cid = r.get("ledger_claim_id") or ""
            cid = cid if "#" in cid else f"{store['lane_run'].format(lane=str(r.get('lane') or '').lower())}#{cid}"
            claim = claims.get(cid)
            if claim and r.get("valid") is True:
                claim["rows"].append({"store": store["name"], **r})
                continue
            if claim:
                notes["left out"].append(f"{store['name']}:{r['row_id']}: marked invalid, its claim stands by itself")
                continue
            gone = [n for n in notes["left out"] if n.startswith((f"{cid.split('#')[0]}: ", f"{cid}: "))]
            why = "; ".join(str(p) for p in r.get("problems") or []) or (f"its claim is left out ({gone[0]})" if gone else
                "its claim was not looked up: a store before this one could not be read" if notes["unreadable"] else "no delivered claim behind it")
            out.append({
                "id": f"{store['name']}:{r['row_id']}", "says": f"{r.get('metric') or '?'}: {r.get('support_span') or 'the row quotes no words'}", "cite": r.get("source_key") or "", "title": "",
                "source": r.get("source_key") or "", "aliases": [], "trust": "project-noted", "reading": "unread",
                "warns": [why], "locator": r.get("locator") or "", "span": r.get("support_span") or "", "text": "", "note": "",
                "where": str(path), "store": store["name"], "owner": store["owner"], "date": store.get("date", ""),
                **_access(store), "rows": [{"store": store["name"], **r}]})
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise StoreError(f"{path}: {type(e).__name__}: {e}") from None


ADAPTERS = {"evidence_runs": _evidence_runs, "claim_rows": _claim_rows}


def metrics_of(v: dict) -> str:
    """Which quantities a project table holds for this claim, by the table's own names; the values are in the row."""
    return ", ".join(dict.fromkeys(str(r.get("metric") or "?") for r in v["rows"]))


# ---------------------------------------------------------------- the registry

def registry() -> list[dict]:
    p = Path(os.environ.get("LSE_HOLDINGS") or REGISTRY)
    try:
        reg = _json(p)
        if reg["schema"] != SCHEMA:
            raise ValueError(f"schema {reg['schema']!r}")
        for s in reg["stores"]:
            if s["adapter"] not in ADAPTERS:
                raise ValueError(f"{s['name']}: unknown adapter {s['adapter']!r}")
            _ = s["path"], s["owner"]
            if not all(isinstance(d, str) for d in s.get("open_to") or []) or isinstance(s.get("open_to"), str):
                raise ValueError(f"{s['name']}: open_to is not a list of door names")
        return reg["stores"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise StoreError(f"registry {p}: {type(e).__name__}: {e}") from None


def views() -> tuple[list[dict], dict]:
    """(every claim held, notes). notes: `unreadable` = a store or run that could not be read (the answer is then not
    complete), `gaps` = the same with the store each belongs to, `stores` = the registry's rows, `left out` = what was read and is not
    shown, with its reason, `late` = runs whose ledger is newer than its check. Raises StoreError for the registry only."""
    out: list[dict] = []
    notes: dict = {"unreadable": [], "left out": [], "late": [], "stores": registry(), "gaps": []}
    claims: dict = {}
    for s in notes["stores"]:
        seen, got = len(notes["unreadable"]), []
        try:
            got = ADAPTERS[s["adapter"]](s, claims, notes)
        except StoreError as e:
            notes["unreadable"].append(f"{s['name']}: {e}")
        notes["gaps"] += [(s, n) for n in notes["unreadable"][seen:]]
        out += got
        claims.update((v["id"], v) for v in got)
    return out, notes


# ---------------------------------------------------------------- have: by identifier or address, never by words

_ARXIV_PATH = re.compile(r"(?:arxiv\.org/[a-z\-]+/|arxiv:\s?)([a-z\-]+(?:\.[a-z]{2})?/\d{7}|\d{4}\.\d{4,5})(?!\d)", re.I)
_PATENT_PATH = re.compile(r"patents\.google\.com/patent/([a-z]{2}\w+)", re.I)
_DOI = re.compile(r"10\.\d{4,9}/[^\s\"'|]+")                          # an item is one identifier or one address, not prose
_ARXIV_DOI = re.compile(r"^doi:10\.48550/arxiv\.(.+)$")
_NATURE = re.compile(r"nature\.com/articles/([a-z\d][\w.\-]+)", re.I)   # the publisher's address is its DOI suffix
_PAGE = re.compile(r"(?:/(?:full|pdf|epdf|pdfft|abstract|meta|html|fulltext|references|figures|summary)|"
                   r"\.(?:e?pdf|html?|xml|full|abstract))$", re.I)       # what a publisher hangs behind the DOI


def _one_key(key: str) -> str:
    m = _ARXIV_DOI.match(key)
    return f"arxiv:{re.sub(r'v[0-9]+$', '', m[1])}" if m else key


def _doi_end(raw: str) -> str:
    """Without what closes a bracket the DOI did not open. `(` and `<` belong to old DOIs, 10.1016/s1364-6613(03)00028-7:
    cut there, every paper of that journal year has one key (idkey's free-text pattern does; review of 2026-12-22)."""
    while raw and (raw[-1] in ".,;:/" or any(raw[-1] == b and raw.count(a) < raw.count(b) for a, b in ("()", "<>", "[]"))):
        raw = raw[:-1]
    return raw


def keys_of(text: str) -> set[str]:
    """The identity keys one identifier string or web address names. A page suffix behind a DOI is tried with and
    without: only a key the stores hold can match, so an extra candidate finds nothing. An arXiv or patent number counts
    only where the text says it is one: `idkey.find_all` reads `7305.1969` out of 10.1002/j.1538-7305.1969.tb01166.x as
    an arXiv id, and every other paper of that journal year would then be held (found 2026-12-22)."""
    idkey = _module("idkey", HERE)
    s = unquote((text or "").strip())
    if not _split(s):
        return set()
    found: set[str] = set()
    parts = [s]
    if re.match(r"https?://", s, re.I):
        u = urlsplit(s)
        parts = [f"{u.netloc}{u.path}", *(v for _k, v in parse_qsl(u.query)), u.fragment]
        found |= {f"doi:10.1038/{_PAGE.sub('', _doi_end(m[1])).lower()}" for m in [_NATURE.search(parts[0])] if m}
    else:
        got = idkey.key_from_identifier(s)
        found |= {got[1]} if got else set()
    for part in parts:
        m = _ARXIV_PATH.search(part)
        found |= {f"arxiv:{m[1].lower()}"} if m else set()
        for m in _DOI.finditer(part):
            raw = _doi_end(m[0])
            while raw:
                d = idkey.norm_doi(raw)
                found |= {f"doi:{d}"} if d else set()
                shorter = _PAGE.sub("", raw)
                raw = shorter if shorter != raw else ""
        m = _PATENT_PATH.search(part)
        n = idkey.norm_patent(m[1]) if m else None
        found |= {f"patent:{n}"} if n else set()
    return {_one_key(k) for k in found}


def _split(url: str):
    """urlsplit, or None for what it refuses (`https://[x`): such an item names nothing, it is not an error of a store."""
    try:
        return urlsplit(url)
    except ValueError:
        return None


def _address(url: str) -> str:
    u = _split(url.strip())
    return "" if u is None else f"{(u.hostname or '').lower().removeprefix('www.')}{u.path.rstrip('/')}" + (f"?{u.query}" if u.query else "")


def _stored_texts(notes: dict) -> list[dict]:
    """Every text a delivered run fetched: {run, name, addresses, file}. An address answers for a page that has no DOI."""
    out = []
    for s in registry():
        if s["adapter"] != "evidence_runs":
            continue
        try:
            home = _evidence_home(s)
        except StoreError:
            continue                        # `views` has already named it
        for p in sorted(home.glob("*/sources/manifest.json")):
            try:
                if _json(p.parent.parent / "run.json")["run"]["state"] != "delivered":
                    continue
                for name, e in _json(p)["entries"].items():
                    urls = {_address(e[k]) for k in ("url", "requested_url", "origin_url") if str(e.get(k) or "").startswith("http")}
                    if urls and e.get("file"):       # no file = refused or challenged: nothing is held
                        out.append({"run": p.parent.parent.name, "name": name, "addresses": urls, "file": e["file"]})
            except Exception as e:  # noqa: BLE001 — named, and the other runs still answer
                notes["unreadable"].append(f"{p.parent.parent.name} sources: {type(e).__name__}: {e}")
    return out


def have(items: list[str], exclude_run: str = "") -> tuple[list[dict], dict]:
    """For each identifier or address: {item, keys, claims (views), texts}. `exclude_run` = the run being filled."""
    held, notes = views()
    by_key: dict[str, list[dict]] = collections.defaultdict(list)
    cache: dict[str, set[str]] = {}
    for v in held:
        if exclude_run and v["id"].startswith(exclude_run + "#"):
            continue
        for ident in {v["source"], *v["aliases"]}:
            if ident not in cache:
                cache[ident] = keys_of(ident)
        for key in set().union(*(cache[i] for i in {v["source"], *v["aliases"]})):
            by_key[key].append(v)
    texts = [t for t in _stored_texts(notes) if t["run"] != exclude_run]
    out = []
    for item in items:
        keys = keys_of(item)
        address = _address(item) if re.match(r"https?://", item.strip(), re.I) else None
        mine = [t for t in texts if address and address in t["addresses"]]
        files = {(t["run"], t["file"]) for t in mine}
        claims = {v["id"]: v for k in keys for v in by_key.get(k, [])}
        claims |= {v["id"]: v for v in held if (v["id"].split("#")[0], v["text"]) in files}
        out.append({"item": item, "keys": sorted(keys), "claims": sorted(claims.values(), key=lambda v: v["id"]),
                    "texts": [{k: t[k] for k in ("run", "name", "file")} for t in mine]})
    return out, notes


def held_line(hit: dict, ids: int = 8) -> str:
    """The one wording of a hit, or '' when nothing is held."""
    if not hit["claims"] and not hit["texts"]:
        return ""
    n = collections.Counter(label(v, names=False) for v in hit["claims"])
    names = [v["id"] for v in hit["claims"]]
    more = f" and {len(names) - ids} more" if len(names) > ids else ""
    said = f"{len(names)} claims ({', '.join(f'{k} {c}' for k, c in sorted(n.items()))}): {', '.join(names[:ids])}{more}" if names \
        else "no claim, only its text: " + ", ".join(f"{t['run']}/{t['file']}" for t in hit["texts"][:ids])
    return f"ALREADY HELD: {hit['item']} -> {said}"


# ---------------------------------------------------------------- command line

def _say(notes: dict) -> int:
    for n in notes["unreadable"]:
        print(f"NOT READ: {n}", file=sys.stderr)
    return 3 if notes["unreadable"] else 0


def cmd_have(a) -> int:
    hits, notes = have(a.items, a.exclude_run)
    if a.json:
        print(json.dumps(hits, ensure_ascii=False, indent=1))
    else:
        for h in hits:
            print(held_line(h) or f"not held: {h['item']}" + ("" if h["keys"] else " (no identifier in it; only its exact address was compared)"))
        if any(h["claims"] for h in hits):
            print("read one: holdings.py show <claim id>")
    return _say(notes) or (0 if any(h["claims"] or h["texts"] for h in hits) else 1)


def cmd_show(a) -> int:
    held, notes = views()
    by = {v["id"]: v for v in held}
    missing = 0
    for want in a.ids:
        path, _, cid = want.replace("\\", "/").rpartition("#")
        v = by.get(want) or by.get(f"{Path(path).parent.name}#{cid}") or by.get(cid)      # an id, or recall's `<file>#<claim>`
        if not v:
            missing += 1
            why = [n for n in notes["left out"] if n.split(":")[0] in (want, Path(path).name, Path(path).parent.name)]
            print(f"no such claim: {want}" + (f" (left out: {why[0]})" if why else ""))
            continue
        print(f"{v['id']}  [{label(v)}; read by another: {v['reading']}]" + (f"  {'; '.join(v['warns'])}" if v["trust"] == "project-noted" else ""))
        print(f"  says:   {v['says']}")
        print(f"  source: {v['cite']} | {v['title']} | {v['source']} | {v['locator']}")
        print(f"  words:  {' '.join(v['span'].split())}")
        p = passage(v)
        print(f"  passage: {p['why']}" + (f" ({p['file']})" if p["file"] else "") if p["why"] else f"  passage: ...{p['before']} [[{p['words']}]] {p['after']}...  <- {p['file']}" + (f" ({p['note']})" if p["note"] else ""))
        if v["note"]:
            print(f"  note by the claim's writer, not checked: {v['note']}")
        for r in v["rows"]:
            print(f"  row of {r['store']}, as it stands there, not checked here: {json.dumps({k: x for k, x in r.items() if k != 'store'}, ensure_ascii=False)}")
        print(f"  from:   {v['where']} ({v['owner']}, {v['date']}{', stays on this machine' + (' but for the door ' + ', '.join(v['open_to']) if v['open_to'] else '') if v['local_only'] else ''})")
    return _say(notes) or (1 if missing else 0)


def cmd_drift(a) -> int:
    held, notes = views()
    for store in registry():
        mine = [v for v in held if v["store"] == store["name"]]
        print(f"{store['name']}: {len(mine)} claims; " + ", ".join(f"{k} {c}" for k, c in sorted(collections.Counter(v["trust"] for v in mine).items())))
    print(f"table rows joined to a claim: {sum(len(v['rows']) for v in held if v['trust'] != 'project-noted')}")
    for n in notes["late"]:
        print(f"ledger newer than its check, so nothing in it reads as checked: {n}")
    print(f"left out: {len(notes['left out'])}")
    for n in notes["left out"]:
        print(f"  {n}")
    return _say(notes)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("have"); h.add_argument("items", nargs="+"); h.add_argument("--exclude-run", default=""); h.add_argument("--json", action="store_true")
    s = sub.add_parser("show"); s.add_argument("ids", nargs="+")
    sub.add_parser("drift")
    a = ap.parse_args(argv)
    try:
        return {"have": cmd_have, "show": cmd_show, "drift": cmd_drift}[a.cmd](a)
    except StoreError as e:
        print(f"NOT READ: {e}", file=sys.stderr)
    except Exception as e:  # noqa: BLE001 — exit 1 means "nothing held", so a fault of any kind must not leave with it
        print(f"NOT READ: this tool failed: {type(e).__name__}: {e}", file=sys.stderr)
    return 3


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        getattr(_s, "reconfigure", lambda **_: None)(encoding="utf-8")
    raise SystemExit(main())
