"""Fixed two-stage recursive NDU: exact rational policy/value/adjoint reference.

This is a deterministic finite-law reference, not a neural or natural-media run.
Only p=(p_root,p_state0,p_state1) is trainable. G, fees, law and driver are fixed.
"""
from fractions import Fraction as Q

SCHEMA = "hepta.recursive-two-stage-reference.v1"
BETA, ALPHA, RATE = Q(3, 4), Q(1, 8), Q(1, 64)
POLICY_MIN, POLICY_MAX = Q(1, 4), Q(3, 4)
INITIAL = (Q(1, 2), Q(1, 3), Q(2, 3))
FIRST_ONE = (Q(1, 4), Q(3, 4))
LAST_ONE = ((Q(1, 4), Q(3, 4)), (Q(3, 4), Q(1, 4)))
QUALITY = ((Q(1, 4), Q(3, 4)), (Q(3, 8), Q(7, 8)))
FIRST_FEE = (Q(1, 64), Q(3, 64))
LAST_FEE = ((Q(1, 64), Q(2, 64)), (Q(2, 64), Q(4, 64)))


def rational(value):
    if type(value) not in (int, Q):
        raise TypeError("exact int or Fraction required; bool/float/string rejected")
    value = Q(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 256:
        raise ValueError("rational input exceeds 256-bit bound")
    return value


def policy(values):
    if not isinstance(values, (tuple, list)):
        raise TypeError("policy must be a tuple or list")
    captured = tuple(values)
    if len(captured) != 3:
        raise ValueError("three policy probabilities required")
    captured = tuple(rational(x) for x in captured)
    if any(not POLICY_MIN <= x <= POLICY_MAX for x in captured):
        raise ValueError("policy outside frozen [1/4,3/4] domain")
    return captured


def quadratic_extension(y):
    y = rational(y)
    return Q(0) if y <= 0 else y*y if y < 1 else 2*y-1


def extension_derivative(y):
    y = rational(y)
    return Q(0) if y <= 0 else 2*y if y < 1 else Q(2)


def continuation(y):
    y = rational(y)
    return BETA*y-ALPHA*quadratic_extension(y)


def continuation_derivative(y):
    return BETA-ALPHA*extension_derivative(y)


def driver(y, fee):
    """Delta=1, g=-fee-y/4-q(y)/8; derivative is F'(y)-1."""
    y, fee = rational(y), rational(fee)
    return -fee+(BETA-1)*y-ALPHA*quadratic_extension(y)


def weights(p):
    return (1-p, p)


def evaluate(values):
    p = policy(values)
    terminal_actions = tuple(tuple(
        -LAST_FEE[s][b]+sum(
            weights(LAST_ONE[s][b])[t]*continuation(QUALITY[s][t])
            for t in range(2))
        for b in range(2)) for s in range(2))
    v = tuple(sum(weights(p[s+1])[b]*terminal_actions[s][b]
                  for b in range(2)) for s in range(2))
    if not all(0 < x < 1 for x in v):
        raise RuntimeError("fixed profile escaped the smooth interior")
    root_actions = tuple(-FIRST_FEE[a]+sum(
        weights(FIRST_ONE[a])[s]*continuation(v[s]) for s in range(2))
        for a in range(2))
    occupancy = tuple(sum(weights(p[0])[a]*weights(FIRST_ONE[a])[s]
                          for a in range(2)) for s in range(2))
    adjoint = tuple(occupancy[s]*continuation_derivative(v[s]) for s in range(2))
    contrasts = tuple(terminal_actions[s][1]-terminal_actions[s][0] for s in range(2))
    gradient = (root_actions[1]-root_actions[0],)+tuple(
        adjoint[s]*contrasts[s] for s in range(2))
    missing_gy = (gradient[0],)+tuple(occupancy[s]*contrasts[s] for s in range(2))
    terminal_adjoint = tuple(tuple(
        adjoint[s]*sum(weights(p[s+1])[b]*weights(LAST_ONE[s][b])[t]
                       for b in range(2))*continuation_derivative(QUALITY[s][t])
        for t in range(2)) for s in range(2))
    value = sum(weights(p[0])[a]*root_actions[a] for a in range(2))
    if not 0 < value < 1:
        raise RuntimeError("root escaped the frozen value domain")
    return dict(policy=p, value=value, continuation_values=v,
                root_actions=root_actions, terminal_actions=terminal_actions,
                state_occupancy=occupancy, continuation_adjoint=adjoint,
                driver_y=tuple(continuation_derivative(x)-1 for x in v),
                gradient=gradient, missing_gy_gradient=missing_gy,
                logit_gradient=tuple(p[i]*(1-p[i])*gradient[i] for i in range(3)),
                terminal_adjoint=terminal_adjoint)


def histories(values):
    """All 16 complete histories, with original law and discounted cash comparator."""
    p = policy(values)
    rows = []
    for a in range(2):
        for s in range(2):
            for b in range(2):
                for t in range(2):
                    probability = (weights(p[0])[a]*weights(FIRST_ONE[a])[s]
                                   *weights(p[s+1])[b]*weights(LAST_ONE[s][b])[t])
                    cash = -FIRST_FEE[a]+BETA*(-LAST_FEE[s][b]+BETA*QUALITY[s][t])
                    score = [Q(0), Q(0), Q(0)]
                    score[0] = Q(1, 1)/p[0] if a else -Q(1, 1)/(1-p[0])
                    score[s+1] = Q(1, 1)/p[s+1] if b else -Q(1, 1)/(1-p[s+1])
                    rows.append(dict(history=(a, s, b, t), probability=probability,
                                     quality=QUALITY[s][t], first_fee=FIRST_FEE[a],
                                     last_fee=LAST_FEE[s][b], discounted_cash=cash,
                                     policy_score=tuple(score)))
    if len(rows) != 16 or sum(r["probability"] for r in rows) != 1:
        raise RuntimeError("complete-law enumeration failed")
    return rows


def candidate(values=INITIAL, *, omit_gy=False):
    """One fixed arithmetic proposal; no choice between proposals and no adoption."""
    if type(omit_gy) is not bool:
        raise TypeError("omit_gy must be bool")
    current = evaluate(values)
    key = "missing_gy_gradient" if omit_gy else "gradient"
    proposed = tuple(current["policy"][i]+RATE*current[key][i] for i in range(3))
    after = evaluate(proposed)
    return dict(before=current, after=after, rate=RATE, omit_gy=omit_gy,
                candidate_policy=proposed, value_change=after["value"]-current["value"],
                adopted=False, model_training=False)


def encode(value):
    if isinstance(value, Q):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value
