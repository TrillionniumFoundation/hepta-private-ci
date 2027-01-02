"""Six predeclared synthetic groups. Supplied but NOT EXECUTED in this task."""
from copy import deepcopy
from fractions import Fraction as Q
import json
import unittest

import waterfill_exact as wf
import verify_waterfill_exact as independent


def qrecord(n, d=1):
    value = Q(n, d)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


class ExactWaterfillCases(unittest.TestCase):
    def checked_row(self, a, ell, expected, multiplier):
        result = wf.solve_row(a, ell)
        self.assertEqual(result["probabilities"], expected)
        self.assertEqual(result["lagrange_multiplier"], multiplier)
        self.assertEqual(result["residuals"]["simplex"], Q(0))
        record = json.loads(json.dumps(wf.to_record(result)))
        self.assertTrue(independent.verify_row(a, ell, record)["verified"])
        return result, record

    def test_01_unconstrained_zero_floor_and_tie(self):
        first, _ = self.checked_row((1, 3), (0, 0), (Q(1, 4), Q(3, 4)), Q(4))
        self.assertEqual(first["floor_indices"], ())
        tied, _ = self.checked_row((1, 1), (Q(1, 2), 0), (Q(1, 2), Q(1, 2)), Q(2))
        self.assertEqual(tied["floor_indices"], (0,))
        self.assertEqual(tied["dual_multipliers"][0], Q(0))

    def test_02_active_floors(self):
        two, _ = self.checked_row((1, 9), (Q(1, 5),)*2,
                                  (Q(1, 5), Q(4, 5)), Q(45, 4))
        self.assertEqual(two["dual_multipliers"], (Q(25, 4), Q(0)))
        three, _ = self.checked_row((1, 2, 7), (Q(1, 5),)*3,
                                    (Q(1, 5), Q(1, 5), Q(3, 5)), Q(35, 3))
        self.assertEqual(three["floor_indices"], (0, 1))
        self.assertEqual(three["dual_multipliers"], (Q(20, 3), Q(5, 3), Q(0)))

    def test_03_probability_scaled_counts_and_zero_row(self):
        B = [[Q(1, 2), Q(1, 2)], [Q(1, 4), Q(3, 4)]]
        C = [[1, 3], [0, 0]]
        original = deepcopy((B, C))
        c, delta = Q(1, 2), Q(1, 10)
        result = wf.probability_step(B, C, c, delta)
        expected = ((Q(3, 8), Q(5, 8)), (Q(1, 4), Q(3, 4)))
        self.assertEqual(result["probabilities"], expected)
        self.assertEqual((B, C), original)
        self.assertEqual(result["rows"][1]["status"], "zero-count-preserved")
        self.assertIsNone(result["rows"][1]["certificate"])
        self.assertTrue(independent.verify_step(B, C, c, delta, wf.to_record(result))["verified"])
        normalized = [[Q(1, 4), Q(3, 4)], [0, 0]]
        scaled = wf.probability_step(B, normalized, {"numerator": "2", "denominator": "4"}, delta)
        self.assertEqual(scaled["probabilities"], expected)
        self.assertTrue(independent.verify_step(B, normalized, c, delta, wf.to_record(scaled))["verified"])
        boundary_B, boundary_C = [[1] for _ in range(256)], [[1] for _ in range(256)]
        boundary = wf.probability_step(boundary_B, boundary_C, Q(1, 2), Q(1, 2))
        self.assertEqual(boundary["probabilities"], ((Q(1),),)*256)
        self.assertTrue(independent.verify_step(boundary_B, boundary_C, Q(1, 2), Q(1, 2),
                                               wf.to_record(boundary))["verified"])

    def test_04_retention_after_floor_redistribution(self):
        B, C = [[Q(4, 5), Q(1, 10), Q(1, 10)]], [[0, 0, 1]]
        c, delta = Q(9, 10), Q(1, 10)
        result = wf.probability_step(B, C, c, delta)
        self.assertEqual(result["probabilities"], ((Q(18, 25), Q(1, 10), Q(9, 50)),))
        cert = result["rows"][0]["certificate"]
        self.assertEqual(cert["floor_indices"], (0, 1))
        self.assertEqual(cert["lagrange_multiplier"], Q(95, 9))
        self.assertEqual(cert["dual_multipliers"], (Q(5, 9), Q(14, 9), Q(0)))
        self.assertTrue(all(x >= c*old for x, old in zip(result["probabilities"][0], B[0])))
        self.assertTrue(independent.verify_step(B, C, c, delta, wf.to_record(result))["verified"])

    def test_05_invalid_domains_and_budget_refusals(self):
        bad_rows = [
            ([], []), ([0, 1], [0, 0]), ([-1, 1], [0, 0]),
            ([1, 1], [-Q(1, 10), 0]), ([1, 1], [Q(1, 2), Q(1, 2)]),
            ([1, 1], [0]), ([True, 1], [0, 0]), ([0.5, 1], [0, 0]),
            ([{"numerator": "01", "denominator": "2"}], [0]),
            ([{"numerator": "1", "denominator": "0"}], [0]),
        ]
        for a, ell in bad_rows:
            with self.subTest(a=a, ell=ell), self.assertRaises(wf.WaterfillError):
                wf.solve_row(a, ell)
        B, C = [[Q(1, 2), Q(1, 2)]], [[1, 3]]
        bad_steps = [
            (B, C, 0, Q(1, 10)), (B, C, 1, Q(1, 10)),
            (B, C, Q(1, 2), 0), (B, C, Q(1, 2), Q(1, 2)),
            ([[Q(1, 2), Q(3, 5)]], C, Q(1, 2), Q(1, 10)),
            ([[Q(1, 20), Q(19, 20)]], C, Q(1, 2), Q(1, 10)),
            (B, [[-1, 3]], Q(1, 2), Q(1, 10)),
            (B, [[1]], Q(1, 2), Q(1, 10)),
            ([[1], [Q(1, 2), Q(1, 2)]], [[1], [1]], Q(1, 2), Q(1, 10)),
        ]
        for args in bad_steps:
            with self.subTest(args=args), self.assertRaises(wf.WaterfillError):
                wf.probability_step(*args)
        budget_calls = [
            ("WF_BUDGET_ELEMENTS", lambda: wf.solve_row([1]*257, [0]*257)),
            ("WF_BUDGET_ELEMENTS", lambda: wf.probability_step([[Q(1, 16)]*16]*17,
                                                               [[1]*16]*17, Q(1, 2), Q(1, 32))),
            ("WF_BUDGET_INPUT_BITS", lambda: wf.solve_row([1 << 256], [0])),
            ("WF_BUDGET_INPUT_BITS", lambda: wf.solve_row(
                [{"numerator": "9"*10000, "denominator": "1"}], [0])),
        ]
        for code, invoke in budget_calls:
            with self.subTest(code=code), self.assertRaises(wf.BudgetError) as raised:
                invoke()
            self.assertEqual(raised.exception.code, code)
            refusal = raised.exception.to_record()
            self.assertEqual(refusal["category"], "budget")
            self.assertFalse(refusal["approximate_fallback"])
            self.assertEqual(json.loads(json.dumps(refusal)), refusal)
        # Distinct prime exponents give pairwise coprime 2**p-1 denominators.
        # Input limbs are <=251 bits, while their sum eventually exceeds the 4096-bit budget.
        exponents = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
                     53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103, 107, 109,
                     113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179,
                     181, 191, 193, 197, 199, 211, 223, 227, 229, 233, 239, 241, 251)
        weights = [Q(1, (1 << exponent)-1) for exponent in exponents]
        with self.assertRaises(wf.BudgetError) as grown:
            wf.solve_row(weights, [0]*len(weights))
        self.assertEqual(grown.exception.code, "WF_BUDGET_VALUE_BITS")
        circular = wf.solve_row((1, 3), (0, 0))
        circular["extra"] = circular
        with self.assertRaises(wf.BudgetError) as loop:
            wf.to_record(circular)
        self.assertEqual(loop.exception.code, "WF_BUDGET_RECORD_DEPTH")

    def test_06_independent_certificate_controls(self):
        a, ell = (1, 9), (Q(1, 5), Q(1, 5))
        _, good = self.checked_row(a, ell, (Q(1, 5), Q(4, 5)), Q(45, 4))
        altered = []
        for key, value in (
            ("probabilities", [qrecord(1, 4), qrecord(4, 5)]),
            ("lagrange_multiplier", qrecord(12)),
            ("dual_multipliers", [qrecord(-1), qrecord(0)]),
            ("floor_indices", []),
            ("profile", "unregistered"),
        ):
            bad = deepcopy(good)
            bad[key] = value
            altered.append(bad)
        bad = deepcopy(good)
        bad["residuals"]["stationarity"][0] = qrecord(1)
        altered.append(bad)
        bad = deepcopy(good)
        bad["probabilities"][0] = {"numerator": "2", "denominator": "10"}
        altered.append(bad)
        bad = deepcopy(good)
        bad["budget"]["limits"]["max_input_bits"] = 512
        altered.append(bad)
        for index, bad in enumerate(altered):
            with self.subTest(index=index), self.assertRaises(independent.VerificationError):
                independent.verify_row(a, ell, bad)
        B, C, c, delta = [[Q(1, 2), Q(1, 2)]], [[0, 0]], Q(1, 2), Q(1, 10)
        record = wf.to_record(wf.probability_step(B, C, c, delta))
        self.assertTrue(independent.verify_step(B, C, c, delta, record)["verified"])
        for key, value in (("c", qrecord(3, 4)), ("delta", qrecord(1, 20)),
                           ("probabilities", [[qrecord(1, 4), qrecord(3, 4)]])):
            bad = deepcopy(record)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(independent.VerificationError):
                independent.verify_step(B, C, c, delta, bad)


if __name__ == "__main__":
    unittest.main()

