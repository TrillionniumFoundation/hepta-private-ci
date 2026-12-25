"""SOURCE ONLY: reserve one cell per positive binary64 weight, then midpoint remainder."""
from bisect import bisect_right
import math

MAX_GRID = 1 << 52
MAX_CLASSES = 10
MASS_TOL_DENOMINATOR = 5_000_000_000_000
SCHEMA = "hepta.positive-support-midpoint.binary64-ratio.v1"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def compile_positive_midpoint(probability, grid_size=MAX_GRID):
    require(type(grid_size) is int and 1 <= grid_size <= MAX_GRID and
            grid_size & (grid_size - 1) == 0, "grid_size")
    require(type(probability) in (tuple, list) and
            1 <= len(probability) <= MAX_CLASSES, "probability_layout")
    require(all(type(p) is float and math.isfinite(p) and 0 <= p <= 1
                for p in probability), "probability_value")
    ratios = [p.as_integer_ratio() for p in probability]
    powers = [denominator.bit_length() - 1 for _, denominator in ratios]
    require(all(denominator == 1 << power for (_, denominator), power in zip(ratios, powers)),
            "binary64_ratio")
    exponent = max(powers)
    weights = [numerator << (exponent - power)
               for (numerator, _), power in zip(ratios, powers)]
    total = sum(weights)
    require(total > 0, "zero_mass")
    require(abs(total - (1 << exponent)) * MASS_TOL_DENOMINATOR <= 1 << exponent,
            "probability_total")
    positive = sum(weight > 0 for weight in weights)
    require(positive <= grid_size, "positive_support_exceeds_grid")
    remaining = grid_size - positive
    cumulative, previous, full_boundary = 0, 0, 0
    rest_boundaries, rest_counts, boundaries, counts = [], [], [], []
    for weight in weights:
        cumulative += weight
        numerator = 2 * remaining * cumulative - total
        boundary = min(remaining, max(0, -((-numerator) // (2 * total))))
        require(previous <= boundary <= remaining, "remaining_boundaries")
        rest = boundary - previous
        count = int(weight > 0) + rest
        full_boundary += count
        rest_boundaries.append(boundary)
        rest_counts.append(rest)
        boundaries.append(full_boundary)
        counts.append(count)
        previous = boundary
    require(sum(rest_counts) == remaining and sum(counts) == grid_size and boundaries[-1] == grid_size,
            "cell_total")
    require(all((weight > 0 and count >= 1) or (weight == 0 and count == 0)
                for weight, count in zip(weights, counts)), "support_identity")
    domination = grid_size if positive == 1 else max(1, remaining)
    return {
        "schema": SCHEMA, "input_hex": tuple(p.hex() for p in probability),
        "grid_size": grid_size, "positive_classes": positive, "remaining_grid": remaining,
        "weights": tuple(weights), "total_weight": total, "common_denominator_exponent": exponent,
        "remaining_boundaries": tuple(rest_boundaries), "remaining_counts": tuple(rest_counts),
        "boundaries": tuple(boundaries), "counts": tuple(counts),
        "mass": tuple(count / grid_size for count in counts),
        "positive_p_zero_q": tuple(weight > 0 and count == 0 for weight, count in zip(weights, counts)),
        "domination": (domination, grid_size), "tv_upper": (grid_size - domination, grid_size),
        "work": {"ratio_conversions": len(probability), "integer_divisions": len(probability),
                 "integer_boundary_count": len(probability),
                 "largest_weight_bits": max(weight.bit_length() for weight in weights),
                 "total_weight_bits": total.bit_length()},
    }


def select_cell(compiled, cell):
    """Consume this compiler's unmodified table; this is not an external-table verifier."""
    require(type(compiled) is dict and compiled.get("schema") == SCHEMA, "compiled_profile")
    require(type(cell) is int and 0 <= cell < compiled["grid_size"], "cell_range")
    index = bisect_right(compiled["boundaries"], cell)
    require(index < len(compiled["counts"]) and compiled["counts"][index] > 0,
            "selected_positive_cells")
    return index
