"""Fixed linear-box/secant fixtures; no original network or sigmoid evaluation."""
from fractions import Fraction as F
from itertools import product
import box_core as C


def run():
    fixtures = [
        [[F(0), F(0)]] * 4,
        [[F(1), F(0)], [F(1), F(0)], [F(0), F(1)], [F(2), F(0)]],
        [[F(-1), F(0)], [F(0), F(-1)], [F(1), F(1)], [F(2), F(0)]],
        [[F(1, 3), F(-1, 2)], [F(-2, 3), F(1, 4)], [F(0), F(1, 2)], [F(1, 2), F(-1, 3)]],
    ]
    checked_pairs = checked_rows = checked_points = 0
    for index, delta in enumerate(fixtures):
        norms = [sum(map(abs, row), F(0)) for row in delta]
        u = [x + 1 for x in norms]
        old = max(*u[:3], u[3] / 2)
        cert = C.certify(delta, u, old)
        for row, bound in zip(delta, cert['row_L1']):
            corner = [F(1 if x > 0 else -1 if x < 0 else 0) for x in row]
            assert sum((x * h for x, h in zip(row, corner)), F(0)) == bound
            checked_rows += 1
        for h in product([F(-1), F(1)], repeat=2):
            errors = [sum((x * y for x, y in zip(row, h)), F(0)) for row in delta]
            for kappa in [F(0), F(1, 4), F(1, 2)]:
                terminal = kappa * errors[3]
                assert abs(terminal) <= 2  # These fixed relaxed fixtures obey saturation too.
                scores = [F(0), *errors[:3], -terminal, terminal]
                assert all(abs(x) <= bound for x, bound in zip(scores, cert['per_action_score_upper']))
                for row in cert['action_pairs'].values():
                    assert abs(scores[row['a']] - scores[row['b']]) <= row['bound']
                    checked_pairs += 1
                checked_points += 1
        if index == 1:
            assert cert['action_pairs']['1:2']['bound'] == 0
            assert cert['action_pairs']['1:5']['bound'] == 1
            assert cert['action_pairs']['1:5']['bound'] < cert['per_action_score_upper'][1] + cert['per_action_score_upper'][5]
    for value in [F(0), F(1, 2), F(1), F(2), F(7, 9)]:
        upper = C.root_upper(value)
        assert upper * upper >= value
    assert checked_rows == 16 and checked_points == 48 and checked_pairs == 720
    return {'passed': True, 'fixed_four_row_fixtures': 4, 'individual_row_tightness_checks': checked_rows,
            'common_h_secant_points': checked_points, 'action_pair_inequalities': checked_pairs,
            'direct_equal_continuation_difference_fixture': 1, 'strict_mixed_pair_improvement_fixture': 1,
            'Q80_root_fixtures': 5, 'actual_sigmoid_calls': 0,
            'actual_model_Actor_DP_gradient_world_calls': [0] * 5,
            'scope': 'Exact expanded box/secant relation only; not actual sigmoid attainability or all-row simultaneous extrema.',
            'counters': dict(C.COUNTS)}
