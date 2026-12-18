"""Stable proper CE loss and analytic scalar derivatives on a finite domain."""

import math


def scalar(value, lower, upper):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Finite represented scalar required")
    value = float(value)
    if not lower <= value <= upper:
        raise ValueError("Argument outside the registered numerical domain")
    return value


def h(z):
    z = scalar(z, -64.0, 64.0)
    if abs(z) <= 0.5:
        term, terms = 0.5, [0.5]
        for index in range(1, 19):
            term *= z / (index + 2)
            terms.append(term)
        return math.fsum(terms)
    return (math.expm1(z) - z) / (z * z)


def proper_loss(eta, prediction, outcome):
    eta = scalar(eta, 0.0, 2.0)
    prediction = scalar(prediction, -32.0, 32.0)
    outcome = scalar(outcome, -32.0, 32.0)
    difference = prediction - outcome
    z = scalar(eta * difference, -64.0, 64.0)
    loss = difference * difference * h(z)
    exprel = 1.0 if z == 0 else math.expm1(z) / z
    gradient = difference * exprel
    curvature = math.exp(z)
    if not all(math.isfinite(x) for x in (loss, gradient, curvature)):
        raise ValueError("Nonfinite loss or derivative")
    return loss, gradient, curvature
