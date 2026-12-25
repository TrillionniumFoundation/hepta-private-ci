"""Fixed complete terminal laws and exact quadrature weights; no sampled content."""

from dataclasses import dataclass
from fractions import Fraction
import math

NAMES = ("safe", "risky")
COSTS = (1, 2)
LAWS = (((Fraction(1), 0.5),), ((Fraction(1, 2), -1.0), (Fraction(1, 2), 2.5)))


@dataclass(frozen=True)
class Row:
    eta: float
    weight: Fraction
    phi: tuple
    outcome: float
    action: int
    physical_cost: int


def features(eta, action, degree):
    if type(eta) not in (float, int) or not math.isfinite(eta) or not 0 <= eta <= 2:
        raise ValueError("Risk coordinate outside [0,2]")
    if action not in (0, 1) or degree not in (0, 3):
        raise ValueError("Registered action and degree required")
    powers, x = [1.0], float(eta) / 2.0
    for _ in range(degree):
        powers.append(powers[-1] * x)
    result = [0.0] * (2 * (degree + 1))
    result[action * (degree + 1) : (action + 1) * (degree + 1)] = powers
    return tuple(result)


def dataset(kind):
    if kind == "neutral":
        risks, degree = (0.0,), 0
    elif kind == "entropic":
        risks, degree = tuple((2 * j + 1) / 32 for j in range(32)), 3
    else:
        raise ValueError("Unknown fixed dataset")
    rows = []
    for eta in risks:
        for action, law in enumerate(LAWS):
            for probability, outcome in law:
                rows.append(
                    Row(
                        eta,
                        probability / Fraction(2 * len(risks)),
                        features(eta, action, degree),
                        outcome,
                        action,
                        COSTS[action],
                    )
                )
    if sum((row.weight for row in rows), Fraction(0)) != 1:
        raise ValueError("Complete quadrature mass required")
    return tuple(rows), degree


def admissible_actions(budget):
    if type(budget) is not int or budget not in (1, 2):
        raise ValueError("Registered physical budget required")
    return tuple(i for i, cost in enumerate(COSTS) if cost <= budget)


def prediction(coefficients, eta, action, degree):
    phi = features(eta, action, degree)
    if len(coefficients) != len(phi):
        raise ValueError("Coefficient dimension differs")
    return math.fsum(float(c) * x for c, x in zip(coefficients, phi))


def decide(coefficients, eta, degree, budget):
    if any(not math.isfinite(float(c)) or abs(float(c)) > 1e6 for c in coefficients):
        raise ValueError("Finite coefficients within the registered prediction domain")
    actions = admissible_actions(budget)
    scores = {
        action: prediction(coefficients, eta, action, degree) for action in actions
    }
    chosen = actions[0]
    for action in actions[1:]:
        if scores[action] > scores[chosen]:
            chosen = action
    return chosen, scores


def serialize_rows(rows):
    return [
        {
            "eta_hex": row.eta.hex(),
            "weight": [row.weight.numerator, row.weight.denominator],
            "feature_hex": [x.hex() for x in row.phi],
            "outcome_hex": row.outcome.hex(),
            "action": NAMES[row.action],
            "physical_cost": row.physical_cost,
        }
        for row in rows
    ]
