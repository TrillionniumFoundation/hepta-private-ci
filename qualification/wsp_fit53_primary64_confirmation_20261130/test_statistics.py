import unittest
from collections import Counter
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import struct
import fixed_statistics as S


class StatisticsControls(unittest.TestCase):
    def test_shared_original_and_exact_mixture(self):
        original = Path(S.E.__file__).read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "f7aa11607aed2eff12996c0a6356279d177b610b36ab8523c5c5c9f97529c695")
        counts = Counter(map(Fraction, [0.5, -0.125, 0.0, 0.5]))
        b, mu = S.BOUNDS["IID"], S.E.DELTA
        expected = sum(w * math.prod((1 + rho * (d - mu) / (b + mu)) ** n for d, n in counts.items())
                       for rho, w in zip(map(Fraction, [1, .5, .25, .125]), map(Fraction, [.5, .25, .125, .125])))
        passed, _ = S.mixture(counts, b, mu, {}, lambda: None)
        self.assertEqual(passed, expected > 160)
        # The n=1 mixture equals1+(43/64)*(d-mu)/(B+mu).
        boundary = Fraction(-10133, 10219)
        self.assertFalse(S.mixture(Counter({Fraction(1): 1}), Fraction(1), boundary, {}, lambda: None)[0])
        self.assertTrue(S.mixture(Counter({Fraction(1): 1}), Fraction(1), boundary - Fraction(1, 10**8), {}, lambda: None)[0])

    def test_tail_boundary_and_small_binomial(self):
        self.assertTrue(S.binomial_reject(4096, 25, Fraction(1, 100), {}, lambda: None))
        self.assertFalse(S.binomial_reject(4096, 26, Fraction(1, 100), {}, lambda: None))
        for k in range(7):
            expected = sum(Fraction(math.comb(6, j) * 2 ** j, 3 ** 6) for j in range(k + 1))
            self.assertEqual(S.binomial_reject(6, k, Fraction(2, 3), {}, lambda: None), expected < Fraction(1, 160))

    def test_complete_family_and_regression_gate(self):
        family = {key: [0.02] * 4096 for key in S.FAMILY}
        work = {}
        result = S.evaluate_family(family, work)
        self.assertTrue(result["all_primary_arithmetic_gates_pass"])
        self.assertFalse(result["source_and_freshness_authenticated"])
        for row in result["results"].values():
            lower = Fraction(**{k: int(v) for k, v in row["mean_lower_bound_bracket"]["lower"].items()})
            self.assertGreater(lower, 0)
            self.assertEqual(row["bad_tail_count"], 0)
        family[S.FAMILY[0]][0] = -0.1
        second = S.evaluate_family(family, {})
        self.assertTrue(second["all_eight_statistical_gates_pass"])
        self.assertTrue(second["statistical_evidence_but_regression_gate_failed"])
        self.assertFalse(second["all_primary_arithmetic_gates_pass"])

    def test_original_words_missing_range_and_budget(self):
        family = {key: [0.0] * 4096 for key in S.FAMILY}
        family[S.FAMILY[0]][0] = -0.0
        result = S.summarize(family[S.FAMILY[0]], "IID", {}, lambda: None)
        self.assertEqual(result["paired_difference_f64_le_sha256"],
                         hashlib.sha256(b"".join(struct.pack("<d", x) for x in family[S.FAMILY[0]])).hexdigest())
        self.assertFalse(result["exact_mixture_mean_test_pass"])
        for invalid in ({}, {**family, S.FAMILY[0]: [0.0] * 4095},
                        {**family, S.FAMILY[0]: [float("nan")] * 4096},
                        {**family, S.FAMILY[0]: [3.0] * 4096}):
            with self.assertRaises(ValueError):
                S.evaluate_family(invalid, {})
        work = {}
        def budget():
            if work.get("paired_words_checked", 0) == 3:
                raise TimeoutError("manufactured fixed budget")
        with self.assertRaises(TimeoutError):
            S.evaluate_family(family, work, budget)
        self.assertEqual(work["paired_words_checked"], 3)
        self.assertNotIn("families_completed", work)


if __name__ == "__main__":
    unittest.main(verbosity=2)
