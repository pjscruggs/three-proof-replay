"""Offline tests. Run with python -B -m unittest -v."""

import hashlib
import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import archives
import bundle
import coverage_check
import matching
import orders
import overlap
import passages
import spacing
import verify
from sources import Corpus, EVIDENCE, ROOT, identify, table, write


class Distribution(unittest.TestCase):
    def test_portable_text(self):
        for name in bundle.FILES + ["SHA256SUMS"]:
            if name.endswith(".gz"):
                continue
            data = (ROOT / name).read_bytes()
            self.assertNotIn(b"\r", data, name)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"), name)
            self.assertIsNone(
                re.search(
                    r"""(?:^|[\s"'(])(?:[a-zA-Z]:[\\/]|/(?:home|Users)/)""",
                    data.decode("utf-8"),
                    re.MULTILINE,
                ),
                name,
            )

    def test_file_error_omits_directories(self):
        exc = FileNotFoundError(2, "missing", str(Path.home() / "absent.tar.gz"))
        self.assertEqual(archives.diagnostic(exc), "FileNotFoundError (absent.tar.gz)")

    def test_bundle_entries(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            dest = Path(tmp) / "sample.zip"
            bundle.bundle(dest)
            with ZipFile(dest) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(
                    archive.namelist(),
                    ["three-proof-replay/" + p for p in sorted(bundle.FILES + ["SHA256SUMS"])],
                )
                for entry in archive.infolist():
                    self.assertEqual(entry.date_time, (1980, 1, 1, 0, 0, 0))
                    self.assertEqual(entry.create_system, 3)
                    self.assertEqual(entry.external_attr >> 16, 0o100644)
                    self.assertFalse(entry.extra or entry.comment)
            with self.assertRaises(FileExistsError):
                bundle.bundle(dest)


class Inputs(unittest.TestCase):
    def test_three_releases(self):
        counts = Counter(item["release"] for item in archives.INPUTS)
        self.assertEqual(counts, {"N": 1, "A": 8, "D": 14})
        self.assertEqual(len(archives.INPUTS[0]["join_in_order"]), 14)
        self.assertEqual(sum(item["lean_files"] for item in archives.INPUTS), 314077)

    def test_modified_cache_fails_offline(self):
        item = {"file": "archive", "sha256": hashlib.sha256(b"good").hexdigest(), "bytes": 4}
        with tempfile.TemporaryDirectory() as tmp, patch.object(archives, "INPUTS", [item]):
            directory = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                archives.prepare(directory, True)
            (directory / "archive").write_bytes(b"oops")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                archives.prepare(directory, True)
            self.assertEqual((directory / "archive").read_bytes(), b"oops")

    def test_assembly_in_order(self):
        parts = {"b": b"first", "a": b"last"}
        item = {
            "join_in_order": ["b", "a"],
            "bytes": 9,
            "sha256": hashlib.sha256(b"firstlast").hexdigest(),
        }
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(archives, "append_url", lambda f, url, limit: f.write(parts[url])),
        ):
            target = Path(tmp) / "assembled"
            archives.download(target, item)
            self.assertEqual(target.read_bytes(), b"firstlast")

    def test_both_resolution_trees(self):
        self.assertEqual(identify("A", "Resolution/ResolutionCharZero/X.lean")[0], "S")
        self.assertEqual(
            identify(
                "A",
                "Resolution/Desingularization/LogResolution/"
                "ResolutionOverIntegers/HironakaResolution/X.lean",
            )[0],
            "E",
        )
        self.assertEqual(
            identify("D", "Arithmetic/project-04/src/R/M12345.lean"),
            ("D", "R.M12345", "project-04"),
        )


