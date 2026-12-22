"""Public check wrappers must reject over-bound inputs before admission."""

from collections.abc import Sequence
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from control_engineering_v2 import candidate, sandbox_control
from control_engineering_v2.control_plane import EngineeringError, semantic_digest
from control_engineering_v2.mutation_testing import run_mutation_testing
from control_engineering_v2.sandbox_control import SandboxCoordinator, SandboxExecutionPolicy


class ReadCounter:
    """A finite failing sentinel: never use an actually nonterminating iterator."""

    def __init__(self, value, maximum_reads):
        self.value = value
        self.maximum_reads = maximum_reads
        self.reads = 0

    def __iter__(self):
        return self

    def __next__(self):
        self.reads += 1
        if self.reads > self.maximum_reads:
            raise AssertionError("input consumed beyond its bounded sentinel")
        return self.value


class MeasuredSequence(Sequence):
    def __init__(self, reported_size, maximum_reads):
        self.reported_size = reported_size
        self.maximum_reads = maximum_reads
        self.reads = 0

    def __len__(self):
        return self.reported_size

    def __getitem__(self, index):
        self.reads += 1
        if self.reads > self.maximum_reads:
            raise AssertionError("inner sequence consumed beyond its bounded sentinel")
        return "arg"


class CheckInputBoundTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-check-input-")
        self.addCleanup(self.temporary.cleanup)
        patcher = mock.patch.object(
            sandbox_control, "_HOST_ADMISSION_ROOT", Path(self.temporary.name)
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.coordinator = SandboxCoordinator(SandboxExecutionPolicy(1, 0))
        self.envelope = candidate.CandidateEnvelope("bounds", "a" * 40, ("src",))
        self.baseline, self.mutant = candidate.generate_candidates(
            self.envelope,
            (candidate.Mutation("add_file", "src/value.py", replacement_text="value = 1\n"),),
        )

    def reject_coordinator(self, checks, code):
        with mock.patch.object(
            self.coordinator, "_enter", side_effect=AssertionError("admission was reached")
        ) as admission:
            with self.assertRaisesRegex(EngineeringError, "^" + code + "$"):
                self.coordinator.execute("/unused", self.envelope, self.baseline, checks)
        admission.assert_not_called()
        self.assertEqual(self.coordinator.peak_parallelism, 0)

    def reject_mutation(self, checks, code):
        with mock.patch.object(
            self.coordinator, "execute", side_effect=AssertionError("execution was reached")
        ) as execution:
            with self.assertRaisesRegex(EngineeringError, "^" + code + "$"):
                run_mutation_testing(
                    "/unused", self.envelope, self.baseline, (self.mutant,), checks,
                    self.coordinator,
                )
        execution.assert_not_called()
        self.assertEqual(self.coordinator.peak_parallelism, 0)

    def test_coordinator_rejects_outer_overflow_before_admission(self):
        checks = ReadCounter(("true",), candidate.MAX_CHECKS + 1)
        self.reject_coordinator(checks, "check_limit_exceeded")
        self.assertEqual(checks.reads, candidate.MAX_CHECKS + 1)

    def test_mutation_rejects_outer_overflow_before_execution(self):
        checks = ReadCounter(("true",), candidate.MAX_CHECKS + 1)
        self.reject_mutation(checks, "check_limit_exceeded")
        self.assertEqual(checks.reads, candidate.MAX_CHECKS + 1)

    def test_inner_generator_is_rejected_without_consumption(self):
        for reject in (self.reject_coordinator, self.reject_mutation):
            with self.subTest(wrapper=reject.__name__):
                reads = []

                def unchecked_arguments():
                    reads.append("entered")
                    raise AssertionError("non-Sequence arguments were consumed")
                    yield "unreachable"

                arguments = unchecked_arguments()
                try:
                    reject((arguments,), "invalid_check")
                    self.assertEqual(reads, [])
                finally:
                    arguments.close()

    def test_oversized_inner_sequence_is_rejected_before_copying(self):
        for reject in (self.reject_coordinator, self.reject_mutation):
            with self.subTest(wrapper=reject.__name__):
                arguments = MeasuredSequence(candidate.MAX_COMMAND_ARGUMENTS + 1, 0)
                reject((arguments,), "invalid_check")
                self.assertEqual(arguments.reads, 0)

    def test_underreported_sequence_cannot_force_unbounded_copying(self):
        for reject in (self.reject_coordinator, self.reject_mutation):
            with self.subTest(wrapper=reject.__name__):
                arguments = MeasuredSequence(1, candidate.MAX_COMMAND_ARGUMENTS + 1)
                reject((arguments,), "invalid_check")
                self.assertEqual(arguments.reads, candidate.MAX_COMMAND_ARGUMENTS + 1)

    def test_exact_count_limits_reach_wrappers_without_changing_check_order(self):
        arguments = tuple("arg-" + str(index) for index in range(candidate.MAX_COMMAND_ARGUMENTS))
        expected = tuple(arguments for _ in range(candidate.MAX_CHECKS))
        self.assertEqual(candidate.normalize_checks(iter(expected)), expected)
        self.assertEqual(semantic_digest(expected), semantic_digest([list(row) for row in expected]))
        with mock.patch.object(
            sandbox_control, "sandbox_candidate",
            side_effect=EngineeringError("recorded_valid_checks"),
        ) as runner:
            with self.assertRaisesRegex(EngineeringError, "^recorded_valid_checks$"):
                self.coordinator.execute(
                    "/unused", self.envelope, self.baseline, iter(expected)
                )
        runner.assert_called_once_with(
            "/unused", self.envelope, self.baseline, expected
        )
        self.assertEqual(self.coordinator._active, 0)
        with mock.patch.object(
            self.coordinator, "execute",
            side_effect=EngineeringError("recorded_valid_checks"),
        ) as execution:
            with self.assertRaisesRegex(EngineeringError, "^recorded_valid_checks$"):
                run_mutation_testing(
                    "/unused", self.envelope, self.baseline, (self.mutant,),
                    iter(expected), self.coordinator,
                )
        execution.assert_called_once_with(
            "/unused", self.envelope, self.baseline, expected
        )

    def test_argument_byte_limits_remain_exact(self):
        one = "x" * candidate.MAX_COMMAND_ARGUMENT_BYTES
        exact = (one,) * (candidate.MAX_COMMAND_BYTES // candidate.MAX_COMMAND_ARGUMENT_BYTES)
        self.assertEqual(candidate.normalize_checks((exact,)), (exact,))
        invalid = (
            (),
            ("",),
            ("bad\x00argument",),
            ("x" * (candidate.MAX_COMMAND_ARGUMENT_BYTES + 1),),
            exact + ("x",),
            ("é" * (candidate.MAX_COMMAND_ARGUMENT_BYTES // 2 + 1),),
        )
        for arguments in invalid:
            for reject in (self.reject_coordinator, self.reject_mutation):
                with self.subTest(arguments_size=len(arguments), wrapper=reject.__name__):
                    reject((arguments,), "invalid_check")


    def reject_direct_before_repository(self, checks, code):
        with mock.patch.object(
            candidate, "Path", side_effect=AssertionError("repository lookup was reached")
        ) as repository:
            with self.assertRaisesRegex(EngineeringError, "^" + code + "$"):
                candidate.sandbox_candidate(
                    "/unused", self.envelope, self.baseline, checks
                )
        repository.assert_not_called()

    def test_direct_candidate_rejects_underreported_sequence_before_repository(self):
        arguments = MeasuredSequence(1, candidate.MAX_COMMAND_ARGUMENTS + 1)
        self.reject_direct_before_repository((arguments,), "invalid_check")
        self.assertEqual(arguments.reads, candidate.MAX_COMMAND_ARGUMENTS + 1)

    def test_direct_candidate_rejects_outer_overflow_before_repository(self):
        checks = ReadCounter(("true",), candidate.MAX_CHECKS + 1)
        self.reject_direct_before_repository(checks, "check_limit_exceeded")
        self.assertEqual(checks.reads, candidate.MAX_CHECKS + 1)

    def test_direct_candidate_exact_counts_reach_repository_boundary(self):
        arguments = tuple(
            "arg-" + str(index) for index in range(candidate.MAX_COMMAND_ARGUMENTS)
        )
        checks = tuple(arguments for _ in range(candidate.MAX_CHECKS))
        with mock.patch.object(
            candidate, "Path", side_effect=EngineeringError("recorded_repository_lookup")
        ) as repository:
            with self.assertRaisesRegex(EngineeringError, "^recorded_repository_lookup$"):
                candidate.sandbox_candidate(
                    "/unused", self.envelope, self.baseline, iter(checks)
                )
        repository.assert_called_once_with("/unused")

    def test_finite_wrapper_inputs_preserve_order_before_execution(self):
        supplied = [["python3", "-V"], ["true"]]
        expected = (("python3", "-V"), ("true",))
        with mock.patch.object(
            sandbox_control, "sandbox_candidate",
            side_effect=EngineeringError("recorded_valid_checks"),
        ) as runner:
            with self.assertRaisesRegex(EngineeringError, "^recorded_valid_checks$"):
                self.coordinator.execute(
                    "/unused", self.envelope, self.baseline, iter(supplied)
                )
        runner.assert_called_once_with(
            "/unused", self.envelope, self.baseline, expected
        )
        self.assertEqual(self.coordinator._active, 0)
        with mock.patch.object(
            self.coordinator, "execute",
            side_effect=EngineeringError("recorded_valid_checks"),
        ) as execution:
            with self.assertRaisesRegex(EngineeringError, "^recorded_valid_checks$"):
                run_mutation_testing(
                    "/unused", self.envelope, self.baseline, (self.mutant,),
                    iter(supplied), self.coordinator,
                )
        execution.assert_called_once_with(
            "/unused", self.envelope, self.baseline, expected
        )


if __name__ == "__main__":
    unittest.main()
