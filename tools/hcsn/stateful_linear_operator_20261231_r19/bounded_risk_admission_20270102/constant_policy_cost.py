"""Original count-potential and active-energy cost for fixed bounded controls.

The policy is deterministic and constant per cell while active. The full
reset/refractory clock is retained. Analytic outward intervals, no path
sampling or time stepping, evaluate the existing original cost functional.
"""

from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from count_potential import CountPotential
from outward_decimal import Outward, encode, rational
from bounded_risk_floor import bounded_risk_floor


def _physical_intersection(value, upper):
    lo, hi = max(Decimal(0), value[0]), min(upper, value[1])
    if lo > hi:
        raise ArithmeticError("analytic interval misses a known physical bound")
    return lo, hi


def _intersect(a,b):
    result=max(a[0],b[0]),min(a[1],b[1])
    if result[0]>result[1]:
        raise ArithmeticError("independent analytic enclosures do not intersect")
    return result


def passage_integrals(arithmetic, beta, diffusion, distance, duration):
    """Enclose F(T), E[tau 1(tau<=T)], and integral_0^T F(s) ds."""
    b, d, x, t = map(rational, (beta, diffusion, distance, duration))
    if d <= 0 or x <= 0:
        raise ValueError("positive diffusion and distance required")
    if t <= 0:
        return dict(cdf=arithmetic.zero, truncated_time=arithmetic.zero,
                    integrated_cdf=arithmetic.zero)
    arithmetic.passage_calls += 1
    scale = arithmetic.sqrt(arithmetic.point(4*d*t))
    z = arithmetic.div(arithmetic.point(x-b*t), scale)
    w = arithmetic.div(arithmetic.point(x+b*t), scale)
    a = arithmetic.div(arithmetic.erfc(z), arithmetic.point(2))
    if w[0] >= 8:
        scaled = (arithmetic.erfcx_positive(w[1])[0],
                  arithmetic.erfcx_positive(w[0])[1])
        bterm = arithmetic.div(arithmetic.mul(
            arithmetic.exp(arithmetic.neg(arithmetic.mul(z, z))), scaled),
            arithmetic.point(2))
    else:
        bterm = arithmetic.div(arithmetic.mul(
            arithmetic.exp(arithmetic.point(b*x/d)), arithmetic.erfc(w)),
            arithmetic.point(2))
    cdf = arithmetic.probability(arithmetic.add(a, bterm))
    tf = arithmetic.mul(arithmetic.point(t), cdf)
    if b == 0:
        factor = arithmetic.mul(arithmetic.point(x), arithmetic.sqrt(
            arithmetic.div(arithmetic.point(t),
                           arithmetic.mul(arithmetic.pi, arithmetic.point(d)))))
        first = arithmetic.mul(factor, arithmetic.exp(arithmetic.point(-x*x/(4*d*t))))
        truncated = arithmetic.sub(first, arithmetic.mul(arithmetic.point(x*x/(2*d)), cdf))
    else:
        truncated = arithmetic.mul(arithmetic.point(x/b), arithmetic.sub(a, bterm))
    truncated = _physical_intersection(truncated, tf[1])
    integrated = _physical_intersection(arithmetic.sub(tf, truncated), tf[1])
    if b != 0 and b*b*t/(4*d) <= Fraction(1,100):
        # The true drift remains b. This density ratio encloses all three
        # nonnegative weighted integrals without dividing a cancellation by b.
        zero = passage_integrals(arithmetic,0,d,x,t)
        low = arithmetic.exp(arithmetic.point(b*x/(2*d)-b*b*t/(4*d)))[0]
        high = arithmetic.exp(arithmetic.point(b*x/(2*d)))[1]
        factors=low,high
        cdf=_intersect(cdf,arithmetic.mul(factors,zero['cdf']))
        truncated=_intersect(truncated,arithmetic.mul(factors,zero['truncated_time']))
        integrated=_intersect(integrated,arithmetic.mul(factors,zero['integrated_cdf']))
    return dict(cdf=cdf, truncated_time=truncated, integrated_cdf=integrated)


