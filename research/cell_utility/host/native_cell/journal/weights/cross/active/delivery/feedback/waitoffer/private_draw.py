"""Exact post-hoc randomized bounds, with availability fixed before a private draw."""
from fractions import Fraction as Q
import json

from .robust import groups


def critical(group):
    fee = sum(a for a, _ in group)
    balance = sum(w for _, w in group)-fee
    if not 0 < balance or fee <= 0:
        raise ValueError("both options must improve on no observation, waiting more at full access")
    for w in sorted((w for _, w in group if w > 0), reverse=True):
        balance -= w
        if balance <= 0:
            return w
    raise ValueError("missing crossing")


def randomized(rows):
    limits = tuple(critical(group) for group in rows)
    n = sum(map(len, rows))
    choices = []
    for level in sorted({0} | {w for group in rows for _, w in group if w > 0}):
        rates = tuple(min(Q(1), Q(level, r)) for r in limits)
        base = sum((1-u)*a for u, row in zip(rates, rows) for a, _ in row)
        weights = sorted(u*w for u, row in zip(rates, rows) for _, w in row)
        attempts = sum(u*len(row) for u, row in zip(rates, rows))
        intercept = base-sum(max(0, level-v) for v in weights)
        choices.append((level, attempts, intercept, base, weights))
    curve = []
    for k in range(n+1):
        level, attempts, intercept, base, w = max(choices, key=lambda z: (z[2]+k*z[0], -z[1]))
        value = base+sum(w[:k])
        if value != intercept+k*level:
            raise ArithmeticError("invalid threshold")
        curve.append(dict(potential=k, level=level, waits=str(attempts), worst=str(value),
                          best=str(base+sum(w[n-k:]))))
    return dict(critical=sorted(limits), curve=curve)


if __name__ == "__main__":
    print(json.dumps(randomized(groups()), sort_keys=True, separators=(",", ":")))
