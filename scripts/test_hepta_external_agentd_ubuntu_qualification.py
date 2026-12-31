"""Fail-closed component orchestration controls; no Rust or model execution."""

import copy
import hashlib
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import hepta_external_agentd_ubuntu_qualification as component

FROZEN = {
    "commit": "a" * 40, "tree": "b" * 40,
    "parents": [component.PRODUCTION_BASE], "dirty": False,
}


def terminal(stage):
    return {
        "status": "passed", "exit_code": 0, "command_exit_code": 0,
        "command": stage[1], "minimum_tests": stage[2],
        "observed_passed_tests": stage[2], "observed_failed_tests": 0,
        "timed_out": False, "output_limit_exceeded": False,
        "source_sha": FROZEN["commit"], "tested_sha": FROZEN["commit"],
        "before": copy.deepcopy(FROZEN), "after": copy.deepcopy(FROZEN),
    }


def write_log(path, names, binary="codex-hepta-agentd::external_mcp_cell", state="PASS", transform=None, slow=False):
    """Synthetic lines follow the preserved CI11 runner format, not real results."""
    lines = [" Nextest run ID 1464b28f-225f-4293-9d1b-7d8b5f1b0924 with nextest profile: local",
             f"    Starting {len(names)} tests across 1 binary (176 tests skipped)"]
    for index, name in enumerate(names):
        if slow and index == 0:
            lines.append(f"TRY 1 SLOW [> 30.000s] {binary} {name}")
        duration = "31.000" if slow and index == 0 else "0.016"
        lines.append(f"        {state} [   {duration}s] {binary} {name}")
    progress = " (1 slow)" if slow else ""
    lines.append(f"     Summary [   31.092s] {len(names)} tests run: {len(names)} passed{progress}, 176 skipped")
    text = "\n".join(lines) + "\n"
    raw = (transform(text) if transform else text).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return {"log_file": path.name, "log_bytes": len(raw), "log_sha256": hashlib.sha256(raw).hexdigest()}


