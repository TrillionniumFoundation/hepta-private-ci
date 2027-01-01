import math
import unittest
import numpy as np
from scipy.optimize import brentq
from scipy.special import betaln
from binary_mixture import binary_joint_bounds, mixture_probability_interval


class BinaryMixtureTests(unittest.TestCase):
    def test_interval_endpoints_match_independent_brent_root(self):
        for n, k in [(20, 1), (20, 10), (200, 17), (10000, 2), (1048576, 107)]:
            lower, upper = mixture_probability_interval((k, n-k), row_count=4, alpha=.05)
            constant = betaln(k+.5, n-k+.5)-betaln(.5, .5)-math.log(4/.05)
            def objective(p):
                return constant-k*math.log(p)-(n-k)*math.log1p(-p)
            reference_l = brentq(objective, 1e-300, k/n, xtol=5e-15)
            reference_u = brentq(objective, k/n, 1-1e-15, xtol=5e-15)
            self.assertAlmostEqual(lower, reference_l, places=9)
            self.assertAlmostEqual(upper, reference_u, places=9)

    def test_zero_counts_symmetry_and_unseen_atom(self):
        lower, upper = mixture_probability_interval((0, 65536), row_count=1, alpha=.05)
        opposite = mixture_probability_interval((65536, 0), row_count=1, alpha=.05)
        self.assertEqual(lower, 0)
        self.assertAlmostEqual(opposite[0], 1-upper)
        self.assertEqual(opposite[1], 1)
        self.assertGreater(upper, 0)
        bounds = binary_joint_bounds((0, 65536), [-8, 1.5], eta=1,row_count=1,alpha=.05)
        self.assertGreater(bounds.lower, .4)
        self.assertLess(bounds.lower, bounds.nominal)

    def test_encloses_all_payoffs_when_true_law_is_in_interval(self):
        lower, upper = mixture_probability_interval((7, 193), row_count=1, alpha=.05)
        rng = np.random.default_rng(9005)
        from robust_joint import entropic_value
        for _ in range(30):
            payoffs = rng.normal(size=2)*3
            bounds = binary_joint_bounds((7,193),payoffs,eta=.8,row_count=1,alpha=.05)
            p = rng.uniform(lower,upper)
            true_value = entropic_value([p,1-p],payoffs,.8)
            self.assertLessEqual(bounds.lower,true_value+1e-10)
            self.assertGreaterEqual(bounds.upper,true_value-1e-10)

    def test_invalid_domain_rejected(self):
        for counts,rows,alpha,beta in [((0,0),1,.05,.5),((1,),1,.05,.5),
                                      ((-1,2),1,.05,.5),((1,1),0,.05,.5),
                                      ((1,1),1,1,.5),((1,1),1,.05,0)]:
            with self.assertRaises(ValueError):
                mixture_probability_interval(counts,row_count=rows,alpha=alpha,beta=beta)


if __name__ == "__main__":
    unittest.main()
