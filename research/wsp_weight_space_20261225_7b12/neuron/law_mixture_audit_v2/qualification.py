"""Predeclared small exact counterexample and interval endpoint cases."""
from fractions import Fraction as F
import core


def run():
    # Both endpoint laws pass all four gates against the same parent, yet the
    # mixed candidate has larger CVaR. The endpoint call saving makes J strict.
    parent = ({F(-1): F(1)}, F(2))
    learned = ({F(-1): F(1)}, F(1))
    independent = ({F(-2): F(1, 40), F(0): F(39, 40)}, F(1))
    p, c = core.model(parent, parent), core.model(learned, independent)
    points = core.partition({'parent': p, 'candidate': c})
    assert points == [F(0), F(1, 39), F(1, 19), F(1)]
    for theta in [F(0), F(1, 39), F(1, 2), F(1)]:
        assert core.value(c, theta) == core.tail_fill(*core.mix(learned, independent, theta))
    comparison = core.compare(c, p, points)
    assert comparison['ranges']['CVaR']['maximum'] == {'theta': F(1, 39), 'value': F(19, 39)}
    assert comparison['four_budget_intervals'] == [
        {'lo': F(0), 'hi': F(0), 'open_lo': False, 'open_hi': False},
        {'lo': F(1), 'hi': F(1), 'open_lo': False, 'open_hi': False}]
    assert core.value(c, F(1, 2))['CVaR'] == F(5, 4)
    assert not comparison['all_theta_four_budgets']
    tied = {F(-1): F(1, 20), F(0): F(19, 20)}
    assert core.threshold(tied, F(0))['CVaR_minimizing_threshold']
    assert core.threshold(tied, F(1))['CVaR_minimizing_threshold']
    assert core.tail_fill(tied, F(1))['CVaR'] == 1
    assert core.intersection(F(0), F(1), [(F(-1, 2), F(1), True)]) == {
        'lo': F(1, 2), 'hi': F(1), 'open_lo': True, 'open_hi': False}
    assert core.intersection(F(0), F(1), [(F(-1, 2), F(1), False), (F(1, 2), F(-1), False)]) == {
        'lo': F(1, 2), 'hi': F(1, 2), 'open_lo': False, 'open_hi': False}
    assert core.intersection(F(0), F(1), [(F(-1, 2), F(1), True), (F(1, 2), F(-1), False)]) is None
    intervals = [{'lo': F(0), 'hi': F(1, 2), 'open_lo': False, 'open_hi': True},
                 {'lo': F(1, 2), 'hi': F(1), 'open_lo': True, 'open_hi': False}]
    assert len(core.union(intervals)) == 2
    intervals[0]['open_hi'] = False
    assert core.union(intervals) == [{'lo': F(0), 'hi': F(1), 'open_lo': False, 'open_hi': False}]
    return {'passed': True, 'counterexample_fixtures': 1, 'counterexample_tail_queries': 4,
            'quantile_tie_fixture': 1, 'strict_interval_cases': 5,
            'counterexample_midpoint_CVaR': [5, 4], 'counterexample_maximum_CVaR': [58, 39],
            'counterexample_maximizer_theta': [1, 39], 'counters': dict(core.COUNTS)}
