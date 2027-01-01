"""hooks/_lib/shellwords.py — the shell vocabulary every command-reading guard unwraps by.

Born 2026-10-30 (implementation-layer SSOT scan, AP-74) by MERGING three hand copies that had
drifted: `hooks/codex_dispatch_guard.py` (no zsh, no cmd, no `/c`/`-lc`, no xargs/call — so
`cmd /c codex exec ...` and `bash -lc "codex exec ..."` were never unwrapped and checked),
`hooks/intake_guard.py` (no `/k`) and `hooks/disk_floor_guard.py` (no `-lc`, no xargs/command).
Each set below is the union; a guard that keeps a word out must say why beside its own extra set.

  SHELL_NAMES          a program that runs a command string it is given (compare without `.exe`)
  SHELL_COMMAND_FLAGS  the flag after which that command string follows
  COMMAND_WRAPPERS     a leading word that runs the NEXT word as the command
  split_outside_quotes / unquote / strip_wrappers
                       the statement splitter and wrapper stripper, moved here unchanged from
                       codex_dispatch_guard on 2026-10-30 when extdispatch_entrypoint_guard needed
                       the same parse (a third hand copy is what this module exists to prevent)

Shared cases: hooks/tests/test_shellwords.py drives the consumer guards over SHELL_CASES.
"""
import re

SHELL_NAMES = frozenset({"bash", "sh", "zsh", "powershell", "pwsh", "cmd"})
SHELL_COMMAND_FLAGS = frozenset({"-c", "-lc", "-command", "/c", "/k"})
COMMAND_WRAPPERS = frozenset({"&", "sudo", "start", "env", "time", "nohup", "exec", "call",
                              "command", "xargs"})


def with_exe(names) -> frozenset:
    """The names plus their `.exe` spellings, for a guard that compares the raw basename."""
    return frozenset(names) | frozenset(n + ".exe" for n in names)


# (wrapper word, shell, flag) combinations every guard must unwrap; test_shellwords builds each
# guard's own trigger command inside them
SHELL_CASES = (
    ("", "bash", "-c"), ("", "bash", "-lc"), ("", "sh", "-c"), ("", "zsh", "-c"),
    ("", "cmd", "/c"), ("", "cmd", "/k"), ("", "powershell", "-Command"), ("", "pwsh", "-c"),
    ("", "bash.exe", "-c"), ("sudo", "bash", "-c"), ("xargs", "", ""), ("call", "", ""),
    ("command", "", ""),
)

ENV_PREFIX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# `<<<` is a one-word here-string, not a heredoc; `1<<n` arithmetic has no terminator line and
# strip_bodies leaves it as text
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
HERESTRING = re.compile(r"@(['\"])[ \t]*\n(.*?)\n\1@", re.S)


def strip_bodies(cmd: str) -> tuple[str, list[str]]:
    """Replace heredoc / here-string BODIES with a placeholder; return them.

    A prompt body is prose, and prose that says `cd D:\\shared` must never be
    parsed as a command.
    """
    bodies: list[str] = []

    def _here(m):
        bodies.append(m.group(2))
        return f"@{m.group(1)}<BODY{len(bodies) - 1}>{m.group(1)}@"
    cmd = HERESTRING.sub(_here, cmd)

    # The placeholder replaces the `<<'EOF'` operator IN PLACE, so it stays on
    # the line of the command that reads it; the body lines are removed.
    out, pos = [], 0
    while True:
        m = HEREDOC.search(cmd, pos)
        if not m:
            out.append(cmd[pos:])
            break
        eol = cmd.find("\n", m.end())
        eol = len(cmd) if eol < 0 else eol
        delim = m.group(2)
        end = re.compile(r"^[ \t]*" + re.escape(delim) + r"[ \t]*$", re.M).search(cmd, eol + 1)
        if not end:
            # no terminator line: not a heredoc that can be bounded, so nothing is removed
            # (a guard sees more text, never less)
            out.append(cmd[pos:m.end()])
            pos = m.end()
            continue
        bodies.append(cmd[eol + 1:end.start()])
        out.append(cmd[pos:m.start()] + f"<BODY{len(bodies) - 1}>" + cmd[m.end():eol])
        pos = end.end()
    return "".join(out), bodies


