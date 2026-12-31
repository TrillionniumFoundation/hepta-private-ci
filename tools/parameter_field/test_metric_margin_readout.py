"""Independent weighted-QP and adversarial tests for metric margin edits."""
import itertools
import math
import unittest
from decimal import Decimal, localcontext
import numpy as np
from .mergeable_readout import leaf, merge
from .margin_readout import apply_margin_patch
from .metric_margin_readout import (
    _joint_divide, _triangular_solve,
    feature_only_summary, minimum_metric_margin_patch,
)


def decimal_diagonal_oracle(feature_diagonal, query, ridge, margin=1.):
    """Exact-input high precision diagonal QP; no float Gram or whitening.

    This oracle is only for zero parent, two classes, and target class one.
    Returns both Decimal values and their F64 conversion, retaining evidence
    when an exact optimal coefficient is outside the F64 range.
    """
    with localcontext() as context:
        context.prec = 1100
        dec = lambda value: Decimal.from_float(float(value))
        diagonal = [dec(v)*dec(v)+dec(ridge) for v in feature_diagonal]
        h = [dec(v) for v in query]
        gamma = sum((v*v/a for v, a in zip(h, diagonal)), Decimal(0))
        row = [dec(margin)*v/(2*gamma*a) for v, a in zip(h, diagonal)]
        energy = dec(margin)*dec(margin)/(4*gamma)
        return {
            "target_row_decimal": row,
            "target_row": np.array([float(v) for v in row]),
            "energy_decimal": energy,
            "energy": float(energy),
        }


def weighted_qp_by_faces(hidden, field, query, target, margin, ridge):
    """Full q*d QP using raw rows and enumeration, not score projection."""
    q, d = field.shape
    metric = hidden.T@hidden+ridge*np.eye(d)
    quadratic = np.kron(np.eye(q), metric)
    other = [j for j in range(q) if j != target]
    constraints = np.zeros((q-1, q*d))
    scores = field@query
    bounds = scores[other]-scores[target]+margin
    for i, j in enumerate(other):
        constraints[i, target*d:(target+1)*d] = query
        constraints[i, j*d:(j+1)*d] = -query
    valid = []
    for bits in itertools.product((0, 1), repeat=q-1):
        active = np.flatnonzero(bits)
        if len(active):
            a = constraints[active]
            solved = np.linalg.solve(quadratic, a.T)
            multipliers = np.linalg.solve(a@solved, bounds[active])
            if np.any(multipliers < -1e-10):
                continue
            change = solved@multipliers
        else:
            change = np.zeros(q*d)
        if np.all(constraints@change >= bounds-1e-10):
            valid.append(change)
    if not valid:
        raise AssertionError("weighted QP oracle found no candidate")
    best = min(valid, key=lambda v: float(v@quadratic@v))
    return best.reshape(q, d), float(best@quadratic@best)/2


