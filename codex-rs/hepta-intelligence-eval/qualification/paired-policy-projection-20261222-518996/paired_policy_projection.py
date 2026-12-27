"""Exact finite-action probability projection for a proposed paired IPS path.

Research prototype only. Callers supply a frozen complete action order and
actual probability vectors. No sampler, authority, native owner or logger is
installed by this module. Integer operations have Python's exact semantics;
a fixed-width port must use checked u128 cross products as documented.
"""

Q32_SCALE = 1 << 32
MAX_ACTIONS = 128


def _probabilities(values, scale):
    if not isinstance(values, (tuple, list)):
        raise ValueError("complete ordered probability vector required")
    if not 1 <= len(values) <= MAX_ACTIONS:
        raise ValueError("action count outside 1..128")
    if any(type(value) is not int or not 0 <= value <= scale for value in values):
        raise ValueError("probabilities must be integer raw units in range")
    if sum(values) != scale:
        raise ValueError("strict normalization required")
    return tuple(values)


def project_policy(behavior, baseline, proposal, bound_raw, *, scale=Q32_SCALE):
    """Return one deterministic L1-nearest feasible normalized distribution.

    For every action, abs(candidate-baseline)*scale <= bound_raw*behavior.
    Baseline must have behavior support. Canonical input order breaks ties.
    """
    if (type(scale) is not int or not 1 <= scale <= Q32_SCALE
            or scale & (scale - 1)):
        raise ValueError("scale must be a power of two no greater than Q32")
    if type(bound_raw) is not int or not 0 <= bound_raw <= scale:
        raise ValueError("raw difference bound outside 0..scale")
    m = _probabilities(behavior, scale)
    b = _probabilities(baseline, scale)
    q = _probabilities(proposal, scale)
    if len(m) != len(b) or len(b) != len(q):
        raise ValueError("complete action vectors must have identical lengths")
    if any(mu == 0 and old != 0 for mu, old in zip(m, b)):
        raise ValueError("baseline is not supported by behavior")
    caps = [bound_raw * mu // scale for mu in m]
    lower = [max(0, old - cap) for old, cap in zip(b, caps)]
    upper = [min(scale, old + cap) for old, cap in zip(b, caps)]
    result = [min(hi, max(lo, value)) for value, lo, hi in zip(q, lower, upper)]
    difference = scale - sum(result)
    if difference > 0:
        for index, hi in enumerate(upper):
            change = min(difference, hi - result[index])
            result[index] += change
            difference -= change
            if difference == 0:
                break
    elif difference < 0:
        excess = -difference
        for index, lo in enumerate(lower):
            change = min(excess, result[index] - lo)
            result[index] -= change
            excess -= change
            if excess == 0:
                break
        difference = -excess
    if difference != 0:
        raise ArithmeticError("baseline feasibility invariant violated")
    return tuple(result)
