#!/usr/bin/env python3
"""Replay parent admission; these fixtures do not execute product tests."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import qualification_evidence_policy as evidence
import qualification_eval_policy as evaluation
import consumer_qualification as qualification
import qualification_algorithm_inputs as algorithm


def fixture(policy):
    ids = (list(policy.ORIGINAL_REQUIRED_IDS) if policy is evidence else
           [*policy.ORIGINAL_COMPILED_IDS, *policy.REQUIRED_SUCCESSOR_IDS])
    ids.append((policy.PACKAGE, "qualification_fixture::additional_current_case"))
    children = ({(policy.PACKAGE, policy.CHILD)} if policy is evidence else set(policy.CHILDREN))
    suites = {}
    for binary, name in sorted(ids):
        suite = suites.setdefault(binary, {
            "binary-id": binary, "package-name": policy.PACKAGE, "status": "listed",
            "kind": "lib" if binary == policy.PACKAGE else "test", "build-platform": "target",
            "testcases": {},
        })
        suite["testcases"][name] = {"kind": "test", "ignored": (binary, name) in children,
                                     "filter-match": {"status": "matches"}}
    data = {"test-count": len(ids), "rust-suites": suites}
    selection = policy.admit_inventory(data)
    cases = [ET.Element("testcase", classname=b, name=n, time="0.001")
             for b, n in selection["selected_test_ids"]]
    log = f"Summary [1.000s] {len(cases)} tests run: {len(cases)} passed, {len(children)} skipped\n"
    return data, selection, cases, log


class DelegatedPolicyTests(unittest.TestCase):
    def test_optional_slow_summary_preserves_complete_admission(self):
        for policy in (evidence, evaluation):
            data, selection, cases, log = fixture(policy)
            before = policy.admit_execution(data, selection, cases, log, REPO)
            for slow in (0, 1, len(cases)):
                colored = "\x1b[32m" + log.replace(" passed,", f" passed ({slow} slow),") + "\x1b[0m"
                with self.subTest(policy=policy.PACKAGE, slow=slow):
                    self.assertEqual(policy.admit_execution(data, selection, cases, colored, REPO), before)
            self.assertFalse(before["whole_product_qualified"])
            self.assertEqual(before["delegated_child_count"], 1 if policy is evidence else 2)

    def test_wrong_counts_retries_and_duplicate_summary_are_rejected(self):
        for policy in (evidence, evaluation):
            data, selected, cases, log = fixture(policy)
            bad_logs = [log + log, log.replace(f"{len(cases)} passed", "0 passed"),
                        log.replace(" skipped", "0 skipped"), "1 binary skipped\n" + log,
                        log.replace(" passed,", " passed (1 slower),")]
            bad_logs += [token + "\n" + log for token in ("RETRY", "FLAKY", "TIMEOUT", "LEAK", "FAIL", "ABORT")]
            for bad in bad_logs:
                with self.subTest(policy=policy.PACKAGE, log=bad), self.assertRaises(ValueError):
                    policy.admit_execution(data, selected, cases, bad, REPO)

    def test_complete_junit_and_no_retry_are_required(self):
        for policy in (evidence, evaluation):
            data, selected, cases, log = fixture(policy)
            bad_cases = [cases[:-1], [*cases, cases[0]], [cases[0], *cases[:-1]]]
            for tag in ("failure", "error", "skipped", "flakyFailure", "rerunFailure", "retry"):
                bad = copy.deepcopy(cases)
                ET.SubElement(bad[0], tag)
                bad_cases.append(bad)
            for bad in bad_cases:
                with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                    policy.admit_execution(data, selected, bad, log, REPO)

    def test_only_original_children_can_be_delegated(self):
        for policy in (evidence, evaluation):
            data, _, _, _ = fixture(policy)
            data["rust-suites"][policy.PACKAGE]["testcases"]["qualification_fixture::additional_current_case"]["ignored"] = True
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(data)

    def test_original_and_successor_ids_and_unfiltered_inventory_are_required(self):
        for policy in (evidence, evaluation):
            data, _, _, _ = fixture(policy)
            binary, name = ((policy.PACKAGE, policy.PARENT) if policy is evidence else policy.REQUIRED_SUCCESSOR_IDS[0])
            bad = copy.deepcopy(data)
            del bad["rust-suites"][binary]["testcases"][name]
            bad["test-count"] -= 1
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(bad)
            data["rust-suites"][binary]["testcases"][name]["filter-match"] = {"status": "mismatch", "reason": "expression"}
            with self.subTest(policy=policy.PACKAGE), self.assertRaises(ValueError):
                policy.admit_inventory(data)


class AlgorithmInputAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        original = qualification.capsule(REPO, "p3")
        extension = json.loads((REPO / algorithm.PROFILE).read_bytes())
        contract = json.loads((REPO / algorithm.CONTRACT).read_bytes())
        paths = {"hia/toolchain.json", algorithm.PROFILE,
                 "hia/tests/fixtures/qualification_p3_original_ids.json"}
        paths.update(row["path"] for row in original["unchanged_algorithm_input_bindings"])
        paths.update(row["original_fixture"] for row in extension["bindings"])
        paths.update(row["path"] for row in contract["qualification_sources"])
        for relative in paths:
            destination = self.repo / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, destination)

    def test_original_algorithm_and_reviewed_source_extensions_are_admitted_together(self):
        admitted = qualification.admit_algorithm_inputs(self.repo)
        self.assertEqual(admitted["original_algorithm_inputs_verified"], 8)
        self.assertFalse(admitted["historical_pass_transferred"])
        self.assertEqual(set(admitted["current_qualification_source_extensions"]),
                         {algorithm.CONTRACT, algorithm.DRIVER})
        self.assertTrue(all(row["original_semantics_unchanged"] for row in
                            admitted["current_qualification_source_extensions"].values()))

    def test_mutated_original_extension_or_live_consumer_cannot_reuse_admission(self):
        paths = (
            "hia/tests/fixtures/qualification_p3_original_ids.json",
            algorithm.PROFILE,
            "hia/tests/fixtures/qualification_timestamp_original/buffer_contract.json",
            "hia/tests/fixtures/qualification_timestamp_original/test_objective_timestamp_abi.py.txt",
            algorithm.CONTRACT, algorithm.DRIVER,
            "hia/objective_timestamp.hepta",
            "hia/tests/objective_timestamp_oracle.py",
            "codex-rs/hepta-agentd/src/objective_runtime.rs",
        )
        for relative in paths:
            path = self.repo / relative
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            try:
                with self.subTest(path=relative), self.assertRaises(ValueError):
                    qualification.admit_algorithm_inputs(self.repo)
            finally:
                path.write_bytes(original)


class LearnedOrderSourceAdmissionTests(unittest.TestCase):
    """Controller fixtures exercise admission, not native/original execution."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.repo, self.native = root / "source", root / "native"
        self.native.mkdir()
        self.contract_path = self.repo / "hia/cognitive_learned_order.buffer_contract.json"
        self.contract = json.loads((REPO / "hia/cognitive_learned_order.buffer_contract.json").read_bytes())
        paths = {row["path"] for row in self.contract["qualification_sources"]}
        paths.update({"hia/cognitive_learned_order.buffer_contract.json",
                      "hia/cognitive_learned_order.hepta", "hia/toolchain.json"})
        for relative in paths:
            destination = self.repo / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, destination)
        self.lock = json.loads((self.repo / "hia/toolchain.json").read_bytes())
        self.report = root / "learned-order.json"
        self.work = root / "learned-order-work"
        (self.work / "oracle").mkdir(parents=True)
        self.compiler = root / "rustc-controller-fixture"
        self.compiler.write_bytes(b"synthetic compiler identity; never executed\n")
        for path in (self.native / "build.json", self.native / "libcodex_hia_cognitive_learned_order.so",
                     self.work / "oracle/original.rs", self.work / "oracle/original",
                     self.work / "original-input.bin", self.work / "original-output.bin"):
            path.write_bytes(("controller fixture: " + path.name + "\n").encode())
        fixture_path = self.repo / "hia/tests/fixtures/cognitive_learned_order/cognitive_ranker.rs.txt"
        raw = fixture_path.read_bytes()
        comparator, = [line.strip() for line in raw.decode().splitlines()
                       if line.strip().startswith("scored.sort_by(") and line.strip().endswith(");")]
        self.expected_sources = {str(self.repo / relative): self.digest(self.repo / relative)
                                 for relative in paths if relative != "hia/toolchain.json"}
        library = self.native / "libcodex_hia_cognitive_learned_order.so"
        self.expected_sources[str(library)] = self.digest(library)
        inputs = (self.native / "build.json", self.repo / "hia/toolchain.json",
                  self.repo / "hia/joint_module_roles.json", self.repo / "hia/cognitive_learned_order.hepta", library)
        self.value = {
            "schema": "codex.hia.cognitive-learned-order-abi.v1", "passed": True,
            "production_admission": True, "original_cases": 1564, "native_calls": 3372,
            "malformed_cases": 79, "concurrent_calls": 64, "failed": 0, "skipped": 0,
            "compiler_sha256": self.lock["bootstrap_sha256"], "compiler_bootstrap_executed_by_raw_gate": False,
            "native_build": {"profile": "current-locked", "module_count": len(self.lock["modules"]),
                             "current_manifest_verified": True, "compiler_generations_verified": ["B1", "B2", "B3"]},
            "original": {
                "fixture_sha256": self.digest(fixture_path),
                "fixture_git_oid": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                "source_commit": "bb66dbde4c2188167064b68c67ae201c9d8fdacf", "comparator": comparator,
                "selected_rustc": str(self.compiler), "compiler": str(self.compiler.resolve()),
                "compiler_sha256": self.digest(self.compiler), "compile_returncode": 0,
                "command": [str(self.compiler.resolve()), "--edition=2024", "-C", "opt-level=2",
                            str(self.work / "oracle/original.rs"), "-o", str(self.work / "oracle/original")],
                "harness_sha256": self.digest(self.work / "oracle/original.rs"),
                "binary_sha256": self.digest(self.work / "oracle/original"),
            },
            "input_sha256": self.digest(self.work / "original-input.bin"),
            "original_output_sha256": self.digest(self.work / "original-output.bin"),
            "inputs": {str(path): self.digest(path) for path in inputs},
            "source_and_library": copy.deepcopy(self.expected_sources),
            "current_qualification_sources": copy.deepcopy(self.contract["qualification_sources"]),
        }
        self.recorded = []

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def record(self, path, expected=None):
        identity = qualification.C.identity(path)
        qualification.C.require(expected is None or identity["sha256"] == expected,
                                "controller recorded input changed")
        self.recorded.append(str(path))
        return identity

    def admit(self, value=None):
        self.report.write_text(json.dumps(self.value if value is None else value))
        return qualification.admit_learned_order_result(
            self.report, {"path": str(self.native)}, self.record, self.repo, self.compiler, self.lock)

    def test_full_producer_inventory_and_original_comparator_are_retained(self):
        admitted = self.admit()
        self.assertEqual(len(self.expected_sources), len(self.contract["qualification_sources"]) + 3)
        self.assertTrue(set(self.expected_sources) <= set(self.recorded))
        self.assertEqual((admitted["original_cases"], admitted["native_calls"],
                          admitted["malformed_cases"], admitted["concurrent_calls"]), (1564, 3372, 79, 64))
        self.assertTrue(admitted["fresh_original_rust_oracle_retained"])
        self.assertFalse(admitted["historical_qualification_transferred"])

    def test_old_four_source_report_missing_each_source_and_extra_source_are_rejected(self):
        old = {str(self.repo / relative) for relative in (
            "hia/cognitive_learned_order.hepta", "hia/tests/test_cognitive_learned_order_abi.py",
            "hia/tests/cognitive_learned_order_original.py")}
        old.add(str(self.native / "libcodex_hia_cognitive_learned_order.so"))
        bad = copy.deepcopy(self.value)
        bad["source_and_library"] = {name: digest for name, digest in self.expected_sources.items() if name in old}
        with self.assertRaisesRegex(ValueError, "source and library inventory differs"):
            self.admit(bad)
        for name in self.expected_sources:
            bad = copy.deepcopy(self.value)
            del bad["source_and_library"][name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                self.admit(bad)
        bad = copy.deepcopy(self.value)
        bad["source_and_library"][str(self.repo / "undeclared.rs")] = "0" * 64
        with self.assertRaises(ValueError):
            self.admit(bad)

    def test_report_cannot_omit_reorder_or_rewrite_current_source_rows(self):
        rows = self.value["current_qualification_sources"]
        alternatives = [None, rows[:-1], [*rows, rows[0]], list(reversed(rows))]
        for key, replacement in (("sha256", "0" * 64), ("bytes", 0), ("path", "undeclared.rs")):
            changed = copy.deepcopy(rows)
            changed[0][key] = replacement
            alternatives.append(changed)
        for changed in alternatives:
            bad = copy.deepcopy(self.value)
            bad["current_qualification_sources"] = changed
            with self.subTest(rows=changed), self.assertRaisesRegex(ValueError, "reported current source inventory"):
                self.admit(bad)

    def test_report_and_contract_cannot_choose_a_smaller_or_different_source_set(self):
        for rows in (self.contract["qualification_sources"][:-1],
                     [*self.contract["qualification_sources"], self.contract["qualification_sources"][0]],
                     list(reversed(self.contract["qualification_sources"]))):
            contract = copy.deepcopy(self.contract)
            contract["qualification_sources"] = rows
            self.contract_path.write_text(json.dumps(contract))
            bad = copy.deepcopy(self.value)
            bad["current_qualification_sources"] = rows
            bad["source_and_library"][str(self.contract_path)] = self.digest(self.contract_path)
            with self.assertRaisesRegex(ValueError, "contract and producer source inventory differ"):
                self.admit(bad)

    def test_current_file_mutation_and_symlink_cannot_reuse_a_source_binding(self):
        path = self.repo / self.contract["qualification_sources"][0]["path"]
        raw = path.read_bytes()
        path.write_bytes(raw + b"\n")
        with self.assertRaisesRegex(ValueError, "qualification source bytes differ"):
            self.admit()
        path.unlink()
        outside = self.repo.parent / "outside.rs"
        outside.write_bytes(raw)
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "leaves the frozen repository"):
            self.admit()
        path.unlink()
        inside = self.repo / "inside.rs"
        inside.write_bytes(raw)
        path.symlink_to(inside)
        with self.assertRaisesRegex(ValueError, "not a regular file"):
            self.admit()

    def test_original_execution_counts_compiler_and_frozen_oracle_remain_required(self):
        mutations = [(key, replacement) for key, replacement in (
            ("original_cases", 1563), ("native_calls", 3371), ("malformed_cases", 78),
            ("concurrent_calls", 63), ("failed", 1), ("skipped", 1),
            ("production_admission", False), ("compiler_bootstrap_executed_by_raw_gate", True))]
        for key, replacement in mutations:
            bad = copy.deepcopy(self.value)
            bad[key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.admit(bad)
        for key, replacement in (("source_commit", "0" * 40), ("fixture_sha256", "0" * 64),
                                 ("compile_returncode", 1), ("compiler_sha256", "0" * 64),
                                 ("command", [str(self.compiler)]), ("comparator", "replacement")):
            bad = copy.deepcopy(self.value)
            bad["original"][key] = replacement
            with self.subTest(original_key=key), self.assertRaises(ValueError):
                self.admit(bad)


class OriginalIntelligenceInventoryTests(unittest.TestCase):
    def test_new_diagnostics_do_not_replace_the_original_bad_utc_regression(self):
        package = "codex-hepta-intelligence"
        missing = "objective_run::tests::invalid_utc_timestamps_leave_the_destination_journal_unchanged"
        profiles = qualification.capsule(REPO, "p3")["full_crate_profiles"]
        additions = ("prompt_delivery::tests::prompt_compilation_diagnostics_use_stable_categories",
                     "prompt_pipeline::tests::prompt_pipeline_diagnostics_do_not_render_opaque_source_details")
        with tempfile.TemporaryDirectory() as temporary:
            inventory = Path(temporary) / "inventory.json"
            for native in (False, True):
                original, = [row for row in profiles if row["package"] == package and row["native"] is native]
                ids = [*original["original_complete_test_ids"], *[[package, name] for name in additions]]
                suites = {}
                for binary, name in ids:
                    suite = suites.setdefault(binary, {"binary-id": binary, "package-name": package,
                                                       "status": "listed", "testcases": {}})
                    suite["testcases"][name] = {"kind": "test", "ignored": False,
                                                "filter-match": {"status": "matches"}}
                data = {"test-count": len(ids), "rust-suites": suites}
                inventory.write_text(json.dumps(data))
                admitted = qualification.admit_full_inventory(REPO, inventory, package, native)
                self.assertEqual(admitted["original_p3_count"], 102)
                del suites[package]["testcases"][missing]
                data["test-count"] -= 1
                inventory.write_text(json.dumps(data))
                with self.subTest(native=native), self.assertRaisesRegex(ValueError, "original Objective/Intelligence test disappeared"):
                    qualification.admit_full_inventory(REPO, inventory, package, native)


if __name__ == "__main__":
    unittest.main()
