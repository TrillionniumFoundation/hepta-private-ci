"""Exact outward F64 bounds; original real domain is never silently tightened."""
import math
from fractions import Fraction as F


def directed(value, upward, count):
    value = F(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('finite directed F64 endpoint required')
    exact = F.from_float(result)
    if (upward and exact < value) or (not upward and exact > value):
        result = math.nextafter(result, math.inf if upward else -math.inf)
        count['directed_F64_neighbor_steps'] = count.get('directed_F64_neighbor_steps', 0) + 1
    exact = F.from_float(result)
    if not math.isfinite(result) or not (exact >= value if upward else exact <= value):
        raise ValueError('outward endpoint relation failed')
    count['directed_F64_endpoints'] = count.get('directed_F64_endpoints', 0) + 1
    return result


def sqrt_up(value, count):
    value = F(value)
    if value < 0:
        raise ValueError('nonnegative radius square required')
    y = math.sqrt(float(value))
    if not math.isfinite(y):
        raise ValueError('finite radius required')
    for _ in range(8):
        square = F.from_float(y)**2
        count['radius_bound_exact_squares'] = count.get('radius_bound_exact_squares', 0) + 1
        if square < value:
            y = math.nextafter(y, math.inf)
            continue
        prior = math.nextafter(y, -math.inf)
        if prior < 0:
            if value != 0 or y != 0:
                raise ValueError('zero radius boundary')
            return y
        prior_square = F.from_float(prior)**2
        count['radius_bound_exact_squares'] += 1
        if prior_square < value:
            return y
        y = prior
    raise ValueError('bounded exact square-root adjacency correction exhausted')


def make(compiled, count):
    parent, eta = compiled['parent_exact'], compiled['halfside']
    fixed = [F.from_float(float(x)) for x in compiled['theta0'][147:]]
    distance = sum(((x-y)**2 for x, y in zip(fixed, parent[147:])), F(0))
    count['fixed_B_radius_squared_terms'] = 49
    radius2 = F(16) - distance
    if radius2 < 0:
        raise ValueError('original fixed B alone exceeds original full196 R4')
    lower = [directed(p-eta, False, count) for p in parent[:147]]
    upper = [directed(p+eta, True, count) for p in parent[:147]]
    radius = sqrt_up(radius2, count)
    return dict(lower=lower, upper=upper, radius=radius, radius2=radius2,
                fixed_B_distance_squared=distance, eta=eta, parent=parent[:147])