class MetricMarginTests(unittest.TestCase):
    def patch(self, hret, w, h, target=0, margin=.7, ridge=.3, **kwargs):
        summary = feature_only_summary(hret, range(len(hret)), "basis:v1")
        return minimum_metric_margin_patch(summary, "basis:v1", w, h,
                                           target, margin, ridge, **kwargs)

    def test_32_full_weighted_qp_oracles(self):
        rng = np.random.default_rng(20261231)
        count = 0
        for classes in range(2, 6):
            for _ in range(8):
                width = int(rng.integers(1, 5))
                hret = rng.normal(size=(width+4, width))
                w = .2*rng.normal(size=(classes, width))
                h = rng.normal(size=width)
                target = int(rng.integers(classes))
                left, right, info = self.patch(hret, w, h, target)
                expected, energy = weighted_qp_by_faces(hret, w, h, target, .7, .3)
                np.testing.assert_allclose(left[:, None]*right, expected, rtol=2e-10, atol=2e-11)
                self.assertAlmostEqual(info["materialized_metric_energy"], energy, places=10)
                actual = apply_margin_patch(w, left, right,
                    expected_field_sha256=info["base_field_sha256"])
                logits = actual@h
                self.assertGreaterEqual(min(logits[target]-np.delete(logits, target)), .7-1e-10)
                count += 1
        self.assertEqual(count, 32)

    def test_feature_only_merge_matches_raw_rows(self):
        rng = np.random.default_rng(82)
        hret, w, h = rng.normal(size=(13, 5)), rng.normal(size=(4, 5)), rng.normal(size=5)
        leaves = [feature_only_summary(hret[a:b], range(a, b), "same")
                  for a, b in ((0, 4), (4, 8), (8, 13))]
        joined = merge(merge(leaves[0], leaves[1]), leaves[2])
        direct = feature_only_summary(hret, range(13), "same")
        a = minimum_metric_margin_patch(joined, "same", w, h, 1, .8, .5)
        b = minimum_metric_margin_patch(direct, "same", w, h, 1, .8, .5)
        np.testing.assert_allclose(a[0][:, None]*a[1], b[0][:, None]*b[1], rtol=2e-12, atol=2e-12)
        self.assertEqual(joined.rhs.shape[1], 2)
        self.assertEqual(a[2]["original_row_count"], 13)

    def test_old_rhs_and_e_are_not_retention_targets(self):
        rng = np.random.default_rng(9)
        hret = rng.normal(size=(7, 3))
        d1 = rng.normal(size=(7, 2)); d1 -= d1.mean(axis=1, keepdims=True)
        d2 = 100*rng.normal(size=(7, 9)); d2 -= d2.mean(axis=1, keepdims=True)
        a, b = leaf(hret, d1, range(7), "same"), leaf(hret, d2, range(7), "same")
        w, h = rng.normal(size=(5, 3)), rng.normal(size=3)
        pa = minimum_metric_margin_patch(a, "same", w, h, 2, 1., .4)
        pb = minimum_metric_margin_patch(b, "same", w, h, 2, 1., .4)
        np.testing.assert_array_equal(pa[0], pb[0])
        np.testing.assert_array_equal(pa[1], pb[1])
        self.assertFalse(pa[2]["summary_rhs_used"])
        self.assertNotEqual(a.residual_squared, b.residual_squared)

    def test_budget_uses_actual_metric_and_frobenius(self):
        hret, w, h = np.eye(2), np.zeros((2, 2)), np.array([1., 0.])
        _, _, info = self.patch(hret, w, h, margin=1., ridge=.5)
        self.assertAlmostEqual(info["materialized_metric_energy"], .375, places=13)
        self.assertAlmostEqual(info["update_frobenius_norm"], math.sqrt(.5), places=13)
        with self.assertRaisesRegex(ValueError, "metric energy budget"):
            self.patch(hret, w, h, margin=1., ridge=.5, max_metric_energy=.3)
        with self.assertRaisesRegex(ValueError, "update budget"):
            self.patch(hret, w, h, margin=1., ridge=.5, max_update_norm=.6)

    def test_tiny_query_and_budget_do_not_underflow(self):
        hret, w = np.zeros((2, 1)), np.zeros((2, 1))
        with self.assertRaisesRegex(ValueError, "update budget"):
            self.patch(hret, w, [1e-150], margin=1e-200, ridge=1., max_update_norm=1e-60)
        left, right, info = self.patch(hret, w, [1e-200], margin=1e-200, ridge=1.)
        np.testing.assert_allclose(left[:, None]*right, [[.5], [-.5]], rtol=2e-14, atol=0.)
        self.assertLess(info["gamma_log2"], -1200)
        self.assertAlmostEqual(info["materialized_metric_energy"], .25, places=14)

    def test_huge_query_reports_energy_underflow_without_zero_norm(self):
        left, right, info = self.patch(np.zeros((2, 1)), np.zeros((2, 1)),
                                      [1e200], margin=1., ridge=1.)
        self.assertGreater(info["update_frobenius_norm"], 0.)
        self.assertTrue(math.isclose(info["update_frobenius_norm"], math.sqrt(.5)*1e-200, rel_tol=2e-14))
        self.assertTrue(info["metric_energy_underflowed"])
        self.assertGreaterEqual(info["materialized_f64_margin"], 1.-1e-10)

    def test_independent_scales_pass_and_rank_loss_rejects(self):
        left, right, _ = self.patch(np.diag([1e16, 1.]), np.zeros((2, 2)),
                                    [0., 1.], margin=1., ridge=1.)
        np.testing.assert_allclose(left[:, None]*right, [[0., .5], [0., -.5]], atol=2e-14)
        with self.assertRaisesRegex(ValueError, "loses numerical rank"):
            self.patch(np.array([[1e20, 1e20], [0., 0.]]), np.zeros((2, 2)),
                       [1., 0.], margin=1., ridge=1.)

    def test_joint_division_recovers_query_component_lost_by_two_steps(self):
        values = np.array([1e300, 1e-30, -1e-30, 0.])
        scales = np.array([1e300, 1e-150, 1e-150, 1.])
        naive = (values/1e300)/scales
        self.assertEqual(naive[1], 0.)
        recovered = _joint_divide(values, 1e300, scales, "scaled query")
        np.testing.assert_allclose(recovered, [1e-300, 1e-180, -1e-180, 0.],
                                   rtol=3e-15, atol=0.)

    def test_nonrepresentable_components_reject_at_each_scaling_stage(self):
        for name in ("augmented equilibration", "scaled query",
                     "whitened query normalization", "metric direction",
                     "metric direction normalization"):
            with self.subTest(stage=name):
                with self.assertRaisesRegex(ValueError, name+" component underflows"):
                    _joint_divide(np.array([1e-300]), 1e100, 1., name)
        with self.assertRaisesRegex(ValueError, "not representable"):
            _joint_divide(np.array([1e300]), 1e-300, 1., "metric direction")
        with self.assertRaisesRegex(ValueError, "triangular solve component underflows"):
            _triangular_solve(np.array([[1e100]]), np.array([1e-300]))
        with self.assertRaisesRegex(ValueError, "triangular dot product"):
            _triangular_solve(np.array([[1., 1e-300], [0., 1.]]),
                              np.array([1., 1e-100]))

    def test_root_v1_counterexample_is_explicit_numerical_rejection(self):
        oracle = decimal_diagonal_oracle([1e300, 0.], [1e300, 1e-30], 1e-300)
        self.assertTrue(math.isclose(oracle["energy"], 2.5e-241, rel_tol=1e-14))
        self.assertNotEqual(oracle["target_row_decimal"][0], 0)
        self.assertEqual(oracle["target_row"][0], 0.)
        with self.assertRaisesRegex(ValueError, "augmented equilibration component underflows"):
            self.patch(np.array([[1e300, 0.]]), np.zeros((2, 2)),
                       [1e300, 1e-30], target=1, margin=1., ridge=1e-300)

    def test_extreme_diagonal_oracles_preserve_each_representable_coefficient(self):
        cases = [
            ([1e160, 0.], [1e300, 1e-30], 1e-300),
            ([1e100, 1e-100], [1e150, 1e-150], 1e-250),
            ([1e-150, 1e150], [1e-150, 1e150], 1e-300),
            ([1e50, 1e-50, 1.], [1e100, -1e-100, 1.], 1e-150),
        ]
        for diagonal, query, ridge in cases:
            with self.subTest(diagonal=diagonal, query=query, ridge=ridge):
                oracle = decimal_diagonal_oracle(diagonal, query, ridge)
                left, right, info = self.patch(np.diag(diagonal),
                    np.zeros((2, len(query))), query, target=1, margin=1., ridge=ridge)
                expected = np.vstack((-oracle["target_row"], oracle["target_row"]))
                np.testing.assert_allclose(left[:, None]*right, expected,
                                           rtol=5e-12, atol=0.)
                self.assertTrue(math.isclose(info["materialized_metric_energy"],
                                             oracle["energy"], rel_tol=5e-12))
                self.assertGreaterEqual(info["materialized_f64_margin"], 1.-1e-10)

    def test_materialized_cost_distortion_rejects_even_if_margin_passes(self):
        with self.assertRaisesRegex(ValueError, "materialized metric optimality"):
            self.patch(np.zeros((1, 1)), np.full((2, 1), 1e16), [1.],
                       target=0, margin=3., ridge=1.)

    def test_materialization_lost_margin_rejects(self):
        w = np.array([[1e16, -1e16], [1e16, -1e16]])
        with self.assertRaisesRegex(ValueError, "not resolved"):
            self.patch(np.zeros((2, 2)), w, [1., 1.], margin=1., ridge=1.)

    def test_noop_zero_query_and_identity_checks(self):
        hret = np.eye(2)
        left, right, info = self.patch(hret, np.array([[2., 0.], [0., 0.]]),
                                      [1., 0.], margin=1.)
        self.assertFalse(np.any(left))
        self.assertFalse(np.any(right))
        self.assertTrue(info["factorization_skipped_noop"])
        with self.assertRaisesRegex(ValueError, "zero hidden"):
            self.patch(hret, np.zeros((2, 2)), [0., 0.], margin=1.)
        summary = feature_only_summary(hret, range(2), "same")
        with self.assertRaisesRegex(ValueError, "coordinate"):
            minimum_metric_margin_patch(summary, "wrong", np.zeros((2, 2)), [1., 0.], 0, 1., .3)
        for ridge in (False, 0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                minimum_metric_margin_patch(summary, "same", np.zeros((2, 2)), [1., 0.], 0, 1., ridge)
        left, right, info = self.patch(hret, np.zeros((2, 2)), [1., 0.])
        with self.assertRaisesRegex(ValueError, "identity"):
            apply_margin_patch(np.ones((2, 2)), left, right,
                               expected_field_sha256=info["base_field_sha256"])


if __name__ == "__main__":
    unittest.main()
