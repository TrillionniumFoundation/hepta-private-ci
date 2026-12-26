from fractions import Fraction as F
import unittest

from main14 import Q, arithmetic, hinge, policies


class NewTheory(unittest.TestCase):
    def test_radius(self):
        x = [F(1,8)]
        p,q = hinge([[1],[-1]],[1,F(1,4)],F(1,8),x,F(3))
        self.assertEqual(p,q)
        self.assertGreater(p,hinge([[1],[-1]],[1,F(1,4)],F(1,8),x,F(0))[1])
        with self.assertRaises(ValueError):
            hinge([[1]],[1],F(1,8),[F(1,7)],F(0))

    def test_order(self):
        profiles = ["linear_discounted","worst_of_two_positive_kernels","clipped_positive_kernel"]
        table = [dict(profile=n,all_policy_pairs=64,safe_pairs=27,strict_root_improvements=14)
                 for n in profiles]
        results = policies(table)
        self.assertEqual(sum(r["root_regressions_among_these"] for r in results),10)

    def test_rounded(self):
        data = dict(monotone_multiplier_pairs=2268,projected_monotone_pairs=6804,
                    golden_values_raw=[5755256177,4509715661,Q])
        self.assertEqual(arithmetic(data)["half_rate_output_gap"],2)