# blank_written_text(): the one writing form it knows, `cat > F <<'E'` (or `>>`, or the target behind),
# F spelled out with an extension no shell runs. `<BODY>` stands for the heredoc operator.
_FILE = r"(?:\"[^\"$`\n]+\"|'[^'\n]+'|[^\s\"'$`<>|;&()*?#\\]+)"
_WRITER = re.compile(rf"\s*cat[ \t]*(?:>>?[ \t]*(?P<a>{_FILE})[ \t]*<BODY>|<BODY>[ \t]*>>?[ \t]*(?P<b>{_FILE}))[ \t]*(?:(?:&&|;).*)?")
_TEXT_EXT = frozenset(("py md txt json jsonl js mjs cjs ts tsx jsx html css csv tsv toml yaml yml xml svg "
                       "sql tex bib rst log diff patch").split())
# one quoted span, escaped character or comment, read left to right
_SPAN = re.compile(r"\\.|'[^']*'|\"(?:\\.|[^\"\\])*\"|(?:^|(?<=[\s;&|()]))#[^\n]*", re.S | re.M)
_A_SHELL = re.compile(r"\b(?:bash|sh|zsh|dash|ksh|fish|source|eval|exec|xargs|ssh|wsl|pwsh|powershell|cmd|shell|comspec)\b", re.I)
# programs that do not run a text file's lines as shell commands, and the words that open or close a loop
_KNOWN = frozenset(("basename cat cd cmp cut cygpath date diff dirname done echo esac export false fi for git grep head "
                    "ls mkdir mktemp node printf py pwd python python3 rg rm sed set sleep sort tail test true uniq "
                    "wait wc").split())
_LEAD = re.compile(r"(?:\s+|(?:if|then|else|elif|do|while|until|!|time|timeout[ \t]+[\d.]+[smh]?)(?=\s)|[A-Za-z_]\w*=\S*(?=\s|$))*")


def bare(text: str, comment: str = "") -> str:
    """`text` with each quoted span one letter (a substitution inside it stays) and each comment gone.
    A quote mark in the result means that the quoting could not be read."""
    def one(m):
        if m[0][0] == "#":
            return comment
        inside = re.sub(r"\$\(\([^()]*\)\)", "", m[0]) if m[0][0] == '"' else ""
        if "`" not in inside and "$(" not in inside:
            return "Q"
        found = re.findall(r"\$\([^()\"'`]*\)", inside)
        return "Q" + "".join(found) if "`" not in inside and len(found) == inside.count("$(") else '"'
    return _SPAN.sub(one, text)


def only_known(cmd: str, more=()) -> bool:
    """Is every program of `cmd` (heredoc bodies already taken out) in _KNOWN or `more`, with no shell
    named anywhere? False when the quoting cannot be read. The gate of the closed forms that let a
    guard skip a part of a command: it admits what is recognised and nothing else."""
    text = bare(cmd)
    if _A_SHELL.search(cmd) or "$'" in cmd or re.search(r"[\"'`]", text):
        return False
    text = re.sub(r"\d*[<>]+&\d?-?|&>>?", " ", re.sub(r"\$\(\([^()]*\)\)", "Q", text))
    parts = []
    while m := re.search(r"\$\(([^()]*)\)", text):
        parts.append(m[1])
        text = text[:m.start()] + "Q" + text[m.end():]
    words = (p[_LEAD.match(p).end():].split() for p in re.split(r"[;|&(){}\n]", "\n".join(parts + [text])))
    return all(re.split(r"[/\\]", w[0])[-1].removesuffix(".exe") in _KNOWN or w[0] in more for w in words if w)


def blank_written_text(cmd: str) -> str:
    """`cmd` with each heredoc body that is only written into a text file replaced by an empty line.

    For guards that search a command's text for command names (2026-12-24, user ruling N3: text that
    is only being written to a file is not read as commands). A closed form: the body goes only when
    the WHOLE command is plain (every program in it is in _KNOWN, no shell is named, every quote and
    every heredoc closes, no `<<` stands in a quote, a comment or an arithmetic) and the heredoc is a
    `cat` writing a quoted-delimiter body into a text file. Anything else is returned as it was, so
    the guard reads it all, as before that date; the first draft listed the ways a written file gets
    run instead, and its review found a dozen more.
    Not seen: git run by the written file itself when the same command starts it with Python or Node,
    and by a known program that is told to run it (`git rebase -x`, `rg --pre`, sed's `e`)."""
    try:
        return _without_written_text(cmd)
    except Exception:                     # a defect here must not turn a deny into a pass
        return cmd


