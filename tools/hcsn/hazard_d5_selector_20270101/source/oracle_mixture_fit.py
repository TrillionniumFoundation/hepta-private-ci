"""Exact finite-grid fit of a two-component episode prior; no owner or adoption.

Evidence rows describe complete episodes under fixed component laws. They are
algebraic inputs, not authenticated independent observations or utility rewards.
"""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class EvidenceRow:
    low: Fraction
    high: Fraction
    multiplicity: int


def validate(rows, incumbent, bits):
    if (type(rows) is not tuple or not 1 <= len(rows) <= 32
            or type(bits) is not int or not 2 <= bits <= 24
            or type(incumbent) is not int):
        raise ValueError("bounded immutable exact-grid problem required")
    scale = 1 << bits
    if not scale//4 <= incumbent <= 3*scale//4:
        raise ValueError("incumbent outside supported prior interval")
    total = 0
    for row in rows:
        if type(row) is not EvidenceRow or type(row.multiplicity) is not int or row.multiplicity <= 0:
            raise ValueError("positive integer episode multiplicity required")
        total += row.multiplicity
        for value in (row.low, row.high):
            if (type(value) is not Fraction or not 0 < value <= 1
                    or max(value.numerator.bit_length(), value.denominator.bit_length()) > 256):
                raise ValueError("bounded positive rational component evidence required")
    if total > 256:
        raise ValueError("bounded total episode count required")
    return scale


def derivative(rows, value):
    """Derivative of complete-episode negative log likelihood, in lambda."""
    return -sum((row.multiplicity*(row.high-row.low)
                 /(row.low+value*(row.high-row.low)) for row in rows), Fraction())


def likelihood(rows, value):
    result = Fraction(1)
    for row in rows:
        result *= (row.low+value*(row.high-row.low))**row.multiplicity
    return result


def fit(rows, incumbent, bits=24):
    """Global grid maximizer by exact signs and at most two final comparisons.

Flat objectives retain the incumbent. Exact ties prefer the nearer incumbent,
then the lower grid word. Neither selection nor a larger fitting likelihood
authorizes parameter installation or predicts independent task benefit.
"""
    scale = validate(rows, incumbent, bits)
    lower, upper = scale//4, 3*scale//4
    if all(row.low == row.high for row in rows):
        return {"word": incumbent, "bits": bits, "reason": "uninformative_keep_incumbent",
                "sign_queries": (), "candidates": (incumbent,),
                "likelihood": likelihood(rows, Fraction(incumbent, scale))}
    queries = []

    def slope(word):
        value = derivative(rows, Fraction(word, scale))
        queries.append((word, value))
        return value

    if slope(lower) >= 0:
        candidates, reason = (lower,), "lower_boundary"
    elif slope(upper) <= 0:
        candidates, reason = (upper,), "upper_boundary"
    else:
        left, right = lower, upper
        while right-left > 1:
            middle = (left+right)//2
            if slope(middle) < 0:
                left = middle
            else:
                right = middle
        candidates, reason = (left, right), "bracket_and_compare"
    values = {word: likelihood(rows, Fraction(word, scale)) for word in candidates}
    best = max(values.values())
    winner = min((word for word in candidates if values[word] == best),
                 key=lambda word: (abs(word-incumbent), word))
    return {"word": winner, "bits": bits, "reason": reason,
            "sign_queries": tuple(queries), "candidates": candidates,
            "likelihood": values[winner]}
