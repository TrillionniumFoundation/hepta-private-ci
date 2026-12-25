"""Independent finite stopping/fee identities, without any physical model."""
from fractions import Fraction as F
from interval_core import Interval
from model_contract import ETA, PRICE
from envelope import mix_lower
from oracle_arithmetic import exp_oracle


def add(a, b):
    return Interval(a.lo+b.lo, a.hi+b.hi)


def multiply_positive(a, b):
    if a.lo < 0 or b.lo < 0:
        raise ValueError('Oracle multiplication requires nonnegative intervals')
    return Interval(a.lo*b.lo, a.hi*b.hi)


def scale_positive(a, weight):
    return Interval(a.lo*weight, a.hi*weight)


def constant_head_oracle(row, store):
    e = exp_oracle(F(-2))
    moment = multiply_positive(e, scale_positive(add(Interval(F(9), F(9)), e), F(1, 10)))
    fees = tuple(exp_oracle(ETA*PRICE*units) for units in (4, 22, 40))
    conditional = add(scale_positive(fees[1], F(1, 3)), scale_positive(fees[2], F(2, 3)))
    full_fee = add(scale_positive(fees[0], F(1, 3)), scale_positive(conditional, F(2, 3)))
    expected = multiply_positive(moment, full_fee)
    actual = row['dynamic_moment_lower']
    result = {'constant_head_moment': moment, 'cumulative_fee_factors': fees,
              'exact_actor_stop_probability': F(1, 3), 'independent_dynamic_interval': expected,
              'actual_lower': actual}
    store.event('constant_head_fee_oracle_returned', **result)
    store.save_json('qualification/constant_head_fee_oracle.json', result)
    assert actual <= expected.hi
    assert expected.lo-actual <= F(1, 2**60)
    return result


def check(store):
    cases = (
        (F(1, 16), F(7, 8), F(1, 16), F(7, 8), (F(1), F(2), F(3))),
        (F(1, 16), F(7, 8), F(1, 16), F(7, 8), (F(3), F(2), F(1))),
        (F(1, 3), F(1, 3), F(1, 3), F(1, 3), (F(2), F(2), F(2))),
        (F(1, 4), F(1, 2), F(1, 5), F(3, 5), (F(7, 9), F(3, 2), F(1, 10))),
        (F(1, 4), F(1, 2), F(1, 5), F(3, 5), (F(1, 10), F(1, 20), F(1, 30))),
        (F(1, 8), F(3, 4), F(1, 4), F(1, 4), (F(1, 2), F(4), F(1, 2))))
    rows = []
    for index, (a, b, c, d, paid) in enumerate(cases):
        continuation, middle = mix_lower(Interval(c, d), paid[1], paid[2])
        actual, roots = mix_lower(Interval(a, b), paid[0], continuation)
        vertices = tuple(q*paid[0]+(1-q)*(r*paid[1]+(1-r)*paid[2])
                         for q in (a, b) for r in (c, d))
        row = {'index': index, 'stop_boxes': ((a, b), (c, d)), 'paid_terminal': paid,
               'intermediate': middle, 'root_endpoints': roots, 'all_four_vertices': vertices,
               'actual': actual, 'oracle': min(vertices)}
        store.event('stopping_oracle_returned', **row)
        assert actual == min(vertices)
        rows.append(row)
    store.save_json('qualification/stopping_vertices.json', rows)
    return {'stopping_endpoint_cases': len(rows), 'constant_head_fee_case': 1}
