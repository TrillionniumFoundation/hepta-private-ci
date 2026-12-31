"""Exact rational tail adapters. No root search, sqrt, model or sampling."""
from fractions import Fraction as F


def scalar(value):
    if type(value) not in (int, str, F):
        raise ValueError("exact int/string/Fraction required")
    return F(value)


def vector(values):
    return tuple(scalar(v) for v in values)


def interval(values):
    pair = vector(values)
    if len(pair) != 2 or pair[0] > pair[1]:
        raise ValueError("ordered two-endpoint interval required")
    return pair


def law(values):
    p = vector(values)
    if not p or min(p) <= 0 or sum(p) != 1:
        raise ValueError("strict positive normalized retained law required")
    return p


def expectation(p, y):
    if len(p) != len(y):
        raise ValueError("same finite support required")
    return sum((pi * yi for pi, yi in zip(p, y)), F(0))


def divergence(p, q):
    p, q = law(p), vector(q)
    if len(p) != len(q) or min(q) < 0 or sum(q) != 1:
        raise ValueError("same-support simplex q required")
    return sum((qi * qi / pi for pi, qi in zip(p, q)), F(0)) - 1


def group_chi(p, q, groups):
    p, q = law(p), vector(q)
    full = divergence(p, q)
    if any(not group for group in groups):
        raise ValueError("nonempty groups required")
    indices = [i for group in groups for i in group]
    if any(type(i) is not int for i in indices) or sorted(indices) != list(range(len(p))):
        raise ValueError("groups must partition the complete finite support")
    grouped_p = tuple(sum((p[i] for i in group), F(0)) for group in groups)
    grouped_q = tuple(sum((q[i] for i in group), F(0)) for group in groups)
    compressed = divergence(grouped_p, grouped_q)
    excess = sum((p[i] * (q[i] / p[i] - qa / pa) ** 2
                  for group, pa, qa in zip(groups, grouped_p, grouped_q)
                  for i in group), F(0))
    if full - compressed != excess or excess < 0:
        raise ArithmeticError("group identity failed")
    return {"p": grouped_p, "q": grouped_q, "full_chi": full,
            "compressed_chi": compressed, "excess": excess}


def proportional_lift(p, group_q, groups):
    p, group_q = law(p), vector(group_q)
    if len(groups) != len(group_q) or min(group_q) < 0 or sum(group_q) != 1:
        raise ValueError("normalized block q required")
    indices = [i for group in groups for i in group]
    if any(not group for group in groups) or any(type(i) is not int for i in indices) or sorted(indices) != list(range(len(p))):
        raise ValueError("complete nonempty partition required")
    output = [F(0)] * len(p)
    for group, qa in zip(groups, group_q):
        pa = sum((p[i] for i in group), F(0))
        for i in group:
            output[i] = qa * p[i] / pa
    return tuple(output)


def lump(known_probabilities, known_intervals, tail_mass, tail_interval):
    known_p = vector(known_probabilities)
    known_y = tuple(interval(v) for v in known_intervals)
    tau, tail = scalar(tail_mass), interval(tail_interval)
    if len(known_p) != len(known_y) or any(p <= 0 for p in known_p):
        raise ValueError("positive known masses and matching intervals required")
    if not 0 <= tau <= 1 or sum(known_p) + tau != 1:
        raise ValueError("exact known plus tail mass must normalize")
    p = known_p + ((tau,) if tau else ())
    low = tuple(v[0] for v in known_y) + ((tail[0],) if tau else ())
    high = tuple(v[1] for v in known_y) + ((tail[1],) if tau else ())
    law(p)
    return {"p": p, "lower": low, "upper": high,
            "tail_index": len(known_p) if tau else None,
            "tail_envelope_semantically_verified": False}


