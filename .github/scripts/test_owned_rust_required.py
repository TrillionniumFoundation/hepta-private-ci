"""Exercise rejection boundaries for original nextest identity matching."""

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from owned_rust_required import (
    check_requirements,
    parse_pass_records,
    step_requirements,
    verify_step_requirements,
)


class OriginalRequirementTests(unittest.TestCase):
    def setUp(self):
        self.command = ["just", "test", "--locked", "-p", "package", "--all-targets"]
        self.binding = {
            "index": 0,
            "package": "package",
            "name": "same_leaf",
            "lane": "runtime",
            "status": "bound",
            "identity": ["package::integration", "original::same_leaf"],
            "eligible_steps": ["original-command"],
        }
        self.contract = {
            "input_identity": {"fixture": "identity"},
            "requirements": [self.binding],
            "original_steps": [
                {
                    "name": "original-command",
                    "command": self.command,
                    "required_bindings": [self.binding],
                }
            ],
        }

    def result(self, binary, test, command=None):
        return [
            {
                "command": self.command if command is None else command,
                "pass_records": [[binary, test]],
            }
        ]

    def test_progress_alignment_and_ansi_keep_the_exact_binary_and_name(self):
        text = (
            "\x1b[32m        PASS\x1b[0m [   0.003s] (  7/319) package::integration original::first\n"
            "        PASS [   0.004s] (318/319) package original::second\n"
            "        PASS [   0.005s] package original::third\n"
        )
        self.assertEqual(
            parse_pass_records(text),
            [
                ["package::integration", "original::first"],
                ["package", "original::second"],
                ["package", "original::third"],
            ],
        )

    def test_fail_skip_summary_and_fragmented_lines_are_not_passes(self):
        text = (
            "FAIL [0.1s] (1/3) package original::same_leaf\n"
            "SKIP [0.1s] (2/3) package original::same_leaf\n"
            "Summary [0.1s] 3 tests run: 3 passed\n"
            "PASS [0.1s] package\noriginal::same_leaf\n"
        )
        self.assertEqual(parse_pass_records(text), [])

    def test_duplicate_pass_identity_refuses_a_retry_or_replayed_record(self):
        with self.assertRaisesRegex(ValueError, "duplicate PASS"):
            parse_pass_records("PASS [0.1s] package original::same_leaf\n" * 2)

    def test_invalid_progress_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid nextest progress"):
            parse_pass_records("PASS [0.1s] (4/3) package original::same_leaf\n")

    def test_same_leaf_in_wrong_binary_is_not_accepted(self):
        report = check_requirements(
            self.contract, self.result("package", "original::same_leaf")
        )
        self.assertEqual(report["passed"], 0)
        self.assertFalse(report["verified"])

    def test_same_binary_and_leaf_in_another_module_is_not_accepted(self):
        report = check_requirements(
            self.contract, self.result("package::integration", "other::same_leaf")
        )
        self.assertEqual(report["passed"], 0)
        self.assertFalse(report["verified"])

    def test_another_feature_command_cannot_satisfy_the_original_step(self):
        changed = self.command + ["--features", "another-profile"]
        report = check_requirements(
            self.contract,
            self.result("package::integration", "original::same_leaf", changed),
        )
        self.assertFalse(report["verified"])

    def test_exact_original_identity_is_accepted(self):
        report = check_requirements(
            self.contract, self.result("package::integration", "original::same_leaf")
        )
        self.assertTrue(report["verified"])
        self.assertEqual(
            report["requirements"][0]["evidence"],
            [
                {
                    "original_step": "original-command",
                    "binary": "package::integration",
                    "test": "original::same_leaf",
                }
            ],
        )

    def test_unknown_binding_fails_even_when_a_matching_leaf_passes(self):
        self.binding["status"] = "unknown"
        report = check_requirements(
            self.contract, self.result("package::integration", "original::same_leaf")
        )
        self.assertEqual(report["unresolved"], 1)
        self.assertFalse(report["verified"])

    def test_ambiguous_original_name_does_not_select_the_first_matching_test(self):
        self.binding["status"] = "ambiguous"
        report = check_requirements(
            self.contract, self.result("package::integration", "original::same_leaf")
        )
        self.assertEqual(report["requirements"][0]["status"], "ambiguous")
        self.assertFalse(report["verified"])

    def test_original_short_and_qualified_aliases_remain_distinct_input_records(self):
        alias = copy.deepcopy(self.binding)
        alias.update(index=1, name="original::same_leaf")
        self.contract["requirements"].append(alias)
        report = check_requirements(
            self.contract, self.result("package::integration", "original::same_leaf")
        )
        self.assertEqual(report["required"], 2)
        self.assertEqual(report["passed"], 2)

    def test_original_per_command_requirement_checks_the_binary(self):
        report = step_requirements(
            self.contract, self.command, [["package", "original::same_leaf"]]
        )
        self.assertEqual(report["missing"], [self.binding])

    def test_failed_native_step_still_rejects_with_exact_missing_command_identity(self):
        step = {
            "name": "native-command",
            "command": self.command,
            "exit": 100,
            "passed": False,
        }
        with self.assertRaisesRegex(
            ValueError, "native step omitted an original per-command requirement"
        ) as error:
            verify_step_requirements(
                self.contract, "runtime", step, [["package", "original::same_leaf"]]
            )
        detail = json.loads(str(error.exception).split(": ", 1)[1])
        self.assertEqual(detail["lane"], "runtime")
        self.assertEqual(detail["step"], "native-command")
        self.assertEqual(detail["original_step"], "original-command")
        self.assertEqual(detail["command"], self.command)
        self.assertEqual(detail["exit"], 100)
        self.assertFalse(detail["passed"])
        self.assertEqual(
            detail["missing"],
            [
                {
                    "name": "same_leaf",
                    "status": "bound",
                    "identities": [["package::integration", "original::same_leaf"]],
                }
            ],
        )

    def test_per_command_diagnostic_keeps_only_missing_require_all_identities(self):
        present = ["package::integration", "original::same_leaf"]
        missing = ["package::integration", "restored::same_leaf"]
        self.binding.update(status="require_all", identities=[present, missing])
        step = {
            "name": "native-command",
            "command": self.command,
            "exit": 0,
            "passed": True,
        }
        # Even a nominally successful command cannot omit an original identity.
        with self.assertRaises(ValueError) as error:
            verify_step_requirements(self.contract, "runtime", step, [present])
        detail = json.loads(str(error.exception).split(": ", 1)[1])
        self.assertEqual(detail["missing"][0]["identities"], [missing])
        verify_step_requirements(self.contract, "runtime", step, [present, missing])

    def test_require_all_does_not_accept_one_of_two_original_identities(self):
        self.binding.update(
            status="require_all",
            identities=[
                ["package::integration", "original::same_leaf"],
                ["package::integration", "restored::same_leaf"],
            ],
        )
        report = check_requirements(
            self.contract, self.result("package::integration", "original::same_leaf")
        )
        self.assertEqual(report["required"], 1)
        self.assertEqual(report["required_identity_bindings"], 2)
        self.assertEqual(report["requirements"][0]["passed_identity_count"], 1)
        self.assertFalse(report["verified"])

    def test_require_all_accepts_only_both_full_identities_in_the_original_step(self):
        identities = [
            ["package::integration", "original::same_leaf"],
            ["package::integration", "restored::same_leaf"],
        ]
        self.binding.update(status="require_all", identities=identities)
        results = [{"command": self.command, "pass_records": identities}]
        report = check_requirements(self.contract, results)
        self.assertTrue(report["verified"])
        self.assertEqual(report["required"], 1)
        self.assertEqual(report["unique_required_identities"], 2)


