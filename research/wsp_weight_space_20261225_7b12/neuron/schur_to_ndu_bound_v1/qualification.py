"""Fixed exact algebra fixtures; not actual-model or environment evaluation."""
from fractions import Fraction as F
import bound_core as C


def run():
    H = [[F(1), F(0)], [F(0), F(4)]]
    L, pivots = C.lower_bound_factor(H, F(1, 2))
    C.verify_factor(H, F(1, 2), L, pivots)
    rejected = 0
    for invalid in [[[F(0), F(0)], [F(0), F(0)]],
                    [[F(1), F(2)], [F(2), F(1)]],
                    [[F(1), F(0)], [F(1), F(4)]]]:
        try:
            C.lower_bound_factor(invalid, F(1, 2))
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('invalid lower certificate accepted')
    D = [[F(1), F(2)], [F(-3), F(1)], [F(0), F(0)], [F(1), F(0)]]
    e = C.energies(D, H)
    assert e == [F(17), F(13), F(0), F(1)]
    features = [[F(0), F(0)], [F(1, 8), F(1)], [F(1), F(0)],
                [F(0), F(1)], [F(-1, 2), F(1, 3)]]
    for h in features:
        leverage = h[0] ** 2 + h[1] ** 2 / 4
        errors = [sum((a * b for a, b in zip(row, h)), F(0)) for row in D]
        assert all(error ** 2 <= energy * leverage for error, energy in zip(errors, e))
        assert sum((x * x for x in errors), F(0)) <= sum(e, F(0)) * leverage
    h = features[1]
    assert (D[0][0] * h[0] + D[0][1] * h[1]) ** 2 == e[0] * (h[0] ** 2 + h[1] ** 2 / 4)
    for value in [F(0), F(1, 2), F(1), F(2), F(7, 9)]:
        upper = C.sqrt_ceil(value)
        assert upper * upper >= value
    epsilon = F(1, 4096)
    calibration_row_MSE = epsilon ** 2 / 2
    assert calibration_row_MSE < F(1, 10**6)
    assert F(1) > 1000000 * calibration_row_MSE

    def clip(x):
        return min(F(2), max(F(-2), x))

    betas = [F(1, 2), F(0), F(1, 4)]
    instant = [F(-1, 8), F(1, 4), F(0)]
    noise = [F(1, 64), F(-1, 32), F(1, 128)]
    grid = [F(-2), F(-1, 2), F(0), F(1, 2), F(2)]
    recursive_checks = 0
    for first in grid:
        for second in grid:
            u, v, bound = first, second, abs(first - second)
            for t in range(2, -1, -1):
                clean_u = clip(u + betas[t] * max(u, 0) + instant[t])
                clean_v = clip(v + betas[t] * max(v, 0) + instant[t])
                assert abs(clean_u - clean_v) <= (1 + betas[t]) * abs(u - v)
                assert (clean_u <= clean_v) if u <= v else (clean_u >= clean_v)
                u = clean_u
                v = clip(v + betas[t] * max(v, 0) + instant[t] + noise[t])
                bound = abs(noise[t]) + (1 + betas[t]) * bound
                assert abs(u - v) <= bound
                recursive_checks += 1
    # One true-Q greedy regret fixture and one uncalibrated-score counterexample.
    true = [F(0), F(1, 2), F(1)]
    perturb = [F(1, 2), F(1, 2), F(-1, 2)]
    selected = max(range(3), key=lambda a: (true[a] + perturb[a], -a))
    assert max(true) - true[selected] <= 2 * max(map(abs, perturb))
    assert max(range(2), key=lambda a: ([F(0), epsilon][a], -a)) == 1
    assert max(range(2), key=lambda a: ([F(0), -epsilon][a], -a)) == 0
    assert 2 * epsilon < F(1, 1000)  # A score change this small can lose true reward 1.

    couplings = [
        [(F(0), F(0), 1, 1, F(1))],
        [(F(0), F(1), 2, 1, F(1))],
        [(F(0), F(-1), 1, 1, F(1, 100)), (F(0), F(0), 1, 1, F(99, 100))],
        [(F(-1), F(1), 2, 1, F(1, 40)), (F(0), F(0), 1, 1, F(39, 40))],
    ]
    for index, rows in enumerate(couplings):
        left, right = {}, {}
        mean0 = mean1 = calls0 = calls1 = eR = eN = F(0)
        for r, s, n, m, probability in rows:
            left[r] = left.get(r, F(0)) + probability
            right[s] = right.get(s, F(0)) + probability
            mean0 += r * probability; mean1 += s * probability
            calls0 += n * probability; calls1 += m * probability
            eR += abs(r - s) * probability; eN += abs(n - m) * probability
        risk0, risk1 = C.risk(left), C.risk(right)
        assert abs(risk0 - risk1) <= 20 * eR
        J0, J1 = mean0 - risk0 / 4 - calls0 / 100, mean1 - risk1 / 4 - calls1 / 100
        assert abs(J0 - J1) <= 6 * eR + eN / 100
        if index == 2:
            assert abs(risk0 - risk1) == 20 * eR
    return {'passed': True, 'exact_SPD_fixture': 1, 'invalid_factor_fixtures_rejected': rejected,
            'Cauchy_feature_rows': len(features), 'exact_row_equalities': 1,
            'sqrt_enclosure_fixtures': 5, 'small_MSE_large_OOD_error_fixture': 1,
            'finite_recursive_scalar_inequalities': recursive_checks,
            'true_Q_regret_fixture': 1, 'uncalibrated_score_flip_fixture': 1,
            'finite_coupling_CVaR_J_fixtures': len(couplings),
            'actual_Actor_model_environment_DP_gradient_calls': [0] * 5,
            'counter_scope': 'Synthetic exact scalar/matrix work only; not a deployed NDU implementation.',
            'counters': dict(C.COUNTS)}
