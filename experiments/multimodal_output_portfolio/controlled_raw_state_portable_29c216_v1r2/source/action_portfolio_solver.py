"""Pointwise exact-real optimum for a finite bounded-logit CE relaxation.

Binary64 evaluation of the proved threshold formula; no directed enclosure,
shared-network realizability, native C0 invocation, or training claim.
"""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Solution:
    probabilities: tuple[float, ...]
    log_probabilities: tuple[float, ...]
    value: float
    high_count: int
    ordered_actions: tuple[int, ...]
    candidate_values: tuple[float, ...]
    logit_span: float


def _problem(values, eta):
    values = tuple(float(v) for v in values)
    eta = float(eta)
    if not 1 <= len(values) <= 64 or not all(map(math.isfinite, values)):
        raise ValueError("One to 64 finite action values")
    if not math.isfinite(eta) or eta <= 0:
        raise ValueError("Finite positive risk sensitivity")
    origin = min(values)
    scaled = tuple(eta * (v - origin) for v in values)
    if not all(map(math.isfinite, scaled)):
        raise ValueError("Scaled action range must be representable")
    return values, eta, origin, scaled


def _lse(values):
    maximum = max(values)
    return maximum + math.log(math.fsum(math.exp(x - maximum) for x in values))


def normalized_log_ce(values, logits, eta=4.0):
    """CE after normalizing finite log weights; accepts any common log offset."""
    values, eta, origin, scaled = _problem(values, eta)
    logits = tuple(float(x) for x in logits)
    if len(logits) != len(values) or not all(map(math.isfinite, logits)):
        raise ValueError("One finite log weight per action")
    maximum = max(logits)
    logs = tuple(x - maximum for x in logits)
    numerator = tuple(x - q for x, q in zip(logs, scaled))
    if not all(map(math.isfinite, logs + numerator)):
        raise ValueError("Shifted log weights must be representable")
    result = origin - (_lse(numerator) - _lse(logs)) / eta
    if not math.isfinite(result):
        raise ArithmeticError("Binary64 CE is not finite for this scaling")
    return result


def solve_bounded_logit_ce(values, *, eta=4.0, logit_span=5.4):
    """Maximize CE over the closure max(log p)-min(log p) <= span.

    Enumerates n+1 ordered threshold vertices, not all 2**n box vertices.
    The span limit preserves positive binary64 probabilities for n <= 64.
    A bounded sigmoid policy generally only approaches a boundary optimum.
    """
    values, eta, _, _ = _problem(values, eta)
    span = float(logit_span)
    if not math.isfinite(span) or not 0 <= span <= 700:
        raise ValueError("Representable logit span in [0, 700]")
    order = tuple(sorted(range(len(values)), key=lambda i: (-values[i], i)))
    candidates = []
    for count in range(len(values) + 1):
        high = set(order[:count])
        logits = tuple(span if i in high else 0.0 for i in range(len(values)))
        candidates.append(normalized_log_ce(values, logits, eta))
    best = max(range(len(candidates)), key=candidates.__getitem__)
    high = set(order[:best])
    logits = tuple(span if i in high else 0.0 for i in range(len(values)))
    shifted = tuple(x - max(logits) for x in logits)
    normalizer = _lse(shifted)
    log_probabilities = tuple(x - normalizer for x in shifted)
    probabilities = tuple(math.exp(x) for x in log_probabilities)
    if not all(p > 0 and math.isfinite(p) for p in probabilities):
        raise ArithmeticError("Positive support was lost")
    return Solution(probabilities, log_probabilities, candidates[best], best,
                    order, tuple(candidates), span)
