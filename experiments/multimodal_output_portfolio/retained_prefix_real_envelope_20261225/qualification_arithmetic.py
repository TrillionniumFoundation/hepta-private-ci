"""Frozen independent exp/log and bounded-simplex comparisons."""
from fractions import Fraction as F
from interval_core import Interval, point
from oracle_arithmetic import exp_oracle, log_oracle, simplex_vertices
from simplex_lp import maximize

EXP_CASES = (F(0),)+tuple(sign*x for x in (F(1, 16), F(1, 2), F(1), F(2), F(4), F(8), F(16)) for sign in (-1, 1))
LOG_CASES = tuple((x, 0) for x in (F(1, 2), F(3, 4), F(1), F(5, 4), F(3, 2), F(2)))+tuple((F(3, 2), k) for k in (-1024, -100, -3, 7, 100, 1024))
LP_CASES = (
 ((0, 1), (0, 0), (1, 1)),
 ((2, 1), (F(1, 4), F(1, 4)), (F(3, 4), F(3, 4))),
 ((3, 2, 1), (0, 0, 0), (1, 1, 1)),
 ((1, 1, 1), (0, 0, 0), (1, 1, 1)),
 ((-3, -1, -2), (0, 0, 0), (1, 1, 1)),
 ((3, 1, 2), (F(1, 5),)*3, (F(1, 2),)*3),
 ((F(1, 3), F(1, 7), -2), (F(1, 2), F(1, 4), F(1, 4)), (F(1, 2), F(1, 4), F(1, 4))),
 ((0, 5, 2), (0, F(1, 4), 0), (F(1, 4), F(3, 4), F(1, 2))))


def overlap(a, b):
    return max(a.lo, b.lo) <= min(a.hi, b.hi)


def check(engine, store):
    rows = []
    for index, value in enumerate(EXP_CASES):
        store.event('oracle_case_started', family='exp', index=index, argument=value)
        actual = engine.exp_point(value)
        store.event('primary_arithmetic_returned', family='exp', index=index, actual=actual)
        oracle = exp_oracle(value)
        row = {'family': 'exp', 'index': index, 'argument': value, 'actual': actual, 'oracle': oracle}
        store.event('oracle_case_returned', **row)
        assert overlap(actual, oracle)
        assert actual.hi-actual.lo <= F(1, 2**70)*max(F(1), oracle.hi)
        rows.append(row)
    for index, sign in enumerate((-1, 1)):
        value = F(sign*512)
        oracle = Interval(F(1, 3**512), F(1, 2**512)) if sign < 0 else Interval(F(2**512), F(3**512))
        actual = engine.exp_point(value)
        row = {'family': 'exp_domain_endpoint', 'index': index, 'argument': value,
               'actual': actual, 'independent_coarse_oracle': oracle}
        store.event('oracle_case_returned', **row)
        assert overlap(actual, oracle)
        rows.append(row)
    for index, (m, power) in enumerate(LOG_CASES):
        value = m*(F(2)**power)
        store.event('oracle_case_started', family='log', index=index, argument=value)
        actual = engine.log_point(value)
        store.event('primary_arithmetic_returned', family='log', index=index, actual=actual)
        oracle = log_oracle(m, power)
        row = {'family': 'log', 'index': index, 'argument': value, 'actual': actual, 'oracle': oracle}
        store.event('oracle_case_returned', **row)
        assert overlap(actual, oracle)
        assert actual.hi-actual.lo <= F(1, 2**70)*(1+abs(oracle.lo)+abs(oracle.hi))
        rows.append(row)
    for index, raw in enumerate(LP_CASES):
        args = tuple(tuple(F(x) for x in row) for row in raw)
        store.event('oracle_case_started', family='simplex', index=index, arguments=args)
        actual = maximize(*args)
        store.event('primary_arithmetic_returned', family='simplex', index=index, actual=actual)
        oracle = simplex_vertices(*args)
        row = {'family': 'simplex', 'index': index, 'actual': actual, 'oracle': oracle}
        store.event('oracle_case_returned', **row)
        assert actual['maximum'] == oracle['maximum']
        assert sum(actual['probabilities']) == 1
        rows.append(row)
    store.save_json('qualification/arithmetic.json', rows)
    return {'exp_direct_series': len(EXP_CASES), 'exp_domain_endpoints': 2,
            'log': len(LOG_CASES), 'simplex': len(LP_CASES)}
