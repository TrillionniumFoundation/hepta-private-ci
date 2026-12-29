"""Exact integer diameter only; no private data is read at import time."""
from fractions import Fraction
import math
import struct

from .config import DIMENSION, HIDDEN, INTEGER_BITS, WORLDS


def targets(train, cue, budget):
    if len(train) != WORLDS or any(c.split != "train" for c in train) or cue not in range(4):
        raise ValueError("eight_training_worlds_only")
    budget.add("target_scalar_copies", WORLDS * HIDDEN)
    return tuple(tuple(x for mode in range(4) if mode != cue for x in c.values[mode])
                 for c in train)


def f32_units(value):
    if not math.isfinite(value) or abs(value) > 1:
        raise ValueError("f32_unit_domain")
    raw = struct.pack("<f", value)
    if struct.unpack("<f", raw)[0] != value:
        raise ValueError("not_an_exact_original_f32_value")
    word = struct.unpack("<I", raw)[0]
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError("nonfinite_f32")
    integer = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -integer if word >> 31 else integer


def diameter(target, cue, budget, retained):
    if len(target) != WORLDS or any(len(row) != HIDDEN for row in target):
        raise ValueError("fixed_geometry_shape")
    state = {"cue": cue, "complete": False, "pairs": [], "current_pair": None,
             "denominator_power_of_two": 298, "integer_peak_bits": 0}
    retained.append(state)
    budget.add("geometry_integer_conversions", WORLDS * HIDDEN)
    units = tuple(tuple(f32_units(v) for v in row) for row in target)
    maximum, witness = 0, None
    for i in range(WORLDS):
        for j in range(i + 1, WORLDS):
            budget.add("geometry_pairs", 1)
            row = {"world_positions": [i, j], "dimensions_complete": 0,
                   "complete": False, "prefix_squared_numerator_decimal": "0"}
            state["current_pair"] = row
            total = 0
            try:
                for x, y in zip(units[i], units[j], strict=True):
                    budget.add("geometry_square_cells", 1)
                    difference = x - y
                    total += difference * difference
                    state["integer_peak_bits"] = max(state["integer_peak_bits"], total.bit_length())
                    if total.bit_length() > INTEGER_BITS:
                        raise OverflowError("declared_integer_geometry_bits")
                    row["dimensions_complete"] += 1
            except BaseException:
                row["prefix_squared_numerator_decimal"] = str(total)
                raise
            row.update(complete=True, squared_numerator_decimal=str(total))
            row.pop("prefix_squared_numerator_decimal")
            state["pairs"].append(row)
            state["current_pair"] = None
            if witness is None or total > maximum:
                maximum, witness = total, [i, j]
    denominator = 1 << 298
    strict = maximum < denominator
    state.update(complete=True, diameter_squared_numerator_decimal=str(maximum),
                 witness_world_positions=witness, strict_diameter_below_one=strict,
                 comparison_method="integer numerator < 2^298; no floating comparison")
    if strict:
        d2 = Fraction(maximum, denominator)
        lower = 18 * (1 - d2) / (3 + d2) ** 3
        rate = 1 - 3 * lower / 2
        state["exact_real_theorem_constants"] = {
            "hessian_lower": {"numerator": str(lower.numerator), "denominator": str(lower.denominator)},
            "ideal_mm_contraction": {"numerator": str(rate.numerator), "denominator": str(rate.denominator)},
            "applies_to": "exact real MM on the target convex hull, not a machine-iterate gap certificate"}
    else:
        state["exact_real_theorem_constants"] = None
    return state
