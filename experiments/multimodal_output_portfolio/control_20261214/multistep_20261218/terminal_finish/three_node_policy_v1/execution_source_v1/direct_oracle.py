"""Independent Decimal full-path evaluation; imports no producer target or policy code."""
from decimal import Decimal
import math

ZERO, ONE = Decimal(0), Decimal(1)


def dec(value):
    return Decimal.from_float(float(value))


def quality(mse, cosine):
    if len(mse) != 8 or len(cosine) != 8:
        raise ValueError("A whole batch of eight is required")
    return sum((ONE / (ONE + dec(m)) / 2
                + (ONE + max(-ONE, min(ONE, dec(c)))) / 4
                for m, c in zip(mse, cosine, strict=True)), ZERO) / 8


def whole_return(calls, q):
    kappa = Decimal(2).ln() / 32
    discount = (-kappa * calls).exp()
    return -(ONE - discount) / (256 * kappa) + discount * q


def transformed(eta, reward):
    eta = dec(eta)
    return reward if eta == 0 else (ONE - (-eta * reward).exp()) / eta


def certainty_equivalent(eta, returns):
    eta = dec(eta)
    n = Decimal(len(returns))
    return (sum(returns, ZERO) / n if eta == 0
            else -(sum(((-eta * r).exp() for r in returns), ZERO) / n).ln() / eta)


def stats(state, context, noise):
    x, c, z = [list(a.reshape(-1)) for a in (state, context, noise)]
    values = [sum((dec(v) ** 2 for v in x), ZERO) / 6144,
              sum(((dec(a) - dec(b)) ** 2 for a, b in zip(x, z, strict=True)), ZERO) / 6144,
              sum((dec(v) ** 2 for v in c), ZERO) / 6144]
    return [v / (ONE + v) for v in values]


def feature_row(values, eta):
    t = dec(eta) - ONE
    return [s * h for s in (ONE, *values) for h in (ONE, t, 2 * t * t - ONE)]


def value_scores(values, eta, coefficients):
    row = feature_row(values, eta)
    raw = [sum((a * dec(b) for a, b in zip(row, col, strict=True)), ZERO)
           for col in zip(*coefficients, strict=True)]
    risk = dec(eta)
    cap = ONE if risk == 0 else min(ONE, Decimal(15) / (16 * risk))
    return raw, [max(Decimal("-0.125"), min(cap, value)) for value in raw]


def ridge_gradient(design, targets, coefficients):
    width, outputs, n = 12, len(coefficients[0]), Decimal(len(design))
    gradient = [[ZERO for _ in range(outputs)] for _ in range(width)]
    for row, target in zip(design, targets, strict=True):
        predicted = [sum((a * dec(b) for a, b in zip(row, col, strict=True)), ZERO)
                     for col in zip(*coefficients, strict=True)]
        for j in range(width):
            for k in range(outputs):
                gradient[j][k] += row[j] * (predicted[k] - dec(target[k])) / n
    for j in range(1, width):
        for k in range(outputs):
            gradient[j][k] += Decimal("0.001") * dec(coefficients[j][k])
    return gradient
