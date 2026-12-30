"""Exact symbolic NDU jets: A + B*sqrt(D), with D>0 and no root evaluation."""
from jet import F, Jet, rat


def ndu_from_moments(mean, variance, cost, delta=F(1), beta=F(1, 8)):
    delta, beta = rat(delta), rat(beta)
    if delta <= 0 or beta < 0 or variance.v < 0:
        raise ValueError("NDU scalar domain")
    if mean.n != variance.n or mean.n != cost.n:
        raise ValueError("NDU jet dimensions")
    D = 1 + variance.v / delta
    value = (mean.v - cost.v + delta * beta, -delta * beta)
    gradient = tuple((mean.g[i] - cost.g[i], -beta * variance.g[i] / (2 * D))
                     for i in range(mean.n))
    hessian = tuple(tuple((mean.h[i][j] - cost.h[i][j],
                           -beta * variance.h[i][j] / (2 * D)
                           + beta * variance.g[i] * variance.g[j]
                           / (4 * delta * D**2))
                          for j in range(mean.n)) for i in range(mean.n))
    return {"positive_radical_squared": D, "value": value,
            "g": gradient, "h": hessian, "delta": delta, "beta": beta,
            "interpretation": "Each pair is A+B*sqrt(D); D is not numerically evaluated."}


def ndu_gradient_by_score(atoms, payoffs, mean, cost, D, beta=F(1, 8)):
    if len(atoms) != len(payoffs) or not atoms:
        raise ValueError("complete common support required")
    answer = []
    for i in range(mean.n):
        a = sum(atom["q"].v * (u.g[i] + u.v * atom["s"][i])
                for atom, u in zip(atoms, payoffs)) - cost.g[i]
        b = -beta / D * sum(
            atom["q"].v * ((u.v - mean.v) * u.g[i]
                           + (u.v**2 - 2 * mean.v * u.v) * atom["s"][i] / 2)
            for atom, u in zip(atoms, payoffs))
        answer.append((a, b))
    return tuple(answer)


def symbolic_record(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [symbolic_record(a) for a in value]
    if isinstance(value, dict):
        return {k: symbolic_record(v) for k, v in value.items()}
    return value


def radical_pair_is_zero(pair, D):
    """Exact equality of A+B*sqrt(D), including rational-square D; no root."""
    a, b = pair
    if D <= 0:
        raise ValueError("positive radical required")
    if b == 0:
        return a == 0
    if a == 0:
        return False
    return a * b < 0 and a * a == b * b * D
