"""Execute only source exception handlers with synthetic ledgers, never calibration."""
import ast
import copy
import hashlib
import json
import pathlib
import tempfile
import time
import traceback
import types
import unittest
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import confirmation_common as common


class FailureLedgerChecks(unittest.TestCase):
    def run_failure_handler(self, path, error, restoration_failed=False, completed=False):
        tree = ast.parse(path.read_text())
        run = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run")
        outer = next(node for node in run.body if isinstance(node, ast.Try))
        probe = ast.Module(body=[ast.Try(
            body=[ast.Raise(exc=ast.Name(id="injected_error", ctx=ast.Load()), cause=None)],
            handlers=copy.deepcopy(outer.handlers), orelse=[], finalbody=[])], type_ignores=[])
        code = compile(ast.fix_missing_locations(probe), str(path) + ":outer_failure_only", "exec")
        with tempfile.TemporaryDirectory(prefix="pft_ledger_logic_") as temporary:
            record = {"id": "synthetic_candidate", "installed_objective_postcheck_attempts": 1,
                      "remaining_reserved_installed_objective_postchecks": 0,
                      "all_actual_oracle_calls_after_calibration": 36}
            def check_parent():
                if restoration_failed:
                    raise ValueError("synthetic parent restoration failure")
            scope = {"injected_error": error, "PROFILE": common.PROFILE,
                     "time": time, "traceback": traceback, "tick": time.perf_counter(),
                     "out": pathlib.Path(temporary), "json_new": common.json_new,
                     "records": [record] if completed else [],
                     "current_candidate": record,
                     "current_candidate_started": time.perf_counter() - .001,
                     "loader": {"attempted_invocations": 1}, "readout_work": {},
                     "identity": types.SimpleNamespace(check_parent=check_parent)}
            with self.assertRaises(type(error)):
                exec(code, scope)
            result = json.loads((pathlib.Path(temporary) / "NEWTON_CALIBRATION_FAILED.json").read_text())
            return record, result

    def test_previous_exact_source_demonstrates_missing_inflight_work(self):
        path = ROOT / "independent_review" / "before_owned_fix" / "confirm_newton_calibration.py"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "45ae16e6852f3024847d96ce2f9ec742ca882b3006980e478564fa78d172cbe4")
        record, result = self.run_failure_handler(path, OSError("synthetic output failure"))
        self.assertEqual(result["records_completed"], [])
        self.assertNotIn("current_candidate_incomplete", result)
        self.assertNotIn("all_actual_oracle_calls_after_calibration", result)

    def test_unfinished_oracle_work_survives_all_unexpected_failure_classes(self):
        path = ROOT / "confirm_newton_calibration.py"
        for error, restoration_failed in (
                (OSError("synthetic output failure"), False),
                (MemoryError("synthetic allocation failure"), False),
                (KeyboardInterrupt("synthetic interruption"), False),
                (ValueError("synthetic restoration failure"), True)):
            with self.subTest(exception=type(error).__name__, restoration_failed=restoration_failed):
                record, result = self.run_failure_handler(path, error, restoration_failed)
                self.assertFalse(result["complete"])
                self.assertEqual(result["records_completed"], [])
                self.assertEqual(result["current_candidate_incomplete"], record)
                self.assertGreaterEqual(result["current_candidate_seconds_until_failure"], 0.)
                self.assertEqual(result["parent_restoration_verified"], not restoration_failed)

    def test_interrupt_after_append_does_not_double_count_completed_candidate(self):
        record, result = self.run_failure_handler(ROOT / "confirm_newton_calibration.py",
            KeyboardInterrupt("synthetic interruption after append"), completed=True)
        self.assertEqual(result["records_completed"], [record])
        self.assertIsNone(result["current_candidate_incomplete"])
        self.assertIsNone(result["current_candidate_seconds_until_failure"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
