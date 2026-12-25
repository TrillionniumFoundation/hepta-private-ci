"""Portable rejection controls for the real learning.operator mutation runner.

CompletedProcess output below is a control fixture, never a Rust qualification.
The installed workflow still runs the original Cargo commands and exact cases.
"""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "learning_operator_mutation", ROOT / "scripts/hepta-learning-operator-mutation.py"
)
MUTATION = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MUTATION
SPEC.loader.exec_module(MUTATION)


def transcript(passed=(), failed=(), ignored=()):
    lines = [f"test {name} ... ok" for name in passed]
    lines += [f"test {name} ... FAILED" for name in failed]
    lines += [
        f"test {name} ... ignored, original performance profile" for name in ignored
    ]
    status = "FAILED" if failed else "ok"
    lines += [
        f"test result: {status}. {len(passed)} passed; {len(failed)} failed; "
        f"{len(ignored)} ignored; 0 measured; 0 filtered out; finished in 0.01s"
    ]
    return "\n".join(lines) + "\n"


def completed(text, code=0):
    return subprocess.CompletedProcess(["cargo", "test"], code, text, None)


class LearningOperatorMutationTests(unittest.TestCase):
    def test_completed_native_cases_and_summary_are_both_required(self):
        required = [MUTATION.MUTANTS[0].required_test]
        result = completed(transcript(required))
        observed = MUTATION.rust_test_observation(result.stdout)
        self.assertTrue(MUTATION.baseline_passed(result, observed, required))
        self.assertFalse(MUTATION.baseline_passed(result, observed, []))

    def test_zero_tests_and_wrong_exact_selector_are_rejected(self):
        required = [MUTATION.MUTANTS[2].required_test]
        for text in (transcript(), transcript(["unrelated_case"])):
            with self.subTest(text=text):
                result = completed(text)
                self.assertFalse(
                    MUTATION.baseline_passed(
                        result, MUTATION.rust_test_observation(text), required
                    )
                )

    def test_compiler_failure_is_not_a_killed_mutant(self):
        result = completed(
            "error[E0432]: unresolved import\nerror: could not compile\n", 101
        )
        self.assertFalse(
            MUTATION.mutant_killed(
                result,
                MUTATION.rust_test_observation(result.stdout),
                MUTATION.MUTANTS[0],
            )
        )

    def test_later_compile_error_invalidates_an_earlier_failed_test(self):
        mutant = MUTATION.MUTANTS[0]
        result = completed(
            transcript(failed=[mutant.required_test])
            + "error: could not compile another target\n",
            101,
        )
        self.assertFalse(
            MUTATION.mutant_killed(
                result, MUTATION.rust_test_observation(result.stdout), mutant
            )
        )

    def test_exact_native_failure_and_cargo_test_trailer_count_as_killed(self):
        mutant = MUTATION.MUTANTS[0]
        result = completed(
            transcript(failed=[mutant.required_test])
            + "error: test failed, to rerun pass --lib\n",
            101,
        )
        self.assertTrue(
            MUTATION.mutant_killed(
                result, MUTATION.rust_test_observation(result.stdout), mutant
            )
        )

    def test_unrelated_native_failure_does_not_kill_the_required_mutant(self):
        mutant = MUTATION.MUTANTS[1]
        result = completed(transcript(failed=["another_test"]), 101)
        self.assertFalse(
            MUTATION.mutant_killed(
                result, MUTATION.rust_test_observation(result.stdout), mutant
            )
        )

    def test_summary_without_cases_and_mismatched_counts_are_rejected(self):
        mutant = MUTATION.MUTANTS[1]
        correct = transcript(failed=[mutant.required_test])
        for text in (
            correct.split("\n", 1)[1],
            correct.replace("1 failed", "2 failed"),
            correct.split("test result:", 1)[0],
        ):
            result = completed(text, 101)
            self.assertFalse(
                MUTATION.mutant_killed(
                    result, MUTATION.rust_test_observation(text), mutant
                )
            )

    def test_original_ignored_performance_cases_are_recorded_not_counted(self):
        mutant = MUTATION.MUTANTS[0]
        result = completed(transcript([mutant.required_test], ignored=["performance"]))
        observed = MUTATION.rust_test_observation(result.stdout)
        self.assertTrue(
            MUTATION.baseline_passed(result, observed, [mutant.required_test])
        )
        self.assertEqual(observed["ignored"], 1)
        self.assertEqual(observed["passed"], 1)
        ignored = completed(transcript(ignored=[mutant.required_test]), 101)
        self.assertFalse(
            MUTATION.mutant_killed(
                ignored, MUTATION.rust_test_observation(ignored.stdout), mutant
            )
        )

    def test_signal_termination_cannot_be_a_killed_mutant(self):
        mutant = MUTATION.MUTANTS[2]
        result = completed(transcript(failed=[mutant.required_test]), -15)
        self.assertFalse(
            MUTATION.mutant_killed(
                result, MUTATION.rust_test_observation(result.stdout), mutant
            )
        )

    def test_original_three_mutants_bind_current_production_and_real_tests(self):
        self.assertEqual(
            [mutant.name for mutant in MUTATION.CURRENT_MUTANTS],
            [
                "duplicate-evidence-admission",
                "payload-pin-digest-binding",
                "fit-time-ledger-revalidation",
            ],
        )
        for mutant in MUTATION.CURRENT_MUTANTS:
            self.assertNotIn("legacy_source16d", mutant.path)
            source = (ROOT / mutant.path).read_text()
            self.assertEqual(source.count(mutant.original), 1)
            self.assertNotEqual(MUTATION.replace(source, mutant), source)
        self.assertEqual(MUTATION.MUTANTS[0].command, MUTATION.OPERATOR_TEST)
        self.assertEqual(MUTATION.MUTANTS[1].command, MUTATION.OPERATOR_TEST)
        self.assertEqual(MUTATION.MUTANTS[2].command, MUTATION.OWNER_TEST)
        self.assertIn("--exact", MUTATION.OWNER_TEST)

    def test_ambiguous_anchor_rejects_and_only_last_revalidation_is_changed(self):
        first = MUTATION.MUTANTS[0]
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            MUTATION.replace(first.original + "\n" + first.original, first)
        last = MUTATION.MUTANTS[2]
        result = MUTATION.replace(last.original + "\n" + last.original, last)
        self.assertEqual(result, last.original + "\n" + last.replacement)

    def exercise_main(self, mode):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        originals = {}
        for mutant in MUTATION.MUTANTS:
            path = root / mutant.path
            path.parent.mkdir(parents=True, exist_ok=True)
            data = (mutant.original + "\n").encode()
            path.write_bytes(data)
            originals[mutant.path] = data
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "add", "."], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "user.name=control fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "commit",
                "-qm",
                "fixture",
            ],
            check=True,
        )
        calls = []
        baseline_count = len(
            dict.fromkeys(mutant.command for mutant in MUTATION.MUTANTS)
        )

        def run_fixture(command):
            index = len(calls)
            calls.append(command)
            if index < baseline_count:
                names = [
                    mutant.required_test
                    for mutant in MUTATION.MUTANTS
                    if mutant.command == command
                ]
                return completed(transcript(names))
            mutant = MUTATION.MUTANTS[index - baseline_count]
            self.assertNotEqual(
                (root / mutant.path).read_bytes(), originals[mutant.path]
            )
            if mode == "compile":
                return completed("error[E0308]: mismatched types\n", 101)
            if mode == "survived":
                return completed(transcript([mutant.required_test]))
            return completed(transcript(failed=[mutant.required_test]), 101)

        with (
            mock.patch.object(MUTATION, "ROOT", root),
            mock.patch.object(MUTATION, "run", side_effect=run_fixture),
            mock.patch.object(
                sys, "argv", ["mutation", "--output", "evidence/mutation.json"]
            ),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            result = MUTATION.main()
        for path, data in originals.items():
            self.assertEqual((root / path).read_bytes(), data)
        return root, result

    def test_compile_failure_restores_original_bytes_and_retains_failure_log(self):
        root, result = self.exercise_main("compile")
        self.assertEqual(result, 1)
        self.assertFalse((root / "evidence/mutation.json").exists())
        log = root / "evidence/mutation.duplicate-evidence-admission.log"
        self.assertIn("error[E0308]", log.read_text())

    def test_surviving_mutation_restores_bytes_without_success_receipt(self):
        root, result = self.exercise_main("survived")
        self.assertEqual(result, 1)
        self.assertFalse((root / "evidence/mutation.json").exists())

    def test_control_fixture_requires_all_six_real_failure_observations(self):
        root, result = self.exercise_main("killed")
        self.assertEqual(result, 0)
        document = json.loads((root / "evidence/mutation.json").read_text())
        self.assertEqual(document["requiredMutants"], 6)
        self.assertEqual(document["killedMutants"], 6)
        self.assertEqual(document["thresholdPercent"], 100)
        self.assertEqual(len(document["baselineCommands"]), 3)
        self.assertEqual(len(list((root / "evidence").glob("*.log"))), 9)
        for mutant in document["mutants"]:
            self.assertIn(
                mutant["requiredFailedTest"], mutant["observation"]["failedTests"]
            )
            self.assertTrue((root / mutant["outputLog"]["path"]).is_file())

    def test_source_three_mutants_keep_original_guards_and_explicit_test_identity(self):
        self.assertEqual(len(MUTATION.SOURCE16D_MUTANTS), 3)
        for current, source in zip(
            MUTATION.CURRENT_MUTANTS, MUTATION.SOURCE16D_MUTANTS, strict=True
        ):
            self.assertEqual(source.name, "source16d-" + current.name)
            self.assertIn("/legacy_source16d_v1/", source.path)
            text = (ROOT / source.path).read_text()
            self.assertEqual(text.count(source.original), 1)
            self.assertNotEqual(MUTATION.replace(text, source), text)
        self.assertEqual(
            MUTATION.SOURCE16D_OWNER_TEST,
            (
                *MUTATION.OWNER_TEST[:9],
                "source16d::" + MUTATION.OWNER_TEST[9],
                *MUTATION.OWNER_TEST[10:],
            ),
        )

    def test_failure_in_one_profile_cannot_kill_other_profiles_guard(self):
        for current, source in zip(
            MUTATION.CURRENT_MUTANTS, MUTATION.SOURCE16D_MUTANTS, strict=True
        ):
            for observed, required in [(current, source), (source, current)]:
                result = completed(transcript(failed=[observed.required_test]), 101)
                self.assertFalse(
                    MUTATION.mutant_killed(
                        result, MUTATION.rust_test_observation(result.stdout), required
                    )
                )

    def test_shared_operator_baseline_requires_both_original_test_namespaces(self):
        required = [
            mutant.required_test
            for mutant in MUTATION.MUTANTS
            if mutant.command == MUTATION.OPERATOR_TEST
        ]
        self.assertEqual(len(required), 4)
        result = completed(transcript(required[:2]))
        self.assertFalse(
            MUTATION.baseline_passed(
                result, MUTATION.rust_test_observation(result.stdout), required
            )
        )
        complete = completed(transcript(required))
        self.assertTrue(
            MUTATION.baseline_passed(
                complete, MUTATION.rust_test_observation(complete.stdout), required
            )
        )


if __name__ == "__main__":
    unittest.main()
