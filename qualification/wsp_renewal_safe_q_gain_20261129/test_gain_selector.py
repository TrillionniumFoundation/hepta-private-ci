"""Independent edge cases for the new sufficient eligibility condition."""
from fractions import Fraction
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "wsp_renewal_safe_q_20261129"))
import safe_q
from gain_selector import GainCore


def worlds(advantages, weights=None):
    n = len(advantages)
    scores = np.tile([0.0, 0.49, -0.4, -0.8, -0.5, 0.5], (n, 1))
    if n > 1:
        scores[1, 1] = -0.1
    h = np.zeros((n, 49))
    h[:, -1] = 1
    advantage = [[Fraction(0) for _ in range(6)] for _ in range(n)]
    for i, value in enumerate(advantages):
        advantage[i][1] = value
    first = dict(H=h, scores=scores, masks=np.ones((n, 6), dtype=bool),
        world_index=0, context=dict(path_weights=weights or [Fraction(1)] * n,
                                   advantage=advantage))
    empty = dict(H=np.empty((0, 49)), scores=np.empty((0, 6)),
        masks=np.empty((0, 6), dtype=bool),
        context=dict(path_weights=[], advantage=[]))
    return [first] + [dict(empty, world_index=i) for i in range(1, 32)]


class GainEligibilityTests(unittest.TestCase):
    def test_exact_strict_cutoff_and_no_fallback(self):
        cutoff = 32 * Fraction.from_float(1e-8)
        core, work = GainCore(safe_q, 1e-8, 32), {}
        self.assertIsNone(core.select_target(worlds([cutoff]), work, lambda: None))
        self.assertEqual(work["positive_targets_below_fixed_gain_bound"], 1)
        point = core.select_target(worlds([cutoff + Fraction(1, 2**100)]), {}, lambda: None)
        self.assertEqual(point["path_gain_bound"], cutoff + Fraction(1, 2**100))

    def test_remove_useless_low_norm_target_before_ranking(self):
        data = worlds([Fraction(1, 10**15), Fraction(1, 1000)])
        old = safe_q.select_target(data, {}, lambda: None)
        new = GainCore(safe_q, 1e-8, 32).select_target(data, {}, lambda: None)
        self.assertEqual((old["node"], new["node"]), (0, 1))

    def test_path_weight_is_part_of_bound(self):
        data = worlds([Fraction(1, 1000), Fraction(1, 1000)],
                      [Fraction(1, 10**9), Fraction(1)])
        result = GainCore(safe_q, 1e-8, 32).select_target(data, {}, lambda: None)
        self.assertEqual((result["node"], result["path_gain_bound"]), (1, Fraction(1, 1000)))

    def test_all_eligible_preserves_original_projection_and_order(self):
        data = worlds([Fraction(1, 100), Fraction(1, 10)])
        old = safe_q.select_target(data, {}, lambda: None)
        core = GainCore(safe_q, 1e-8, 32)
        new = core.select_target(data, {}, lambda: None)
        self.assertEqual(old["key"], new["key"])
        np.testing.assert_array_equal(old["local_delta"], new["local_delta"])
        self.assertIs(core.solve_dual, safe_q.solve_dual)
        self.assertIs(core.constraints, safe_q.constraints)

    def test_nonpositive_or_wrong_profile_refused(self):
        core = GainCore(safe_q, 1e-8, 32)
        self.assertIsNone(core.select_target(worlds([Fraction(0), Fraction(-1)]), {}, lambda: None))
        with self.assertRaises(ValueError):
            core.select_target(worlds([Fraction(1)])[:31], {}, lambda: None)


if __name__ == "__main__":
    unittest.main()
