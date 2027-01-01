#!/usr/bin/env python3
"""Reject rebinding the Python manifest's original semantic evidence."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
PATH = "hia/external_system_manifest_encoding.buffer_contract.json"
SPEC = importlib.util.spec_from_file_location(
    "current_source_dag", ROOT / "tools/refresh_hia_union_current_bindings_v2.py"
)
AUTHOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUTHOR)


class CurrentSourcesRefreshTests(unittest.TestCase):
    def setUp(self):
        self.document = json.loads((ROOT / PATH).read_bytes())

    def read(self, path):
        return (ROOT / path).read_bytes()

    def test_legacy_inventory_does_not_read_python_inputs(self):
        def forbidden(path):
            self.fail("legacy inventory unexpectedly read " + path)

        AUTHOR.check_python_originals(
            "hia/old.buffer_contract.json", {"qualification_inputs": []}, forbidden
        )

    def test_exact_python_originals_are_read_in_full(self):
        observed = []

        def read(path):
            observed.append(path)
            return self.read(path)

        AUTHOR.check_python_originals(PATH, self.document, read)
        self.assertEqual(
            observed,
            [
                "hia/fixtures/external_system_manifest_encoding/proposal_original.py",
                "tools/hepta-engineering-control/test_assimilation_contracts.py",
            ],
        )

    def test_unknown_inventory_owner_or_schema_is_rejected(self):
        for key, value in (
            ("schema", "unknown"),
            ("module", "another_module"),
            ("current_sources", {}),
        ):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.document)
                changed[key] = value
                with self.assertRaises((AssertionError, KeyError, TypeError)):
                    AUTHOR.check_python_originals(PATH, changed, self.read)
        with self.assertRaises(AssertionError):
            AUTHOR.check_python_originals(
                "hia/another.buffer_contract.json", self.document, self.read
            )

    def test_complete_declared_population_is_required(self):
        for value in (True, "54", 53, 55):
            with self.subTest(value=value):
                changed = copy.deepcopy(self.document)
                changed["qualification"]["python_import_closure"][
                    "current_source_descriptors"
                ] = value
                with self.assertRaises(AssertionError):
                    AUTHOR.check_python_originals(PATH, changed, self.read)
        changed = copy.deepcopy(self.document)
        changed["current_sources"].pop()
        with self.assertRaises(AssertionError):
            AUTHOR.check_python_originals(PATH, changed, self.read)

    def test_frozen_source_identity_and_complete_bytes_are_required(self):
        for key in ("semantic_reference", "preserved_original_tests"):
            for field, value in (
                ("bytes", True),
                ("bytes", 0),
                ("sha256", "0" * 64),
                ("git_blob", "0" * 40),
            ):
                with self.subTest(key=key, field=field, value=value):
                    changed = copy.deepcopy(self.document)
                    changed[key][field] = value
                    with self.assertRaises(AssertionError):
                        AUTHOR.check_python_originals(PATH, changed, self.read)
        for replaced in (
            self.document["semantic_reference"]["frozen_fixture"],
            self.document["preserved_original_tests"]["path"],
        ):
            with self.subTest(replaced=replaced):
                def damaged(path):
                    raw = self.read(path)
                    return raw[:-1] + b"x" if path == replaced else raw

                with self.assertRaises(AssertionError):
                    AUTHOR.check_python_originals(PATH, self.document, damaged)

    def test_original_paths_and_test_claims_cannot_be_relaxed(self):
        mutations = [
            ("semantic_reference", "frozen_fixture", "other.py"),
            ("preserved_original_tests", "path", "other.py"),
            ("preserved_original_tests", "whole_file_unchanged", False),
            ("preserved_original_tests", "methods", True),
            ("preserved_original_tests", "methods", 1),
            ("preserved_original_tests", "skips_permitted", False),
            ("preserved_original_tests", "skips_permitted", 1),
        ]
        for group, key, value in mutations:
            with self.subTest(group=group, key=key, value=value):
                changed = copy.deepcopy(self.document)
                changed[group][key] = value
                with self.assertRaises(AssertionError):
                    AUTHOR.check_python_originals(PATH, changed, self.read)

    def test_only_current_fingerprints_are_removed_for_inverse_check(self):
        changed = copy.deepcopy(self.document)
        changed["current_sources"][0].update(bytes=0, sha256="1" * 64, git_blob="2" * 40)
        self.assertEqual(AUTHOR.noncurrent(changed), AUTHOR.noncurrent(self.document))
        for mutate in (
            lambda d: d["current_sources"][0].update(path="other.py"),
            lambda d: d["source_origin"].update(historical_qualification_transferred=True),
            lambda d: d["qualification"]["status"].update(formal_raw_abi_gate_passed=True),
            lambda d: d["semantic_reference"].update(sha256="1" * 64),
        ):
            changed = copy.deepcopy(self.document)
            mutate(changed)
            self.assertNotEqual(
                AUTHOR.noncurrent(changed), AUTHOR.noncurrent(self.document)
            )

    def test_original_identities_match_independent_formal_gate_constants(self):
        self.assertEqual(
            self.document["semantic_reference"]["sha256"],
            "db8c740910b62f52469d6fe903d3a04ac30bd97932f045a7288b9247cbb33975",
        )
        self.assertEqual(
            self.document["preserved_original_tests"]["sha256"],
            "6ac80c6dea065f48b7e24fddbe498734b829b3c68cd9f4636d299a71b5edfacc",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
