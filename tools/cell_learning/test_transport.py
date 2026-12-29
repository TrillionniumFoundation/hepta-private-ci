"""Behavioral oracles use raw rows and exact rational arithmetic."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as F
import unittest

import numpy as np

from transport import (Q, G_SCALE, B_SCALE, MAX_ROWS, AffineAdapter, FeatureContract,
                       LocalStatistics, RationalStatistics, fit, pool,
                       quantization_bound, transform_rows_q24, transport,
                       transport_prior)


def contract(name="canonical", width=2):
    return FeatureContract(name, name + ":schema", name + ":normalization",
                           "two-score-units", "squared-error", ("a", "b"), 3, width)


def identity(c):
    return AffineAdapter(c, c, tuple(tuple(Q * int(i == j) for j in range(c.width + 1))
                                     for i in range(c.width + 1)), "identity")


def raw_moments(rows, adapter):
    x = [[sum(F(v * adapter.matrix_q24[i][j], Q * Q)
              for i, v in enumerate(tuple(features) + (Q,)))
          for j in range(adapter.target.width + 1)] for _, features, _ in rows]
    y = [[F(v, Q) for v in target] for _, _, target in rows]
    p, m = adapter.target.width + 1, len(adapter.target.action_ids)
    gram = [[sum(row[i] * row[j] for row in x) for j in range(p)] for i in range(p)]
    rhs = [[sum(row[i] * target[j] for row, target in zip(x, y))
            for j in range(m)] for i in range(p)]
    return gram, rhs


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.c = contract()
        self.rows = tuple((str(i), (i * Q // 8, (3 - i) * Q // 8),
                           (Q if i % 2 else -Q, Q // 2)) for i in range(6))
        self.local = LocalStatistics.from_rows(self.c, self.rows)

    def test_exact_raw_row_oracle_with_affine_bias(self):
        adapter = AffineAdapter(self.c, contract("mapped"),
                                ((Q // 2, -Q // 4, 0), (Q, Q, 0), (Q // 8, 0, Q)), "known map")
        actual = transport(self.local, adapter)
        gram, rhs = raw_moments(self.rows, adapter)
        self.assertEqual([[F(v, G_SCALE) for v in row] for row in actual.gram], gram)
        self.assertEqual([[F(v, B_SCALE) for v in row] for row in actual.rhs], rhs)
        self.assertEqual(actual.gram[-1][-1], 6 * G_SCALE)

    def test_two_client_coordinate_fit_matches_centralized_single_prior(self):
        c2 = contract("second encoder")
        second = tuple(("other-" + key, (2 * x[0], x[1] + x[0]), y)
                       for key, x, y in self.rows)
        back = AffineAdapter(c2, self.c, ((Q // 2, -Q // 2, 0), (0, Q, 0), (0, 0, Q)), "inverse coordinates")
        merged = pool((transport(self.local, identity(self.c)),
                       transport(LocalStatistics.from_rows(c2, second), back)))
        canonical = self.rows + tuple((key, x, y) for key, x, y in transform_rows_q24(second, back))
        central = transport(LocalStatistics.from_rows(self.c, canonical), identity(self.c))
        self.assertEqual(merged.gram, central.gram)
        self.assertEqual(merged.rhs, central.rhs)
        precision, natural = .7 * np.eye(3), np.ones((3, 2)) * .2
        weights, report = fit(merged, precision, natural)
        reference, _ = fit(central, precision, natural)
        np.testing.assert_array_equal(weights, reference)
        wrong, _ = fit(merged, 2 * precision, 2 * natural)
        self.assertGreater(np.linalg.norm(weights - wrong), .01)
        self.assertEqual(report["global_prior_applications"], 1)

    def test_nonorthogonal_prior_preserves_reparameterized_predictions(self):
        adapter = AffineAdapter(self.c, contract("scaled"),
                                ((2 * Q, 0, 0), (0, Q // 2, 0), (Q // 4, 0, Q)), "known scaling")
        precision, natural = .4 * np.eye(3), np.arange(6).reshape(3, 2) * .07
        old, _ = fit(transport(self.local, identity(self.c)), precision, natural)
        moved = transport(self.local, adapter)
        metric, h = transport_prior(precision, natural, adapter)
        new, _ = fit(moved, metric, h)
        wrong, _ = fit(moved, precision, natural)
        x = np.array([(*x, Q) for _, x, _ in self.rows]) / Q
        z = x @ (np.asarray(adapter.matrix_q24) / Q)
        np.testing.assert_allclose(x @ old, z @ new, atol=1e-12, rtol=1e-12)
        self.assertGreater(np.linalg.norm(x @ old - z @ wrong), .01)

    def test_equal_moments_do_not_determine_row_quantization(self):
        c = contract(width=1)
        a = tuple(("a" + str(i), (v,), (Q, Q)) for i, v in enumerate((0, 3, 3)))
        b = tuple(("b" + str(i), (v,), (Q, Q)) for i, v in enumerate((1, 1, 4)))
        sa, sb = LocalStatistics.from_rows(c, a), LocalStatistics.from_rows(c, b)
        self.assertEqual(sa.gram, sb.gram)
        self.assertEqual(sa.rhs, sb.rhs)
        half = AffineAdapter(c, c, ((Q // 2, 0), (0, Q)), "half coordinate")
        self.assertEqual(transport(sa, half).gram, transport(sb, half).gram)
        qa = LocalStatistics.from_rows(c, transform_rows_q24(a, half))
        qb = LocalStatistics.from_rows(c, transform_rows_q24(b, half))
        self.assertNotEqual(qa.gram, qb.gram)

    def test_negative_native_truncation_and_overflow(self):
        c = contract(width=1)
        half = AffineAdapter(c, c, ((Q // 2, 0), (0, Q)), "half")
        rows = (("x", (-3,), (Q, -Q)), ("y", (3,), (Q, -Q)))
        self.assertEqual([r[1] for r in transform_rows_q24(rows, half)], [(-1,), (1,)])
        doubled = AffineAdapter(c, c, ((2 * Q, 0), (0, Q)), "double")
        with self.assertRaises(ValueError):
            transform_rows_q24((("x", (8 * Q,), (Q, -Q)),), doubled)

    def test_quantization_gram_rhs_and_weight_bounds(self):
        rows = tuple((str(i), (i * 10271 - 51233, i * 7919 - 33217),
                      (Q // 3, (i - 3) * Q // 9)) for i in range(12))
        adapter = AffineAdapter(self.c, contract("fractional"),
                                ((Q // 2, Q // 4, 0), (Q // 8, Q, 0), (0, 0, Q)), "fractional")
        ideal = transport(LocalStatistics.from_rows(self.c, rows), adapter)
        quantized = transport(LocalStatistics.from_rows(adapter.target, transform_rows_q24(rows, adapter)), identity(adapter.target))
        w, _ = fit(ideal, .5 * np.eye(3), np.zeros((3, 2)))
        wq, _ = fit(quantized, .5 * np.eye(3), np.zeros((3, 2)))
        bound = quantization_bound(ideal, w, minimum_precision=.5)
        dg = np.array(quantized.gram, dtype=float) / G_SCALE - np.array(ideal.gram, dtype=float) / G_SCALE
        db = np.array(quantized.rhs, dtype=float) / B_SCALE - np.array(ideal.rhs, dtype=float) / B_SCALE
        self.assertLessEqual(np.linalg.norm(dg), bound["gram_frobenius"] + 1e-14)
        self.assertLessEqual(np.linalg.norm(db), bound["rhs_frobenius"] + 1e-14)
        self.assertLessEqual(np.linalg.norm(wq - w), bound["weight_frobenius"] + 1e-14)

    def test_rank_loss_allows_data_projection_but_refuses_prior_equivalence(self):
        adapter = AffineAdapter(self.c, contract("collision"),
                                ((Q, Q, 0), (0, 0, 0), (0, 0, Q)), "colliding columns")
        projected = transport(self.local, adapter)
        fit(projected, np.eye(3), np.zeros((3, 2)))
        with self.assertRaises(ValueError):
            transport_prior(np.eye(3), np.zeros((3, 2)), adapter)

    def test_duplicate_sources_and_exact_contract_mismatch_refused(self):
        s = transport(self.local, identity(self.c))
        with self.assertRaises(ValueError):
            pool((s, s))
        with self.assertRaises(ValueError):
            LocalStatistics.from_rows(self.c, self.rows + self.rows[:1])
        for name, value in (("encoder", "wrong"), ("schema", "wrong"),
                            ("normalization", "wrong"), ("generation", 4)):
            changed = replace(self.c, **{name: value})
            with self.subTest(name=name), self.assertRaises(ValueError):
                transport(self.local, identity(changed))

    def test_adapter_refuses_target_semantics_and_bias_changes(self):
        for name, value in (("target_units", "other units"), ("objective", "other objective"),
                            ("action_ids", ("b", "a")), ("generation", 4)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                AffineAdapter(self.c, replace(self.c, **{name: value}), identity(self.c).matrix_q24, "invalid")
        with self.assertRaises(ValueError):
            AffineAdapter(self.c, self.c, ((Q, 0, 1), (0, Q, 0), (0, 0, Q)), "invalid bias")

    def test_strict_contracts_rows_and_constructors(self):
        for changes in ({"width": True}, {"width": 65}, {"generation": -1},
                        {"action_ids": ["a", "b"]}, {"action_ids": ("a", "a")}, {"encoder": ""}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(self.c, **changes)
        for rows in ((), (("x", (Q,), (Q, Q)),), (("x", (True, Q), (Q, Q)),),
                     (("x", (9 * Q, Q), (Q, Q)),), (("x", (Q, Q), (float("nan"), Q)),)):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                LocalStatistics.from_rows(self.c, rows)
        for cls in (LocalStatistics, RationalStatistics):
            with self.assertRaises(TypeError):
                cls()

    def test_immutable_inputs_and_outputs(self):
        rows = [["x", [Q, Q], [Q, -Q]]]
        s = LocalStatistics.from_rows(self.c, rows)
        before = s.gram
        rows[0][1][0] = 0
        self.assertEqual(s.gram, before)
        with self.assertRaises(FrozenInstanceError):
            s.gram = ()
        w, _ = fit(transport(s, identity(self.c)), np.eye(3), np.zeros((3, 2)))
        with self.assertRaises(ValueError):
            w[0, 0] = 2

    def test_prior_finiteness_spd_condition_and_namespace(self):
        s = transport(self.local, identity(self.c))
        for a, h in ((np.zeros((3, 3)), np.zeros((3, 2))),
                     (np.eye(3), np.full((3, 2), np.nan)),
                     (np.diag([1, 1, -1]), np.zeros((3, 2)))):
            with self.assertRaises(ValueError):
                fit(s, a, h)
        with self.assertRaises(ValueError):
            fit(s, np.eye(3), np.zeros((3, 2)), maximum_condition=1)
        with self.assertRaises(ValueError):
            fit(self.local, np.eye(3), np.zeros((3, 2)))
        with self.assertRaises(ValueError):
            quantization_bound(s, np.zeros((3, 2)), minimum_precision=0)

    def test_numeric_type_coercion_and_overflow_refused(self):
        s = transport(self.local, identity(self.c))
        for precision in (np.eye(3, dtype=complex), np.eye(3, dtype=bool),
                          np.eye(3).astype(str)):
            with self.subTest(dtype=precision.dtype), self.assertRaises(ValueError):
                fit(s, precision, np.zeros((3, 2)))
        with np.errstate(over="ignore", invalid="ignore"):
            with self.assertRaises(ValueError):
                fit(s, np.eye(3), np.full((3, 2), 1e200))
            with self.assertRaises(ValueError):
                quantization_bound(s, np.full((3, 2), 1e200), minimum_precision=.5)

    def test_capacity_boundary_and_pool_contract(self):
        c = contract(width=1)
        rows = lambda count: ((str(i), (0,), (0, 0)) for i in range(count))
        admitted = LocalStatistics.from_rows(c, rows(MAX_ROWS))
        self.assertEqual(len(admitted.sample_ids), MAX_ROWS)
        with self.assertRaises(ValueError):
            LocalStatistics.from_rows(c, rows(MAX_ROWS + 1))
        with self.assertRaises(ValueError):
            transform_rows_q24(rows(MAX_ROWS + 1), identity(c))
        first = transport(admitted, identity(c))
        extra = transport(LocalStatistics.from_rows(c, (("extra", (0,), (0, 0)),)), identity(c))
        def overflow_stream():
            yield first
            yield extra
            raise AssertionError("pool consumed past the first capacity violation")
        with self.assertRaises(ValueError):
            pool(overflow_stream())
        changed = replace(c, encoder="another canonical encoder")
        other = transport(LocalStatistics.from_rows(changed, (("extra", (0,), (0, 0)),)), identity(changed))
        with self.assertRaises(ValueError):
            pool((first, other))

    def test_pool_stream_stops_at_first_invalid_part(self):
        s = transport(self.local, identity(self.c))
        for bad in (s, object()):
            def stream():
                yield s
                yield bad
                raise AssertionError("pool consumed past an invalid source")
            with self.subTest(bad=type(bad)), self.assertRaises(ValueError):
                pool(stream())
        with self.assertRaises(ValueError):
            pool(iter(()))

    def test_mixed_boolean_containers_refused_before_promotion(self):
        s = transport(self.local, identity(self.c))
        for boolean in (True, np.bool_(True)):
            precision = [[boolean, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
            with self.assertRaisesRegex(ValueError, "bool"):
                fit(s, precision, np.zeros((3, 2)))
        for boolean in (False, np.bool_(False)):
            natural = [[boolean, 0.0], [0.0, 0.0], [0.0, 0.0]]
            with self.assertRaisesRegex(ValueError, "bool"):
                fit(s, np.eye(3), natural)
            with self.assertRaisesRegex(ValueError, "bool"):
                quantization_bound(s, natural, minimum_precision=1.0)
        cyclic = []
        cyclic.append(cyclic)
        with self.assertRaisesRegex(ValueError, "matrix"):
            fit(s, cyclic, np.zeros((3, 2)))

    def test_solver_and_ridge_bound_refuse_other_objectives(self):
        c = replace(self.c, objective="cross-entropy")
        s = transport(LocalStatistics.from_rows(c, self.rows), identity(c))
        with self.assertRaisesRegex(ValueError, "squared-error"):
            fit(s, np.eye(3), np.zeros((3, 2)))
        with self.assertRaisesRegex(ValueError, "squared-error"):
            quantization_bound(s, np.zeros((3, 2)), minimum_precision=1.0)


if __name__ == "__main__":
    unittest.main()
