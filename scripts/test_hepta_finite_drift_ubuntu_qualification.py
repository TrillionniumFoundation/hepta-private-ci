"""Qualification orchestration controls only: no Rust, sampling or model execution."""

import copy
import hashlib
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import hepta_finite_drift_ubuntu_qualification as component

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


def write_log(path, names, *, transform=None, slow=False):
    """Synthetic official-shaped lines test parsing, not native execution."""
    lines = [" Nextest run ID 1464b28f-225f-4293-9d1b-7d8b5f1b0924 with nextest profile: local",
             f"    Starting {len(names)} tests across 1 binary (219 tests skipped)"]
    for index, name in enumerate(names):
        if slow and index == 0:
            lines.append(f"TRY 1 SLOW [> 30.000s] {component.TEST_BINARY} {name}")
        duration = "31.000" if slow and index == 0 else "0.016"
        lines.append(f"        PASS [   {duration}s] {component.TEST_BINARY} {name}")
    progress = " (1 slow)" if slow else ""
    lines.append(f"     Summary [   31.092s] {len(names)} tests run: {len(names)} passed{progress}, 219 skipped")
    text = "\n".join(lines) + "\n"
    raw = (transform(text) if transform else text).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return {"log_file": path.name, "log_bytes": len(raw),
            "log_sha256": hashlib.sha256(raw).hexdigest()}