def exact_witness(p, y, beta, delta, threshold=None):
    p, y = law(p), vector(y)
    beta, delta = scalar(beta), scalar(delta)
    if len(p) != len(y) or beta < 0 or delta <= 0:
        raise ValueError("fixed-risk finite witness contract")
    if beta == 0:
        value = expectation(p, y)
        return {"kind": "exact_mean", "value": value, "q": p,
                "penalty": (F(0), F(0)), "threshold": None}
    if threshold is None:
        raise ValueError("explicit exact threshold witness required")
    t = scalar(threshold)
    u = tuple(max(F(0), t - yi) for yi in y)
    s = expectation(p, u)
    h2 = expectation(p, tuple(ui * ui for ui in u))
    c = 1 + beta * beta * delta
    if s <= 0 or h2 + delta != c * s * s:
        raise ValueError("not an exact KKT root witness")
    kappa = 1 / s
    if not 0 < kappa <= beta:
        raise ValueError("exact witness kappa outside contract")
    q = tuple(pi * kappa * ui for pi, ui in zip(p, u))
    chi = divergence(p, q)
    if not 0 <= chi < beta * beta * delta:
        raise ValueError("exact witness not in strict chi ball")
    if kappa * kappa != beta * beta - chi / delta:
        raise ArithmeticError("KKT radical identity failed")
    penalty = delta * (beta - kappa)
    value = t - c * s + beta * delta
    if value != expectation(p, tuple(qi * yi / pi for pi, qi, yi in zip(p, q, y))) + penalty:
        raise ArithmeticError("KKT primal value identity failed")
    return {"kind": "exact_kkt", "value": value, "q": q,
            "penalty": (penalty, penalty), "threshold": t, "kappa": kappa}


def transport_from_certified_lower(p, low, high, beta, delta, lower_bound, q, penalty):
    """Lower-bound truth is an explicit external premise in this entry point."""
    p, low, high, q = law(p), vector(low), vector(high), vector(q)
    beta, delta, lower_bound = scalar(beta), scalar(delta), scalar(lower_bound)
    plo, phi = interval(penalty)
    if len(p) != len(low) or len(low) != len(high) or any(a > b for a, b in zip(low, high)):
        raise ValueError("same-support ordered payoff bounds required")
    if beta < 0 or delta <= 0:
        raise ValueError("fixed beta>=0 and delta>0 required")
    chi = divergence(p, q)
    if beta == 0:
        if q != p or (plo, phi) != (F(0), F(0)):
            raise ValueError("mean limit requires q=p and zero penalty")
    else:
        rho, scale = beta * beta * delta, beta * delta
        if chi > rho or not 0 <= plo <= phi <= scale:
            raise ValueError("infeasible chi/penalty enclosure")
        a, b = 1 - phi / scale, 1 - plo / scale
        if not a * a <= 1 - chi / rho <= b * b:
            raise ValueError("penalty square enclosure failed")
    primal_low_upper = sum((qi * yi for qi, yi in zip(q, low)), F(0)) + phi
    if lower_bound > primal_low_upper:
        raise ValueError("external lower exceeds feasible primal upper")
    change = tuple(b - a for a, b in zip(low, high))
    weighted_width = sum((qi * di for qi, di in zip(q, change)), F(0))
    upper = min(expectation(p, high), primal_low_upper + weighted_width)
    if upper < lower_bound:
        raise ValueError("inconsistent certified bracket")
    return {"interval": (lower_bound, upper), "primal_gap_upper": primal_low_upper - lower_bound,
            "weighted_payoff_width": weighted_width, "q": q,
            "lower_bound_verified_in_this_entry_point": False}


def transport_from_exact_witness(p, low, high, beta, delta, threshold=None):
    witness = exact_witness(p, low, beta, delta, threshold)
    output = transport_from_certified_lower(
        p, low, high, beta, delta, witness["value"], witness["q"], witness["penalty"])
    output["lower_bound_verified_in_this_entry_point"] = True
    output["exact_witness"] = witness
    return output


def optimizer_tail_mass_cap(p, low, beta, tail_index):
    p, low, beta = law(p), vector(low), scalar(beta)
    if len(p) != len(low) or beta < 0:
        raise ValueError("finite fixed-risk lower vector required")
    if tail_index is None:
        return F(0)
    if type(tail_index) is not int or not 0 <= tail_index < len(p):
        raise ValueError("valid tail coordinate required")
    tau, m = p[tail_index], low[tail_index]
    gap = sum((pi * max(F(0), yi - m) for i, (pi, yi) in enumerate(zip(p, low))
               if i != tail_index), F(0))
    return min(F(1), tau + beta * tau * gap)


def intersect(a, b):
    a, b = interval(a), interval(b)
    output = (max(a[0], b[0]), min(a[1], b[1]))
    return interval(output)
