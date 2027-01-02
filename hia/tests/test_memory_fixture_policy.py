"""Reject omitted memory workloads and falsely counted crash helper results."""

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import memory_fixture_policy as policy


class MemoryFixtureSelectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-memory-selection-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        sources = {}
        for name in policy.SOURCES:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name in policy.ORIGINAL_SOURCE_PREFIXES:
                current = Path(__file__).resolve().parents[2] / name
                path.write_bytes(current.read_bytes())
            else:
                path.write_text("reviewed fixture: " + name + "\n")
            sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        binding = patch.object(policy, "SOURCES", sources)
        binding.start()
        self.addCleanup(binding.stop)
        original = Path(__file__).resolve().parents[2] / policy.ORIGINAL_INVENTORY
        retained = self.repo / policy.ORIGINAL_INVENTORY
        retained.parent.mkdir(parents=True)
        retained.write_bytes(original.read_bytes())
        for view in policy.ORIGINAL_SOURCE_VIEWS.values():
            view_source = Path(__file__).resolve().parents[2] / view["path"]
            view_target = self.repo / view["path"]
            view_target.parent.mkdir(parents=True, exist_ok=True)
            view_target.write_bytes(view_source.read_bytes())
        cases = json.loads(original.read_bytes())["cases"]
        self.ordinary = next(row["name"] for row in cases
                             if not row["ignored"] and row["name"] not in policy.HELPERS)
        self.data = {"test-count": 313, "rust-suites": {policy.BINARY: {
            "binary-id": policy.BINARY, "package-name": policy.PACKAGE, "status": "listed",
            "testcases": {row["name"]: {"kind": "test", "ignored": row["ignored"],
                                       "filter-match": {"status": "matches"}} for row in cases},
        }}}
        self.inventory = self.repo / "inventory.json"

    def selection(self):
        self.inventory.write_text(json.dumps(self.data))
        return policy.admit_inventory(self.repo, self.inventory)

    def cases(self, selection):
        return [ET.Element("testcase", classname=binary, name=name)
                for binary, name in selection["selected_test_ids"]]

    def test_all_seven_original_parents_run_and_children_are_not_passes(self):
        selected = self.selection()
        result = policy.admit_result(selected, self.cases(selected), ["3", "3"])
        self.assertEqual((result["compiled_test_count"], result["executed_test_count"],
                          result["excluded_fixture_count"]), (313, 310, 3))
        self.assertEqual(len(result["qualification_parent_ids"]), 7)
        self.assertEqual(len(result["helper_parent_ids"]), 3)

    def test_each_source_binding_is_required(self):
        for name in policy.SOURCES:
            with self.subTest(source=name):
                path = self.repo / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.assertRaisesRegex(ValueError, "source needs renewed review"):
                    self.selection()
                path.write_bytes(original)

    def test_missing_parent_or_child_blocks_selection(self):
        original = copy.deepcopy(self.data)
        for missing in (*policy.HELPERS, *policy.PARENTS, self.ordinary):
            with self.subTest(missing=missing):
                self.data = copy.deepcopy(original)
                del self.data["rust-suites"][policy.BINARY]["testcases"][missing]
                self.data["test-count"] -= 1
                with self.assertRaises(ValueError):
                    self.selection()

    def test_complete_original_outbox_prefix_retains_its_independent_binding(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        original = policy.ORIGINAL_SOURCE_PREFIXES[name]
        self.assertEqual(original, {
            "bytes": 102753,
            "sha256": "03a9cba1b1a4f3547491ed0185814d2155eaa7f952185a88361c77a9e0d76e7b",
        })
        data = policy.original_source_view(self.repo, name)
        self.assertGreater(len(data), original["bytes"])
        self.assertEqual(hashlib.sha256(data[:original["bytes"]]).hexdigest(),
                         original["sha256"])
        self.assertEqual(policy.admit_sources(self.repo), policy.SOURCES)

    def test_renewing_full_hash_cannot_admit_a_changed_or_truncated_original_prefix(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        path = self.repo / name
        original = path.read_bytes()
        for changed in (bytes([original[0] ^ 1]) + original[1:],
                        original[:policy.ORIGINAL_SOURCE_PREFIXES[name]["bytes"] - 1]):
            with self.subTest(bytes=len(changed)):
                path.write_bytes(changed)
                sources = {**policy.SOURCES, name: hashlib.sha256(changed).hexdigest()}
                with patch.object(policy, "SOURCES", sources):
                    with self.assertRaisesRegex(ValueError, "original memory fixture prefix changed"):
                        self.selection()
        path.write_bytes(original)

    def test_unreviewed_ignored_and_expression_filtered_tests_are_rejected(self):
        cases = self.data["rust-suites"][policy.BINARY]["testcases"]
        for ignored, match in ((True, {"status": "matches"}),
                               (False, {"status": "mismatch", "reason": "expression"})):
            cases[self.ordinary] = {"kind": "test", "ignored": ignored, "filter-match": match}
            with self.assertRaisesRegex(ValueError, "ignored or filtered|filtered memory"):
                self.selection()

    def test_reviewed_identities_cannot_be_silently_unignored_or_moved(self):
        for name in (*policy.HELPERS, *policy.PARENTS):
            with self.subTest(name=name):
                original = copy.deepcopy(self.data)
                case = self.data["rust-suites"][policy.BINARY]["testcases"][name]
                case["ignored"] = not case["ignored"]
                with self.assertRaisesRegex(ValueError, "ignored state changed"):
                    self.selection()
                self.data = original
        self.data["rust-suites"]["wrong-binary"] = self.data["rust-suites"].pop(policy.BINARY)
        self.data["rust-suites"]["wrong-binary"]["binary-id"] = "wrong-binary"
        with self.assertRaises(ValueError):
            self.selection()

    def test_new_ordinary_tests_are_required_in_actual_results(self):
        cases = self.data["rust-suites"][policy.BINARY]["testcases"]
        cases["new-regression"] = copy.deepcopy(cases[self.ordinary])
        self.data["test-count"] += 1
        selected = self.selection()
        actual = self.cases(selected)
        self.assertEqual(policy.admit_result(selected, actual, ["3"])["executed_test_count"], 311)
        actual = [case for case in actual if case.get("name") != "new-regression"]
        with self.assertRaisesRegex(ValueError, "JUnit cases differ"):
            policy.admit_result(selected, actual, ["3"])

    def test_junit_cannot_omit_duplicate_or_substitute_a_case(self):
        selected = self.selection()
        actual = self.cases(selected)
        variants = [actual[:-1], actual + [actual[0]],
                    actual + [ET.Element("testcase", classname=policy.BINARY,
                                         name=next(iter(policy.HELPERS)))],
                    [*actual[:-1], ET.Element("testcase", classname=policy.BINARY, name="foreign")]]
        for changed in variants:
            with self.assertRaises(ValueError):
                policy.admit_result(selected, changed, ["3"])

    def test_extra_skip_and_missing_skip_accounting_are_rejected(self):
        selected = self.selection()
        for skipped in ([], ["0"], ["1"], ["4"], ["3", "4"]):
            with self.assertRaisesRegex(ValueError, "three reviewed"):
                policy.admit_result(selected, self.cases(selected), skipped)

    def test_selection_owner_source_counts_and_identities_cannot_change(self):
        original = self.selection()
        for change in ({"package": "other"}, {"source_hashes": {}},
                       {"compiled_test_count": 10}, {"required_parent_ids": []},
                       {"excluded_fixture_ids": []}, {"excluded_fixture_count": 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                policy.admit_result({**original, **change}, self.cases(original), ["3"])

    def test_only_exact_manual_workloads_receive_the_qualification_watchdog(self):
        parsed = tomllib.loads(policy.configuration_overrides())["profile"]["local"]["overrides"]
        self.assertEqual(len(parsed), 7)
        self.assertEqual({row["filter"] for row in parsed}, {
            "package(codex-hepta-memory) & test(=" + parent + ")" for parent in policy.PARENTS})
        for row in parsed:
            self.assertEqual(row["slow-timeout"], {"period": "30s", "terminate-after": 60})
            self.assertEqual(row["retries"], 0)
        arguments = policy.command_arguments()
        self.assertEqual(arguments[:4], ["--run-ignored", "all", "--test-threads", "1"])
        self.assertEqual(arguments[4], "-E")
        self.assertIn("binary_id(=codex-hepta-memory)", arguments[5])
        for child in policy.HELPERS:
            self.assertIn("test(=" + child + ")", arguments[5])
        for parent in policy.PARENTS:
            self.assertNotIn("test(=" + parent + ")", arguments[5])

    def test_owner_configuration_preserves_all_original_other_settings(self):
        original = self.repo / "original.toml"
        original.write_text('[store]\ndir="/external/store"\n[profile.default]\nretries=1\n'
                            '[profile.local]\ninherits="default"\n[[profile.local.overrides]]\n'
                            'filter="package(other)"\nretries=2\n')
        output = self.repo / "memory.toml"
        record = policy.write_configuration(original, output)
        value = tomllib.loads(output.read_text())
        self.assertEqual(record["qualification_parent_count"], 7)
        self.assertEqual(value["store"], {"dir": "/external/store"})
        self.assertEqual(value["profile"]["default"], {"retries": 1})
        self.assertEqual(value["profile"]["local"]["overrides"][0],
                         {"filter": "package(other)", "retries": 2})
        with self.assertRaises(FileExistsError):
            policy.write_configuration(original, output)

    def test_inherited_manual_fixture_modes_cannot_reduce_or_replace_workloads(self):
        environment = {"PATH": "/tools", "HEPTA_KG_HISTORY_CORRECTIONS": "1",
                       "HEPTA_MEMORY_CRASH_EVIDENCE_ROOT": "/foreign",
                       **{prefix + "MODE": "inherited" for prefix in policy.FIXTURE_ENVIRONMENT_PREFIXES}}
        original = dict(environment)
        evidence = self.repo / "retained"
        actual = policy.owner_environment(environment, evidence)
        self.assertEqual(actual, {"PATH": "/tools", "HEPTA_MEMORY_CRASH_EVIDENCE_ROOT": str(evidence)})
        self.assertEqual(environment, original)
        self.assertTrue(evidence.is_dir())

    def test_original_compiled_inventory_tampering_is_rejected(self):
        path = self.repo / policy.ORIGINAL_INVENTORY
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "original compiled memory inventory changed"):
            self.selection()


    def test_inverse_recovers_exact_reviewed_full_source_without_writing_current(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        current = (self.repo / name).read_bytes()
        restored = policy.original_source_view(self.repo, name)
        self.assertEqual(len(restored), 103188)
        self.assertEqual(hashlib.sha256(restored).hexdigest(),
                         "4867b2200c892a5b55aabbe6f97f8920a37fc7616e5303b2488b8df58a717fcc")
        self.assertEqual((self.repo / name).read_bytes(), current)
        self.assertNotEqual(restored, current)

    def test_changed_or_truncated_inverse_manifest_is_rejected(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        path = self.repo / policy.ORIGINAL_SOURCE_VIEWS[name]["path"]
        original = path.read_bytes()
        for changed in (original + b" ", original[:-1]):
            with self.subTest(bytes=len(changed)):
                path.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, "original memory fixture prefix changed"):
                    self.selection()
        path.write_bytes(original)

    def test_renewed_manifest_hash_cannot_admit_wrong_path_or_source_identity(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        record = policy.ORIGINAL_SOURCE_VIEWS[name]
        path = self.repo / record["path"]
        original = path.read_bytes()
        variants = []
        for field, replacement in (("path", "codex-rs/foreign.rs"),
                                   ("native_qualification_transferred", True)):
            changed = json.loads(original)
            changed[field] = replacement
            variants.append(changed)
        changed = json.loads(original)
        changed["current"]["bytes"] -= 1
        variants.append(changed)
        changed = json.loads(original)
        changed["original"]["sha256"] = "0" * 64
        variants.append(changed)
        for changed in variants:
            encoded = json.dumps(changed).encode()
            path.write_bytes(encoded)
            records = {**policy.ORIGINAL_SOURCE_VIEWS, name: {
                **record, "manifest_sha256": hashlib.sha256(encoded).hexdigest()}}
            with patch.object(policy, "ORIGINAL_SOURCE_VIEWS", records):
                with self.assertRaisesRegex(ValueError, "original memory fixture prefix changed"):
                    self.selection()
        path.write_bytes(original)

    def test_renewed_manifest_hash_cannot_admit_changed_or_overlapping_inverse_spans(self):
        name = "codex-rs/hepta-memory/src/local_lease_outbox_tests.rs"
        record = policy.ORIGINAL_SOURCE_VIEWS[name]
        path = self.repo / record["path"]
        original = path.read_bytes()
        variants = []
        changed = json.loads(original)
        changed["changes"][0]["current_lines"] = ["changed current span"]
        variants.append(changed)
        changed = json.loads(original)
        changed["changes"].insert(1, copy.deepcopy(changed["changes"][0]))
        variants.append(changed)
        changed = json.loads(original)
        changed["changes"][0]["current_start"] = True
        variants.append(changed)
        changed = json.loads(original)
        changed["changes"][0]["original_lines"] = ["changed historical source"]
        variants.append(changed)
        for changed in variants:
            encoded = json.dumps(changed).encode()
            path.write_bytes(encoded)
            records = {**policy.ORIGINAL_SOURCE_VIEWS, name: {
                **record, "manifest_sha256": hashlib.sha256(encoded).hexdigest()}}
            with patch.object(policy, "ORIGINAL_SOURCE_VIEWS", records):
                with self.assertRaisesRegex(ValueError, "original memory fixture prefix changed"):
                    self.selection()
        path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