def _without_written_text(cmd: str) -> str:
    parts, pos = [], 0                    # (start of the text, operator, end of its line, closing line)
    while m := HEREDOC.search(cmd, pos):
        eol = cmd.find("\n", m.end())
        end = eol >= 0 and re.compile(r"^" + ("\\t*" if "<<-" in m[0] else "") + re.escape(m[2]) + r"\r?$",
                                      re.M).search(cmd, eol + 1)
        if not end or not re.match(r"[\s;|&<>()]", cmd[m.end()]):      # `<<X.y`: the word goes on
            return cmd
        parts.append((pos, m, eol, end))
        pos = end.end()
    if not parts or not only_known("".join(cmd[p:eol] + "\n" for p, _, eol, _ in parts) + cmd[pos:]):
        return cmd
    out, before = [], ""
    for p, m, eol, end in parts:
        text = before + cmd[p:m.start()]
        # quoted spans, escaped characters and comments overwritten; NUL marks where the operator stands
        code = _SPAN.sub(lambda s: "Q" * len(s[0]), text + "\0")
        if code[-1] != "\0" or re.search(r"[\"'`]|\(\(|\$\[", code) or ")#" in text:   # `$(a)#`: no comment
            return cmd
        at = max((s.end() for s in re.finditer(r"&&|[;\n]", code)), default=0)
        w = _WRITER.fullmatch(text[at:] + "<BODY>" + cmd[m.end():eol].rstrip("\r"))
        base = re.split(r"[/\\]", (w["a"] or w["b"]).strip("\"'"))[-1] if w else ""
        written = m[1] and "." in base and base.rpartition(".")[2].lower() in _TEXT_EXT
        before += cmd[p:eol + 1]
        out.append(cmd[p:eol + 1] + ("\n" if written else cmd[eol + 1:end.start()]) + end[0])
    return "".join(out) + cmd[pos:]


def split_outside_quotes(text: str, seps: tuple) -> list[str]:
    """Split on any of `seps` (longest first) where it sits OUTSIDE quotes.

    A separator inside '...' or "..." is text, not shell structure: on
    2026-10-12 `-match 'deny_receipt|codex|compact_loss'` was split on its
    pipes and the word `codex` scored as a dispatch (rows 620f37, ee22ac — the
    second was the misfire report quoting the first). Inside double quotes a
    backslash (bash) or backtick (PowerShell) escapes the next character. An
    UNBALANCED quote falls back to splitting everywhere, the pre-2026-10-12
    behaviour: when the quoting cannot be determined this guard sees more
    statements, never fewer.
    """
    parts, cur, quote, i = [], [], None, 0
    while i < len(text):
        ch = text[i]
        if quote:
            cur.append(ch)
            if quote == '"' and ch in "\\`" and i + 1 < len(text):
                cur.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in "'\"":
            # bash reads `\"` outside quotes as a literal quote, PowerShell as one that opens a
            # string: the quoting cannot be determined, so split everywhere
            return re.split("|".join(re.escape(s) for s in seps), text)
        if ch in "'\"":
            quote = ch
            cur.append(ch)
            i += 1
            continue
        sep = next((s for s in seps if text.startswith(s, i)), None)
        if sep:
            parts.append("".join(cur))
            cur = []
            i += len(sep)
            continue
        cur.append(ch)
        i += 1
    if quote:
        return re.split("|".join(re.escape(s) for s in seps), text)
    parts.append("".join(cur))
    return parts


def unquote(tok: str) -> str:
    t = tok.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "'\"":
        return t[1:-1]
    return t        # an inner quote (`key="v"`) is part of the value


def strip_wrappers(toks: list[str]) -> list[str]:
    """Drop leading env assignments, COMMAND_WRAPPERS words and `timeout [opts] DURATION`, and a
    leading `(`, so toks[0] is the word that actually runs."""
    while toks:
        head = unquote(toks[0]).lstrip("(")
        low = head.lower()
        if not head:
            toks = toks[1:]
        elif ENV_PREFIX.match(head):
            toks = toks[1:]
        elif low in COMMAND_WRAPPERS:
            toks = toks[1:]
        elif low == "timeout":          # timeout [-k N] [-s SIG] DURATION cmd
            toks = toks[1:]
            while toks and unquote(toks[0]).startswith("-"):
                toks = toks[2:] if unquote(toks[0]) in ("-k", "-s", "--kill-after",
                                                       "--signal") else toks[1:]
            toks = toks[1:] if toks else toks
        else:
            break
    if toks:
        toks = [toks[0].lstrip("(")] + toks[1:]
    return toks
