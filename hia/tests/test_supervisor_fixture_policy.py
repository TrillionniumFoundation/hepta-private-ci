#!/usr/bin/env python3
"""Focused admission controls; actual Supervisor behavior runs through its parents."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crash_fixture_policy as C
import supervisor_fixture_policy as S

REPO = Path(__file__).resolve().parents[2]


class SupervisorFixturePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        source = self.repo / S.SOURCE
        source.parent.mkdir(parents=True)
        source.write_bytes((REPO / S.SOURCE).read_bytes())
        self.path = self.repo / "inventory.json"
        names = (*S.PARENTS, "paired_fixture_survives_a_closed_probe", S.WORKER)
        cases = {
            name: {"kind": "test", "ignored": name == S.WORKER,
                   "filter-match": ({"status": "mismatch", "reason": "ignored"}
                                    if name == S.WORKER else {"status": "matches"})}
            for name in names
        }
        self.data = {"test-count": len(cases), "rust-suites": {
            S.BINARY: {"binary-id": S.BINARY, "package-name": S.PACKAGE,
                       "status": "listed", "testcases": cases}}}

    def admit(self, data=None):
        self.path.write_text(json.dumps(self.data if data is None else data))
        return S.admit_inventory(self.repo, self.path)

    def cases(self, selection):
        return [ET.Element("testcase", classname=binary, name=name)
                for binary, name in selection["selected_test_ids"]]

    def test_exact_child_and_both_actual_parents(self):
        selection = self.admit()
        result = S.admit_result(selection, self.cases(selection), ["1"])
        self.assertEqual(result["executed_test_count"], 3)
        self.assertEqual(result["required_parent_ids"],
                         [[S.BINARY, name] for name in S.PARENTS])
        self.assertTrue(C.has_fixture(S.PACKAGE))
        self.assertNotIn("--run-ignored", C.inventory_command(S.PACKAGE, False, self.path))
        self.assertEqual(C.admit_result(selection, self.cases(selection), ["1"]), result)

    def test_missing_either_parent_is_rejected(self):
        for parent in S.PARENTS:
            with self.subTest(parent=parent):
                value = copy.deepcopy(self.data)
                del value["rust-suites"][S.BINARY]["testcases"][parent]
                value["test-count"] -= 1
                with self.assertRaises(ValueError):
                    self.admit(value)

    def test_any_additional_ignored_test_is_rejected(self):
        value = copy.deepcopy(self.data)
        row = value["rust-suites"][S.BINARY]["testcases"][S.PARENTS[0]]
        row.update(ignored=True, **{"filter-match": {"status": "mismatch", "reason": "ignored"}})
        with self.assertRaises(ValueError):
            self.admit(value)

    def test_direct_or_wrongly_filtered_child_is_rejected(self):
        value = copy.deepcopy(self.data)
        value["rust-suites"][S.BINARY]["testcases"][S.WORKER]["filter-match"] = {"status": "matches"}
        with self.assertRaises(ValueError):
            self.admit(value)

    def test_wrong_binary_and_missing_child_are_rejected(self):
        for changed in ("renamed_child", None):
            with self.subTest(changed=changed):
                value = copy.deepcopy(self.data)
                row = value["rust-suites"][S.BINARY]["testcases"].pop(S.WORKER)
                if changed:
                    value["rust-suites"][S.BINARY]["testcases"][changed] = row
                else:
                    value["test-count"] -= 1
                with self.assertRaises(ValueError):
                    self.admit(value)

    def test_source_drift_is_rejected(self):
        with (self.repo / S.SOURCE).open("ab") as stream:
            stream.write(b"\n")
        with self.assertRaises(ValueError):
            self.admit()

    def test_actual_junit_must_equal_every_selected_identity(self):
        selected = self.admit()
        cases = self.cases(selected)
        for actual in (cases[:-1], cases + cases[:1]):
            with self.subTest(count=len(actual)):
                with self.assertRaises(ValueError):
                    S.admit_result(selected, actual, ["1"])

    def test_skip_count_and_delegation_metadata_are_exact(self):
        selected = self.admit()
        for skipped in ([], ["0"], ["2"]):
            with self.subTest(skipped=skipped):
                with self.assertRaises(ValueError):
                    S.admit_result(selected, self.cases(selected), skipped)
        wrong = copy.deepcopy(selected)
        wrong["required_parent_ids"] = [[S.BINARY, S.PARENTS[0]]]
        with self.assertRaises(ValueError):
            S.admit_result(wrong, self.cases(selected), ["1"])


if __name__ == "__main__":
    unittest.main()