class FiniteDriftAdmissionTests(unittest.TestCase):
    def test_wrong_context_and_mismatched_source_or_format_are_refused(self):
        valid = {
            "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": component.REPOSITORY,
            "GITHUB_REF": component.BRANCH, "GITHUB_EVENT_NAME": "push",
            "GITHUB_SHA": FROZEN["commit"], "SOURCE_SHA": FROZEN["commit"],
            "TESTED_SHA": FROZEN["commit"], "HEPTA_CI_LANE": "source-head",
            "HEPTA_FORMAT_BASE": component.FORMAT_BASE, "BASE_SHA": component.FORMAT_BASE,
        }
        self.assertEqual(component.require_context(valid, "linux"), FROZEN["commit"])
        for key, value in {
            "GITHUB_REF": component.full.BRANCH, "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": "fixture/fork", "RUNNER_ENVIRONMENT": "self-hosted",
            "SOURCE_SHA": "d" * 40, "TESTED_SHA": "e" * 40,
            "HEPTA_CI_LANE": "base-merge", "GITHUB_SHA": "short",
            "HEPTA_FORMAT_BASE": "HEAD", "BASE_SHA": "HEAD",
        }.items():
            with self.subTest(field=key), self.assertRaises(ValueError):
                component.require_context({**valid, key: value}, "linux")
        with self.assertRaises(ValueError):
            component.require_context(valid, "darwin")

    def test_plan_has_two_real_filters_and_six_plus_ten_distinct_cases(self):
        self.assertEqual(component.plan(), [
            ("01-finite-count", ["just", "test", "--locked", "-p", "codex-hepta-bellman-operator",
                "--lib", "research_count_confidence::tests::", "--test-threads=1"], 6),
            ("02-drift-ledger", ["just", "test", "--locked", "-p", "codex-hepta-bellman-operator",
                "--lib", "research_drift_ledger::tests::", "--test-threads=1"], 10),
        ])
        flat = [name for names in component.TEST_NAMES.values() for name in names]
        self.assertEqual(len(flat), 16)
        self.assertEqual(len(set(flat)), 16)
        self.assertEqual(len(component.TEST_NAMES["01-finite-count"]), 6)
        self.assertEqual(len(component.TEST_NAMES["02-drift-ledger"]), 10)
        self.assertTrue(all(name.startswith("research_count_confidence::tests::")
                            for name in component.TEST_NAMES["01-finite-count"]))
        self.assertTrue(all(name.startswith("research_drift_ledger::tests::")
                            for name in component.TEST_NAMES["02-drift-ledger"]))

    def test_production_changes_cannot_enter_the_ci_only_source_delta(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = b"".join(b"A\0" + name.encode() + b"\0"
                            for name in sorted(component.ADDED_PATHS))
            with (
                mock.patch.object(component.execution, "git", return_value=component.PRODUCTION_TREE),
                mock.patch.object(component.subprocess, "check_output",
                                  return_value=rows + b"M\0codex-rs/core/src/lib.rs\0"),
            ):
                with self.assertRaisesRegex(ValueError, "outside the five"):
                    component.validate_scope(root, FROZEN)
            with self.assertRaisesRegex(ValueError, "directly extend"):
                component.validate_scope(root, {**FROZEN, "parents": ["d" * 40]})

    def test_original_storage_bytes_and_git_object_both_remain_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = b"original storage fixture\n"
            path = root / "storage.rs"
            path.write_bytes(data)
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            rows = b"".join(b"A\0" + name.encode() + b"\0"
                            for name in sorted(component.ADDED_PATHS))
            def git(*args):
                return component.PRODUCTION_TREE if args[1].endswith("^{tree}") else blob
            with (
                mock.patch.object(component, "PRESERVED_BLOBS", {"storage.rs": blob}),
                mock.patch.object(component.execution, "git", side_effect=git),
                mock.patch.object(component.subprocess, "check_output", return_value=rows),
            ):
                component.validate_scope(root, FROZEN)
                path.write_bytes(data + b"changed")
                with self.assertRaisesRegex(ValueError, "storage"):
                    component.validate_scope(root, FROZEN)
                path.write_bytes(data)
                with mock.patch.object(component.execution, "git", side_effect=(
                        component.PRODUCTION_TREE, "0" * 40)):
                    with self.assertRaisesRegex(ValueError, "storage"):
                        component.validate_scope(root, FROZEN)

    def test_exact_named_cases_refuse_missing_duplicate_failed_or_unrelated_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            path = output / ("01-finite-count.json." + "0" * 32 + ".log")
            expected = component.TEST_NAMES["01-finite-count"]
            def admits(record):
                return component.named_cases(output, record, component.TEST_BINARY, expected)["passed"]
            self.assertFalse(admits({}))
            self.assertTrue(admits(write_log(path, expected)))
            for names in (expected[:-1], (*expected[:-1], expected[0]),
                          (*expected, "fixture::unrelated")):
                self.assertFalse(admits(write_log(path, names)))
            for transform in (lambda text: text.replace("PASS [", "FAIL ["),
                              lambda text: text.replace("PASS [", "TRY 2 PASS ["),
                              lambda text: text.replace("Summary", "not-a-Summary"),
                              lambda text: text + text,
                              lambda text: text.replace("6 passed", "6 passed (1 flaky)"),
                              lambda text: text.replace(component.TEST_BINARY, "wrong-binary"),
                              lambda text: text.replace("profile: local", "profile: default")):
                self.assertFalse(admits(write_log(path, expected, transform=transform)))
            record = write_log(path, expected)
            self.assertFalse(admits({**record, "log_file": "../escape.log"}))
            self.assertFalse(admits({**record, "log_bytes": True}))
            self.assertFalse(admits({**record, "log_sha256": "0" * 64}))
            path.write_bytes(path.read_bytes() + b"changed\n")
            self.assertFalse(admits(record))

    def test_first_attempt_slow_is_accepted_without_reclassifying_retries(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            path = output / ("01-finite-count.json." + "0" * 32 + ".log")
            def admits(record):
                return component.named_cases(output, record, component.TEST_BINARY,
                                             component.TEST_NAMES["02-drift-ledger"])["passed"]
            self.assertTrue(admits(write_log(path, component.TEST_NAMES["02-drift-ledger"], slow=True)))
            for transform in (lambda text: text.replace("(1 slow)", "(2 slow)"),
                              lambda text: text.replace("TRY 1 SLOW", "TRY 2 SLOW"),
                              lambda text: text.replace("> 30.000s", "> 32.000s"),
                              lambda text: text.replace("TRY 1 SLOW", "TRY 1 FAIL"),
                              lambda text: text.replace(" (1 slow)", "")):
                self.assertFalse(admits(write_log(path, component.TEST_NAMES["02-drift-ledger"],
                                                 slow=True, transform=transform)))

    def test_zero_test_or_changed_source_receipts_cannot_admit_native_stage(self):
        stage = component.plan()[0]
        record = terminal(stage)
        self.assertTrue(component.full.passed(record, stage, FROZEN))
        for changes in ({"observed_passed_tests": 0}, {"observed_failed_tests": 1},
                        {"observed_passed_tests": True}, {"command_exit_code": 101},
                        {"after": {**FROZEN, "dirty": True}},
                        {"command": ["cargo", "check"]}):
            self.assertFalse(component.full.passed({**record, **changes}, stage, FROZEN))


class FiniteDriftOrchestrationTests(unittest.TestCase):
    def run_control(self, failed=False, wrong_names=False, expired=False,
                    failed_post=None, failed_stage=None):
        """Mock processes only: actual file records exercise admission ordering."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "evidence"
            output.mkdir()
            target = root / "target"
            state = {"source": copy.deepcopy(FROZEN),
                     "started_monotonic": time.monotonic() -
                     (component.full.TOTAL_SECONDS + 1 if expired else 0)}
            component.full.write_json(output / "SOURCE.json", state, exclusive=True)
            calls = []

            def dispatch(path, command, minimum_tests, timeout_seconds):
                stage = next(item for item in component.plan() if item[0] == path.stem)
                self.assertEqual((command, minimum_tests), (stage[1], stage[2]))
                self.assertGreater(timeout_seconds, 0)
                calls.append((path.stem, command))
                record = terminal(stage)
                if failed and (failed_stage is None or failed_stage == stage[0]):
                    record.update(status="failed", exit_code=101, command_exit_code=101,
                                  observed_passed_tests=0)
                else:
                    wanted = component.TEST_NAMES[stage[0]]
                    names = ["wrong::" + name for name in wanted] if wrong_names else wanted
                    log = output / (path.name + "." + "0" * 32 + ".log")
                    record.update(write_log(log, names))
                component.full.write_json(path, record, exclusive=True)
                return record["exit_code"]

            def postprocess(_output, name, command, _state):
                calls.append((name, command))
                return {"status": "failed" if failed_post == name else "passed"}

            with (
                mock.patch.object(component, "require_context"),
                mock.patch.object(component, "validate_scope"),
                mock.patch.object(component.full, "paths",
                                  return_value=(root, output, target / "debug" / "codex")),
                mock.patch.object(component.execution, "identity", return_value=copy.deepcopy(FROZEN)),
                mock.patch.object(component.execution, "run", side_effect=dispatch),
                mock.patch.object(component.subprocess, "check_output", return_value="fixture tool"),
                mock.patch.object(component.os, "chdir"),
                mock.patch.object(component.full, "postprocess", side_effect=postprocess),
                mock.patch.object(component, "collect", return_value=0),
            ):
                component.run(output, {"CARGO_TARGET_DIR": str(target)})
            records = {p.stem: component.full.read_json(p) for p in output.glob("*.json")}
            return calls, records

    def test_complete_admission_precedes_scoped_fix_fmt_with_no_later_test(self):
        calls, records = self.run_control()
        self.assertEqual([row[0] for row in calls],
                         ["01-finite-count", "02-drift-ledger", "03-fix", "04-fmt"])
        self.assertEqual(calls[2][1], ["just", "fix", "--locked", "-p", "codex-hepta-bellman-operator"])
        self.assertEqual(calls[3][1], ["just", "fmt", "--base", component.FORMAT_BASE])
        self.assertEqual(records["ADMISSIONS"]["postprocess"], {"fix": "passed", "fmt": "passed"})
        self.assertTrue(records["ADMISSIONS"]["no_tests_after_fix_or_fmt"])

    def test_either_failed_or_wrong_named_stage_blocks_both_postprocessors(self):
        for options in ({"failed": True, "failed_stage": "01-finite-count"},
                        {"failed": True, "failed_stage": "02-drift-ledger"},
                        {"wrong_names": True}):
            calls, records = self.run_control(**options)
            self.assertEqual([row[0] for row in calls], ["01-finite-count", "02-drift-ledger"])
            self.assertFalse(all(records["ADMISSIONS"]["component_stages"].values()))
            self.assertIn("POSTPROCESS_NOT_STARTED", records)

    def test_expired_shared_budget_dispatches_nothing(self):
        calls, records = self.run_control(expired=True)
        self.assertEqual(calls, [])
        for name in component.TEST_NAMES:
            self.assertEqual(records[name]["reason"], "qualification_budget_exhausted")
        self.assertIn("POSTPROCESS_NOT_STARTED", records)

    def test_failed_postprocess_is_retained_without_native_replay(self):
        for failed in ("03-fix", "04-fmt"):
            with self.subTest(stage=failed):
                calls, records = self.run_control(failed_post=failed)
                names = [row[0] for row in calls]
                self.assertEqual(names.count("01-finite-count"), 1)
                self.assertEqual(names.count("02-drift-ledger"), 1)
                self.assertEqual(records["ADMISSIONS"]["postprocess"]["fix"],
                                 "failed" if failed == "03-fix" else "passed")
                if failed == "03-fix":
                    self.assertNotIn("04-fmt", names)
                    self.assertEqual(records["04-fmt"]["reason"], "scoped_fix_did_not_pass")
                else:
                    self.assertEqual(records["ADMISSIONS"]["postprocess"]["fmt"], "failed")

    def test_collection_keeps_postprocess_as_a_distinct_untested_derivative(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "evidence"
            output.mkdir()
            changed_name = "codex-rs/hepta-bellman-operator/src/research_drift_ledger.rs"
            changed_path = root / changed_name
            changed_path.parent.mkdir(parents=True, exist_ok=True)
            changed_path.write_text("formatted fixture\n", encoding="utf-8")
            lock = root / "codex-rs/Cargo.lock"
            lock.write_text("original fixture lock\n", encoding="utf-8")
            stage = component.plan()[0]
            state = {"source": copy.deepcopy(FROZEN), "scope": component.SCOPE,
                     "locks": {"codex-rs/Cargo.lock": component.full.file_identity(lock)},
                     "stages": [{"name": item[0], "command": item[1], "minimum_tests": item[2]}
                                for item in component.plan()]}
            component.full.write_json(output / "SOURCE.json", state)
            for item in component.plan():
                component.full.write_json(output / (item[0] + ".json"), terminal(item))
            component.full.write_json(output / "ADMISSIONS.json", {
                "component_stages": {item[0]: True for item in component.plan()},
                "postprocess": {"fix": "passed", "fmt": "passed"}})
            def git_output(command, **_kwargs):
                if "--binary" in command:
                    return b"synthetic postprocess patch\n"
                if "--name-only" in command:
                    return changed_name.encode() + b"\0"
                return b""
            with (
                mock.patch.object(component.full, "paths",
                                  return_value=(root, output, root / "unused-codex")),
                mock.patch.object(component.execution, "identity",
                                  return_value={**FROZEN, "dirty": True}),
                mock.patch.object(component.subprocess, "check_output", side_effect=git_output),
            ):
                self.assertEqual(component.collect(output, {}, successful_run=True), 0)
            summary = component.full.read_json(output / "SUMMARY.json")
            self.assertEqual(summary["tested_source"], FROZEN)
            self.assertFalse(summary["postprocess_changes_retested"])
            self.assertTrue(summary["after_head_identity"]["dirty"])
            self.assertIn(changed_name, summary["derivative_identity"]["changed_files"])
            self.assertFalse(summary["natural_or_adaptive_calibration_qualified"])
            self.assertFalse(summary["actual_model_training_performed"])


if __name__ == "__main__":
    unittest.main()
