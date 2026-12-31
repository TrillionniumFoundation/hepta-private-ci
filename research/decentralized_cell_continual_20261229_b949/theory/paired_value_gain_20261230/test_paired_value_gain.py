"""Independent exact controls; no original finite-belief qualification is run."""
from fractions import Fraction as F
from itertools import product
import json
import time
import unittest

from paired_value_gain import ClipProfile, Interval, ndu_input_difference
from paired_value_gain import net_gain, paired_backup_gain

COUNTS = {"interval_enclosures": 0, "exact_point_comparisons": 0,
          "complete_two_level_policy_pairs": 0,
          "tree_backup_bound_calls": 0, "independent_scalar_backups": 0}


def point(x):
    return Interval(F(x), F(x))


def linear_profile():
    return ClipProfile.ndu(magnitude=F(1), rho=F(1), lam=F(0),
                           threshold=point(-2))


def exact_backup(children, fee):
    # Direct definition for lambda=beta=0, rho=1, uniform two-way joint law.
    COUNTS["independent_scalar_backups"] += 1
    return max(F(-1), min(F(0), (sum(children) / len(children) - fee) / 2))


def paired_node(before, child_bounds, old_fee, new_fee):
    delta = ndu_input_difference(tuple(child_bounds), point(new_fee - old_fee),
                                magnitude=F(1), beta=F(0), kernel_tv=F(0))
    old_argument = point(sum(before) / len(before) - old_fee)
    COUNTS["tree_backup_bound_calls"] += 1
    return paired_backup_gain(old_argument, delta, linear_profile())


class PairedGainTests(unittest.TestCase):
    def test_shared_uncertainty_preserves_positive_shift(self):
        old_argument = Interval(F(-3, 2), F(-1, 2))
        bound = paired_backup_gain(old_argument, point(F(1, 4)), linear_profile())
        self.assertEqual(bound, point(F(1, 8)))
        old_value = Interval(F(-3, 4), F(-1, 4))
        new_value = Interval(F(-5, 8), F(-1, 8))
        independent = new_value.subtract(old_value)
        self.assertLess(independent.lo, 0)
        self.assertGreater(bound.lo, 0)

    def test_identical_policy_has_zero_gain_despite_uncertain_level(self):
        gain = paired_backup_gain(Interval(F(-4), F(1)), point(0), linear_profile())
        self.assertEqual(gain, point(0))

    def test_positive_input_shift_can_be_fully_absorbed_by_clipping(self):
        gain = paired_backup_gain(Interval(F(-3), F(-5, 2)),
                                  point(F(1, 4)), linear_profile())
        self.assertEqual(gain, point(0))
        self.assertEqual(exact_backup((F(-1), F(-1)), F(2)),
                         exact_backup((F(-1, 2), F(-1, 2)), F(2)))

    def test_additional_cost_can_preserve_or_reverse_the_decision(self):
        gross = point(F(1, 8))
        self.assertEqual(net_gain(gross, Interval(F(0), F(1, 16))),
                         Interval(F(1, 16), F(1, 8)))
        self.assertEqual(net_gain(gross, point(F(1, 4))), point(F(-1, 8)))

    def test_invalid_premises_are_rejected(self):
        with self.assertRaises(ValueError):
            ndu_input_difference((point(0),), point(0), magnitude=F(1),
                                 beta=F(2), kernel_tv=F(0))
        with self.assertRaises(ValueError):
            ndu_input_difference((), point(0), magnitude=F(1),
                                 beta=F(0), kernel_tv=F(0))
        with self.assertRaises(ValueError):
            ClipProfile.ndu(magnitude=F(1), rho=F(1), lam=F(1),
                            threshold=point(-2))
        with self.assertRaises(TypeError):
            Interval(0.0, F(1))

    def test_grid_inclusion_with_threshold_and_slope_uncertainty(self):
        starts = tuple(F(x) for x in (-4, -3, -2, -1, 0, 1))
        deltas = (F(-1), F(-1, 2), F(0), F(1, 2), F(1))
        profiles = (
            linear_profile(),
            ClipProfile(F(1), Interval(F(-9, 4), F(-7, 4)), F(1, 2), F(1, 2)),
            ClipProfile(F(1), point(-2), F(1, 4), F(3, 4)),
        )
        for profile in profiles:
            for i, left in enumerate(starts):
                for right in starts[i:]:
                    old = Interval(left, right)
                    for j, lower in enumerate(deltas):
                        for upper in deltas[j:]:
                            bound = paired_backup_gain(old, Interval(lower, upper), profile)
                            COUNTS["interval_enclosures"] += 1
                            for x in starts:
                                if not left <= x <= right:
                                    continue
                                for d in deltas:
                                    if not lower <= d <= upper:
                                        continue
                                    before = max(F(-1), min(F(0), x / 2))
                                    after = max(F(-1), min(F(0), (x + d) / 2))
                                    actual = after - before
                                    COUNTS["exact_point_comparisons"] += 1
                                    self.assertLessEqual(bound.lo, actual)
                                    self.assertLessEqual(actual, bound.hi)

    def test_complete_two_level_policies_against_direct_backward_values(self):
        leaves = tuple(product((F(-1), F(0)), repeat=4))
        root_fees = (F(0), F(1), F(2))
        for old_leaves, new_leaves in product(leaves, repeat=2):
            old_children, new_children, bounds = [], [], []
            for index, (old_fee, new_fee) in enumerate(
                    ((F(1, 4), F(0)), (F(0), F(1, 2)))):
                before = old_leaves[2 * index:2 * index + 2]
                after = new_leaves[2 * index:2 * index + 2]
                old_children.append(exact_backup(before, old_fee))
                new_children.append(exact_backup(after, new_fee))
                paired = tuple(point(y - x) for x, y in zip(before, after))
                bounds.append(paired_node(before, paired, old_fee, new_fee))
            for old_fee, new_fee in product(root_fees, repeat=2):
                old_root = exact_backup(old_children, old_fee)
                new_root = exact_backup(new_children, new_fee)
                bound = paired_node(old_children, bounds, old_fee, new_fee)
                actual = new_root - old_root
                COUNTS["complete_two_level_policy_pairs"] += 1
                self.assertLessEqual(bound.lo, actual)
                self.assertLessEqual(actual, bound.hi)


if __name__ == "__main__":
    started = time.monotonic()
    run = unittest.main(verbosity=2, exit=False)
    result = {"tests_run": run.result.testsRun, "failures": len(run.result.failures),
              "errors": len(run.result.errors), "skipped": len(run.result.skipped),
              "passed": run.result.wasSuccessful(), "observed_counts": COUNTS,
              "elapsed_seconds": time.monotonic() - started,
              "scope": "exact rational lambda=beta=0 controls and independent full two-level values",
              "model_calls": 0, "native_calls": 0, "training_runs": 0,
              "original_finite_belief_update_calls": 0}
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
