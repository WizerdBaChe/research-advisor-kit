"""runs.py tests — LSEL-04 / LSEL-08 acceptance (two-sided fixtures, F-1 gate, init refusal, adopt, bridge)."""
import argparse
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import runs  # noqa: E402

GOOD = HERE / "fixtures" / "good-run"
BAD = HERE / "fixtures" / "bad-run"


def ns(**kw):
    return argparse.Namespace(**kw)


class TempHome(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lse-runs-"))
        (self.tmp / "literature").mkdir()
        os.environ["LSE_RUN_HOME"] = str(self.tmp / "literature" / "EvidenceRuns")
        os.environ["LSE_RUN_UNFILED"] = str(self.tmp / "unfiled")
        os.environ["LSE_BRIDGE_PATH"] = str(self.tmp / "bridge.md")
        self.reg = self.tmp / "registry.json"
        shutil.copy(runs.SKILL_DIR / "consumers" / "registry.json", self.reg)
        os.environ["LSE_REGISTRY_PATH"] = str(self.reg)
        self.assertEqual(runs.cmd_init(ns()), 0)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        for k in ("LSE_RUN_HOME", "LSE_RUN_UNFILED", "LSE_BRIDGE_PATH", "LSE_REGISTRY_PATH"):
            os.environ.pop(k, None)

    def open_args(self, q="template-stripped Ag 薄膜在 633 nm 的 SPP 傳播長度 (propagation length)", **kw):
        base = dict(question=q, caller="user", preset="", depth="quick", mode="1", purpose="", source_types="",
                    scope="", output_format="", language="", domain="", slug="", model="", was_revision_of="")
        base.update(kw)
        return ns(**base)

    def place_good(self, run_id="20260903_good-copy"):
        h = runs.home()
        d = h / run_id
        shutil.copytree(GOOD, d)
        run = runs.load_run(d)
        run["run"]["id"] = run_id
        run["run"]["home"] = str(h)
        run["run"]["state"] = "checked"
        runs.save_run(d, run)
        return d


class TestOpenAndRegister(TempHome):
    def test_open_writes_reuse_check_and_folder(self):
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(runs.cmd_open(self.open_args()), 0)
        out = json.loads(buf.getvalue())
        run = runs.load_run(Path(out["path"]))
        self.assertTrue(run["reuse_check"]["trail_line"].startswith("reuse check: "))
        self.assertEqual(run["run"]["state"], "open")
        self.assertTrue(run["run"]["filed"])
        self.assertIn(run["reuse_check"]["trail_line"], run["result"]["search_trail"])

    def test_register_refuses_without_reuse_check(self):
        d = self.place_good("20260903_no-reuse")
        run = runs.load_run(d)
        run["reuse_check"] = {"ran_at": "", "terms": [], "matches": [], "trail_line": "reuse check: "}
        runs.save_run(d, run)
        (d / "record.md").unlink()
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = runs.cmd_register(ns(run_dir=str(d)))
        self.assertEqual(rc, 2)
        self.assertFalse((d / "record.md").exists())          # nothing written
        self.assertEqual(runs.load_index(runs.home())["entries"], [])
        self.assertIn("reuse_check", buf.getvalue())

    def test_register_refuses_a_failing_citecheck(self):
        # review 2026-11-07: the same good run registers with fail=0 and is refused with fail=1
        d = self.place_good()
        cc = json.loads((d / "citecheck.json").read_text(encoding="utf-8"))
        cc["fail"] = 1
        cc["rows"][0]["checks"][0]["verdict"] = "FAIL"
        (d / "citecheck.json").write_text(json.dumps(cc), encoding="utf-8")
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = runs.cmd_register(ns(run_dir=str(d)))
        self.assertEqual(rc, 2)
        self.assertIn("carries 1 FAIL", buf.getvalue())
        self.assertNotEqual(runs.load_run(d)["run"]["state"], "delivered")

    def test_register_good_then_find_both_languages(self):
        d = self.place_good()
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.cmd_register(ns(run_dir=str(d))), 0)
        run = runs.load_run(d)
        self.assertEqual(run["run"]["state"], "delivered")
        idx = runs.load_index(runs.home())
        self.assertEqual([e["run_id"] for e in idx["entries"]], ["20260903_good-copy"])
        self.assertIn("doi:10.0000/fake.2022.234", idx["entries"][0]["keys"])
        for term in ("傳播長度", "propagation"):
            hits = runs.find_entries(runs.home(), [runs.fold(term)])
            self.assertEqual(len(hits), 1, term)
        self.assertTrue((runs.home() / "README.md").read_text(encoding="utf-8").startswith("---\nxi: 1"))
        rec = (d / "record.md").read_text(encoding="utf-8")
        self.assertIn("kind: literature", rec)
        self.assertIn("閉路 (loop)", rec)

    def test_pure_chinese_rephrasing_finds_the_first(self):
        # build-verification B-4: a pure-Chinese question (no Latin) must still hit a same-topic run via CJK bigrams
        d = self.place_good()
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            runs.cmd_register(ns(run_dir=str(d)))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                runs.cmd_open(self.open_args(q="銀薄膜的表面電漿子傳播長度大概是多少"))
        out = json.loads(buf.getvalue())
        self.assertIn("20260903_good-copy", out["matches"], out)
        self.assertGreater(len(runs.terms_of("銀薄膜的表面電漿子傳播長度大概是多少")), 5)

    def test_backslash_in_question_keeps_the_card_valid_yaml(self):
        # build-verification B-5: a question carrying a backslash (regex, LaTeX, Windows path) must not break the card
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        d = self.place_good()
        run = runs.load_run(d)
        run["request"]["question"] = r"為什麼 \mu m 與 C:\path 的 \d+ 會出錯"
        runs.save_run(d, run)
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.cmd_register(ns(run_dir=str(d))), 0)
        text = (d / "record.md").read_text(encoding="utf-8")
        fm = text.split("---")[1]
        card = yaml.safe_load(fm)
        self.assertIn("\\mu", card["what"])

    def test_second_open_finds_the_first(self):
        d = self.place_good()
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            runs.cmd_register(ns(run_dir=str(d)))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                runs.cmd_open(self.open_args())
        out = json.loads(buf.getvalue())
        self.assertEqual(out["matches"], ["20260903_good-copy"])
        self.assertIn("1 prior run(s) matched", out["reuse_check"])

    def test_open_names_the_runs_nobody_closed(self):
        import io
        import contextlib
        for run_id, state, created in (("20260903_forgotten", "open", "2026-09-03T10:00:00+08:00"), ("20260903_dropped", "aborted", "2026-09-03T10:00:00+08:00"),
                                       ("20260903_done", "delivered", "2026-09-03T10:00:00+08:00"), ("29990101_fresh", "open", "2999-01-01T10:00:00+08:00")):
            d = self.place_good(run_id)
            run = runs.load_run(d)
            run["run"].update(state=state, created=created)
            runs.save_run(d, run)
        (runs.home() / "20260904_broken").mkdir()
        (runs.home() / "20260904_broken" / "run.json").write_text("{", encoding="utf-8")
        (runs.home() / "20260904_cp950").mkdir()
        (runs.home() / "20260904_cp950" / "run.json").write_bytes('{"run": {"state": "開啟"}}'.encode("cp950"))
        self.assertEqual(runs.left_open(runs.home()), ["20260903_forgotten", "20260904_broken (run.json unreadable)", "20260904_cp950 (run.json unreadable)"])
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(runs.cmd_open(self.open_args()), 0)
        self.assertIn("20260903_forgotten", err.getvalue())
        json.loads(out.getvalue())                             # stdout stays the one JSON line callers parse

    def test_left_open_counts_whole_days(self):
        import datetime
        for days in (7, 8):
            d = self.place_good(f"20260903_open-{days}-days")
            run = runs.load_run(d)
            run["run"].update(state="open", created=(datetime.date.today() - datetime.timedelta(days=days)).isoformat() + "T23:59:59+08:00")
            runs.save_run(d, run)
        self.assertEqual(runs.left_open(runs.home()), ["20260903_open-8-days"])