class Matches(unittest.TestCase):
    def test_ties_and_boundary(self):
        c = Corpus({1: "a", 2: "b", 3: "c"}, {1: "N", 2: "S", 3: "S"}, {})
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            write(p / "modules.tsv", "id view rare", [(1, 0, 8), (2, 2, 8), (3, 2, 8)])
            for n, expected in [(4, {}), (3, {1: 2})]:
                write(p / "candidates.tsv", "left right shared", [(1, 2, 4), (1, 3, n)])
                self.assertEqual(orders.select(c, p)["NS"], expected)

    def test_all_six_pairs_required(self):
        pairs = {a + b: {i: j} for i, a in enumerate("NESD") for j, b in enumerate("NESD") if i < j}
        self.assertEqual(orders.all_four(pairs), {0: (0, 1, 2, 3)})
        pairs["ED"].clear()
        self.assertFalse(orders.all_four(pairs))

    def test_complete_targets_unmatched_caller_and_indirect_route(self):
        modules = {i: matching.Module(0, i, 0, 0, i, 4) for i in range(4)}
        graph = {0: [1, 2], 1: [3], 2: [], 3: [2]}
        self.assertEqual(matching.eligible(modules, graph, {1: 8}), {})
        self.assertEqual(matching.eligible(modules, graph, {1: 8, 2: 9}), {0: [8, 9]})
        self.assertEqual(matching.alternate(graph, 0, 2), [0, 1, 3, 2])
        self.assertEqual(matching.alternate(graph, 0, 1), [])

    def test_spaces_unicode_and_newlines(self):
        a = passages.span(["def long :=", "", "\tφ"], 1, 5)
        b = passages.span(["def x := π"], 1, 5)
        self.assertEqual(a.substitute(b), ["def x :=", "", "\tπ"])
        self.assertEqual(a.positions[-1], (3, 2))
        with self.assertRaises(ValueError):
            passages.span(["def x := π"], 1, 4)

    def test_renaming_is_bijective_and_preserves_layout(self):
        self.assertEqual(coverage_check.renaming("x x", "y y"), {"x": "y"})
        for bad in ("y z", "y  y"):
            with self.assertRaises(ValueError):
                coverage_check.renaming("x x", bad)
        with self.assertRaises(ValueError):
            coverage_check.renaming("x y", "z z")

    def test_exclude_test_file_and_ambiguous_readings(self):
        rows = [
            ("w000000", 1, "a", "b", 0, 1, "heading"),
            ("w000000", 1, "b", "b", 1, 2, "body"),
            ("w000000", 2, "b", "b", 2, 3, "body"),
            ("w000000", 3, "c", "c", 3, 4, "body"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            totals = [passages.held_out(rows[:i], Path(tmp))["predictions"] for i in (2, 3, 4)]
            self.assertEqual(totals, [0, 1, 0])

    def test_padding_position_and_width(self):
        old = "  · have hgt : s.length < j := by omega"
        new = "    rw [w175748 s t i j hi h,"
        self.assertEqual(
            spacing.predict(old, "    rw [concatUpperIso_hom_of_pos s t i j hi h,", old, new),
            "3+17",
        )
        self.assertEqual(
            spacing.predict(old, "    rw [concatObjIsoRight_hom_of_pos s t i j hi h,", old, new),
            "2+19",
        )
        self.assertEqual(spacing.observed(new), "-")
        self.assertEqual(spacing.observed(new.replace("s t", "s" + " " * 18 + "t")), "3+17")
        self.assertEqual(spacing.predict(old, "  missing", old, new), "NA")


class Overlap(unittest.TestCase):
    def test_fractional_lines_and_double_credit(self):
        raw = "α b\nc".encode()
        result = list(overlap.weights(raw, "0:2 1:1 1:1", 3, [(1, 3, 100)]))
        self.assertEqual(result, [(100, 1, 3, 1, 2, 1.5)])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            list(overlap.weights(raw, "0:2 1:1 1:1", 3, [(0, 2, 100), (1, 3, 101)]))
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            overlap.project(raw, "0:1", 1)

    def test_one_copy(self):
        pieces = {1: (7, 3, 0), 2: (3, 3, 1)}
        values = {1: {1: [0.8, 0.5], 2: [0.7], 4: [0.6]}, 2: {1: [0.4], 2: [0.3]}}
        stats = overlap.summarize(pieces, values, {1})
        self.assertEqual(stats["copies_excluded"], 1)
        self.assertEqual(stats["all_three"]["line_equivalents"], 0.5)
        with self.assertRaisesRegex(ValueError, "Copy link"):
            overlap.summarize({1: (7, 3, 0), 2: (3, 2, 1)}, values, set())

    def test_reports(self):
        result = verify.calculate(verify.REFERENCE)
        verify.check_evidence(result)
        self.assertEqual(
            result, json.loads((ROOT / "reference/summary.json").read_text(encoding="utf8"))
        )
        self.assertEqual(
            sum(1 for r in table(EVIDENCE / "overruns.tsv") if r["has_prefix"] == "1"), 119
        )
        self.assertEqual(result["imports"]["standard"]["ordered_after"], 281)


if __name__ == "__main__":
    unittest.main()
