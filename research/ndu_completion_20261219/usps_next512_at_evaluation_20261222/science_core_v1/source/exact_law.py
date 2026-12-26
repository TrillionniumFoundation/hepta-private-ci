"""Independent Fraction node reference and complete 320-history laws; no model imports."""
from dataclasses import dataclass
from fractions import Fraction
import math

Q = 1 << 52
DENOMINATOR = Q ** 4
SHAPES = {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
          "baseline_actor_0": (10, 3), "baseline_actor_1": (10, 10, 3), "baseline_actor_2": (10, 3),
          "edited_actor_0": (10, 3), "edited_actor_1": (10, 10, 3), "edited_actor_2": (10, 3)}
FEATURE_SHAPES = {"0": (10, 96), "1": (10, 10, 96), "2": (10, 96)}


def require(condition, code):
    if not condition:
        raise ValueError(code)


@dataclass(frozen=True)
class ReferenceNode:
    p: tuple
    counts: tuple


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def reference_node(values):
    require(type(values) in (list, tuple) and len(values) in (3, 10)
            and all(type(v) is float and math.isfinite(v) and 0 <= v <= 1 for v in values), "node_values")
    raw = tuple(Fraction.from_float(v) for v in values)
    total = sum(raw)
    require(total > 0 and abs(total - 1) <= Fraction(1, 5_000_000_000_000), "node_total")
    p = tuple(v / total for v in raw)
    positive, cumulative, previous, counts = sum(v > 0 for v in p), Fraction(0), 0, []
    require(positive <= Q, "node_support_size")
    remaining = Q - positive
    for value in p:
        cumulative += value
        boundary = min(remaining, max(0, ceil_fraction(remaining * cumulative - Fraction(1, 2))))
        counts.append(int(value > 0) + boundary - previous)
