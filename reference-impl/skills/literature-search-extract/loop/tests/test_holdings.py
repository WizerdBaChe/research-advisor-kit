"""holdings.py tests: each trust word has a case that must give it and one that must not; both id forms; what is left
out; a store that cannot be read; the forms an address takes. Everything runs on a fixture home, never on the real one."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import holdings  # noqa: E402

DOI = "10.1364/oe.25.013035"


def claim(cid, tag="full", source=DOI, **more):
    return {"claim_id": cid, "claim": f"{cid} says the loss is 1.4 dB", "source_id": source, "cite_as": "Xu 2023",
            "expect_title": "A study of made-up parts", "locator": "p.2", "access_tag": tag,
            "support_span": "loss of 1.4 dB", "source_text": "sources/xu.txt", **more}


NAMES = ("support", "metadata", "numeric", "unit")


def check(row, *words, text=None):
    """A citecheck row: the words in the order of NAMES; None = that check did not speak."""
    return {"claim_id": row["claim_id"], "claim": row["claim"] if text is None else text,
            "checks": [[n, w, "said"] for n, w in zip(NAMES, words) if w]}


class Fixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="holdings-test-")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.home = self.tmp / "runs"
        self.home.mkdir()
        self.table = self.tmp / "rows.json"
        self.registry([{"name": "ev", "adapter": "evidence_runs", "path": str(self.home), "owner": "skill"},
                       {"name": "survey", "adapter": "claim_rows", "path": str(self.table), "owner": "project",
                        "lane_run": "run-{lane}", "date": "2026-09-12"}])
        self.table.write_text("[]", encoding="utf-8")
        old = {k: os.environ.get(k) for k in ("LSE_HOLDINGS", "LSE_RUN_HOME")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in old.items()])
        os.environ["LSE_HOLDINGS"] = str(self.tmp / "holdings.json")
        os.environ.pop("LSE_RUN_HOME", None)

    def registry(self, stores, schema="lse-holdings/1"):
        (self.tmp / "holdings.json").write_text(json.dumps({"schema": schema, "stores": stores}), encoding="utf-8")

    def run_folder(self, name, rows, checks=None, state="delivered", withdrawn=(), sources=(), manifest=None):
        d = self.home / name
        (d / "sources").mkdir(parents=True)
        (d / "run.json").write_text(json.dumps({"run": {"id": name, "state": state, "created": "2026-09-12T01:00:00"},
                                                "result": {"sources": list(sources)}, "invalidation": {"claims": list(withdrawn)}}), encoding="utf-8")
        (d / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        if checks is not None:
            (d / "citecheck.json").write_text(json.dumps(checks), encoding="utf-8")
        if manifest:
            (d / "sources" / "manifest.json").write_text(json.dumps({"entries": manifest}), encoding="utf-8")
        return d

    def held(self):
        got, self.notes = holdings.views()
        return {v["id"]: v for v in got}

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = holdings.main(list(argv))
        return rc, out.getvalue(), err.getvalue()


class TestTrust(Fixture):
    def test_each_word_from_its_own_case(self):
        rows = {n: claim(n, tag) for n, tag in (("full", "full"), ("part", "partial"), ("abs", "abstract"), ("second", "secondary"),
                                                ("fail", "full"), ("nocheck", "full"), ("odd", "full"), ("othertext", "full"),
                                                ("newtag", "skimmed"), ("second_fail", "secondary"), ("empty", "full"))}
        self.run_folder("r", rows.values(), [
            check(rows["full"], "OK", "WARN"), check(rows["part"], "OK"), check(rows["abs"], "OK"), check(rows["second"], "WARN"),
            check(rows["fail"], "OK", "FAIL"), check(rows["odd"], "OK", "MAYBE"), check(rows["othertext"], "OK", text="an older wording"),
            check(rows["newtag"], "OK"), check(rows["second_fail"], "FAIL"), check(rows["empty"])])
        got = {k.split("#")[1]: v["trust"] for k, v in self.held().items()}
        self.assertEqual(got, {"full": "checked/full", "part": "checked/partial", "abs": "checked/abstract", "second": "second-hand",
                               "fail": "check-failed", "nocheck": "unchecked", "odd": "unchecked", "othertext": "unchecked",
                               "newtag": "unchecked", "second_fail": "check-failed", "empty": "unchecked"})
        self.assertEqual(self.held()["r#full"]["warns"], ["metadata"])

    def test_words_nobody_could_look_for_are_not_checked(self):
        """2026-12-22, one research run: `support WARN no source_text stored` and no FAIL came out as checked/abstract."""
        a, b = claim("a", "abstract"), claim("b")
        self.run_folder("r", [a, b], [check(a, "WARN", "OK", "OK"), check(b, None, "OK", "OK")])
        self.assertEqual({v["trust"] for v in self.held().values()}, {"unchecked"})

    def test_a_number_the_quoted_words_do_not_carry_is_open(self):
        rows = {"num": claim("num"), "unit": claim("unit"), "own": claim("own", derived=True), "marked": claim("marked", claim="[computed] 3 dB in all"),
                "other": claim("other"), "second": claim("second", "secondary")}
        self.run_folder("r", rows.values(), [check(rows["num"], "OK", None, "WARN"), check(rows["unit"], "OK", None, "OK", "WARN"),
                                             check(rows["own"], "OK", None, "OK"), check(rows["marked"], "OK"), check(rows["other"], "OK", "WARN", "OK"),
                                             check(rows["second"], "WARN", None, "WARN")])
        self.assertEqual({k.split("#")[1]: v["trust"] for k, v in self.held().items()},
                         {"num": "number-open", "unit": "number-open", "own": "number-open", "marked": "number-open", "other": "checked/full", "second": "second-hand"})
        warned = check(rows["num"], "OK", None, "WARN", "WARN")
        self.assertEqual(holdings._trust(rows["num"], warned, "supports"), "checked/full")          # somebody read the passage for it
        self.assertEqual(holdings._trust(rows["own"], check(rows["own"], "OK"), "supports"), "number-open")   # no passage can state it
        self.assertEqual(holdings._trust(rows["num"], warned, "partly"), "partly-supported")
        self.assertEqual(holdings._trust(rows["num"], warned, "does-not-support"), "check-failed")

    def test_no_check_file_means_nothing_is_checked(self):
        self.run_folder("r", [claim("a"), claim("b", "secondary")])
        self.assertEqual({v["trust"] for v in self.held().values()}, {"unchecked"})

    def test_the_label_never_hides_a_warning(self):
        """Review 2, 2026-12-22: a source under a correction notice, or one no registry knows, read as plainly checked."""
        a, b, c = claim("a"), claim("b"), claim("c")
        noted = {**check(b, "OK"), "checks": [["support", "OK", ""], ["retraction", "WARN", "expression of concern"], ["identifier", "WARN", ""]]}
        self.run_folder("r", [a, b, c], [check(a, "OK", "OK"), noted, check(c, "OK", "WARN", "WARN")])
        got = {k: (holdings.label(v), holdings.label(v, names=False)) for k, v in self.held().items()}
        self.assertEqual(got, {"r#a": ("checked/full", "checked/full"), "r#b": ("checked/full, warned: identifier, retraction", "checked/full, warned"),
                               "r#c": ("number-open, warned: metadata", "number-open, warned")})
        self.assertIn("(checked/full 1, checked/full, warned 1, number-open, warned 1)", self.cli("have", DOI)[1])
        self.assertIn("[checked/full, warned: identifier, retraction;", self.cli("show", "r#b")[1])

    def test_the_writers_caveat_goes_with_the_claim(self):
        """Review 4, 2026-12-22: "4 um" lost "the text does not say whether that is a full width"."""
        a = claim("a", note="full width or one side: not said")
        self.run_folder("r", [a], [check(a, "OK", "WARN")])
        self.assertEqual(holdings.label(self.held()["r#a"]), "checked/full, noted, warned: metadata")
        self.assertIn("note by the claim's writer, not checked: full width or one side: not said", self.cli("show", "r#a")[1])

    def test_a_ledger_edited_after_its_check_is_unchecked(self):
        a = claim("a")
        for name, late in (("same", 0), ("sync", holdings.SAME_WRITE_S - 5), ("edited", holdings.SAME_WRITE_S + 5)):
            d = self.run_folder(name, [a], [check(a, "OK")])
            t = (d / "citecheck.json").stat().st_mtime
            os.utime(d / "ledger.jsonl", (t + late, t + late))
        self.assertEqual({k: v["trust"] for k, v in self.held().items()}, {"same#a": "checked/full", "sync#a": "checked/full", "edited#a": "unchecked"})
        self.assertEqual((self.notes["late"], self.notes["left out"]), (["edited"], []))
        self.assertIn("nothing in it reads as checked: edited", self.cli("drift")[1])

    def test_a_late_ledger_keeps_a_refusal_and_gives_no_false_reason(self):
        a, b, w = claim("a"), claim("b"), claim("w")
        d = self.run_folder("late", [a, b, w], [check(a, "FAIL"), check(b, "OK", "WARN"), check(w, "OK")], withdrawn=["w"])
        os.utime(d / "ledger.jsonl", (d.stat().st_mtime + 999,) * 2)
        self.assertEqual({k: holdings.label(v) for k, v in self.held().items()}, {"late#a": "check-failed", "late#b": "unchecked, warned: metadata"})
        self.assertIn("(left out: late#w: withdrawn)", self.cli("show", "late#w")[1])
        self.assertNotIn("left out", self.cli("show", "late#none")[1])

    def test_two_rows_under_one_id_are_not_told_apart(self):
        a = claim("a")
        self.run_folder("r", [a, {**a, "claim": "a different thing"}], [check(a, "OK")])
        got, _ = holdings.views()
        self.assertEqual([v["trust"] for v in got], ["unchecked", "unchecked"])

    def test_what_a_reader_said_is_taken_from_supportcheck(self):
        row, fine = claim("a"), check(claim("a"), "OK")
        self.assertEqual(holdings._trust(row, fine, "supports"), "checked/full")
        self.assertEqual(holdings._trust(row, fine, "partly"), "partly-supported")
        self.assertEqual(holdings._trust(row, fine, "does-not-support"), "check-failed")
        self.assertEqual(holdings._trust(row, fine, "unread"), "checked/full")
        self.assertEqual(holdings._trust(row, fine, "cannot"), "unchecked")
        self.assertEqual(holdings._trust(row, fine, "stale"), "unchecked")       # a refusal of the older form may still stand
        d = self.run_folder("r", [row], [check(row, "OK")])
        self.assertEqual(self.held()["r#a"]["reading"], "unread")
        (d / "support.json").write_text('{"schema": "something else"}', encoding="utf-8")
        self.assertEqual(self.held(), {})                                 # a reading nobody can read hides no refusal
        self.assertIn("r: ValueError", self.notes["unreadable"][0])

    def test_words_that_left_the_text_after_the_check(self):
        """Only a run with a reading can tell: supportcheck looks for the words again, citecheck.json does not keep them."""
        a, b = claim("a"), claim("b", support_span="words that are not there")
        d = self.run_folder("r", [a, b], [check(a, "OK"), check(b, "OK")])
        (d / "sources" / "xu.txt").write_text("We measured a loss of 1.4 dB per sample.", encoding="utf-8")
        (d / "support.json").write_text(json.dumps({"schema": holdings._module("supportcheck", holdings.SKILL_DIR / "verify").SCHEMA,
                                                    "packets": [], "rows": []}), encoding="utf-8")
        self.assertEqual({k: v["trust"] for k, v in self.held().items()}, {"r#a": "checked/full", "r#b": "unchecked"}, self.notes)


class TestLeftOut(Fixture):
    def test_only_delivered_runs_and_only_standing_claims(self):
        rows = [claim("a"), claim("b")]
        ok = [check(r, "OK") for r in rows]
        for state in ("open", "aborted", "superseded", "invalidated"):
            self.run_folder(state, rows, ok, state=state)
        d = self.run_folder("good", rows, ok, withdrawn=["b"])
        (d / "ledger_unconfirmed.jsonl").write_text(json.dumps(claim("c")), encoding="utf-8")
        self.assertEqual(set(self.held()), {"good#a"})
        self.assertEqual(sorted(self.notes["left out"]), ["aborted: aborted", "good#b: withdrawn", "invalidated: invalidated", "open: open", "superseded: superseded"])
        rc, out, _ = self.cli("show", "superseded#a", "good#nope")
        self.assertEqual(rc, 1)
        self.assertIn("left out: superseded: superseded", out)

    def test_one_broken_run_is_named_and_the_rest_answers(self):
        a = claim("a")
        self.run_folder("good", [a], [check(a, "OK")])
        (self.run_folder("bad", [a]) / "run.json").write_text("{", encoding="utf-8")
        self.assertEqual(set(self.held()), {"good#a"})
        rc, out, err = self.cli("have", DOI)
        self.assertEqual(rc, 3)
        self.assertIn("ALREADY HELD", out)
        self.assertIn("NOT READ: bad", err)

    def test_one_malformed_row_costs_its_own_run_only(self):
        a = claim("a")
        self.run_folder("good", [a, claim("n", source=12345)], [check(a, "OK")])
        self.run_folder("list_id", [claim(["x"])], [])
        self.run_folder("dict_check", [a], [{"claim_id": "a", "claim": a["claim"], "checks": [{"name": "support"}]}])
        self.assertEqual(set(self.held()), {"good#a", "good#n"})
        self.assertEqual([n.split(":")[0] for n in self.notes["unreadable"]], ["dict_check", "list_id"])
        self.assertEqual(self.cli("have", DOI)[0], 3)                    # answered, and said to be incomplete


class TestSurveyRows(Fixture):
    def rows(self, *rows):
        self.table.write_text(json.dumps([{"row_id": f"R{i}", "metric": "width_um", "value": 1, "unit": "um", "source_key": f"doi:{DOI}", **r}
                                          for i, r in enumerate(rows)]), encoding="utf-8")

    def test_a_valid_row_joins_its_claim_in_both_id_forms(self):
        a = claim("L1-C1")
        self.run_folder("run-l1", [a], [check(a, "OK")])
        self.rows({"ledger_claim_id": "L1-C1", "lane": "L1", "valid": True}, {"ledger_claim_id": "run-l1#L1-C1", "lane": "L9", "valid": True, "value": 2})
        got = self.held()
        self.assertEqual(set(got), {"run-l1#L1-C1"})
        self.assertEqual([r["value"] for r in got["run-l1#L1-C1"]["rows"]], [1, 2])

    def test_a_table_row_is_printed_whole_and_never_restated(self):
        """Reviews 2 and 3, 2026-12-22: `temp K 300` came from the design card, and ±2 um was printed as 2 um."""
        a = claim("L1-C1")
        self.run_folder("run-l1", [a], [check(a, "OK")])
        row = {"ledger_claim_id": "L1-C1", "lane": "L1", "valid": True, "value": 2.0, "plus_minus": True, "temp_K": 300,
               "inherited_from_design": ["temp_K"], "a_field_added_next_year": "x"}
        self.rows(row, {**row, "metric": "mass_g"}, {**row, "ledger_claim_id": "gone"})
        held = self.held()
        self.assertEqual(holdings.metrics_of(held["run-l1#L1-C1"]), "width_um, mass_g")
        _, out, _ = self.cli("show", "run-l1#L1-C1")
        shown = [json.loads(line.split("not checked here: ")[1]) for line in out.splitlines() if line.startswith("  row of survey,")]
        self.assertEqual(shown, json.loads(self.table.read_text(encoding="utf-8"))[:2])
        self.assertNotIn("2.0", held["survey:R2"]["says"])                       # the row without a claim: its quantity, no value
        self.assertIn('"plus_minus": true', self.cli("show", "survey:R2")[1])

    def test_a_row_without_a_standing_claim_is_never_called_checked(self):
        a = claim("L1-C1")
        self.run_folder("run-l1", [a], [check(a, "OK")])
        self.run_folder("run-l2", [a], [check(a, "OK")], state="superseded")
        self.rows({"ledger_claim_id": "gone", "lane": "L1", "valid": False, "problems": ["no verdict"]},
                  {"ledger_claim_id": "L1-C1", "lane": "L2", "valid": True},       # its run was replaced
                  {"ledger_claim_id": "L1-C1", "lane": "L1", "valid": False},      # says nothing its claim does not
                  {"ledger_claim_id": "L1-C1", "lane": "L1", "valid": "yes"})      # not the table's word for valid
        got = self.held()
        self.assertEqual({k: v["trust"] for k, v in got.items()}, {"run-l1#L1-C1": "checked/full", "survey:R0": "project-noted", "survey:R1": "project-noted"})
        self.assertEqual((got["survey:R0"]["warns"], got["survey:R1"]["warns"]), (["no verdict"], ["its claim is left out (run-l2: superseded)"]))
        self.assertEqual(got["run-l1#L1-C1"]["rows"], [])
        rc, out, _ = self.cli("show", f"{self.table}#survey:R0")           # the form recall's `where` gives
        self.assertEqual((rc, "[project-noted;" in out), (0, True))

    def test_a_row_whose_run_could_not_be_read_is_not_said_to_have_no_claim(self):
        self.run_folder("run-l1", [claim("L1-C1")])
        (self.home / "run-l1" / "run.json").write_text("{", encoding="utf-8")
        self.rows({"ledger_claim_id": "L1-C1", "lane": "L1", "valid": True})
        self.assertIn("could not be read", self.held()["survey:R0"]["warns"][0])

    def test_a_store_that_cannot_be_read_does_not_silence_the_other(self):
        a = claim("a")
        self.run_folder("r", [a], [check(a, "OK")])
        self.table.unlink()
        self.assertEqual(set(self.held()), {"r#a"})
        self.assertIn("survey", self.notes["unreadable"][0])
        self.assertEqual(self.cli("drift")[0], 3)

    def test_a_registry_that_cannot_be_read_is_said(self):
        for broken in ("other/1", "lse-holdings/1"):
            self.registry([{"name": "x", "adapter": "no-such", "path": ".", "owner": "o"}], broken)
            rc, _, err = self.cli("have", DOI)
            self.assertEqual(rc, 3)
            self.assertIn("NOT READ: registry", err)


class TestHave(Fixture):
    def setUp(self):
        super().setUp()
        a, b, c = claim("a"), claim("b", source="arXiv:2203.12989"), claim("c", source="unresolved:maker-page", source_text="sources/maker.txt")
        self.run_folder("r", [a, b, c], [check(x, "OK") for x in (a, b, c)],
                        sources=[{"identifier": "arXiv:2203.12989", "key": "doi:10.1038/s41467-023-40035-0", "aliases": ["arxiv:2203.12989"]}],
                        manifest={"maker": {"url": "https://www.maker.example/Specs/", "file": "sources/maker.txt"},
                                  "wall": {"url": "https://wall.example/p", "route": "hand_to_user"},
                                  "pasted": {"route": "paste", "origin_url": "https://paste.example/document/7", "file": "sources/pasted.txt"},
                                  "moved": {"url": "https://new.example/x", "requested_url": "http://old.example/x", "file": "sources/moved.txt"}})

    def ids(self, item, **kw):
        hits, _ = holdings.have([item], **kw)
        return [v["id"] for v in hits[0]["claims"]]

    def test_the_forms_one_paper_takes(self):
        for item in (DOI, DOI.upper(), f"doi:{DOI}", f"https://doi.org/{DOI}", f"https://pub.example/doi/pdf/{DOI}?download=true",
                     f"https://pub.example/article/{DOI}/full", f"https://pub.example/content/pdf/{DOI}.pdf", f"https://pub.example/x/{DOI}/full/html#s2",
                     f"https://pub.example/view?doi={DOI}&page=2", "https://pub.example/doi/10.1364%2FOE.25.013035"):
            self.assertEqual(self.ids(item), ["r#a"], item)
        for item in ("arXiv:2203.12989", "2203.12989v3", "https://arxiv.org/abs/2203.12989v2", "https://arxiv.org/pdf/2203.12989.pdf",
                     "https://www.arxiv.org/html/2203.12989v1", "10.48550/arXiv.2203.12989", "https://doi.org/10.48550/arXiv.2203.12989",
                     "https://www.nature.com/articles/s41467-023-40035-0.pdf", "10.1038/s41467-023-40035-0"):
            self.assertEqual(self.ids(item), ["r#b"], item)

    def test_what_is_not_held(self):
        for item in ("10.1364/oe.25.013036", "10.1364/oe.25.01303", "https://arxiv.org/abs/2203.12988", "https://arxiv.org/list/physics.optics/recent",
                     "https://pub.example/toc/oe/25", "loss 1.4 dB", "A study of made-up parts", "https://wall.example/p", ""):
            hits, _ = holdings.have([item])
            self.assertEqual((hits[0]["claims"], hits[0]["texts"], holdings.held_line(hits[0])), ([], [], ""), item)
        self.assertEqual(self.cli("have", "10.1364/oe.25.013036")[0], 1)

    def test_the_older_addresses_of_one_publisher(self):
        a = claim("old", source="10.1038/nphoton.2010.179")
        self.run_folder("r4", [a], [check(a, "OK")])
        for item in ("https://www.nature.com/articles/nphoton.2010.179", "https://www.nature.com/articles/nphoton.2010.179.pdf",
                     "https://www.nature.com/articles/nphoton.2010.179.epdf?sharing_token=x", "https://www.nature.com/articles/nphoton.2010.179."):
            self.assertEqual(self.ids(item), ["r4#old"], item)
        self.assertEqual(self.ids("https://www.nature.com/articles/nphoton.2010.17"), [])

    def test_digits_inside_a_doi_are_no_arxiv_id(self):
        a, p = claim("bell", source="10.1002/j.1538-7305.1969.tb01166.x"), claim("pat", source="US7031567B2")
        self.run_folder("r2", [a, p], [check(x, "OK") for x in (a, p)])
        self.assertEqual(self.ids("10.1002/j.1538-7305.1969.tb01166.x"), ["r2#bell"])
        for other in ("10.1002/j.1538-7305.1969.tb01167.x", "https://pub.example/doi/10.1002/j.1538-7305.1969.tb01167.x", "arXiv:2203.129891"):
            self.assertEqual(self.ids(other), [], other)
        self.assertEqual(self.ids("https://patents.google.com/patent/US7031567B2/en"), ["r2#pat"])
        self.assertEqual(self.ids("https://pub.example/US7031567B2/en"), [])

    def test_brackets_inside_a_doi_do_not_cut_it(self):
        """Review 2026-12-22: cut at `(`, 10.1016/s1364-6613(03)00028-7 left the key of every paper of that journal year."""
        old, sici = "10.1016/s1364-6613(03)00028-7", "10.1002/(sici)1097-4571(199806)49:8<693::aid-asi4>3.0.co;2-o"
        a, b = claim("old", source=f"doi:{old}"), claim("sici", source=sici)
        self.run_folder("r3", [a, b], [check(x, "OK") for x in (a, b)])
        for item in (old, f"https://doi.org/{old}", f"https://doi.org/{old.replace('(', '%28').replace(')', '%29')}", f"https://pub.example/doi/pdf/{old}.pdf",
                     f"(https://doi.org/{old})", f"<https://doi.org/{old}>"):
            self.assertEqual(self.ids(item), ["r3#old"], item)
        for item in (sici, f"https://doi.org/{sici}", "https://doi.org/" + sici.replace("<", "%3C").replace(">", "%3E")):
            self.assertEqual(self.ids(item), ["r3#sici"], item)
        for item in ("10.1016/s1364-6613(03)00999-9", "https://doi.org/10.1016/s1364-6613(03)00999-9", "10.1016/s1364-6613(03",
                     "https://doi.org/10.1002/(sici)1097-4571(199806)49:8<700::aid-asi5>3.0.co;2-o", "https://doi.org/10.1002/(sici"):
            self.assertEqual(self.ids(item), [], item)
        self.assertEqual(self.ids(f"(see https://doi.org/{DOI})"), ["r#a"])

    def test_an_address_without_an_identifier_matches_only_itself(self):
        self.assertEqual(self.ids("http://maker.example/Specs"), ["r#c"])
        self.assertEqual(self.ids("https://maker.example/specs"), [])
        hits, _ = holdings.have(["https://old.example/x"])
        self.assertEqual(([t["name"] for t in hits[0]["texts"]], hits[0]["claims"]), (["moved"], []))
        self.assertIn("no claim, only its text: r/sources/moved.txt", holdings.held_line(hits[0]))
        self.assertEqual([t["name"] for t in holdings.have(["https://paste.example/document/7"])[0][0]["texts"]], ["pasted"])

    def test_a_fault_never_leaves_with_the_exit_that_means_nothing_held(self):
        self.assertEqual(self.cli("have", "https://[x")[0], 1)              # the item names nothing
        real, holdings._address = holdings._address, lambda u: 1 / 0
        try:
            rc, _, err = self.cli("have", "https://maker.example/specs")
        finally:
            holdings._address = real
        self.assertEqual((rc, "NOT READ: this tool failed: ZeroDivisionError" in err), (3, True))

    def test_the_run_being_filled_does_not_answer(self):
        self.assertEqual(self.ids(DOI, exclude_run="r"), [])
        self.assertEqual(holdings.have(["https://maker.example/Specs"], exclude_run="r")[0][0]["texts"], [])
        self.assertEqual(self.ids(DOI, exclude_run="other"), ["r#a"])

    def test_the_line_and_the_record(self):
        rc, out, _ = self.cli("have", DOI, "10.1364/none")
        self.assertEqual(rc, 0)
        self.assertIn(f"ALREADY HELD: {DOI} -> 1 claims (checked/full 1): r#a", out)
        self.assertIn("not held: 10.1364/none", out)
        for name in ("r#a", str(self.home / "r" / "ledger.jsonl") + "#a"):
            rc, out, _ = self.cli("show", name)
            self.assertEqual((rc, "says:   a says the loss is 1.4 dB" in out, "[checked/full;" in out), (0, True, True), name)


class TestPassage(Fixture):
    """The original text around the quoted words: the source's own characters, or the reason there are none."""
    def one(self, text, span="loss of 1.4 dB", **more):
        row = claim("a", **more)
        row["support_span"] = span
        d = self.run_folder("r1", [row], [check(row, "OK")])
        if text is not None:
            (d / "sources" / "xu.txt").write_text(text, encoding="utf-8")
        return self.held()["r1#a"]

    def test_the_words_stand_in_their_context(self):
        v = self.one("The sample was placed on the stage. A total loss of 1.4 dB\nwas measured at 300 K in all samples.")
        p = holdings.passage(v)
        self.assertEqual((p["before"], p["words"], p["after"], p["why"]),
                         ("The sample was placed on the stage. A total", "loss of 1.4 dB", "was measured at 300 K in all samples.", ""))
        self.assertEqual(Path(p["file"]), self.home / "r1" / "sources" / "xu.txt")

    def test_a_line_break_in_the_quoted_words_does_not_hide_them(self):
        """The gate folds a hyphen at a line end, so the passage must find what the gate found; an escape beside them is shown read."""
        p = holdings.passage(self.one("a propa-\ngation length of 5 \\u03bcm here", span="propagation length of 5"))
        self.assertEqual((p["words"], p["after"]), ("propa- gation length of 5", "\u03bcm here"))

    def test_the_words_are_shown_where_they_stand_by_themselves(self):
        p = holdings.passage(self.one("Part A gives 1.5 dB. Part B gives 5 dB here. Part C gives 15 dB.", span="5 dB"))
        self.assertEqual((p["before"], p["note"]), ("Part A gives 1.5 dB. Part B gives", ""))

    def test_several_places_are_said(self):
        p = holdings.passage(self.one("Part B gives 5 dB. Part C gives 5 dB.", span="5 dB"))
        self.assertEqual((p["before"], p["note"]), ("Part B gives", "the first of 2 places where they stand"))

    def test_words_cut_out_of_a_longer_one_are_said(self):
        p = holdings.passage(self.one("a loss of 1.5 dB only", span="5 dB"))
        self.assertEqual((p["words"], p["note"]), ("5 dB", "they begin or end inside a longer word or number there"))

    def test_words_cut_out_at_every_place_are_said_too(self):
        p = holdings.passage(self.one("Part A gives 1.5 dB. Part C gives 15 dB.", span="5 dB"))
        self.assertEqual((p["words"], p["note"]), ("5 dB", "they begin or end inside a longer word or number in each of the 2 places"))

    def test_an_escape_beside_the_words_is_no_letter(self):
        p = holdings.passage(self.one("a loss of \\u22645 dB only", span="5 dB"))
        self.assertEqual((p["before"], p["note"]), ("a loss of \u2264", ""))

    def test_a_file_outside_the_run_is_not_read(self):
        v = self.one("x")
        (self.home / "private.txt").write_text("secret loss of 1.4 dB", encoding="utf-8")
        for ref in ("../private.txt", str(self.home / "private.txt")):
            p = holdings.passage({**v, "text": ref})
            self.assertEqual((p["words"], p["why"]), ("", "its source file is outside the run's folder"), ref)

    def test_half_a_character_and_unseen_ones_do_not_get_out(self):
        self.assertEqual(holdings.shown("a\x1b[31m\nb\x00c"), "a [31m b c")
        self.assertEqual(holdings.shown("a \\ud835\\udc65 b \\ud835 c \ud835 d\u200be\U000e0041\nf"), "a \U0001d465 b \ufffd c \ufffd de f")

    def test_the_context_is_cut_at_words(self):
        p = holdings.passage(self.one("alpha " * 100 + "loss of 1.4 dB" + " omega" * 100), around=20)
        self.assertEqual((p["before"], p["after"]), ("alpha alpha alpha", "omega omega omega"))

    def test_nothing_to_show_is_said_with_its_reason(self):
        self.assertEqual(holdings.passage(self.one("the text speaks of something else"))["why"], "the quoted words are not in the stored text")

    def test_a_missing_file_no_text_and_no_words(self):
        v = self.one(None)
        p = holdings.passage(v)
        self.assertEqual((p["why"], p["file"]), ("its stored source file could not be read", "sources/xu.txt: FileNotFoundError"))
        self.assertIn("could not be read (sources/xu.txt: FileNotFoundError)", self.cli("show", "r1#a")[1])
        self.assertEqual(holdings.passage({**v, "text": ""})["why"], "no source text is stored for it")
        self.assertEqual(holdings.passage({**v, "span": " "})["why"], "it quotes no words")
        p = holdings.passage({**v, "text": "pages:D:/private/nowhere.pdf#p=1"})
        self.assertEqual(p["why"], "the stored page of its source could not be read")
        self.assertIn("nowhere.pdf", p["file"])      # the path stands in the one field a door leaves empty

    def test_show_prints_it(self):
        self.one("A total loss of 1.4 dB was measured.")
        self.assertIn("passage: ...A total [[loss of 1.4 dB]] was measured....  <- ", self.cli("show", "r1#a")[1])


