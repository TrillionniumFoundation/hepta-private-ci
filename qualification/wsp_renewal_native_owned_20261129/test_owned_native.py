import unittest
import json
from pathlib import Path
import tempfile
import native_artifacts as artifacts
from owned_native import qualify

class ContractControls(unittest.TestCase):
    def process(self):
        return dict(terminal="SUCCEEDED", child_exit_code=0, child_signal=None,
            child_reaped=True, cleanup_certain=True, process_group_terminated=True,
            scientific_cost_complete=True, scientific_cpu_seconds=2.0, scientific_wall_seconds=3.0)
    def result(self):
        return dict(complete=True, cleanup_certain=True, native_child_launch_attempts=5,
            records=[{} for _ in range(5)], all_pass=False)
    def test_complete_numeric_mismatch_is_kept(self):
        self.assertEqual(qualify(self.process(), self.result()), (True, False))
    def test_outer_old_budget_cannot_substitute(self):
        for key, value in (("scientific_cpu_seconds", 180.01), ("scientific_wall_seconds", 240.01)):
            process = self.process(); process[key] = value
            self.assertEqual(qualify(process, self.result()), (False, False))
    def test_unknown_cost_or_cleanup_never_promotes(self):
        for key, value in (("scientific_cpu_seconds", None), ("scientific_wall_seconds", float("nan")),
                           ("scientific_cost_complete", False), ("cleanup_certain", False)):
            process = self.process(); process[key] = value
            self.assertEqual(qualify(process, self.result()), (False, False))
    def test_partial_result_does_not_qualify(self):
        result = self.result(); result["native_child_launch_attempts"] = 4
        self.assertEqual(qualify(self.process(), result), (False, False))
    def test_complete_archive_and_mutated_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/"attempt").mkdir()
            result = self.result()
            result.update(actual_python_work={}, records=[dict(fit=x, status="MISMATCH",
                process=dict(child_reaped=True, cleanup_certain=True)) for x in (11,23,37,53,71)])
            (root/"attempt/RESULT.json").write_text(json.dumps(result))
            summary = artifacts.package(root, result, "a"*64, lambda: None)
            self.assertTrue(artifacts.verify(root, summary, lambda: None)["all_members_verified"])
            self.assertFalse(summary["numeric_all_pass"])
            with (root/"attempt/JOB_RECEIPT.json").open("ab") as stream:stream.write(b" ")
            with self.assertRaises(ValueError):artifacts.verify(root, summary, lambda: None)
    def test_reaped_comparison_failure_has_complete_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/"attempt").mkdir()
            result = self.result()
            result.update(complete=False, actual_python_work={}, error="original comparison exception",
                native_child_launch_attempts=1, records=[dict(fit=11, process=dict(child_reaped=True, cleanup_certain=True))])
            (root/"attempt/RESULT.json").write_text(json.dumps(result))
            summary = artifacts.package(root, result, "a"*64, lambda: None)
            ledger = json.loads((root/"attempt/ATTEMPT_LEDGER.json").read_text())
            self.assertEqual(ledger["records"][0]["status"], "FAILED_DURING_COMPARISON")
            self.assertEqual(ledger["original_result_error"], "original comparison exception")
            self.assertFalse(summary["complete_diagnostic"])
    def test_unknown_native_writer_blocks_packaging(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.result(); result["records"] = []
            with self.assertRaises(ValueError):artifacts.package(directory, result, "a"*64, lambda: None)
    def test_five_successful_matches(self):
        result = self.result(); result["all_pass"] = True
        self.assertEqual(qualify(self.process(), result), (True, True))

if __name__ == "__main__":
    unittest.main()
