"""Fixed algebra controls; no retained experiment input, optimizer or network."""
from fractions import Fraction as Q
import json
import time

import safe_algebra as s


def run():
    started = time.perf_counter()
    checks = []
    hidden = (Q(1, 2),) + (Q(0),)*47
    theta = ((Q(2),)+(Q(0),)*47+(Q(-1, 4),),
             (Q(-1),)+(Q(0),)*47+(Q(1, 8),),
             (Q(0),)*48+(Q(1, 16),))
    affine = s.exact_affine(hidden, theta)
    observed = (Q(0), Q(3, 4), Q(-3, 8), Q(1, 16), Q(1, 4), Q(-1, 4))
    assert affine == observed[1:4]
    checks.append('affine_bias_and_row_mapping')
    zero = (Q(0),)*6
    assert s.fixed_dominates(zero, 0, 4) and s.fixed_dominates(zero, 4, 5)
    assert s.comparison(hidden, affine, zero, 0, 4, s.DELTA) is None
    try:
        s.comparison(hidden, affine, zero, 5, 4, s.DELTA)
    except ValueError:
        pass
    else:
        raise AssertionError('wrong immutable tie must be rejected')
    checks.append('immutable_lex_ties_not_fake_positive_margins')
    displacement = tuple(Q((j % 7)-3, 2**22) for j in range(147))
    new_theta = tuple(tuple(theta[a][j]+displacement[49*a+j] for j in range(49)) for a in range(3))
    changed = s.exact_affine(hidden, new_theta)
    for winner, opponent in ((1, 2), (2, 1), (1, 4), (5, 3), (0, 2)):
        coefficients, rhs = s.comparison(hidden, affine, observed, winner, opponent, s.DELTA)
        lhs = sum(value*displacement[index] for index, value in coefficients.items())
        count = int(winner in s.Q_ACTIONS)+int(opponent in s.Q_ACTIONS)
        gap = s.score(winner, changed, observed)-s.score(opponent, changed, observed)
        assert rhs-lhs == gap-s.DELTA-count*s.EPSILON
    checks.append('all_Q_fixed_comparison_directions_exact')
    for value in (Q(1, 3), Q(-1, 3), Q(0), Q(1, 2**20), Q(2**20+1, 3)):
        down = s.float_down(value)
        assert Q.from_float(down) <= value
    checks.append('one_sided_RHS_rounding')
    assert s.terminal_difference((Q(2, 5), Q(3, 5)), 4, 5) == (Q(-2, 5), Q(2, 5))
    assert s.terminal_difference((Q(2, 5), Q(3, 5)), 5, 5) == (Q(0), Q(0))
    checks.append('common_terminal_posterior_sign_and_identity')
    node = {'baseline': 1, 'legal': [True, True, True, False, True, True], 'endpoint': (Q(3, 4), Q(3, 4))}
    values = {0:(Q(0),Q(0)),1:(Q(1, 8),Q(1, 4)),2:(Q(1, 2),Q(1, 2)),4:(Q(-1, 2),Q(-1, 2)),5:(Q(1, 2),Q(1, 2))}
    advantages = s.advantage_bounds(node, values, values[1])
    assert advantages[1] == (0,0) and s.safe_actions(node, advantages) == (1,2,5)
    checks.append('baseline_identity_and_unsafe_interval_exclusion')
    # Score constraints may allow multiple safe winners. Every possible safe
    # ordering below still excludes all unsafe actions from the native argmax.
    for a1,a2,a5 in ((1,2,3),(3,1,2),(2,3,1)):
        scores = (Q(-1),Q(a1),Q(a2),Q(0),Q(-2),Q(a5))
        chosen = s.legal_argmax(scores,node['legal'])
        assert chosen in s.safe_actions(node, advantages)
    checks.append('safe_actions_can_reorder_without_unsafe_argmax')
    return {'status':'PASS','checks':checks,'check_count':len(checks),
            'actual_model_calls':0,'actual_data_reads':0,'optimizer_calls':0,'new_draws':0,
            'wall_seconds':time.perf_counter()-started}


if __name__ == '__main__':
    print(json.dumps(run(),sort_keys=True))