def load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CurrentHelperTests(unittest.TestCase):
    def setUp(self):
        scripts = Path(__file__).resolve().parent
        self.producer = load_script(
            "runtime", scripts.parents[1] / "scripts" / "hepta_ci_runtime_binaries.py"
        )
        self.driver = load_script("lane", scripts / "run-owned-rust-qualification.py")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.target = Path(temporary.name).resolve()
        self.staging = self.target / "stage"
        self.staging.mkdir()
        self.binary = self.target / "hepta-infer-worker"
        self.binary.write_bytes(b"reviewed helper")
        self.binary.chmod(0o700)
        self.binding = {
            "path": str(self.binary),
            "target": self.binary.name,
            "target_directory": str(self.target),
            "sha256": self.producer.file_digest(self.binary),
        }

    def stage(self):
        return self.driver.stage_helpers(
            [self.binding], self.staging, self.producer.test_environment
        )

    def test_relinked_test_alias_does_not_replace_the_helper(self):
        staged = self.stage()
        self.binary.write_bytes(b"test features")
        environment = self.producer.test_environment(staged, (), {})
        self.assertEqual(staged[0]["built_path"], str(self.binary))
        self.assertEqual(staged[0]["sha256"], self.binding["sha256"])
        for name in ("hepta-infer-worker", "hepta_infer_worker"):
            path = Path(environment[f"CARGO_BIN_EXE_{name}"])
            self.assertEqual(path.read_bytes(), b"reviewed helper")
        with self.assertRaisesRegex(ValueError, "changed after building"):
            self.producer.test_environment([self.binding], (), {})

    def test_drift_before_copy_and_after_staging_is_rejected(self):
        self.binary.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed after building"):
            self.stage()
        self.binary.write_bytes(b"reviewed helper")
        staged = self.stage()
        path = Path(staged[0]["path"])
        path.chmod(0o700)
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed after building"):
            self.producer.test_environment(staged, (), {})

    def test_existing_output_cannot_be_reused(self):
        path = self.staging / self.binary.name
        path.write_bytes(b"unrelated")
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(path.read_bytes(), b"unrelated")


if __name__ == "__main__":
    unittest.main()
