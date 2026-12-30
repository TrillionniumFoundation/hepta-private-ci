"""API and stored-weight regression checks, separate from the dual oracle."""
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from exact_edit import solve_edit, verify_stored_edit


class ExactEditTests(unittest.TestCase):
    def test_rejects_implicit_approximation_and_malformed_shapes(self):
        invalid = [True, 0.5, float("nan"), float("inf"), None, "nan", "1/0"]
        for value in invalid:
            with self.subTest(value=str(value)):
                with self.assertRaises((ValueError, TypeError, ZeroDivisionError)):
                    solve_edit([[value]], [[1]], [[1]])
        for f, x, y in [([], [[1]], [[1]]), ([[1], [0, 1]], [[1], [1]], [[1]]),
                        ([[1]], [[1], [2]], [[1]]), ([[1]], [[1, 2]], [[1]]),
                        ([[1]], [[1]], [])]:
            with self.subTest(shape=(f, x, y)):
                with self.assertRaises(ValueError):
                    solve_edit(f, x, y)
        for budget in [-1, "-1/100", True, 0.25]:
            with self.subTest(budget=budget):
                with self.assertRaises((ValueError, TypeError)):
                    solve_edit([[]], [[1]], [[1]], budget_squared=budget)

    def test_budget_is_whole_update_squared_norm(self):
        answer = solve_edit([[1], [0]], [[0], [1]], [[1], [2]], budget_squared=4)
        self.assertEqual(answer["status"], "budget_exceeded")
        self.assertEqual(answer["minimum_norm_squared"], "5")
        self.assertTrue(answer["constraints_feasible"])
        self.assertFalse(answer["adoption_performed"])
        equal = solve_edit([[1], [0]], [[0], [1]], [[1], [2]], budget_squared=5)
        self.assertEqual(equal["status"], "feasible")

    def test_protection_redundancy_and_target_reordering(self):
        f = [[1, 0], [1, 0], [0, 0]]
        x = [[1, 0], [-1, 0], [0, 2]]
        y = [[2, 6], [-4, 2]]
        original = solve_edit(f, x, y)
        redundant_f = [[3, -2, 0], [3, -2, 0], [0, 0, 0]]
        reordered = solve_edit(redundant_f, [row[::-1] for row in x],
                               [row[::-1] for row in y])
        self.assertEqual(original["delta"], [["1", "-1", "3"], ["-2", "2", "1"]])
        self.assertEqual(original["delta"], reordered["delta"])
        self.assertEqual(original["minimum_norm_squared"], "20")
        self.assertEqual(original["minimum_norm_squared"], reordered["minimum_norm_squared"])

    def test_infeasibility_witness_uses_original_constraints(self):
        f = [[2, 4], [2, 4], [0, 0]]
        x = [[1, 3], [0, 2], [1, 1]]
        y = [[1, 2], [0, 0]]
        answer = solve_edit(f, x, y, budget_squared=100)
        self.assertEqual(answer["status"], "constraints_infeasible")
        v = list(map(Q, answer["witness"]["target_relation"]))
        c = list(map(Q, answer["witness"]["protected_relation"]))
        xv = [sum(a * b for a, b in zip(row, v)) for row in x]
        fc = [sum(a * b for a, b in zip(row, c)) for row in f]
        yv = [sum(a * b for a, b in zip(row, v)) for row in y]
        self.assertEqual(xv, fc)
        self.assertTrue(any(yv))
        self.assertIsNone(answer["within_budget"])

    def test_stored_addition_can_lose_representable_delta(self):
        old = 2**24
        new = struct.unpack("f", struct.pack("f", old + 1))[0]
        result = verify_stored_edit([[]], [[1]], [[1]], [[old]], [[Q.from_float(new)]],
                                    budget_squared=1)
        self.assertFalse(result["candidate_passed"])
        self.assertEqual(result["effective_delta"], [["0"]])
        self.assertEqual(result["target_residual"], [["-1"]])

    def test_rounded_candidate_failure_is_not_global_infeasibility(self):
        f, x, y = [[1], [0], [0]], [[0], [1], [2]], [[1]]
        bad = verify_stored_edit(f, x, y, [[0, 0, 0]], [[0, "1/4", "1/2"]],
                                budget_squared=1)
        good = verify_stored_edit(f, x, y, [[0, 0, 0]], [[0, "1/2", "1/4"]],
                                 budget_squared=1)
        self.assertFalse(bad["candidate_passed"])
        self.assertTrue(good["candidate_passed"])
        self.assertEqual(bad["quantized_domain_global_feasibility"], "not_assessed")
        over = verify_stored_edit(f, x, y, [[0, 0, 0]], [[0, 0, "1/2"]],
                                 budget_squared="11/50")
        self.assertEqual(over["target_residual"], [["0"]])
        self.assertFalse(over["candidate_passed"])
        self.assertFalse(over["within_budget"])

    def test_stored_shape_mismatch_is_rejected(self):
        for old, new in [([[0]], [[0]]), ([[0, 0]], [[0]]), ([[0, 0]], [[0, 0], [0, 0]])]:
            with self.subTest(old=old, new=new):
                with self.assertRaises(ValueError):
                    verify_stored_edit([[1], [0]], [[0], [1]], [[1]], old, new)

    def test_cli_preserves_exact_numbers(self):
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "input.json", Path(temp) / "result.json"
            source.write_text(json.dumps({"F": [[1], [0]], "X": [[1], ["1/1000000000000"]],
                                          "Y": [[1]], "budget_squared": "999999999999999999999999"}))
            run = subprocess.run([sys.executable, str(Path(__file__).with_name("exact_edit.py")),
                                  str(source), "--output", str(output)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            answer = json.loads(output.read_text())
            self.assertEqual(answer["status"], "budget_exceeded")
            self.assertEqual(answer["minimum_norm_squared"], "1000000000000000000000000")


if __name__ == "__main__":
    unittest.main(verbosity=2)
