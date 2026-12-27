"""Independent replay of the two observed v1 failure paths against v2."""
from pathlib import Path
import hashlib
import importlib.util
import io
import json
import sys
import time
import unittest
from unittest import mock
import numpy as np

CORE = Path("/tmp/pft_newton_reference_66c09050769a/ce_newton_reference.py")
PIN = "efd476b6682661d3b544e2cb2b1d92c4a3fb9934"
before = CORE.read_bytes()
actual = hashlib.sha1(b"blob "+str(len(before)).encode()+b"\0"+before).hexdigest()
if actual != PIN:
    raise RuntimeError("reviewed v2 core bytes differ")
spec = importlib.util.spec_from_file_location("independently_reviewed_newton_v2", CORE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
records = []


def make():
    return module.FullVocabularyNewton(
        np.ones((2, 1)), np.zeros((2, 1)), np.zeros(2),
        np.zeros(2, dtype=int), np.ones((1, 1)), 0.1, 1.0)


class InitialAccountingReplay(unittest.TestCase):
    def check_report(self, delta, report, phase, initial_evaluated):
        self.assertFalse(report["converged"])
        self.assertEqual(report["failure_stage"], phase)
        self.assertEqual(report["core_oracle_calls"], 1)
        self.assertEqual(report["oracle_counts"],
                         {"objective_gradient": 1, "hessian_vector": 0,
                          "directional_projection": 0, "line_difference": 0})
        self.assertEqual(report["accepted_steps"], 0)
        self.assertEqual(report["trace"], [])
        self.assertEqual(report["initial_state_evaluated"], initial_evaluated)
        self.assertFalse(report["terminal_evaluation_attempted"])
        self.assertFalse(report["terminal_point_recomputed"])
        np.testing.assert_array_equal(delta, np.zeros((1, 1)))
        json.dumps(report, allow_nan=False)
        records.append({"case": phase, "structured_report": report,
                        "zero_parameters_preserved": True})

    def test_charged_initial_state_failure(self):
        solver = make()
        def fail(delta, ledger=None, final=False):
            ledger.take("objective_gradient", final=final)
            raise ValueError("independent initial state failure after charged oracle")
        with mock.patch.object(solver, "state", side_effect=fail) as called:
            delta, report = solver.fit()
        self.assertEqual(called.call_count, 1)
        self.assertIsNone(report["initial_objective"])
        self.check_report(delta, report, "initial_objective_gradient", False)

    def test_first_preconditioner_solve_failure(self):
        solver = make()
        with mock.patch.object(solver, "precondition", side_effect=np.linalg.LinAlgError(
                "independent initial preconditioner solve failure")):
            delta, report = solver.fit()
        self.assertIsNotNone(report["initial_objective"])
        self.assertFalse(report["initial_preconditioner_succeeded"])
        self.check_report(delta, report, "initial_preconditioned_gradient", True)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent/"INITIAL_ACCOUNTING_V2_INDEPENDENT_RECEIPT.json"
    if out.exists():
        raise RuntimeError("refusing to replace independent v2 receipt")
    output = io.StringIO()
    started = time.perf_counter()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(InitialAccountingReplay))
    elapsed = time.perf_counter()-started
    receipt = {
        "scope": "only two concrete failure-path replays; no natural fitting",
        "source_git_object": PIN,
        "source_sha256": hashlib.sha256(before).hexdigest(),
        "sources_unchanged": before == CORE.read_bytes(),
        "python": sys.version, "numpy": np.__version__,
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "successful": result.wasSuccessful(),
        "elapsed_seconds": elapsed, "test_log": output.getvalue(),
        "observations": records,
    }
    with out.open("x") as f:
        json.dump(receipt, f, indent=2, allow_nan=False)
        f.write("\n")
    print(output.getvalue(), end="")
    print(json.dumps({"successful": result.wasSuccessful(),
                      "tests_run": result.testsRun,
                      "elapsed_seconds": elapsed,
                      "source_unchanged": receipt["sources_unchanged"]}))
    raise SystemExit(0 if result.wasSuccessful() and receipt["sources_unchanged"] else 1)