class TestDoor(Fixture):
    """A store leaves this machine only through a door it names."""
    def views_with(self, **store):
        row = claim("a")
        if not (self.home / "r1").exists():
            self.run_folder("r1", [row], [check(row, "OK")])
        self.registry([{"name": "ev", "adapter": "evidence_runs", "path": str(self.home), "owner": "skill", **store}])
        return self.held()["r1#a"]

    def test_who_may_read(self):
        shut, opened = self.views_with(), self.views_with(local_only=True, open_to=["chat-owner-1to1"])
        self.assertEqual([holdings.readable(shut, d) for d in ("", "chat-owner-1to1")], [True, False])       # not said = stays here
        self.assertEqual([holdings.readable(opened, d) for d in ("", "chat-owner-1to1", "chat-group")], [True, True, False])
        self.assertTrue(holdings.readable(self.views_with(local_only=False), "chat-group"))

    def test_a_table_row_carries_its_own_stores_doors(self):
        self.registry([{"name": "survey", "adapter": "claim_rows", "path": str(self.table), "owner": "p", "lane_run": "run-{lane}", "open_to": ["x"]}])
        self.table.write_text(json.dumps([{"row_id": "R1", "metric": "m", "support_span": "s", "source_key": "k", "valid": False}]), encoding="utf-8")
        v = self.held()["survey:R1"]
        self.assertEqual([holdings.readable(v, d) for d in ("x", "y")], [True, False])

    def test_a_door_list_written_as_one_word_is_refused(self):
        self.registry([{"name": "ev", "adapter": "evidence_runs", "path": str(self.home), "owner": "skill", "open_to": "chat-owner-1to1"}])
        with self.assertRaisesRegex(holdings.StoreError, "open_to is not a list"):
            holdings.registry()


