#!/usr/bin/env python3
"""Unit tests for intelligence execution-record admission, not native receipts."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "intelligence_status",
    Path(__file__).with_name("hepta-intelligence-control-status.py"),
)
assert SPEC is not None and SPEC.loader is not None
STATUS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(STATUS)


class CommandEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.head = "a" * 40
        self.command = STATUS.COMMANDS["intelligence-tests.json"]
        self.log = b"test canonical::tests::example ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored;\n"
        (self.root / "command.log").write_bytes(self.log)
        identity = {
            "commit": self.head,
            "tree": "b" * 40,
            "parents": [],
            "dirty": False,
        }
        self.record = {
            "command": self.command,
            "tested_sha": self.head,
            "source_sha": self.head,
            "base_sha": "c" * 40,
            "lane": "source-head",
            "status": "passed",
            "command_exit_code": 0,
            "exit_code": 0,
            "timed_out": False,
            "output_limit_exceeded": False,
            "before": identity,
            "after": copy.deepcopy(identity),
            "log_file": "command.log",
            "log_bytes": len(self.log),
            "log_sha256": hashlib.sha256(self.log).hexdigest(),
            "observed_passed_tests": 1,
            "observed_failed_tests": 0,
        }

    def tearDown(self) -> None:
        self.directory.cleanup()

    def admit(self, record: dict | None = None) -> tuple[dict, str]:
        path = self.root / "command.json"
        path.write_text(json.dumps(record or self.record), encoding="utf-8")
        return STATUS.validate_command_record(
            path, self.command, self.head, "source-head"
        )

    def test_exact_record_and_named_test_are_observed(self) -> None:
        _, text = self.admit()
        self.assertEqual(
            STATUS.observed_test_name(text, "example"), "canonical::tests::example"
        )

    def test_nonterminal_failed_and_wrong_source_records_are_rejected(self) -> None:
        for key, value in (
            ("status", "queued"),
            ("status", "failed"),
            ("status", "running"),
            ("exit_code", 1),
            ("command_exit_code", 1),
            ("tested_sha", "d" * 40),
            ("lane", "base-merge"),
            ("timed_out", True),
            ("observed_passed_tests", 0),
        ):
            changed = copy.deepcopy(self.record)
            changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.admit(changed)

    def test_changed_checkout_and_log_are_rejected(self) -> None:
        changed = copy.deepcopy(self.record)
        changed["after"]["dirty"] = True
        with self.assertRaises(ValueError):
            self.admit(changed)
        (self.root / "command.log").write_bytes(self.log + b"substituted")
        with self.assertRaises(ValueError):
            self.admit()

    def test_missing_ignored_and_ambiguous_test_passes_are_rejected(self) -> None:
        for text in (
            "test something_else ... ok\n",
            "test example ... ignored\n",
            "test one::example ... ok\ntest two::example ... ok\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                STATUS.observed_test_name(text, "example")

    def test_pass_projection_requires_real_command_records(self) -> None:
        with self.assertRaises(ValueError):
            STATUS.project_execution({}, {}, self.head, "source-head", "passed", None)

    def test_log_path_cannot_escape_record_directory(self) -> None:
        changed = copy.deepcopy(self.record)
        changed["log_file"] = "../command.log"
        with self.assertRaises(ValueError):
            self.admit(changed)


class SourceMappingTests(unittest.TestCase):
    def test_current_reviewed_mappings_resolve(self) -> None:
        implementation, trace = STATUS.validate_declarations()
        self.assertFalse(implementation["claimBoundary"]["productExecutionProved"])
        self.assertTrue(trace["executionContract"]["ordinaryProductTests"])
        self.assertTrue(trace["executionContract"]["qualificationOnlyTests"])

    def test_retained_watchdog_and_utility_regressions_cannot_be_omitted(self) -> None:
        implementation = STATUS.load_json(STATUS.DOCS / "IMPLEMENTATION_MAP.json")
        original = STATUS.load_json(STATUS.DOCS / "TEST_TRACEABILITY.json")
        for name in (
            "independent_watchdog_observes_detached_work",
            "utility_universe_rejects_foreign_and_missing_candidates",
        ):
            changed = copy.deepcopy(original)
            changed["executionContract"]["ordinaryProductTests"] = [
                test
                for test in changed["executionContract"]["ordinaryProductTests"]
                if test["name"] != name
            ]
            with (
                self.subTest(name=name),
                mock.patch.object(
                    STATUS, "load_json", side_effect=[implementation, changed]
                ),
                self.assertRaisesRegex(
                    ValueError, "required current regression omitted"
                ),
            ):
                STATUS.validate_declarations()

    def test_historical_mapping_cannot_be_reported_as_execution(self) -> None:
        implementation = STATUS.load_json(STATUS.DOCS / "IMPLEMENTATION_MAP.json")
        changed = STATUS.load_json(STATUS.DOCS / "TEST_TRACEABILITY.json")
        changed["executionContract"]["historicalRequiredTests"][
            "allHistoricalNamesExecuted"
        ] = True
        with (
            mock.patch.object(
                STATUS, "load_json", side_effect=[implementation, changed]
            ),
            self.assertRaisesRegex(ValueError, "cannot claim all historical names ran"),
        ):
            STATUS.validate_declarations()


class CurrentRunnerEvidenceTests(unittest.TestCase):
    def test_nextest_pass_row_is_bound_to_the_named_test(self) -> None:
        text = (
            "PASS [ 0.001s] (1/1) codex-hepta-agentd policy::example\n"
            "Summary [ 0.002s] 1 test run: 1 passed, 0 skipped\n"
        )
        self.assertEqual(STATUS.observed_test_name(text, "example"), "policy::example")

    def test_nextest_summary_does_not_admit_nested_libtest_or_ignored_rows(
        self,
    ) -> None:
        for text in (
            "test policy::example ... ok\nSummary 1 test run: 1 passed\n",
            "SKIP [ 0.000s] (1/1) codex-hepta-agentd policy::example\nSummary 0 tests run: 0 passed\n",
            "PASS [ 0.001s] one one::example\nPASS [ 0.002s] two two::example\nSummary 2 tests run: 2 passed\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                STATUS.observed_test_name(text, "example")

    def test_projection_keeps_current_map_and_separates_qualification_evidence(
        self,
    ) -> None:
        implementation = STATUS.load_json(STATUS.DOCS / "IMPLEMENTATION_MAP.json")
        trace = STATUS.load_json(STATUS.DOCS / "TEST_TRACEABILITY.json")
        before_implementation, before_trace = copy.deepcopy((implementation, trace))
        contract = trace["executionContract"]
        record_names = []

        def record(path, command, head, lane):
            record_names.append(path.name)
            names = [
                test["name"]
                for test in contract["ordinaryProductTests"]
                if STATUS.PACKAGE_RECORDS[test["package"]] == path.name
            ]
            if path.name == "agentd-qualification-tests.json":
                names = [test["name"] for test in contract["qualificationOnlyTests"]]
            log = (
                "".join(f"PASS [ 0.001s] package module::{name}\n" for name in names)
                + f"Summary {max(1, len(names))} tests run: {max(1, len(names))} passed\n"
            )
            return {"log_sha256": hashlib.sha256(log.encode()).hexdigest()}, log

        with (
            mock.patch.object(STATUS, "validate_command_record", side_effect=record),
            mock.patch.object(STATUS, "git", return_value="c" * 40),
        ):
            actual, projected = STATUS.project_execution(
                implementation,
                trace,
                "a" * 40,
                "source-head",
                "passed",
                Path("/records"),
            )
        self.assertEqual(implementation, before_implementation)
        self.assertEqual(trace, before_trace)
        self.assertEqual(
            {key: value for key, value in actual.items() if key != "executionEvidence"},
            before_implementation,
        )
        self.assertEqual(set(record_names), set(STATUS.COMMANDS))
        self.assertTrue(actual["executionEvidence"]["allRequiredCommandsPassed"])
        self.assertFalse(actual["executionEvidence"]["implementationMapMigrated"])
        self.assertFalse(actual["executionEvidence"]["allHistoricalNamesExecuted"])
        self.assertFalse(actual["executionEvidence"]["productExecutionProved"])
        self.assertEqual(
            projected["executionContract"]["qualificationOnlyTests"][0][
                "commandRecord"
            ],
            "agentd-qualification-tests.json",
        )


if __name__ == "__main__":
    unittest.main()
