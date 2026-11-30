"""Manufactured exact controls, including infeasible/equality/feasible cases."""
from fractions import Fraction as F
import unittest
import loss_filtration as lf


def row(first):
    return [float(first)] + [0.0] * 146


def example(radius_parent=2.0):
    return ([row(1), row(-1)], [2.0, 2.0], [1.0, 1.0],
            row(radius_parent), [(0, 0, 1), (0, 1, 1)],
            {(0, 0, 1): F(1, 2**100), (0, 1, 1): F(1, 4)})


class Controls(unittest.TestCase):
    def test_near_tie_can_be_removed_with_stronger_exact_certificate(self):
        args = example()
        r = lf.filtrate(*args, {})
        self.assertEqual(lf.unpack(r["best_value_loss_lower_bound"]), F(1, 4))
        self.assertEqual(len(r["cutoffs"]), 2)
        self.assertTrue(r["cutoffs"][0]["ray_unbounded_above"])
        self.assertEqual(lf.unpack(r["cutoffs"][1]["exact_scale"]), 2)
        self.assertEqual(lf.unpack(r["cutoffs"][1]["witnessed_dual"]), 2)
        self.assertFalse(r["original_source_authenticated"])
        self.assertEqual(r["model_forwards"], 0)

    def test_feasible_high_loss_subset_does_not_claim_improvement(self):
        r = lf.filtrate(*example(8.0), {})
        self.assertEqual(lf.unpack(r["best_value_loss_lower_bound"]), F(1, 2**100))
        self.assertFalse(r["cutoffs"][1]["recorded_constraint_ball_excluded"])
        self.assertEqual(lf.unpack(r["cutoffs"][1]["ball_objective_bound"]), 8)

    def test_equality_and_nonpositive_ray_do_not_exclude(self):
        r = lf.filtrate([row(1)], [2.0], [1.0], row(4),
                       [(0, 0, 1)], {(0, 0, 1): F(1)}, {})
        self.assertEqual(lf.unpack(r["cutoffs"][0]["witnessed_dual"]), 2)
        self.assertFalse(r["cutoffs"][0]["recorded_constraint_ball_excluded"])
        r = lf.filtrate([row(1)], [-1.0], [1.0], row(0),
                       [(0, 0, 1)], {(0, 0, 1): F(1)}, {})
        self.assertEqual(lf.unpack(r["cutoffs"][0]["exact_scale"]), 0)
        self.assertFalse(r["cutoffs"][0]["recorded_constraint_ball_excluded"])

    def test_incremental_duals_match_independent_fraction_reconstruction(self):
        A = [row(1), row(-2), row(3), row(1)]
        b, lam, q = [2.0, 1.0, 4.0, 0.5], [0.5, 0.25, 0.5, 0.0], row(2)
        keys = [(0, 0, 1), (0, 1, 2), (0, 2, 1), (0, 3, 1)]
        losses = {keys[0]: F(1, 8), keys[1]: F(1, 4), keys[2]: F(1, 4)}
        r = lf.filtrate(A, b, lam, q, keys, losses, {})
        for part in r["cutoffs"]:
            c = lf.unpack(part["cutoff"])
            keep = [i for i in range(4) if lam[i] > 0 and losses[keys[i]] >= c]
            alpha = sum((F(lam[i]) * F(b[i]) for i in keep), F())
            v = [sum((F(lam[i]) * F(A[i][j]) for i in keep), F()) for j in range(147)]
            beta = sum((x*x for x in v), F())
            self.assertEqual(lf.unpack(part["alpha"]), alpha)
            self.assertEqual(lf.unpack(part["beta"]), beta)
            self.assertEqual(lf.unpack(part["unscaled_dual"]), alpha-beta/2)
        order = [2, 0, 3, 1]
        rr = lf.filtrate([A[i] for i in order], [b[i] for i in order],
                        [lam[i] for i in order], q, [keys[i] for i in order], losses, {})
        for x, y in zip(r["cutoffs"], rr["cutoffs"]):
            for name in ("cutoff", "alpha", "beta", "exact_scale", "witnessed_dual",
                         "recorded_constraint_ball_excluded"):
                self.assertEqual(x[name], y[name])

    def test_fail_closed_missing_losses_invalid_words_and_budget(self):
        args = list(example())
        for losses in ({args[4][0]: F(1)}, {**args[5], (9, 9, 1): F(1)},
                       {args[4][0]: F(-1), args[4][1]: F(1)}):
            with self.assertRaises(ValueError):
                lf.filtrate(*args[:5], losses, {})
        bad = list(args); bad[2] = [-1.0, 1.0]
        with self.assertRaises(ValueError):
            lf.filtrate(*bad, {})
        bad = list(args); bad[0] = [row(float("nan")), row(-1)]
        with self.assertRaises(ValueError):
            lf.filtrate(*bad, {})
        work = {}
        def stop():
            if work.get("cutoffs_completed", 0) == 1:
                raise TimeoutError("bounded retained attempt")
        with self.assertRaises(TimeoutError):
            lf.filtrate(*args, work, stop)
        self.assertNotIn("filtrations_completed", work)
        self.assertEqual(work["cutoffs_completed"], 1)
        for bad in ({"numerator": "2", "denominator": "2"},
                    {"numerator": "1", "denominator": "0"},
                    {"numerator": True, "denominator": "2"}):
            with self.assertRaises(ValueError):
                lf.unpack(bad)


if __name__ == "__main__":
    unittest.main()
