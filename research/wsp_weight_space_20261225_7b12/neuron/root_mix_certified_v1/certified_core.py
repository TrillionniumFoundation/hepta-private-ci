"""Exact integer feasible sets for a fixed outward PMF mixture evaluator."""
from itertools import product


def ceil_div(a, b):
    assert type(a) is int and type(b) is int and b != 0
    return -((-a)//b)


def interpolate(a, b, k, denominator, upper):
    assert all(type(x) is int for x in (a,b,k,denominator))
    assert 0 <= k <= denominator and denominator > 0
    numerator = (denominator-k)*a+k*b
    return ceil_div(numerator,denominator) if upper else numerator//denominator


def box(model, k, denominator):
    out = {}
    for metric in ('mean','calls'):
        out[metric] = [interpolate(model['safe'][metric][j],model['global'][metric][j],
                                  k,denominator,bool(j)) for j in (0,1)]
    out['CVaR'] = [min(interpolate(line['safe'][j],line['global'][j],k,denominator,bool(j))
                        for line in model['risk_lines']) for j in (0,1)]
    assert all(a <= b for a,b in out.values())
    return out


def hard_pass(model, k, denominator):
    v, p = box(model,k,denominator), model['parent']
    return v['mean'][0] >= p['mean'][1] and v['CVaR'][1] <= p['CVaR'][0] and v['calls'][1] <= p['calls'][0]


def integer_intersection(constraints, denominator):
    """All a*k<=b with integer k in [0,denominator], including equalities."""
    low, high = 0, denominator
    reason = None
    for index, (a,b) in enumerate(constraints):
        assert type(a) is int and type(b) is int
        if a > 0:
            high = min(high,b//a)
        elif a < 0:
            low = max(low,ceil_div(b,a))
        elif b < 0:
            reason = {'constant_infeasible_index':index}
    if reason is not None or low > high:
        return None
    assert all(a*low <= b and a*high <= b for a,b in constraints)
    return [low,high]


def feasible_sets(models, denominator):
    assert len(models) == 2 and type(denominator) is int and denominator > 0
    common = []
    for m in models:
        a,b = m['safe']['mean'][0], m['global']['mean'][0]
        common.append((a-b,denominator*(a-m['parent']['mean'][1])))
        a,b = m['safe']['calls'][1], m['global']['calls'][1]
        common.append((b-a,denominator*(m['parent']['calls'][0]-a)))
    out = []
    for indices in product(*(range(len(m['risk_lines'])) for m in models)):
        constraints = list(common)
        for m,index in zip(models,indices):
            line = m['risk_lines'][index]
            a,b = line['safe'][1],line['global'][1]
            constraints.append((b-a,denominator*(m['parent']['CVaR'][0]-a)))
        bounds = integer_intersection(constraints,denominator)
        out.append({'threshold_indices':list(indices),'bounds':bounds,
                    'constraints':[[a,b] for a,b in constraints]})
    return out


def uniform_mean_margin(models, segments, denominator):
    """Strict mean improvement implies strict research-J improvement here.

    This statement assumes nonnegative gamma/c, zero research edit charge,
    and the already enforced nonincreasing risk/call interval budgets.
    """
    bounds = [s['bounds'] for s in segments if s['bounds'] is not None]
    if not bounds:
        return None
    return [min(box(m,k,denominator)['mean'][0]-m['parent']['mean'][1]
                for bound in bounds for k in bound) for m in models]
