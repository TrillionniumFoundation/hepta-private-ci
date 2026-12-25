"""One cached-Pstar anchored scalar proposal; no model, NumPy, RNG or host transcendental."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite, nextafter
from interval_math import Interval as I, ONE, ZERO, SCALE, total, exp, ce, exact_record, tick


def need(ok, name):
    if not bool(ok):
        raise ValueError(name)


class Unresolved(ValueError):
    """A proved positive quantity has no positive lower interval endpoint."""


def normalized(vector):
    p = tuple(F.from_float(float(v)) for v in vector)
    need(all(0 <= v <= 1 for v in p) and sum(p) > 0, "Pstar_vector_domain")
    z = sum(p, F(0))
    return tuple(v / z for v in p)


def nodes(physical, actors):
    p0 = normalized(physical[0])
    pt, pit = (tuple(normalized(v) for v in table) for table in physical[1:])
    a0 = tuple(normalized(v) for v in actors[0])
    at = tuple(normalized(v) for rows in actors[1] for v in rows)
    ai = tuple(normalized(v) for v in actors[2])
    need(len(p0) == len(pt) == len(pit) == len(a0) == len(ai) == 10 and len(at) == 100,
         "node_family_layout")
    need(all(len(v) == 10 for v in pt + pit) and all(len(v) == 3 for v in a0 + at + ai),
         "node_vector_layout")
    need(all(v[1] == 0 for v in at) and all(v[2] == 0 for v in ai), "illegal_slots_zero")
    return p0, pt, pit, a0, at, ai


def terminal_law(node):
    p0, pt, pit, a0, at, ai = node
    values = [p0[i] * a0[i][0] for i in range(10)]
    for action in (0, 2):
        values += [p0[i] * a0[i][1] * pt[i][j] * at[10*i+j][action]
                   for i in range(10) for j in range(10)]
    values += [p0[i] * a0[i][2] * ai[i][0] for i in range(10)]
    values += [p0[i] * a0[i][2] * ai[i][1] * pit[i][j]
               for i in range(10) for j in range(10)]
    need(len(values) == 320 and sum(values, F(0)) == 1, "exact_terminal_probability")
    tick("Pstar_exact_leaves", 320)
    return tuple(values)


def odds(r, exponential):
    need(0 <= r <= 1, "odds_domain")
    if r == 0:
        return ZERO
    if r == 1:
        return ONE
    p = I.fraction(r)
    value = p * exponential / (ONE - p + p * exponential)
    # Intersection with a known mathematical range; no physical probabilities are floored.
    return I(max(0, value.lo), min(SCALE, value.hi))


@dataclass(frozen=True)
class Cached:
    node: tuple
    law: tuple
    reward: tuple
    exponent: tuple
    prefixes: tuple
    other: I
    moment0: I
    ce0: I
    gradient: I
    exp_keys: int


def cached(physical, actors, reward):
    node = nodes(physical, actors)
    law = terminal_law(node)
    r = tuple(F.from_float(float(v)) for v in reward)
    need(len(r) == 320 and 5 * (max(r) - min(r)) < 6, "fixed_reward_range")
    cache = {}
    for value in r:
        if value not in cache:
            cache[value] = exp(I.fraction(-5 * value))
    need(len(cache) <= 37, "reward_key_budget")
    tick("reward_exp_keys", len(cache))
    e = tuple(cache[value] for value in r)
    p0, pt, pit, a0, at, ai = node
    prefixes = []
    for i in range(10):
        for j in range(10):
            k = 10*i+j
            w = p0[i] * a0[i][1] * pt[i][j]
            delta = ZERO if r[110+k] == r[10+k] else e[110+k] - e[10+k]
            prefixes.append((w, at[k][2], e[10+k], delta, r[110+k] <= r[10+k]))
    tick("T_prefix_terms", 100)
    other = total(I.fraction(law[k]) * e[k] for k in (*range(10), *range(210, 320)))
    moment = total(I.fraction(p) * value for p, value in zip(law, e))
    folded = other + total(I.fraction(w) * (a + I.fraction(rho) * d)
                           for w, rho, a, d, positive in prefixes)
    need(moment.lo > 0 and max(moment.lo, folded.lo) <= min(moment.hi, folded.hi),
         "two_baseline_moment_routes")
    derivative = total(I.fraction(w * rho * (1-rho)) * d
                       for w, rho, a, d, positive in prefixes)
    return Cached(node, law, r, e, tuple(prefixes), other, moment, ce(moment), (-derivative / moment).over(5), len(cache))


def local_curvature_upper(value, sign, edge_exp):
    minimum, numerator = value.other, ZERO
    for w, rho, a, delta, positive in value.prefixes:
        at_zero, at_edge = I.fraction(rho), odds(rho, edge_exp)
        low, high = (at_zero.lo, at_edge.hi) if sign > 0 else (at_edge.lo, at_zero.hi)
        need(0 <= low <= high <= SCALE, "curvature_probability_range")
        chosen = I(low, low) if positive else I(high, high)
        minimum = minimum + I.fraction(w) * (a + delta * chosen)
        u = min(SCALE // 4, high, SCALE-low)
        numerator = numerator + I.fraction(w) * delta.absolute() * I(u, u)
    if minimum.lo <= 0:
        raise Unresolved("curvature_positive_moment_lower_unresolved")
    upper = (numerator / I(minimum.lo, minimum.lo)).over(5).upper()
    need(upper >= 0, "curvature_nonnegative")
    return min(F(1, 5), upper), dict(moment_lower=exact_record(minimum.lower()),
                                   local_upper=exact_record(upper))


def toward_zero(value):
    need(isinstance(value, F) and 0 <= value <= 32, "step_rounding_domain")
    out = float(value)
    if F.from_float(out) > value:
        out = nextafter(out, 0.0)
    need(isfinite(out) and 0 <= F.from_float(out) <= value, "step_rounding_bound")
    return out


def propose(values):
    need(len(values) == 512, "fixed_training_count")
    gradient = total(v.gradient for v in values).over(512)
    base = dict(gradient=gradient.record(),direction=0,c=0.0,c_hex=0.0.hex(),
                curvature_upper=None,LB="0/1",status="gradient_sign_unresolved",curvature_rows=[])
    if gradient.lo <= 0 <= gradient.hi:
        return base
    sign = 1 if gradient.lo > 0 else -1
    k = gradient.lower() if sign > 0 else -gradient.upper()
    edge = exp(I.ratio(sign * 32))
    try:
        bounds = [local_curvature_upper(v, sign, edge) for v in values]
    except Unresolved as error:
        base.update(status=str(error), direction=sign)
        return base
    upper = sum((b for b, row in bounds), F(0)) / 512
    step = toward_zero(min(F(32), k / upper) if upper else F(32))
    signed = sign * step if step else 0.0
    t = F.from_float(step)
    lb = k * t - upper * t * t / 2
    need(lb >= 0, "negative_proposal_lower_bound")
    base.update(direction=sign,c=signed,c_hex=signed.hex(),k=exact_record(k),
        curvature_upper=exact_record(upper),LB=exact_record(lb),
        status="proposed" if step else "no_nonzero_binary64_step",curvature_rows=[row for b,row in bounds])
    return base


def reference(value, exponential):
    law = [I.fraction(p) for p in value.law]
    for k, (w, rho, a, delta, positive) in enumerate(value.prefixes):
        p = odds(rho, exponential)
        law[10+k] = I.fraction(w) * (ONE-p)
        law[110+k] = I.fraction(w) * p
    moment = total(p * e for p, e in zip(law, value.exponent))
    return tuple(law), ce(moment)


def exact_law_ce(law, value):
    need(len(law) == 320 and sum(law, F(0)) == 1 and all(p >= 0 for p in law), "exact_law_for_CE")
    return ce(total(I.fraction(p) * e for p, e in zip(law, value.exponent)))


def reference_tv_upper(actual, reference_law):
    need(len(actual) == len(reference_law) == 320, "TV_layout")
    bound = sum((max(abs(p-i.lower()), abs(p-i.upper())) for p,i in zip(actual,reference_law)),F(0))/2
    return min(F(1), bound)
