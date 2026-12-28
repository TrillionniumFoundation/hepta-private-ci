"""Exercise first-failure stopping without spawning a child or evaluating a Cell."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import run_state_router_continuation as driver
from .native_renewal import QualificationError, durable_json, exception_record


class ContinuationStoppingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = None
        destination = os.environ.get("HEPTA_HYBRID_CONTINUATION_CASES")
        if destination:
            self.directory = Path(destination)/self._testMethodName
            self.directory.mkdir(parents=True, exist_ok=False)
        else:
            self.temporary = tempfile.TemporaryDirectory()
            self.directory = Path(self.temporary.name)
        self.output, self.calls = self.directory/"continuation", []
        self.commit = "0"*40
        self.evidence = dict(scope="orchestration fixtures only; child execution is replaced",
            native_FFI_calls=0, new_Cell_evaluations=0, child_processes_spawned=0,
            original_suite_passed=False)

    def tearDown(self):
        self.evidence["simulated_requests"] = self.calls
        durable_json(self.directory/"CASE.json", self.evidence)
        if self.temporary is not None:
            self.temporary.cleanup()

    def recovered(self, output, bundle, commit):
        output.mkdir()
        return dict(storage_recovered=True, recovered_passing_qualification=False,
            original_suite_passed=False, original_case_passed=False,
            new_Cell_evaluations=0, new_exponential_evaluations=0, native_FFI_calls=0,
            original_owner_label="old-owner-fixture")

    def process(self, root, output, index, case, commit, returncode=0):
        self.calls.append(dict(index=index, case=case))
        label = "fixture_"+str(index)
        directory = output/"runs"/label
        directory.mkdir()
        durable_json(directory/"PLAN.json", dict(actual_owner_label=label, source_commit=commit))
        return dict(label=label, case_output=str(directory), mode=case[0], scheduler=case[1],
            separate_failure_probe=case[2], returncode=returncode, exception=None)

    def retained_failure(self, attempted):
        path = self.output/"CONTINUATION_FAILURE.json"
        failure = json.loads(path.read_text())
        self.assertFalse(failure["continuation_passed"])
        self.assertFalse(failure["original_suite_passed"])
        self.assertEqual(len(failure["attempted_cases"]), attempted)
        self.assertEqual(failure["unattempted_cases"], [list(case) for case in driver.CASES[attempted:]])
        self.assertGreater(failure["complete_continuation_wall_ns"], 0)
        self.assertIn("uncertain_case_internal_work", failure)
        self.assertFalse((self.output/"CONTINUATION.json").exists())
        self.assertNotIn(("integer_reference", "serial", False), [tuple(item["case"]) for item in self.calls])
        self.evidence["retained_failure"] = failure
        return failure

    def test_first_child_failure_retains_pending_three_and_stops(self):
        def failed(*args):
            return self.process(*args, returncode=1)
        with patch.object(driver, "source_package", return_value={"fixture":True}), \
             patch.object(driver, "recover", side_effect=self.recovered), \
             patch.object(driver, "run_case", side_effect=failed):
            with self.assertRaisesRegex(QualificationError, "registered child failed") as caught:
                driver.run(self.output, self.directory/"fixture-not-read.zip", self.commit)
        self.assertEqual(len(self.calls), 1)
        self.evidence["expected_refusal"] = exception_record(caught.exception)
        self.retained_failure(1)

    def test_serial_comparison_failure_stops_before_native_batch_or_probe(self):
        with patch.object(driver, "source_package", return_value={"fixture":True}), \
             patch.object(driver, "recover", side_effect=self.recovered), \
             patch.object(driver, "run_case", side_effect=self.process), \
             patch.object(driver, "inspect_case", return_value={"fixture_passed":True}), \
             patch.object(driver, "compare_trace_files",
                 return_value={"complete_semantic_objects_equal":False, "fixture_difference":True}):
            with self.assertRaisesRegex(QualificationError, "complete semantic trace mismatch") as caught:
                driver.run(self.output, self.directory/"fixture-not-read.zip", self.commit)
        self.assertEqual(len(self.calls), 2)
        self.evidence["expected_refusal"] = exception_record(caught.exception)
        failure = self.retained_failure(2)
        self.assertEqual(len(failure["comparisons"]), 1)
        self.assertFalse(failure["comparisons"][0]["complete_semantic_objects_equal"])
        self.assertTrue((self.output/"COMPARISON_serial.json").exists())


if __name__ == "__main__":
    unittest.main()