class TestCost(unittest.TestCase):
    def test_the_lookup_side_does_not_load_idutils(self):
        """The recall leg calls `views`; idutils alone costs about half a second."""
        code = "import sys; sys.path.insert(0, sys.argv[1]); import holdings; holdings.views(); print('idutils' in sys.modules)"
        with tempfile.TemporaryDirectory() as t:
            reg = Path(t) / "h.json"
            reg.write_text(json.dumps({"schema": "lse-holdings/1", "stores": [{"name": "ev", "adapter": "evidence_runs", "path": t, "owner": "o"}]}), encoding="utf-8")
            r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(HERE.parent)], capture_output=True, text=True, encoding="utf-8",
                               env={**os.environ, "LSE_HOLDINGS": str(reg), "LSE_RUN_HOME": t}, timeout=60)
        self.assertEqual(r.stdout.strip(), "False", r.stderr)


class TestTheRealRegistry(unittest.TestCase):
    def test_it_is_well_formed(self):
        """The shipped registry parses, names known adapters, and spells no machine folder."""
        old = os.environ.pop("LSE_HOLDINGS", None)
        try:
            stores = holdings.registry()
        finally:
            if old is not None:
                os.environ["LSE_HOLDINGS"] = old
        self.assertTrue(stores)
        self.assertTrue(all(s["path"].startswith("${") for s in stores), stores)


if __name__ == "__main__":
    unittest.main()
