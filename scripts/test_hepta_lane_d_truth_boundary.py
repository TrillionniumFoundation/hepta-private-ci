#!/usr/bin/env python3
"""Declared caller source checks remain mandatory without execution claims."""

import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).with_name("hepta-lane-d-semantic-conformance.py")
SPEC = importlib.util.spec_from_file_location("lane_d_truth_boundary", SCRIPT)
assert SPEC and SPEC.loader
LANE_D = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LANE_D)


class LaneDDeclaredCallerTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        self.root.mkdir()
        self.source_path = "caller.rs"
        (self.root / self.source_path).write_text(
            "pub fn read_only_caller() {}\n", encoding="utf-8"
        )
        patch = mock.patch.object(LANE_D, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.row = {
            "module": "utility.ndu",
            "dimensions": {
                "productCaller": {"authenticatedProductionEstablished": False},
                "productionWriter": {"activated": False},
                "independentAcceptance": {"established": False},
                "activation": {"established": False},
                "release": {"established": False},
            },
        }
        self.mapping = {
            "claimBoundary": {
                "productionImplementation": False,
                "productExecutionProved": False,
                "independentAcceptance": False,
                "activation": False,
                "release": False,
            },
            "productCallers": [
                {
                    "sourcePath": self.source_path,
                    "nativeSymbol": "crate::read_only_caller",
                }
            ],
        }

    def check(self, claim: bool | None) -> None:
        boundary = self.mapping["claimBoundary"]
        key = "requestLocalReadOnlyProductExecutionProved"
        if claim is None:
            boundary.pop(key, None)
        else:
            boundary[key] = claim
        LANE_D.verify_truth_boundary(self.row, self.mapping)

    def test_missing_declared_symbol_rejected_in_every_claim_state(self) -> None:
        self.mapping["productCallers"][0]["nativeSymbol"] = "missing_read_only_caller"
        for claim in (None, False, True):
            with self.subTest(claim=claim):
                with self.assertRaisesRegex(
                    SystemExit, "missing read-only caller symbol"
                ):
                    self.check(claim)

    def test_valid_source_does_not_mutate_or_promote_claims(self) -> None:
        for claim in (None, False, True):
            for wording in (
                "unproved",
                "request_local_read_only_established",
                "editorial",
            ):
                with self.subTest(claim=claim, wording=wording):
                    self.row["dimensions"]["productCaller"]["state"] = wording
                    key = "requestLocalReadOnlyProductExecutionProved"
                    if claim is None:
                        self.mapping["claimBoundary"].pop(key, None)
                    else:
                        self.mapping["claimBoundary"][key] = claim
                    before = copy.deepcopy((self.row, self.mapping))
                    self.check(claim)
                    self.assertEqual((self.row, self.mapping), before)

    def test_proved_read_only_execution_requires_declared_callers(self) -> None:
        for present in (False, True):
            with self.subTest(present=present):
                self.mapping.pop("productCallers", None)
                if present:
                    self.mapping["productCallers"] = []
                with self.assertRaisesRegex(SystemExit, "missing read-only caller"):
                    self.check(True)

    def test_unproved_execution_can_have_no_caller_declaration(self) -> None:
        for claim in (None, False):
            for present in (False, True):
                with self.subTest(claim=claim, present=present):
                    self.mapping.pop("productCallers", None)
                    if present:
                        self.mapping["productCallers"] = []
                    self.check(claim)

    def test_later_declared_caller_cannot_hide_behind_valid_first_caller(self) -> None:
        self.mapping["productCallers"].append(
            {"sourcePath": self.source_path, "nativeSymbol": "missing_read_only_caller"}
        )
        for claim in (None, False, True):
            with self.subTest(claim=claim):
                with self.assertRaisesRegex(
                    SystemExit, "missing read-only caller symbol"
                ):
                    self.check(claim)

    def test_source_path_checks_apply_when_execution_is_unproved(self) -> None:
        (self.root.parent / "outside.rs").write_text(
            "pub fn read_only_caller() {}\n", encoding="utf-8"
        )
        for path, error in (
            ("missing.rs", "missing caller source"),
            ("../outside.rs", "caller-path escape"),
        ):
            for claim in (None, False):
                with self.subTest(path=path, claim=claim):
                    self.mapping["productCallers"][0]["sourcePath"] = path
                    with self.assertRaisesRegex(SystemExit, error):
                        self.check(claim)

    def test_non_list_caller_declarations_are_rejected(self) -> None:
        for callers in (None, False, {}, "caller.rs"):
            with self.subTest(callers=callers):
                self.mapping["productCallers"] = callers
                with self.assertRaisesRegex(SystemExit, "invalid caller list"):
                    self.check(False)

    def test_malformed_caller_fields_are_rejected(self) -> None:
        valid = self.mapping["productCallers"][0]
        cases = (
            (None, "invalid caller declaration"),
            ({}, "invalid caller source path"),
            ({**valid, "sourcePath": False}, "invalid caller source path"),
            ({**valid, "sourcePath": ""}, "invalid caller source path"),
            ({"sourcePath": self.source_path}, "invalid caller native symbol"),
            ({**valid, "nativeSymbol": False}, "invalid caller native symbol"),
            ({**valid, "nativeSymbol": ""}, "invalid caller native symbol"),
            ({**valid, "nativeSymbol": "crate::"}, "invalid caller native symbol"),
        )
        for caller, error in cases:
            with self.subTest(caller=caller):
                self.mapping["productCallers"] = [caller]
                with self.assertRaisesRegex(SystemExit, error):
                    self.check(False)


if __name__ == "__main__":
    unittest.main()