class ComponentAdmissionTests(unittest.TestCase):
    def test_wrong_context_and_mismatched_source_are_refused(self):
        valid = {
            "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": component.REPOSITORY,
            "GITHUB_REF": component.BRANCH, "GITHUB_EVENT_NAME": "push",
            "GITHUB_SHA": FROZEN["commit"], "SOURCE_SHA": FROZEN["commit"],
            "TESTED_SHA": FROZEN["commit"], "HEPTA_CI_LANE": "source-head",
        }
        self.assertEqual(component.require_context(valid, "linux"), FROZEN["commit"])
        for key, value in {
            "GITHUB_REF": component.full.BRANCH, "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": "fixture/fork", "RUNNER_ENVIRONMENT": "self-hosted",
            "SOURCE_SHA": "d" * 40, "TESTED_SHA": "e" * 40,
            "HEPTA_CI_LANE": "base-merge", "GITHUB_SHA": "short",
        }.items():
            with self.subTest(field=key), self.assertRaises(ValueError):
                component.require_context({**valid, key: value}, "linux")
        with self.assertRaises(ValueError):
            component.require_context(valid, "darwin")

    def test_exact_named_cases_refuse_missing_duplicate_failed_or_unrelated_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            path = output / ("03-external-owner.json." + "0" * 32 + ".log")
            expected = component.TEST_CASES["03-external-owner"]["tests"]
            def admits(record):
                return component.named_cases(output, record, "codex-hepta-agentd::external_mcp_cell", expected)["passed"]
            self.assertFalse(admits({}))
            record = write_log(path, expected)
            self.assertTrue(admits(record))
            variants = (expected[:-1], (*expected[:-1], expected[0]),
                        (*expected, "fixture::unrelated"), component.TEST_CASES["04-native-regression"]["tests"])
            for names in variants:
                self.assertFalse(admits(write_log(path, names)))
            for state in ("FAIL", "TRY 1 FAIL", "SKIP", "FLAKY", "prefix PASS"):
                self.assertFalse(admits(write_log(path, expected, state=state)))
            for transform in (lambda text: text.replace("Summary", "not-a-Summary"),
                              lambda text: text + text,
                              lambda text: text.replace("4 passed", "4 passed (1 flaky)"),
                              lambda text: text.replace("codex-hepta-agentd::external_mcp_cell", "wrong-binary"),
                              lambda text: text.replace("profile: local", "profile: default")):
                self.assertFalse(admits(write_log(path, expected, transform=transform)))
            record = write_log(path, expected)
            self.assertFalse(admits({**record, "log_file": "../escape.log"}))
            self.assertFalse(admits({**record, "log_bytes": True}))
            self.assertFalse(admits({**record, "log_sha256": "0" * 64}))
            path.write_bytes(path.read_bytes() + b"changed\n")
            self.assertFalse(admits(record))

    def test_production_changes_cannot_enter_the_ci_only_source_delta(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = b"".join(b"A\0" + name.encode() + b"\0" for name in sorted(component.ADDED_PATHS))
            with (
                mock.patch.object(component.execution, "git", return_value=component.PRODUCTION_TREE),
                mock.patch.object(component.subprocess, "check_output", return_value=rows + b"M\0codex-rs/core/src/lib.rs\0"),
            ):
                with self.assertRaisesRegex(ValueError, "outside the five"):
                    component.validate_scope(root, FROZEN)
            with self.assertRaisesRegex(ValueError, "directly extend"):
                component.validate_scope(root, {**FROZEN, "parents": ["d" * 40]})

    def test_build_or_zero_test_receipts_cannot_admit_named_test_stages(self):
        stage = component.plan(Path("/fixture/codex"))[1]
        record = terminal(stage)
        self.assertTrue(component.full.passed(record, stage, FROZEN))
        for changes in ({"observed_passed_tests": 0}, {"observed_failed_tests": 1},
                        {"observed_passed_tests": True}, {"command_exit_code": 101},
                        {"after": {**FROZEN, "dirty": True}},
                        {"command": component.plan(Path("/fixture/codex"))[0][1]}):
            self.assertFalse(component.full.passed({**record, **changes}, stage, FROZEN))


class ComponentOrchestrationTests(unittest.TestCase):
    def run_control(self, failed=None, replaced=False, wrong_names=False,
                    expired=False, changed_after_external=False, slow=False):
        """Synthetic process receipts test scheduling only, never native claims."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "evidence"
            output.mkdir()
            target = root / "target"
            binary = target / "debug" / "codex"
            state = {"source": copy.deepcopy(FROZEN), "started_monotonic": time.monotonic() - (component.full.TOTAL_SECONDS + 1 if expired else 0),
                     "locks": {"codex-rs/Cargo.lock": {"sha256": "fixture"}}}
            component.full.write_json(output / "SOURCE.json", state, exclusive=True)
            stages = component.plan(binary)
            calls = []

            def dispatch(path, command, minimum_tests, timeout_seconds):
                stage = next(value for value in stages if value[0] == path.stem)
                self.assertEqual((command, minimum_tests), (stage[1], stage[2]))
                self.assertGreater(timeout_seconds, 0)
                calls.append(path.stem)
                record = terminal(stage)
                if path.stem == failed:
                    record.update(status="failed", exit_code=100, command_exit_code=100)
                elif minimum_tests:
                    names = component.TEST_CASES[path.stem]["tests"]
                    test_binary = component.TEST_CASES[path.stem]["binary"]
                    log = output / (path.name + "." + "0" * 32 + ".log")
                    record.update(write_log(log, tuple("wrong::" + name for name in names)
                                            if wrong_names else names, test_binary,
                                            slow=slow and path.stem == "04-native-regression"))
                component.full.write_json(path, record, exclusive=True)
                return record["exit_code"]

            def postprocess(_output, name, _command, _state):
                calls.append(name)
                return {"status": "passed"}

            binary_identity = {"path": str(binary), "sha256": "fixture-built-cli"}
            observations = 0

            def observe_binary(_path):
                nonlocal observations
                observations += 1
                changed_at = 2 if replaced else 3 if changed_after_external else None
                return ({**binary_identity, "sha256": "replaced"}
                        if changed_at is not None and observations >= changed_at else binary_identity)
            with (
                mock.patch.object(component, "require_context"),
                mock.patch.object(component, "validate_scope"),
                mock.patch.object(component.full, "paths", return_value=(root, output, binary)),
                mock.patch.object(component.execution, "identity", return_value=copy.deepcopy(FROZEN)),
                mock.patch.object(component.execution, "run", side_effect=dispatch),
                mock.patch.object(component.subprocess, "check_output", return_value="fixture tool"),
                mock.patch.object(component.os, "chdir"),
                mock.patch.object(component.full, "observed_binary", side_effect=observe_binary),
                mock.patch.object(component.full, "postprocess", side_effect=postprocess),
                mock.patch.object(component, "collect", return_value=0),
            ):
                component.run(output, {"CARGO_TARGET_DIR": str(target)})
            records = {p.stem: component.full.read_json(p) for p in output.glob("*.json")}
            return calls, records

    def test_prior_parser_is_retained_only_as_historical_evidence(self):
        stages = component.plan(Path("/fixture/codex"))
        self.assertEqual(sum(stage[2] for stage in stages), 27)
        self.assertEqual(stages[0][0], "02-same-source-cli-build")
        self.assertEqual(stages[0][2], 0)
        self.assertEqual(len(component.TEST_CASES), 4)
        self.assertTrue(all(row["binary"].startswith("codex-hepta-agentd::")
                            for row in component.TEST_CASES.values()))
        self.assertEqual(component.PRIOR_PARSER_EVIDENCE["source"],
                         "715eeac661dd2f7ecabdb610117ea41c7b3f591c")
        self.assertEqual(component.PRIOR_PARSER_EVIDENCE["scope"],
                         "historical-original-source-only")

    def test_failed_or_replaced_cli_blocks_all_owner_targets(self):
        for options, reason in (({"failed": "02-same-source-cli-build"}, "same_source_cli_build_not_admitted"),
                                ({"replaced": True}, "same_source_cli_changed_before_use")):
            calls, records = self.run_control(**options)
            self.assertIn("02-same-source-cli-build", calls)
            for name in component.CLI_STAGES:
                self.assertNotIn(name, calls)
                self.assertEqual(records[name]["reason"], reason)
            self.assertNotIn("07-fix", calls)

    def test_equal_counts_with_wrong_names_do_not_enable_postprocess(self):
        calls, records = self.run_control(wrong_names=True)
        self.assertNotIn("07-fix", calls)
        self.assertFalse(records["ADMISSIONS"]["component_stages"]["03-external-owner"])
        self.assertFalse(records["ADMISSIONS"]["component_stages"]["04-native-regression"])

    def test_all_actual_admissions_precede_fix_fmt_and_no_later_test(self):
        calls, records = self.run_control()
        self.assertEqual(calls[-2:], ["07-fix", "08-fmt"])
        self.assertTrue(all(records["ADMISSIONS"]["component_stages"].values()))
        self.assertEqual(records["ADMISSIONS"]["postprocess"], {"fix": "passed", "fmt": "passed"})
        self.assertTrue(records["ADMISSIONS"]["no_tests_after_fix_or_fmt"])

    def test_external_failure_does_not_skip_the_original_whole_native_target(self):
        calls, records = self.run_control(failed="03-external-owner")
        self.assertIn("04-native-regression", calls)
        self.assertTrue(records["ADMISSIONS"]["component_stages"]["04-native-regression"])
        self.assertFalse(records["ADMISSIONS"]["component_stages"]["03-external-owner"])
        self.assertNotIn("07-fix", calls)

    def test_legacy_native_failure_is_not_reclassified_by_new_component_success(self):
        calls, records = self.run_control(failed="04-native-regression")
        stages = records["ADMISSIONS"]["component_stages"]
        self.assertTrue(stages["02-same-source-cli-build"])
        self.assertTrue(stages["03-external-owner"])
        self.assertFalse(stages["04-native-regression"])
        self.assertNotIn("07-fix", calls)
        self.assertNotIn("08-fmt", calls)

    def test_expired_shared_budget_dispatches_neither_build_nor_tests(self):
        calls, records = self.run_control(expired=True)
        self.assertEqual(calls, [])
        for stage in component.plan(Path("/fixture/codex")):
            self.assertEqual(records[stage[0]]["reason"], "qualification_budget_exhausted")
        self.assertIn("POSTPROCESS_NOT_STARTED", records)

    def test_cli_changed_after_external_result_closes_it_and_blocks_all_later_targets(self):
        calls, records = self.run_control(changed_after_external=True)
        self.assertIn("03-external-owner", calls)
        self.assertFalse(records["ADMISSIONS"]["component_stages"]["03-external-owner"])
        for name in ("04-native-regression", "05-external-adoption", "06-native-model-only"):
            self.assertNotIn(name, calls)
            self.assertEqual(records[name]["reason"], "same_source_cli_changed_before_use")
        self.assertNotIn("07-fix", calls)


    def test_each_added_target_failure_remains_visible_and_blocks_postprocess(self):
        for failed in ("05-external-adoption", "06-native-model-only"):
            with self.subTest(stage=failed):
                calls, records = self.run_control(failed=failed)
                self.assertIn("04-native-regression", calls)
                self.assertIn("05-external-adoption", calls)
                self.assertIn("06-native-model-only", calls)
                self.assertFalse(records["ADMISSIONS"]["component_stages"][failed])
                self.assertNotIn("07-fix", calls)
                self.assertNotIn("08-fmt", calls)
                self.assertIn("POSTPROCESS_NOT_STARTED", records)

    def test_first_attempt_slow_admits_but_mismatched_or_retried_progress_refuses(self):
        # Synthetic orchestration fixture only. Real original slow logs were
        # independently verified in 350422; this does not rerun or relabel them.
        calls, records = self.run_control(slow=True)
        self.assertTrue(all(records["ADMISSIONS"]["component_stages"].values()))
        self.assertEqual(calls[-2:], ["07-fix", "08-fmt"])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            path = output / ("05-external-adoption.json." + "0" * 32 + ".log")
            row = component.TEST_CASES["05-external-adoption"]
            def admits(record):
                return component.named_cases(output, record, row["binary"], row["tests"])["passed"]
            self.assertTrue(admits(write_log(path, row["tests"], row["binary"], slow=True)))
            for transform in (lambda text: text.replace("(1 slow)", "(2 slow)"),
                              lambda text: text.replace("TRY 1 SLOW", "TRY 2 SLOW"),
                              lambda text: text.replace("> 30.000s", "> 32.000s"),
                              lambda text: text.replace("TRY 1 SLOW", "TRY 1 FAIL"),
                              lambda text: text.replace(" (1 slow)", "")):
                self.assertFalse(admits(write_log(path, row["tests"], row["binary"],
                                                 slow=True, transform=transform)))


if __name__ == "__main__":
    unittest.main()
