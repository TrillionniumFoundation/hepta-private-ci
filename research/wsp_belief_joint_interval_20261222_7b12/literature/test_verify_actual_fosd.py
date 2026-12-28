"""Mathematical functional tests, not model-quality evidence."""
import unittest
from fractions import Fraction as F

from verify_actual_fosd import compare_cdf, exact_metrics, pmf


class ExactDistributionTests(unittest.TestCase):
    def test_identity_and_strict_dominance(self):
        base = {F(-1): F(1, 2), F(1): F(1, 2)}
        self.assertTrue(compare_cdf(base, base)["fosd"])
        self.assertFalse(compare_cdf(base, base)["strict_somewhere"])
        better = {F(-1): F(1, 4), F(1): F(3, 4)}
        self.assertTrue(compare_cdf(better, base)["strict_somewhere"])
        self.assertFalse(compare_cdf(base, better)["fosd"])

    def test_mean_gain_can_hide_tail_regression(self):
        base = {F(-1): F(1, 2), F(1): F(1, 2)}
        candidate = {F(-10): F(1, 10), F(2): F(9, 10)}
        bm, br = exact_metrics(base)
        cm, cr = exact_metrics(candidate)
        self.assertGreater(cm, bm)
        self.assertGreater(cr, br)
        r = compare_cdf(candidate, base)
        self.assertFalse(r["fosd"])
        self.assertEqual(r["maximum_cdf_violation"], "1/10")
        self.assertEqual(r["violation_payoff"], "-10")

    def test_cvar_partial_atom_is_exact(self):
        mean, cvar = exact_metrics({F(-10): F(1, 50), F(1): F(49, 50)})
        self.assertEqual(mean, F(39, 50))
        self.assertEqual(cvar, F(17, 5))

    def test_invalid_mass_and_duplicate_atoms_rejected(self):
        with self.assertRaises(ValueError):
            pmf([{"payoff": "0", "mass": "1/2"}])
        with self.assertRaises(ValueError):
            pmf([{"payoff": "0", "mass": "1/2"}, {"payoff": "0", "mass": "1/2"}])


if __name__ == "__main__":
    unittest.main()