def active_clock(arithmetic, cell, duration, action):
    """Full future count moments and expected total active clock time."""
    b, d, a, r, coordinate, t, u = [rational(v) for v in (
        cell['beta'], cell['diffusion'], cell['reset'], cell['refractory'],
        cell['coordinate'], duration, action)]
    if d <= 0 or a <= 0 or r <= 0 or t < 0:
        raise ValueError("positive physical coefficients and nonnegative duration required")
    if cell['kind'] == 'active' and coordinate > 0:
        available, x = t, coordinate
    elif cell['kind'] == 'refractory' and 0 <= coordinate < r:
        available, x = max(Fraction(0), t-r+coordinate), a
    else:
        raise ValueError("complete active or refractory state required")
    ratio = available/r
    support = 0 if available == 0 else -(-ratio.numerator//ratio.denominator)
    if support > 8:
        raise ValueError("complete count support exceeds eight future hits")
    mean, second, occupancy = arithmetic.zero, arithmetic.zero, arithmetic.zero
    tails, layers = [], []
    for k in range(1, support+1):
        y = x+(k-1)*a
        upper_time = available-(k-1)*r
        lower_time = max(Fraction(0), available-k*r)
        upper = passage_integrals(arithmetic, b-u, d, y, upper_time)
        lower = passage_integrals(arithmetic, b-u, d, y, lower_time)
        occupied = _physical_intersection(arithmetic.sub(
            upper['integrated_cdf'], lower['integrated_cdf']),
            arithmetic.point(min(r, upper_time))[1])
        occupancy = arithmetic.add(occupancy, occupied)
        mean = arithmetic.add(mean, upper['cdf'])
        second = arithmetic.add(second, arithmetic.mul(arithmetic.point(2*k-1), upper['cdf']))
        tails.append(encode(upper['cdf']))
        layers.append(dict(hit=k, distance_exact=str(y), upper_time_exact=str(upper_time),
                           lower_time_exact=str(lower_time), refractory_occupancy=encode(occupied)))
    active = _physical_intersection(arithmetic.sub(arithmetic.point(available), occupancy),
                                    arithmetic.point(available)[1])
    return dict(mean=mean, second_moment=second, active_time=active,
                available_exact=str(available), support=support,
                count_tails=tails, occupancy_layers=layers)


def evaluate_constant_policy(problem, caps, actions, fees, *, precision=100):
    """Return exact-model outward enclosures for risk and original total cost.

    Count fees are the existing CountPotential.delta, including fixed prior
    counts. Quadratic energy is charged only during actual active periods.
    """
    floor = bounded_risk_floor(problem, caps, precision=precision)
    if type(actions) is not list or len(actions) != len(caps):
        raise ValueError("one deterministic constant action per cell required")
    upper, control = [rational(v) for v in caps], [rational(v) for v in actions]
    if any(abs(u) > cap for u, cap in zip(control, upper)):
        raise ValueError("constant action exceeds the original actuator cap")
    if type(fees) is not dict or set(fees) != {'hit_costs','pair_costs','prior_counts','temperature'}:
        raise ValueError("complete original count-potential and temperature fields required")
    potential = CountPotential(fees['hit_costs'], fees['pair_costs'],
                               fees['prior_counts'], fees['temperature'])
    if len(potential.prior) != len(control):
        raise ValueError("fee and physical cell dimensions differ")
    transformed = deepcopy(problem)
    for cell, u in zip(transformed['cells'], control):
        cell['beta'] = rational(cell['beta'])-u
    if control == upper:
        actual_risk = floor
    else:
        # This is an exact drift representation of the same fixed policy Q_u.
        # It is not a new minimum-risk claim for the original actuator family.
        actual_risk = bounded_risk_floor(transformed, [0]*len(control), precision=precision)
    arithmetic = Outward(precision)
    clocks = [active_clock(arithmetic, c, problem['duration'], u)
              for c, u in zip(problem['cells'], control)]
    count_cost, energy = arithmetic.zero, arithmetic.zero
    for shifted, row in zip(potential.shifted, clocks):
        count_cost = arithmetic.add(count_cost, arithmetic.mul(arithmetic.point(shifted), row['mean']))
    for i, j, coefficient in potential.pairs:
        pair = arithmetic.mul(clocks[i]['mean'], clocks[j]['mean'])
        count_cost = arithmetic.add(count_cost, arithmetic.mul(arithmetic.point(coefficient), pair))
    for cell, u, row in zip(problem['cells'], control, clocks):
        factor = potential.temperature*u*u/(4*rational(cell['diffusion']))
        energy = arithmetic.add(energy, arithmetic.mul(arithmetic.point(factor), row['active_time']))
    total = arithmetic.add(count_cost, energy)
    encoded_clocks = []
    for row in clocks:
        encoded_clocks.append({k: encode(v) if k in ('mean','second_moment','active_time') else v
                               for k,v in row.items()})
    return dict(policy='deterministic_constant_per_cell_while_active',
                actions_exact=[str(u) for u in control], caps_exact=[str(u) for u in upper],
                risk=actual_risk['risk_minimum'], bounded_minimum_risk=floor['risk_minimum'],
                original_count_cost=encode(count_cost), original_active_energy=encode(energy),
                original_total_cost=encode(total), cells=encoded_clocks,
                temperature_exact=str(potential.temperature),
                count_cost_definition='CountPotential.delta with unchanged prior counts',
                counters=dict(passage_enclosures=arithmetic.passage_calls,
                              risk_passage_enclosures=actual_risk['counters']['passage_enclosures'],
                              minimum_risk_passage_enclosures=floor['counters']['passage_enclosures'],
                              series_terms=arithmetic.series_terms, time_steps=0, sampled_paths=0,
                              owner_writes=0, training_updates=0),
                globally_cost_optimal=False)
