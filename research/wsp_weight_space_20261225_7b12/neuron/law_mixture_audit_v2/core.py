"""Exact saved-distribution law mixing; no model, policy search or DP."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations

ALPHA, GAMMA, COST = F(19, 20), F(1, 4), F(1, 100)
COUNTS = Counter()
MAX_BITS = 65536


def checked(x):
    if type(x) is not F or max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError('bounded exact scalar exceeded')
    return x


def affine(a, b, theta):
    return checked(a + b * theta)


def mix(left, right, theta):
    """theta weights left; both full root distributions use the same theta."""
    COUNTS['saved_distribution_mix_calls'] += 1
    if not F(0) <= theta <= F(1): raise ValueError('mixture parameter outside [0,1]')
    distribution = {}
    for source, weight in [(left[0], theta), (right[0], 1 - theta)]:
        for reward, mass in source.items():
            distribution[reward] = checked(distribution.get(reward, F(0)) + weight * mass)
    distribution = {r: p for r, p in distribution.items() if p}
    if sum(distribution.values(), F(0)) != 1: raise ValueError('root PMF not normalized')
    return distribution, checked(theta * left[1] + (1 - theta) * right[1])


def model(learned, independent):
    COUNTS['affine_models_built'] += 1
    for pmf, calls in (learned, independent):
        if not pmf or sum(pmf.values(), F(0)) != 1 or any(p <= 0 for p in pmf.values()):
            raise ValueError('invalid exact saved root PMF')
        if not F(1) <= calls <= F(7): raise ValueError('call expectation outside old source bound')
    means = [checked(sum((r * p for r, p in pmf.items()), F(0))) for pmf, _ in (independent, learned)]
    knots = sorted({-r for r in learned[0]} | {-r for r in independent[0]})
    if len(knots) > 8: raise ValueError('frozen support closure exceeded')
    lines = []
    for eta in knots:
        values = [checked(eta + sum((p * max(-r - eta, F(0)) for r, p in pmf.items()), F(0)) / (1 - ALPHA))
                  for pmf, _ in (independent, learned)]
        lines.append({'eta': eta, 'a': values[0], 'b': checked(values[1] - values[0])})
    return {'mean': (means[0], checked(means[1] - means[0])),
            'calls': (independent[1], checked(learned[1] - independent[1])), 'risk_lines': lines}


def value(m, theta):
    COUNTS['affine_model_queries'] += 1
    COUNTS['risk_line_scalar_evaluations'] += len(m['risk_lines'])
    mean, calls = affine(*m['mean'], theta), affine(*m['calls'], theta)
    risk = min(affine(row['a'], row['b'], theta) for row in m['risk_lines'])
    return {'mean': mean, 'CVaR': risk, 'calls': calls, 'J': checked(mean - GAMMA * risk - COST * calls)}


def tail_fill(pmf, calls):
    """Independent upper-loss-tail fill, including fractional boundary atoms."""
    COUNTS['independent_tail_fills'] += 1
    remaining, total = 1 - ALPHA, F(0)
    for reward, mass in sorted(pmf.items()):
        take = min(mass, remaining)
        total = checked(total - reward * take)
        remaining = checked(remaining - take)
        if not remaining: break
    if remaining: raise ValueError('incomplete loss tail')
    mean = checked(sum((r * p for r, p in pmf.items()), F(0)))
    risk = checked(total / (1 - ALPHA))
    return {'mean': mean, 'CVaR': risk, 'calls': calls, 'J': checked(mean - GAMMA * risk - COST * calls)}


def partition(models):
    """Keep all within-model pair intersections, including non-active ones."""
    points = {F(0), F(1)}
    for m in models.values():
        for x, y in combinations(m['risk_lines'], 2):
            COUNTS['line_pairs_checked'] += 1
            if x['b'] == y['b']: continue
            theta = checked((y['a'] - x['a']) / (x['b'] - y['b']))
            if 0 < theta < 1: points.add(theta)
    if len(points) > 114: raise ValueError('frozen partition bound exceeded')
    return sorted(points)


def metric_lines(m, theta):
    COUNTS['piecewise_metric_line_queries'] += 1
    COUNTS['risk_line_scalar_evaluations'] += len(m['risk_lines'])
    active = min(m['risk_lines'], key=lambda row: (affine(row['a'], row['b'], theta), row['eta']))
    a, b = m['mean']; c, d = m['calls']; e, f = active['a'], active['b']
    return {'mean': (a, b), 'CVaR': (e, f), 'calls': (c, d),
            'J': (checked(a - GAMMA * e - COST * c), checked(b - GAMMA * f - COST * d))}


def intersection(lo, hi, inequalities):
    """Intersect a+b*theta>=0 (strict when flagged), retaining endpoint flags."""
    open_lo = open_hi = False
    for a, b, strict in inequalities:
        if not b:
            if a < 0 or (strict and not a): return None
            continue
        root = checked(-a / b)
        if b > 0:
            if root > lo: lo, open_lo = root, strict
            elif root == lo: open_lo |= strict
        else:
            if root < hi: hi, open_hi = root, strict
            elif root == hi: open_hi |= strict
    if lo > hi or (lo == hi and (open_lo or open_hi)): return None
    return {'lo': lo, 'hi': hi, 'open_lo': open_lo, 'open_hi': open_hi}


def union(intervals):
    rows = sorted(intervals, key=lambda r: (r['lo'], r['open_lo'], r['hi']))
    output = []
    for row in rows:
        row = dict(row)
        if not output or row['lo'] > output[-1]['hi'] or (row['lo'] == output[-1]['hi'] and row['open_lo'] and output[-1]['open_hi']):
            output.append(row); continue
        old = output[-1]
        if row['lo'] == old['lo']: old['open_lo'] &= row['open_lo']
        if row['hi'] > old['hi']: old['hi'], old['open_hi'] = row['hi'], row['open_hi']
        elif row['hi'] == old['hi']: old['open_hi'] &= row['open_hi']
    return output


def compare(candidate, parent, points):
    COUNTS['complete_relative_envelope_comparisons'] += 1
    records = []
    for theta in points:
        c, p = value(candidate, theta), value(parent, theta)
        records.append({'theta': theta, 'delta': {key: checked(c[key] - p[key]) for key in c}})
    ranges = {}
    for key in ('mean', 'CVaR', 'calls', 'J'):
        low = min(records, key=lambda row: (row['delta'][key], row['theta']))
        high = max(records, key=lambda row: (row['delta'][key], -row['theta']))
        ranges[key] = {'minimum': {'theta': low['theta'], 'value': low['delta'][key]},
                       'maximum': {'theta': high['theta'], 'value': high['delta'][key]}}
    feasible, positive_j, zeros = [], [], set()
    for lo, hi in zip(points, points[1:]):
        midpoint = checked((lo + hi) / 2)
        c, p = metric_lines(candidate, midpoint), metric_lines(parent, midpoint)
        delta = {key: (checked(c[key][0] - p[key][0]), checked(c[key][1] - p[key][1])) for key in c}
        inequalities = [(a * sign, b * sign, key == 'J')
                        for key, sign in [('mean', 1), ('CVaR', -1), ('calls', -1), ('J', 1)]
                        for a, b in [delta[key]]]
        valid = intersection(lo, hi, inequalities)
        if valid: feasible.append(valid)
        valid = intersection(lo, hi, [(*delta['J'], True)])
        if valid: positive_j.append(valid)
        a, b = delta['J']
        if b:
            zero = checked(-a / b)
            if lo <= zero <= hi: zeros.add(zero)
    four = (ranges['mean']['minimum']['value'] >= 0 and ranges['CVaR']['maximum']['value'] <= 0 and
            ranges['calls']['maximum']['value'] <= 0 and ranges['J']['minimum']['value'] > 0)
    return {'ranges': ranges, 'all_theta_four_budgets': four,
            'four_budget_intervals': union(feasible), 'strict_J_positive_intervals': union(positive_j),
            'J_isolated_roots': sorted(zeros),
            'root_note': 'identically zero segments are not listed as isolated roots'}


def threshold(pmf, eta):
    COUNTS['common_threshold_corner_checks'] += 1
    above = checked(sum((p for r, p in pmf.items() if -r > eta), F(0)))
    at_or_above = checked(sum((p for r, p in pmf.items() if -r >= eta), F(0)))
    return {'eta': eta, 'P_loss_gt_eta': above, 'P_loss_ge_eta': at_or_above,
            'CVaR_minimizing_threshold': above <= 1 - ALPHA <= at_or_above}
