"""Exact structured oracles; no model or NumPy import."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import unittest
from verify_witness import dyadic32, binary64_fraction, nearest_binary64, matrix_proof, lower_bound, fraction_record


def identity_data():
    matrix = [[(int(i == j), 0) for j in range(128)] for i in range(176)]
    inverse = [[int(i == j) for j in range(128)] for i in range(128)]
    return matrix, inverse


class ExactWitnessTests(unittest.TestCase):
    def test_binary32_exact_values(self):
        cases = {0: (0, 0), 0x80000000: (0, 0), 0x3f800000: (1, 0),
                 0xc0200000: (-5, 1), 1: (1, 149),
                 0x7f7fffff: (((1 << 24)-1) << 104, 0)}
        for word, expected in cases.items():
            self.assertEqual(dyadic32(word), expected)
        for word in (0x7f800000, 0xff800000, 0x7fc00001):
            with self.assertRaises(ValueError):
                dyadic32(word)

    def test_binary64_protocol_and_ties(self):
        rho = nearest_binary64(Fraction(19, 20), "3fee666666666666")
        self.assertEqual(rho, Fraction(4278419646001971, 4503599627370496))
        self.assertGreater(rho, Fraction(9, 10))
        one = 0x3ff0000000000000
        halfway = (binary64_fraction(one)+binary64_fraction(one+1))/2
        self.assertEqual(nearest_binary64(halfway, format(one, "016x")), 1)
        with self.assertRaises(ValueError):
            nearest_binary64(halfway, format(one+1, "016x"))

    def test_signed_decimal_is_a_downward_bound(self):
        for value in (Fraction(-5, 4), Fraction(-12345, 10000), Fraction(-1, 1000),
                      Fraction(1, 1000), Fraction(12345, 10000)):
            record = fraction_record(value, 2)
            shown = Fraction(record["decimal_floor"])
            self.assertLessEqual(shown, value)
            self.assertLess(value-shown, Fraction(1, 100))
        self.assertEqual(fraction_record(Fraction(-5, 4), 2)["decimal_floor"], "-1.25")

    def test_two_column_factor_four_and_protection_factor_two(self):
        matrix, inverse = identity_data()
        h = [(3 if j == 0 else 1 if j == 127 else 0, 0) for j in range(128)]
        coefficients = [3 if i == 0 else 1 if i == 127 else 0 for i in range(176)]
        proof = matrix_proof(matrix, h, list(range(128)), coefficients, 0, inverse, 0)
        self.assertEqual(proof["rho"], 0)
        self.assertEqual(proof["coefficient_error"], 0)
        self.assertEqual(proof["protection_support"], 3)
        self.assertEqual(proof["risk_weighted_square"], 64)
        tolerance = Fraction(1, 100000)
        result = lower_bound(proof, Fraction(2), tolerance, Fraction(1, 20000))
        bound = Fraction(int(result["joint_risk_lower"]["numerator"]),
                         int(result["joint_risk_lower"]["denominator"]))
        remaining = 2-6*tolerance
        self.assertEqual(bound, 2*(remaining/2)**2/(2*64))

    def test_neumann_correction_with_nonzero_residual(self):
        matrix, inverse = identity_data()
        h = [(int(j == 127), 0) for j in range(128)]
        inverse = [[15*x for x in row] for row in inverse]
        proof = matrix_proof(matrix, h, list(range(128)), [0]*176, 0, inverse, 4)
        self.assertEqual(proof["rho"], Fraction(1, 16))
        self.assertEqual(proof["residual_infinity"], 1)
        self.assertEqual(proof["coefficient_error"], 1)
        self.assertEqual(proof["protection_support"], 16)
        self.assertEqual(proof["risk_weighted_square"], 96*96+64*16)

    def test_rejects_noninvertible_inverse_witness(self):
        matrix, _ = identity_data()
        h = [(int(j == 127), 0) for j in range(128)]
        with self.assertRaises(ValueError):
            matrix_proof(matrix, h, list(range(128)), [0]*176, 0, [[0]*128 for _ in range(128)], 0)


if __name__ == "__main__":
    run = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ExactWitnessTests))
    root = Path(__file__).resolve().parent
    receipt = {"tests_run": run.testsRun, "failures": len(run.failures), "errors": len(run.errors),
        "successful": run.wasSuccessful(), "arithmetic": "integers/Fraction only",
        "verifier_sha256": hashlib.sha256((root/"verify_witness.py").read_bytes()).hexdigest(),
        "test_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_calls": 0, "candidate_fits": 0, "actual_arrays_read_by_tests": False}
    (root/"TEST_RECEIPT.json").write_text(json.dumps(receipt, indent=2)+"\n")
    raise SystemExit(0 if run.wasSuccessful() else 1)
