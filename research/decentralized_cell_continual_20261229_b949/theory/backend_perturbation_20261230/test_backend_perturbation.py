"""Deterministic rational controls; no learned model or scientific fit."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys
import unittest

import backend_perturbation as B
from observed_hidden_bound import observed_hidden_bound

if not __debug__ or sys.flags.optimize != 0:
    raise RuntimeError("control assertions must remain enabled")

CLOSED_FORM_SYSTEMS = 0


def sqnorm(v):
    return sum((x * x for x in v), F())


def flat(matrix):
    return tuple(x for row in matrix for x in row)


def trans(a):
    return list(map(list, zip(*a)))


def mm(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F())
             for col in zip(*b)] for row in a]


def plus(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def minus(a, b):
    return [[x - y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def times(a, c):
    return [[c * x for x in row] for row in a]


def mn(a):
    return B.norm_upper(flat(a))


def solve2(a, rhs):
    """Closed rational 2x2 identity only; no library solver and no model data."""
    global CLOSED_FORM_SYSTEMS
    CLOSED_FORM_SYSTEMS += 1
    det = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    if det == 0:
        raise ValueError("fixed control system must be nonsingular")
    inverse = [[a[1][1] / det, -a[0][1] / det],
               [-a[1][0] / det, a[0][0] / det]]
    return mm(inverse, rhs)


def normal(x, y, lam, prior):
    n = len(x)
    a = plus(times(mm(trans(x), x), F(1, n)), [[lam, F()], [F(), lam]])
    rhs = plus(times(mm(trans(x), y), F(1, n)), times(prior, lam))
    return a, rhs


def objective(x, y, w, lam, prior):
    return sqnorm(flat(minus(mm(x, w), y))) / len(x) + lam * sqnorm(flat(minus(w, prior)))


def features(h, mu, scale, qmean, qscale):
    z = [(x - m) / s for x, m, s in zip(h, mu, scale)]
    q = [z[i] * z[j] for i in range(len(z)) for j in range(i, len(z))]
    return z, q, z + [(x - m) / s for x, m, s in zip(q, qmean, qscale)]


def fp_features(h, mu, scale, qmean, qscale):
    z = [(x - m) / s for x, m, s in zip(h, mu, scale)]
    q = [z[i] * z[j] for i in range(len(z)) for j in range(i, len(z))]
    return z, z + [(x - m) / s for x, m, s in zip(q, qmean, qscale)]


def simplex(scores):
    """Independent direct rational projection; checks its KKT support."""
    ordered = sorted(scores, reverse=True)
    support = [j for j in range(1, len(scores) + 1)
               if ordered[j - 1] > (sum(ordered[:j]) - 1) / j]
    if not support:
        raise AssertionError("nonempty simplex support required")
    n = max(support)
    threshold = (sum(ordered[:n]) - 1) / n
    out = tuple(max(F(), x - threshold) for x in scores)
    if sum(out) != 1:
        raise AssertionError("exact projection mass")
    if any((x - y != threshold) if y > 0 else (x > threshold)
           for x, y in zip(scores, out)):
        raise AssertionError("projection KKT")
    return out


def mixed(scores, eta):
    return tuple((1 - eta) * x + eta / len(scores) for x in simplex(scores))


def log_interval(value, terms=24):
    """Independent atanh-series enclosure, with exact rational tail."""
    if value < 1:
        lo, hi = log_interval(1 / value, terms)
        return -hi, -lo
    if value == 1:
        return F(), F()
    k = 0
    while value >= 2:
        value /= 2
        k += 1

    def interval(x):
        y = (x - 1) / (x + 1)
        lo = 2 * sum((y ** (2 * j + 1) / (2 * j + 1) for j in range(terms)), F())
        tail = 2 * y ** (2 * terms + 1) / ((2 * terms + 1) * (1 - y * y))
        return lo, lo + tail

    lo, hi = interval(value)
    l2, h2 = interval(F(2))
    return lo + k * l2, hi + k * h2


class BoundsControls(unittest.TestCase):
    def test_01_exact_input_and_outward_square_root(self):
        for value in [F(), F(1, 16), F(2), F(3, 5), F(1, 1 << 1075), F(1 << 80)]:
            for bits in (8, 32, 64):
                r = B.sqrt_upper(value, bits=bits)
                self.assertGreaterEqual(r * r, value)
                if r:
                    self.assertLess((r - F(1, 1 << bits)) ** 2, value)
        for bad in (True, 0.5, complex(1, 0), "1/2", float("nan")):
            with self.assertRaises(TypeError):
                B.rational(bad)
        for bad in (-1, F(-1, 4)):
            with self.assertRaises(ValueError):
                B.rational(bad)
        with self.assertRaises(ValueError):
            B.shared_lift_bound(0, 0, 1, 1, 1)
        self.assertEqual(B.rational(F(1, 3)), F(1, 3))

    def test_02_shared_two_normalizers_32_to_560(self):
        d = 32
        m = d * (d + 1) // 2
        mu = [F(i % 5, 7) for i in range(d)]
        scale = [F(1, 2), F(1), F(2), F(3)] * 8
        qm = [F(i % 7 - 3, 11) for i in range(m)]
        qs = [F(1, 4), F(1), F(2)] * (m // 3)
        self.assertEqual(len(qs), m)
        for case in range(8):
            a = [F((case + i) % 9 - 4, 3) for i in range(d)]
            b = [x + F(((case + 2 * i) % 5) - 2, 1024) for i, x in enumerate(a)]
            za, _, fa = features(a, mu, scale, qm, qs)
            zb, _, fb = features(b, mu, scale, qm, qs)
            bound = B.shared_lift_bound(B.norm_upper(x - y for x, y in zip(a, b)),
                min(scale), min(qs), B.norm_upper(za), B.norm_upper(zb))
            self.assertEqual(len(fa), 560)
            self.assertLessEqual(sqnorm(x - y for x, y in zip(fa, fb)), bound.feature_l2 ** 2)
        self.assertEqual(B.shared_lift_bound(0, 1, 1, 3, 3).feature_l2, 0)

    def test_03_explicit_elementwise_roundoff_and_gradual_underflow(self):
        for d in (2, 32):
            pairs = d * (d + 1) // 2
            mu = [float(F(i % 3, 7)) for i in range(d)]
            scale = [float(F(i % 4 + 1, 9)) for i in range(d)]
            qm = [float(F(i % 5 - 2, 11)) for i in range(pairs)]
            qs = [float(F(i % 3 + 1, 13)) for i in range(pairs)]
            for shift in (0.0, 1e-7, -1e-7):
                a = [float(F(i % 7 - 3, 5)) for i in range(d)]
                b = [x + shift for x in a]
                za, fa = fp_features(a, mu, scale, qm, qs)
                zb, fb = fp_features(b, mu, scale, qm, qs)
                bound = B.shared_lift_fp64_bound(
                    B.norm_upper(F(x) - F(y) for x, y in zip(a, b)),
                    min(map(F, scale)), min(map(F, qs)),
                    B.norm_upper(F(x) - F(y) for x, y in zip(a, mu)),
                    B.norm_upper(F(x) - F(y) for x, y in zip(b, mu)),
                    B.norm_upper(map(F, qm)), B.norm_upper(map(F, za)),
                    B.norm_upper(map(F, zb)), width=d)
                self.assertLessEqual(sqnorm(F(x) - F(y) for x, y in zip(fa, fb)),
                                     bound.feature_l2 ** 2)
        tiny = F(1, 1 << 1074)
        rounded = F(float(tiny) / 2)
        self.assertEqual(rounded, 0)
        self.assertLessEqual(abs(rounded - tiny / 2), B.normalization_roundoff(tiny, 2, 1))


    def test_04_separately_reestimated_normalizers_need_extra_terms(self):
        for case in range(6):
            a = [F(case - 2, 3), F(4 - case, 5)]
            b = [a[0] + F(1, 17), a[1] - F(1, 19)]
            ma, mb = [F(1, 3), F(-1, 7)], [F(1, 4), F(-2, 7)]
            sa, sb = [F(1, 2), F(3, 4)], [F(2, 3), F(5, 6)]
            na, nb = [F(1, 8), F(-1, 9), F(1, 10)], [F(1, 9), F(1, 10), F(-1, 8)]
            ta, tb = [F(1, 5), F(2, 5), F(3, 5)], [F(2, 7), F(3, 7), F(4, 7)]
            za, qa, fa = features(a, ma, sa, na, ta)
            zb, _, fb = features(b, mb, sb, nb, tb)
            bound = B.reestimated_lift_bound(
                B.norm_upper(x - y for x, y in zip(a, b)), min(sb), min(tb),
                B.norm_upper(x - y for x, y in zip(ma, mb)),
                max(abs(1 / x - 1 / y) for x, y in zip(sa, sb)),
                B.norm_upper(x - y for x, y in zip(a, ma)),
                B.norm_upper(za), B.norm_upper(zb),
                B.norm_upper(x - y for x, y in zip(na, nb)),
                max(abs(1 / x - 1 / y) for x, y in zip(ta, tb)),
                B.norm_upper(x - y for x, y in zip(qa, na)))
            self.assertLessEqual(sqnorm(x - y for x, y in zip(fa, fb)), bound.feature_l2 ** 2)
        # Identical hidden input need not give identical features under different means.
        _, _, fa = features([F(1)], [F()], [F(1)], [F()], [F(1)])
        _, _, fb = features([F(1)], [F(1)], [F(1)], [F()], [F(1)])
        self.assertEqual(B.shared_lift_bound(0, 1, 1, 1, 0).feature_l2, 0)
        self.assertGreater(sqnorm(x - y for x, y in zip(fa, fb)), 0)

    def test_05_exact_ridge_residual_identity_and_original_objective(self):
        xa = [[F(-1), F()], [F(), F(1)], [F(1), F(-1)]]
        y = [[F(1, 3), F(-1, 3)], [F(-2, 3), F(2, 3)], [F(1, 3), F(-1, 3)]]
        for case in range(6):
            eps, lam = F(case + 1, 64), F(1, 8 if case < 3 else 2)
            e = [[eps, F()], [F(), -eps], [eps, eps]]
            xb = plus(xa, e)
            prior = [[F(), F()], [F(), F()]] if case < 3 else [
                [F(1, 7), F(-1, 8)], [F(), F(1, 9)]]
            aa, ba = normal(xa, y, lam, prior)
            ab, bb = normal(xb, y, lam, prior)
            wa, wb = solve2(aa, ba), solve2(ab, bb)
            if case % 2:
                wa[0][0] += F(1, 101)
                wb[1][1] -= F(1, 103)
            ga, gb = minus(mm(aa, wa), ba), minus(mm(ab, wb), bb)
            ra = minus(y, mm(xa, wa))
            dw = minus(wb, wa)
            rhs = plus(times(minus(mm(trans(e), ra), mm(mm(trans(xb), e), wa)), F(1, 3)),
                       minus(gb, ga))
            self.assertEqual(mm(ab, dw), rhs)
            bound = B.ridge_displacement_bound(3, mn(e), mn(xb), mn(ra), mn(wa),
                                                 lam, mn(ga), mn(gb))
            self.assertLessEqual(sqnorm(flat(dw)), bound * bound)
            change = objective(xa, y, wb, lam, prior) - objective(xa, y, wa, lam, prior)
            linear = 2 * sum((a * b for a, b in zip(flat(ga), flat(dw))), F())
            identity = linear + sqnorm(flat(mm(xa, dw))) / 3 + lam * sqnorm(flat(dw))
            self.assertEqual(change, identity)
            self.assertLessEqual(change, B.same_objective_change_bound(3, mn(xa), lam, bound, mn(ga)))
            if case % 2 == 0:
                self.assertEqual(sqnorm(flat(ga)), 0)
                self.assertGreaterEqual(change, 0)

    def test_06_stored_systems_need_residual_and_spectral_evidence(self):
        a = [[F(3), F(1, 2)], [F(1, 2), F(2)]]
        b = [[F(13, 4), F(3, 5)], [F(3, 5), F(17, 8)]]
        wa, wb = [[F(1), F(-1)], [F(1, 2), F(2)]], [[F(5, 4), F(-3, 4)], [F(1), F(7, 4)]]
        rhs_a, rhs_b = [[F(1), F()], [F(), F(1)]], [[F(4, 3), F()], [F(1, 7), F(1)]]
        da, db = minus(mm(a, wa), rhs_a), minus(mm(b, wb), rhs_b)
        alpha = B.symmetric_gershgorin_lower(b)
        self.assertGreater(alpha, 0)
        bound = B.stored_system_displacement_bound(alpha, mn(minus(b, a)), mn(minus(rhs_b, rhs_a)),
                                                   mn(wa), mn(da), mn(db))
        self.assertLessEqual(sqnorm(flat(minus(wb, wa))), bound * bound)
        gamma = [[F(-1, 4), F()], [F(), F(1, 8)]]
        xi = [[F(1, 9), F()], [F(), F(-1, 7)]]
        stored_residual = minus(mm(plus(a, gamma), wa), plus(rhs_a, xi))
        true_residual = minus(mm(a, wa), rhs_a)
        rb = B.true_normal_residual_bound(mn(stored_residual), mn(gamma), mn(wa), mn(xi))
        self.assertLessEqual(sqnorm(flat(true_residual)), rb * rb)
        # SPD but not diagonally dominant: this sufficient certificate is inconclusive.
        self.assertEqual(B.symmetric_gershgorin_lower([[F(1), F(2)], [F(2), F(5)]]), -1)
        for bad in (0, -1):
            with self.assertRaises(ValueError):
                B.stored_system_displacement_bound(bad, 1, 1, 1, 0, 0)
        with self.assertRaises(ValueError):
            B.symmetric_gershgorin_lower([[1, 2], [3, 4]])
        # A nominal lambda cannot make an arbitrary stored covariance PSD.
        lam = F(1, 10**6)
        self.assertLess(B.symmetric_gershgorin_lower([[-lam, 0], [0, -lam]]), 0)


    def test_07_prediction_simplex_brier_nll_and_action_utility(self):
        wa = [[F(1, 3), F(-1, 4), F(1, 7)], [F(2, 5), F(1, 6), F(-1, 3)]]
        wb = plus(wa, [[F(1, 32), F(), F(-1, 64)], [F(), F(-1, 48), F(1, 96)]])
        utilities = (F(-3), F(), F(4))
        for case in range(5):
            xa = [F(case - 2, 3), F(case + 1, 7)]
            xb = [xa[0] + F(1, 101), xa[1] - F(1, 103)]
            sa = [x + F(1, 3) for x in mm([xa], wa)[0]]
            sb = [x + F(1, 3) for x in mm([xb], wb)[0]]
            score = B.prediction_bound(B.norm_upper(xb), mn(minus(wb, wa)),
                B.norm_upper(x - y for x, y in zip(xa, xb)), mn(wa), 0, 0, 0)
            self.assertLessEqual(sqnorm(x - y for x, y in zip(sa, sb)), score * score)
            for eta in (F(1, 10**6), F(1, 8)):
                pa, pb = mixed(sa, eta), mixed(sb, eta)
                bounds = B.simplex_metric_bounds(score, 3, eta, 7, 0, 0)
                dp = [x - y for x, y in zip(pa, pb)]
                self.assertLessEqual(sqnorm(dp), bounds.probability_delta_l2 ** 2)
                self.assertLessEqual(sum(map(abs, dp)) / 2, bounds.tv_if_both_are_distributions)
                utility = abs(sum((x * y for x, y in zip(dp, utilities)), F()))
                self.assertLessEqual(utility, bounds.utility_if_both_are_distributions)
                for target in range(3):
                    la = sqnorm(pa) - 2 * pa[target] + 1
                    lb = sqnorm(pb) - 2 * pb[target] + 1
                    self.assertLessEqual(abs(la - lb), bounds.brier_absolute_difference)
                    ratio = max(pa[target], pb[target]) / min(pa[target], pb[target])
                    _, independent_upper = log_interval(ratio)
                    self.assertLessEqual(independent_upper, bounds.nll_absolute_difference)

    def test_08_projection_gap_is_not_a_probability_mass_check(self):
        scores = [F(1, 7), F(4, 7), F(-2, 5)]
        exact = simplex(scores)
        approximate = [x + F(i + 1, 1000) for i, x in enumerate(exact)]
        cert = B.projection_gap_certificate(scores, approximate)
        self.assertLessEqual(sqnorm(x - y for x, y in zip(approximate, exact)),
                             cert.raw_projection_error_l2 ** 2)
        eta = F(1, 10**6)
        mixed_normalized = [(1 - eta) * x + eta / 3 for x in cert.normalized]
        final = [F(float(x)) for x in mixed_normalized]
        error = B.final_probability_error_bound(scores, approximate, final, eta)
        ideal = mixed(scores, eta)
        self.assertLessEqual(sqnorm(x - y for x, y in zip(final, ideal)), error * error)
        # A vector with EXACT mass one can still be a very bad projection.
        wrong = B.projection_gap_certificate([F(), F(2)], [F(1), F()])
        self.assertGreater(wrong.variational_gap, 0)
        self.assertEqual(wrong.raw_normalization_error_l2, 0)
        self.assertLessEqual(F(2), wrong.raw_projection_error_l2 ** 2)
        with self.assertRaises(ValueError):
            B.projection_gap_certificate([0, 1], [0, 0])

    def test_09_rounded_probability_residuals_and_missing_positive_floor(self):
        sa, sb, eta = [F(1, 3), F(2, 3)], [F(2, 5), F(3, 5)], F(1, 100)
        pa, pb = mixed(sa, eta), mixed(sb, eta)
        ea, eb = F(1, 2000), F(1, 3000)
        actual_a, actual_b = (pa[0] + ea, pa[1]), (pb[0], pb[1] - eb)
        bound = B.simplex_metric_bounds(B.norm_upper(x - y for x, y in zip(sa, sb)),
                                         2, eta, 1, ea, eb)
        self.assertNotEqual(sum(actual_a), 1)
        self.assertGreater(bound.minimum_probability_lower, 0)
        for i in range(2):
            la, lb = sqnorm(actual_a) - 2 * actual_a[i] + 1, sqnorm(actual_b) - 2 * actual_b[i] + 1
            self.assertLessEqual(abs(la - lb), bound.brier_absolute_difference)
            ratio = max(actual_a[i], actual_b[i]) / min(actual_a[i], actual_b[i])
            self.assertLessEqual(log_interval(ratio)[1], bound.nll_absolute_difference)
        no_floor = B.simplex_metric_bounds(1, 256, F(1, 10**6), 1, 1, 0)
        self.assertIsNone(no_floor.nll_absolute_difference)

    def test_10_conditioning_and_argmax_counterexamples(self):
        for denominator in (10, 100, 1000):
            e = F(1, denominator)
            # Centered labels [-1,1], designs [-e,e] and [-2e,2e], lambda=e^2.
            wa, wb = 1 / (2 * e), 2 / (5 * e)
            self.assertEqual(abs(wb - wa), 1 / (10 * e))
            self.assertLess(2 * e * e, F(1, denominator))
        for power in (10, 30, 60):
            e = F(1, 1 << power)
            sa, sb = [e, F()], [F(), e]
            pa, pb = mixed(sa, F(1, 10**6)), mixed(sb, F(1, 10**6))
            self.assertGreater(pa[0], pa[1])
            self.assertLess(pb[0], pb[1])
            self.assertFalse(B.argmax_stable(e, e))
        self.assertTrue(B.argmax_stable(F(3, 10), F(1, 10)))
        self.assertFalse(B.argmax_stable(F(2, 10), F(1, 10)))

    def test_11_retained_report_only_and_old_identity_gate(self):
        raw = (Path(__file__).parent / "inputs/COMPARISON.original.json").read_bytes()
        result = observed_hidden_bound(raw)
        self.assertEqual(result["shape"], [51200, 32])
        self.assertEqual(result["changed_words"], 642030)
        self.assertFalse(result["downstream_ridge_or_utility_numeric_bound_available"])
        self.assertFalse(result["original_exact_hash_gate_replaced"])
        self.assertFalse(result["raw_arrays_read_by_this_reader"])
        self.assertEqual(result["extra_model_forwards"], 0)
        with self.assertRaises(ValueError):
            observed_hidden_bound(raw + b"\n")
        print(json.dumps({"observed_hidden_bound": result,
                          "fixed_2x2_closed_form_evaluations": CLOSED_FORM_SYSTEMS,
                          "new_model_forwards": 0, "scientific_fits": 0},
                         sort_keys=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
