"""Compile exact binary64 ratios to integer midpoint-cell thresholds."""
from bisect import bisect_right
import math

MAX_GRID = 1 << 52
MAX_CLASSES = 10
MASS_TOL_DENOMINATOR = 5_000_000_000_000


def require(condition, code):
    if not condition:
        raise ValueError(code)


def compile_midpoint(probability, grid_size=MAX_GRID):
    require(type(grid_size) is int and 1 <= grid_size <= MAX_GRID and
            grid_size & (grid_size - 1) == 0, 'grid_size')
    require(type(probability) in (tuple, list) and
            1 <= len(probability) <= MAX_CLASSES, 'probability_layout')
    require(all(type(p) is float and math.isfinite(p) and 0 <= p <= 1
                for p in probability), 'probability_value')
    ratios = [p.as_integer_ratio() for p in probability]
    exponents = [denominator.bit_length() - 1 for _, denominator in ratios]
    require(all(denominator == 1 << exponent
                for (_, denominator), exponent in zip(ratios, exponents)), 'binary64_ratio')
    exponent = max(exponents)
    weights = [numerator << (exponent - power)
               for (numerator, _), power in zip(ratios, exponents)]
    total = sum(weights)
    require(total > 0, 'zero_mass')
    require(abs(total - (1 << exponent)) * MASS_TOL_DENOMINATOR <= 1 << exponent,
            'probability_total')
    cumulative, boundaries, counts = 0, [], []
    previous = 0
    for weight in weights:
        cumulative += weight
        numerator = 2 * grid_size * cumulative - total
        boundary = min(grid_size, max(0, -((-numerator) // (2 * total))))
        require(previous <= boundary <= grid_size, 'monotone_boundaries')
        counts.append(boundary - previous)
        boundaries.append(boundary)
        previous = boundary
    require(boundaries[-1] == grid_size and sum(counts) == grid_size, 'cell_total')
    require(all(weight != 0 or count == 0 for weight, count in zip(weights, counts)),
            'zero_probability_cells')
    return {
        'schema': 'hepta.exact-midpoint.binary64-ratio.v1',
        'input_hex': tuple(p.hex() for p in probability),
        'grid_size': grid_size,
        'weights': tuple(weights),
        'total_weight': total,
        'common_denominator_exponent': exponent,
        'boundaries': tuple(boundaries),
        'counts': tuple(counts),
        'mass': tuple(count / grid_size for count in counts),
        'positive_p_zero_q': tuple(weight > 0 and count == 0 for weight, count in zip(weights, counts)),
        'work': {'ratio_conversions': len(probability), 'integer_divisions': len(probability),
                 'integer_boundary_count': len(probability),
                 'largest_weight_bits': max(weight.bit_length() for weight in weights),
                 'total_weight_bits': total.bit_length()},
    }


def select_cell(compiled, cell):
    """Select from this compiler's returned table; cells are supplied externally."""
    require(type(cell) is int and 0 <= cell < compiled['grid_size'], 'cell_range')
    index = bisect_right(compiled['boundaries'], cell)
    require(index < len(compiled['counts']) and compiled['counts'][index] > 0,
            'selected_positive_cells')
    return index