class TestCheck(TempHome):
    def test_a_citecheck_field_that_is_no_record_is_a_finding_not_a_crash(self):
        d = self.place_good("20260903_string-field")
        run = runs.load_run(d)
        for value, fails in ((run["ledger"]["citecheck"], 0), ("PASS (0 FAIL)", 1), (None, 1)):
            run["ledger"]["citecheck"] = value
            (d / "run.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(sum("re-run register" in m for s, r, m in runs.check_run(d) if (s, r) == ("FAIL", "V2")), fails, value)

    def test_fixtures_two_sided(self):
        good = runs.check_run(GOOD)
        self.assertEqual([f for f in good if f[0] == "FAIL"], [], good)
        bad = runs.check_run(BAD)
        rules = {r for s, r, _ in bad if s == "FAIL"}
        self.assertTrue({"V1", "V2", "V3", "V4", "V7", "V8", "V9"} <= rules, bad)
        self.assertGreaterEqual(len([f for f in bad if f[0] == "FAIL"]), 6)
        # the good fixture predates the fetch instrument: V9 must WARN there, never FAIL
        self.assertTrue(any(s == "WARN" and r == "V9" for s, r, _ in good), good)

    def test_bom_ledger_reads_like_the_same_ledger_without_one(self):
        d = self.place_good("20260903_bom-ledger")
        p = d / "ledger.jsonl"
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())    # what PowerShell's Out-File writes
        v2 = [f for f in runs.check_run(d) if f[1] == "V2" and f[0] == "FAIL"]
        self.assertEqual(v2, [], v2)

    def test_v9_promotes_to_fail_after_the_cutoff(self):
        d = self.place_good("20260903_post-cutoff")
        run = runs.load_run(d)
        run["run"]["created"] = "2026-10-01T10:00:00+08:00"
        runs.save_run(d, run)
        f = runs.check_run(d)
        self.assertTrue(any(s == "FAIL" and r == "V9" and "access_route" in m for s, r, m in f), f)
        self.assertTrue(any(s == "FAIL" and r == "V9" and "manifest.json is absent" in m for s, r, m in f), f)

    def test_v9_unparseable_created_is_unknown_and_stays_warn(self):
        # QA 2026-09-11 F-14: "not-a-date" sorts after the cutoff lexicographically; it must NOT promote to FAIL
        d = self.place_good("20260903_bad-date")
        run = runs.load_run(d)
        run["run"]["created"] = "not-a-date-at-all"
        runs.save_run(d, run)
        f = runs.check_run(d)
        self.assertFalse(any(s == "FAIL" and r == "V9" for s, r, m in f), f)
        self.assertTrue(any(s == "WARN" and r == "V9" for s, r, m in f), f)

    def test_v9_pending_excerpt_and_v8_gate_fail(self):
        d = self.place_good("20260903_pending")
        (d / "sources" / "manifest.json").write_text(json.dumps({"schema": "lse-sources-manifest@1", "entries": {
            "park2022": {"file": "sources/park2022.txt", "route": "script", "retention_policy": "excerpt",
                         "retention_state": "pending-excerpt"}}}), encoding="utf-8")
        (d / "citecheck.json").write_text(json.dumps([{"claim_id": "C1", "claim": "x", "checks": [
            ["support", "FAIL", "support_span is NOT in park2022.txt"]]}]), encoding="utf-8")
        f = runs.check_run(d)
        self.assertTrue(any(s == "FAIL" and r == "V9" and "pending-excerpt" in m for s, r, m in f), f)
        self.assertTrue(any(s == "FAIL" and r == "V8" and "C1:support" in m for s, r, m in f), f)

    def test_v9_pending_excerpt_uncited_is_staged_warn(self):
        # inbox.py ingest registers a licensed PDF that arrived after delivery: no ledger row cites it
        # yet, so there is nothing to excerpt — WARN, not FAIL. The cited case above stays FAIL.
        d = self.place_good("20260903_staged")
        (d / "sources" / "manifest.json").write_text(json.dumps({"schema": "lse-sources-manifest@1", "entries": {
            "park2022": {"file": "sources/park2022.txt", "route": "script", "retention_policy": "full",
                         "retention_state": "full", "status": "written"},
            "Park2022_fulltext": {"file": "sources/Park2022_fulltext.txt", "route": "local_pdf", "key": "doi:10.1/x",
                                  "retention_policy": "excerpt", "retention_state": "pending-excerpt"}}}), encoding="utf-8")
        f = runs.check_run(d)
        self.assertFalse(any(s == "FAIL" and r == "V9" and "pending-excerpt" in m for s, r, m in f), f)
        self.assertTrue(any(s == "WARN" and r == "V9" and "Park2022_fulltext" in m and "staged" in m for s, r, m in f), f)

    def support_file(self, d, verdict, claim_sha=None, why=None):
        sc = runs._supportcheck()
        row = runs.ledger_rows(d)[0]
        on = sc.inputs_of(row, sc.text_of(row, d)[0])
        on["claim_sha256"] = claim_sha or on["claim_sha256"]
        read = {"at": "2026-12-23T10:00:00", "reader": "r", "said": verdict, "verdict": None if why else verdict, "counted": not why,
                "why_not_counted": why, "basis": "", "note": "n", "access_tag": "abstract", **on}
        (d / "support.json").write_text(json.dumps({"schema": sc.SCHEMA, "packets": [
            {"reader": "r", "brief_sha256": sc.brief_sha(), "packet_sha256": "p", "controls": {"passed": True}}], "rows": [
            {"claim_id": row["claim_id"], "reads": [read]}]}), encoding="utf-8")

    def test_v10_support_reading_is_forwarded_and_never_fails(self):
        v10 = lambda d: [(s, m) for s, r, m in runs.check_run(d) if r == "V10"]      # noqa: E731
        d = self.place_good("20260903_support")
        self.assertEqual(v10(d), [])                                   # a run from before the instrument is not nagged
        self.assertEqual(runs.support_lines(d), [])
        run = runs.load_run(d)
        run["run"]["created"] = "2026-12-23T10:00:00+08:00"
        runs.save_run(d, run)
        self.assertEqual(v10(d), [])                                   # `quick`: no reminder
        run["run"]["depth"] = "standard"
        runs.save_run(d, run)
        self.assertEqual([s for s, m in v10(d) if m.startswith("1 unread (C1)")], ["WARN"])
        self.support_file(d, "supports")
        self.assertEqual(v10(d), [])
        self.assertIn("支撐 1 · 部分 0", runs.support_lines(d)[0])
        rows = [{**r, "access_tag": "abstract"} for r in runs.ledger_rows(d)]          # the tag is read from the ledger as it stands
        (d / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        self.assertIn("支撐 1（其中 1 列只看得到摘要）", runs.support_lines(d)[0])
        self.assertIn("支撐 1（其中 1 列只看得到摘要）", runs.record_md(runs.load_run(d), d))
        self.support_file(d, "does-not-support")
        self.assertEqual([s for s, m in v10(d) if m.startswith("1 does-not-support (C1)")], ["WARN"])
        self.support_file(d, "partly")
        self.assertEqual([s for s, m in v10(d) if m.startswith("1 partly (C1)")], ["WARN"])
        self.support_file(d, "supports", claim_sha="0" * 64)
        self.assertEqual([s for s, m in v10(d) if m.startswith("1 stale (C1)")], ["WARN"])
        for why in ("reader-failed-controls", "not-answered", "basis-not-in-passage"):      # read, and the reading does not count
            self.support_file(d, "supports", why=why)
            self.assertEqual([s for s, m in v10(d) if m.startswith("1 unread (C1)")], ["WARN"], why)
            self.assertIn("支撐 0 ", runs.support_lines(d)[0])

        # the text goes: support goes with it and is named; a low verdict stays
        text = d / runs.ledger_rows(d)[0]["source_text"]
        kept = text.read_text(encoding="utf-8")
        for verdict, card, says in (("supports", "支撐 0 · 部分 0 · 不支撐 0 · 未查 1", "1 not checkable now (C1)"),
                                    ("does-not-support", "支撐 0 · 部分 0 · 不支撐 1 · 未查 0", "1 does-not-support (C1)")):
            text.write_text(kept, encoding="utf-8")
            self.support_file(d, verdict)
            text.unlink()
            self.assertIn(card, runs.support_lines(d)[0])
            self.assertEqual([s for s, m in v10(d) if m.startswith(says)], ["WARN"])

    def test_v10_and_report_leave_the_same_rows_open(self):
        import contextlib
        import io
        sc = runs._supportcheck()
        d = self.place_good("20260903_sameopen")
        run = runs.load_run(d)
        run["run"].update(created="2026-12-23T10:00:00+08:00", depth="standard")
        runs.save_run(d, run)
        good = runs.ledger_rows(d)[0]
        kinds = {"readable": ({}, "unread"), "no source_text": ({"source_text": None}, "not checkable now"),
                 "file missing": ({"source_text": "sources/none.txt"}, "not checkable now"), "span absent": ({"support_span": "words that are not in it"}, "not checkable now"),
                 "secondary": ({"access_tag": "secondary"}, None), "computed": ({"derived": True}, None)}
        for with_file in (False, True):                 # a support.json that says C1 is supported, or none at all
            for names in [[k] for k in kinds] + [list(kinds)]:
                rows = ([good] if with_file else []) + [{**good, **kinds[k][0], "claim_id": f"X{n}"} for n, k in enumerate(names)]
                (d / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
                self.support_file(d, "supports") if with_file else (d / "support.json").unlink(missing_ok=True)
                want = {f"X{n}": kinds[k][1] for n, k in enumerate(names) if kinds[k][1]}
                found = [(s, m) for s, r, m in runs.check_run(d) if r == "V10"]
                named = {cid: kind for _, m in found for kind in ("unread", "not checkable now") if f" {kind} (" in m
                         for cid in m.split("(", 1)[1].split(")", 1)[0].split(", ")}
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    code = sc.report(d)
                listed = sorted(ln.split(":")[0].split()[-1] + " " + " ".join(ln.split(":")[0].split()[:-1])
                                for ln in out.getvalue().splitlines() if ln.startswith("  "))        # a list: a row named twice is seen
                self.assertEqual(listed, sorted(f"X{n} {kinds[k][1] or 'not-checked'}" for n, k in enumerate(names)), (with_file, names))
                self.assertEqual((named, {s for s, _ in found} <= {"WARN"}, len(found)), (want, True, len(set(want.values()))), (with_file, names))
                self.assertEqual(code, 3 if want or not with_file else 0, (with_file, names))

    def test_report_names_a_declared_row_whose_id_repeats(self):
        import contextlib
        import io
        d = self.place_good("20260903_repeatid")
        good = runs.ledger_rows(d)[0]
        rows = [{**good, "claim_id": "X", "source_text": None}, {**good, "claim_id": "X", "derived": True}]
        (d / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        (d / "support.json").unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            runs._supportcheck().report(d)
        self.assertEqual([ln.split(":")[0].strip() for ln in out.getvalue().splitlines() if ln.startswith("  ")], ["not checkable now X", "not-checked       X"])

    def test_unreadable_support_file_is_said_and_never_stops_the_card(self):
        d = self.place_good("20260903_badsupport")
        for text in ('{"schema": "other/9", "rows": [], "packets": []}', '{"schema": "lse-support/1", "rows": []}', '{"schema": "lse-sup', "[]", ""):
            (d / "support.json").write_text(text, encoding="utf-8")
            self.assertEqual([(s, "cannot be confirmed" in m) for s, r, m in runs.check_run(d) if r == "V10"], [("WARN", True)], text)
            self.assertIn("讀不出來", runs.record_md(runs.load_run(d), d))        # register / adopt / reflux write the card last

    def test_selftest_calibrated(self):
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.selftest(), 0)


class TestInitAndUnfiled(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lse-unfiled-"))
        os.environ["LSE_RUN_UNFILED"] = str(self.tmp / "unfiled")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        for k in ("LSE_RUN_HOME", "LSE_RUN_UNFILED"):
            os.environ.pop(k, None)

    def test_init_refuses_missing_vault(self):
        os.environ["LSE_RUN_HOME"] = str(self.tmp / "nowhere" / "EvidenceRuns")
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.cmd_init(ns()), 1)
        self.assertFalse((self.tmp / "nowhere").exists())

    def test_open_unfiled_then_adopt(self):
        os.environ["LSE_RUN_HOME"] = str(self.tmp / "nowhere" / "EvidenceRuns")
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            runs.cmd_open(ns(question="unfiled run question about SPP", caller="user", preset="", depth="quick",
                             mode="1", purpose="", source_types="", scope="", output_format="", language="",
                             domain="", slug="", model="", was_revision_of=""))
        out = json.loads(buf.getvalue())
        self.assertFalse(out["filed"])
        self.assertIn("home unavailable", out["reuse_check"])
        self.assertTrue(Path(out["path"]).is_relative_to(self.tmp / "unfiled"))
        # the vault comes back
        (self.tmp / "literature").mkdir()
        os.environ["LSE_RUN_HOME"] = str(self.tmp / "literature" / "EvidenceRuns")
        with contextlib.redirect_stdout(io.StringIO()):
            runs.cmd_init(ns())
            self.assertEqual(runs.cmd_adopt(ns(run_dir=out["path"])), 0)
        moved = runs.home() / out["run_id"]
        self.assertTrue(moved.exists())
        self.assertTrue(runs.load_run(moved)["run"]["filed"])
        self.assertEqual(runs.load_index(runs.home())["entries"], [])   # still open -> not indexed until delivered


class TestRegistryAndBridge(TempHome):
    def test_bridge_idempotent_and_stale_detection(self):
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.cmd_bridge(ns()), 0)
            first = Path(os.environ["LSE_BRIDGE_PATH"]).read_bytes()
            self.assertEqual(runs.cmd_bridge(ns()), 0)
            second = Path(os.environ["LSE_BRIDGE_PATH"]).read_bytes()
        self.assertEqual(first, second)
        self.assertEqual([f for f in runs.check_registry() if f[0] == "FAIL"], [])
        reg = json.loads(self.reg.read_text(encoding="utf-8"))
        reg["consumers"][0]["why_it_matters_here"] += " (edited)"
        self.reg.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
        rules = {r for s, r, _ in runs.check_registry() if s == "FAIL"}
        self.assertIn("R4", rules)

    def test_illegal_status_transition_fails(self):
        reg = json.loads(self.reg.read_text(encoding="utf-8"))
        reg["consumers"][0]["history"] = [{"status": "retired", "at": "2026-01-01"}]
        reg["consumers"][0]["status"] = "planned"
        self.reg.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
        rules = {r for s, r, _ in runs.check_registry() if s == "FAIL"}
        self.assertIn("R3", rules)

    def test_bridge_check_on_a_skill_tree_is_two_sided(self):
        """bridge-check --dir: the commit-time gate's verdict (tools/copy-census rows.toml R35)."""
        import io
        import re
        import contextlib
        home = runs.SKILL_DIR.parents[1]
        census = home / "tools" / "copy-census"
        if not (census / "rows.toml").is_file():
            self.skipTest("no tools/copy-census beside this skill (the row lives in the home tree)")
        sys.path.insert(0, str(census))
        self.addCleanup(sys.path.remove, str(census))
        import copies                                   # the row's stale_line, read from its one home
        row = next(d for d in copies.derived_rows(copies.load_rows(str(home / "tools/copy-census/rows.toml")))
                   if "bridge-check" in d["check"])
        tree = self.tmp / "tree"
        (tree / "consumers").mkdir(parents=True)
        (tree / "references").mkdir()
        registry, bridge = tree / "consumers" / "registry.json", tree / "references" / "bridge.md"
        shutil.copy(self.reg, registry)
        os.environ["LSE_REGISTRY_PATH"] = str(registry)
        os.environ["LSE_BRIDGE_PATH"] = str(bridge)

        def verdict():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = runs.cmd_bridge_check(ns(dir=str(tree)))
            return rc, [l for l in buf.getvalue().splitlines() if re.search(row["stale_line"], l)]

        self.assertEqual(verdict(), (0, []))                       # bridge not rendered: WARN, nothing stale
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runs.cmd_bridge(ns()), 0)
        self.assertEqual(verdict(), (0, []))                       # fresh
        registry.write_bytes(registry.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(verdict(), (0, []))                       # CRLF on disk, LF in the index: same sha
        reg = json.loads(registry.read_text(encoding="utf-8"))
        reg["consumers"][0]["why_it_matters_here"] += " (edited)"
        registry.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
        self.assertEqual(verdict()[0], 1)                          # stale: exit 1 ...
        self.assertEqual(len(verdict()[1]), 1)                     # ... and one line the row's stale_line matches
        stamped = bridge.read_text(encoding="utf-8")
        bridge.write_text(re.sub(r"<!-- generated-from:.*?-->", "", stamped), encoding="utf-8")
        self.assertEqual((verdict()[0], len(verdict()[1])), (1, 1))  # no stamp: cannot be fresh
        registry.unlink()
        self.assertEqual((verdict()[0], len(verdict()[1])), (1, 1))  # registry gone, bridge there: stale
        bridge.unlink()
        self.assertEqual(verdict(), (2, []))                       # not a skill tree: undetermined, no stale line


class RelatedWikilink(unittest.TestCase):
    """2026-11-28: a bare `[[run-id]]` matches only an alias and does not open in Obsidian (kv-lint KV-4,
    calibrated against `obsidian unresolved`). Asserted value: the rendered link text per related id
    (old build: `[[<id>]]` for all three)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lse-rel-"))
        (self.tmp / "Acc2020_x").mkdir()
        (self.tmp / "Acc2020_x" / "Acc2020_x_keypoint.md").write_text("x", encoding="utf-8")
        cal = self.tmp / "_calibration" / "Cal2010_y" / "sonnet-B"
        cal.mkdir(parents=True)
        (cal / "narrative-record.md").write_text("x", encoding="utf-8")
        self.saved = runs.PAPERSURVEY_HOME
        runs.PAPERSURVEY_HOME = self.tmp

    def tearDown(self):
        runs.PAPERSURVEY_HOME = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_links_point_at_real_files(self):
        self.assertEqual(runs.wikilink_for("Acc2020_x"), "[[Acc2020_x_keypoint|Acc2020_x]]")
        self.assertEqual(runs.wikilink_for("Cal2010_y__sonnet-B"), "[[Cal2010_y/sonnet-B/narrative-record|Cal2010_y__sonnet-B]]")
        self.assertEqual(runs.wikilink_for("Nowhere1999_z"), "[[Nowhere1999_z]]")   # unresolvable: left bare, V6 warns


if __name__ == "__main__":
    unittest.main()
