"""Control the retained NDU driver; synthetic replies are not ABI evidence."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True

import ndu_fixed_consumer_oracle as preference
import ndu_pareto_consumer_oracle as oracle


DISPOSITIONS = (
    "InfeasibleExplicitAbstain", "UniqueParetoRecommendation",
    "ParetoSetRequiresSlowPath", "ScalarizedRecommendation",
    "ScalarizationTieRequiresSlowPath",
)
ERRORS = (
    "EmptyContributions", "ContributionLimitExceeded", "CandidateLimitExceeded",
    "DimensionLimitExceeded", "RequiredOrganLimitExceeded", "EmptyObjectiveDigest",
    "EmptyProfileDigest", "MixedObjective", "MixedGeneration", "DuplicateAxis",
    "MissingAggregationRule", "DuplicateAggregationRule", "AggregationAxisMismatch",
    "NegativeTolerance", "EmptySupportDigest", "DuplicateOrganContribution",
    "MissingRequiredOrgan", "MissingAxis", "UnknownAxis", "NegativeCeiling",
    "MissingAbstainCandidate", "AbstainInfeasible", "AggregationConflict",
    "IncompleteScalarization", "InvalidWeight", "Arithmetic",
)


def complete_fixture():
    results = ["OK:" + value for value in DISPOSITIONS]
    results += ["ERR:fixture:" + value for value in ERRORS]
    return [f"case-{index:04d}\t{results[index % len(results)]}\tfixture-{index}"
            for index in range(800)]


class CommandControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ndu-command-control-")
        self.work = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def test_success_retains_exact_binary_output_and_command_identity(self):
        argv = [sys.executable, "-c",
                "import sys; sys.stdout.buffer.write(b'out\\x00\\xff'); "
                "sys.stderr.buffer.write(b'diagnostic\\n')"]
        commands = []
        result = oracle.command(argv, self.work, "success", commands)
        self.assertEqual(commands, [result])
        self.assertEqual(result["argv"], argv)
        self.assertEqual(result["exit_code"], 0)
        for stream, expected in (("stdout", b"out\x00\xff"),
                                 ("stderr", b"diagnostic\n")):
            path = Path(result[stream])
            self.assertEqual(path.read_bytes(), expected)
            self.assertEqual(result[stream + "_bytes"], len(expected))
            self.assertEqual(result[stream + "_sha256"], oracle.sha(path))

    def test_nonzero_exit_keeps_failure_evidence_before_refusal(self):
        argv = [sys.executable, "-c",
                "import sys; sys.stdout.buffer.write(b'partial'); "
                "sys.stderr.buffer.write(b'refused\\xff'); sys.exit(7)"]
        commands = []
        with self.assertRaisesRegex(RuntimeError, "NDU consumer compilation failed: failed"):
            oracle.command(argv, self.work, "failed", commands)
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0]["argv"], argv)
        self.assertEqual(commands[0]["exit_code"], 7)
        self.assertEqual(Path(commands[0]["stdout"]).read_bytes(), b"partial")
        self.assertEqual(Path(commands[0]["stderr"]).read_bytes(), b"refused\xff")

    def test_timeout_cannot_return_a_success_record(self):
        commands = []
        failure = subprocess.TimeoutExpired(["fixture-compiler"], 240)
        with mock.patch.object(oracle.subprocess, "run", side_effect=failure) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                oracle.command(["fixture-compiler"], self.work, "timeout", commands)
        self.assertEqual(run.call_args.kwargs["timeout"], 240)
        self.assertEqual(commands, [])

    def test_failed_first_build_preserves_frozen_inputs_and_pending_scope(self):
        report = {}
        original_command = oracle.command
        requested = []

        def refuse(argv, work, stem, commands=None):
            requested.append(argv)
            return original_command(
                [sys.executable, "-c", "import sys; sys.stderr.write('controlled refusal'); sys.exit(9)"],
                work, stem, commands,
            )

        with mock.patch.object(oracle, "command", side_effect=refuse):
            with self.assertRaisesRegex(RuntimeError, "NDU consumer compilation failed: original-build"):
                oracle.build_consumers(self.work, self.work / "native", report)
        self.assertEqual(len(requested), 1)
        self.assertIn("--locked", requested[0])
        value = report["consumer_oracle"]
        self.assertIs(value["builds_complete"], False)
        self.assertIs(value["whole_crate_qualified"], False)
        self.assertEqual(value["commands"][0]["exit_code"], 9)
        self.assertIn("source_authority", value)
        self.assertTrue(value["inputs"])
        self.assertTrue(all(oracle.sha(path) == digest
                            for path, digest in value["inputs"].items()))
        self.assertNotIn("current_binary_sha256", value)


class ComparisonControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ndu-comparison-control-")
        self.root = Path(self.temporary.name)
        self.serial = 0

    def tearDown(self):
        self.temporary.cleanup()

    def compare(self, original, current, failure=None, exit_codes=(0, 0), drift=False):
        self.serial += 1
        work = self.root / f"attempt-{self.serial}"
        bound = self.root / f"bound-{self.serial}"
        bound.write_bytes(b"independently bound input")
        inputs = {str(bound): oracle.sha(bound)}
        dependency = self.root / f"preference-{self.serial}"
        dependency.write_bytes(b"separate preference input")
        old = self.root / "reference-executable"
        new = self.root / "current-executable"
        report = {}
        calls = []
        bodies = [("\n".join(lines) + "\n").encode() for lines in (original, current)]

        def run(argv, *, capture_output, timeout):
            index = len(calls)
            self.assertLess(index, 2)
            self.assertEqual(argv, [str((old, new)[index])])
            self.assertTrue(capture_output)
            self.assertEqual(timeout, 120)
            calls.append(argv)
            if drift and index == 1:
                bound.write_bytes(b"changed after both source bindings")
            return subprocess.CompletedProcess(argv, exit_codes[index], bodies[index], b"fixture stderr")

        with mock.patch.object(oracle, "build_consumers", return_value=(old, new, inputs)), \
                mock.patch.object(oracle.subprocess, "run", side_effect=run), \
                mock.patch.object(preference, "compare_preference_consumers",
                                  return_value={str(dependency): oracle.sha(dependency)}) as next_gate:
            if failure is not None:
                with self.assertRaisesRegex(RuntimeError, failure):
                    oracle.compare_consumers(work, self.root / "native", report)
                next_gate.assert_not_called()
                return report, work
            result = oracle.compare_consumers(work, self.root / "native", report)
            self.assertEqual(len(calls), 2)
            next_gate.assert_called_once_with(
                work / "preference", self.root / "native", report,
                work / "original-consumer/target/debug/deps",
                work / "current-consumer/libcodex_utils_hia_native.rlib",
            )
            self.assertEqual(result[str(dependency)], oracle.sha(dependency))
            self.assertEqual(result[str(bound)], oracle.sha(bound))
            self.assertEqual(report["consumer_original_output_sha256"], oracle.sha(work / "original.stdout"))
            self.assertEqual(report["consumer_current_output_sha256"], oracle.sha(work / "current.stdout"))
            return report, work

    def test_complete_ordered_receipts_proceed_to_independent_preference_gate(self):
        rows = complete_fixture()
        report, _ = self.compare(rows, rows)
        self.assertEqual(report["consumer_cases"], 800)
        self.assertEqual(report["consumer_dispositions"], sorted("OK:" + name for name in DISPOSITIONS))
        self.assertEqual(set(report["consumer_error_variants"]), set(ERRORS))

    def test_equal_but_short_outputs_are_refused(self):
        rows = complete_fixture()[:799]
        self.compare(rows, rows, "case inventory differs")

    def test_different_case_counts_are_refused(self):
        rows = complete_fixture()
        self.compare(rows, rows + [rows[-1]], "case inventory differs")

    def test_one_changed_receipt_is_refused_and_both_outputs_remain(self):
        rows = complete_fixture()
        changed = list(rows)
        changed[754] += " altered-receipt"
        _, work = self.compare(rows, changed, "case 754 differs")
        self.assertEqual((work / "original.stdout").read_text().splitlines(), rows)
        self.assertEqual((work / "current.stdout").read_text().splitlines(), changed)

    def test_reordered_receipts_are_refused(self):
        rows = complete_fixture()
        changed = list(rows)
        changed[410], changed[411] = changed[411], changed[410]
        self.compare(rows, changed, "case 410 differs")

    def test_equal_outputs_missing_each_required_disposition_are_refused(self):
        for value in DISPOSITIONS:
            with self.subTest(disposition=value):
                rows = [line.replace("\tOK:" + value + "\t", "\tERR:fixture:Arithmetic\t")
                        for line in complete_fixture()]
                self.compare(rows, rows, "disposition coverage differs")

    def test_equal_outputs_missing_each_required_error_are_refused(self):
        for value in ERRORS:
            with self.subTest(error=value):
                rows = [line.replace("\tERR:fixture:" + value + "\t",
                                     "\tOK:UniqueParetoRecommendation\t")
                        for line in complete_fixture()]
                self.compare(rows, rows, "typed error coverage is incomplete")

    def test_reference_process_failure_is_refused(self):
        rows = complete_fixture()
        self.compare(rows, rows, "consumer execution failed: original", exit_codes=(8, 0))

    def test_current_process_failure_is_refused(self):
        rows = complete_fixture()
        self.compare(rows, rows, "consumer execution failed: current", exit_codes=(0, 8))

    def test_bound_source_drift_blocks_preference_admission(self):
        rows = complete_fixture()
        self.compare(rows, rows, "source, generated harness, dependency or executable changed", drift=True)


if __name__ == "__main__":
    unittest.main()
