"""Finite exact learning-gate reference; no RNG, model loader or owner authority.

The current-error-only gate below is a deliberately narrow engineering
counterexample, not a reproduction of memorized mistake-gated learning.
All risks refer to a fresh independent Bernoulli label after one update.
"""
from fractions import Fraction as F


def risk(p, q):
    return (1 - p) * q * q + p * (q - 1) * (q - 1)


def label_rows(p, q):
    prediction = int(q >= F(1, 2))
    return [(1 - p, 0, 2 * q, prediction != 0),
            (p, 1, 2 * (q - 1), prediction != 1)]


def gate_law(p, q, correct_probability, error_probability, importance=False):
    """Enumerate the joint law of original label and selected/skipped gradient.

    The gate coin has the supplied conditional probability independently of
    further randomness. This enumeration draws no coins. Selection may depend
    on the observed label through its current error status.
    """
    assert 0 < p < 1 and 0 <= q <= 1
    assert 0 <= correct_probability <= 1 and 0 <= error_probability <= 1
    rows = []
    for label_mass, label, gradient, error in label_rows(p, q):
        probability = error_probability if error else correct_probability
        if importance and probability == 0 and gradient != 0:
            raise ValueError('positive inclusion probability required for nonzero gradients')
        if probability:
            update = gradient / probability if importance else gradient
            rows.append(dict(probability=label_mass * probability, label=label,
                             selected=True, gradient=update))
        if probability < 1:
            rows.append(dict(probability=label_mass * (1 - probability), label=label,
                             selected=False, gradient=F(0)))
    assert sum(row['probability'] for row in rows) == 1
    return rows


def moments(rows):
    mean = sum(row['probability'] * row['gradient'] for row in rows)
    second = sum(row['probability'] * row['gradient'] ** 2 for row in rows)
    cost = sum(row['probability'] for row in rows if row['selected'])
    return dict(mean=mean, second=second, variance=second - mean * mean,
                expected_selected_updates=cost)


def updated_risk(p, q, rate, rows, clip=None):
    total = F(0)
    for row in rows:
        g = row['gradient']
        if clip is not None:
            g = max(-clip, min(clip, g))
        total += row['probability'] * risk(p, q - rate * g)
    return total


def encode(value):
    if isinstance(value, F):
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value
