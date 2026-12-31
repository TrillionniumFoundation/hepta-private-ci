"""Exact all-time arithmetic bounds for the unchanged R5 CTMC cascade.

Import performs no model construction, Poisson evaluation, or numerical query.
The theorem and operational assumptions are in UNIFORM_NUMERICS_ZH.md.
"""
from fractions import Fraction as F

D = F(8, 25)
T = F(6, 5)
UNIT = F(1, 1 << 53)
TINY = F(1, 1 << 1074)
STORAGE_DEN = 1 << 48
NUMERIC_GATE = F(1, 10**10)
TAIL_GATE = F(1, 10**20)
GRIDS = {"coarse": (F(1, 8), 192), "fine": (F(1, 16), 512)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _tick(callback, name):
    if callback is not None:
        callback(name)


def power_two(exponent):
    require(type(exponent) is int and -2048 <= exponent <= 2048,
            "Frozen rational power-of-two range")
    return F(1 << max(exponent, 0), 1 << max(-exponent, 0))


def rounding(operations, tick=None):
    require(type(operations) is int and 0 <= operations < (1 << 52),
            "Declared binary64 operation count")
    _tick(tick, "rounding_envelope")
    denominator = 1 - operations * UNIT
    return operations * UNIT / denominator, operations * TINY / denominator


def derive(grid, tick=None):
    require(type(grid) is str and grid in GRIDS, "Frozen CTMC grid")
    _tick(tick, "uniform_bound")
    delta, degree = GRIDS[grid]
    nu = 2 * D / delta**2
    maximum = nu * T
    maximum_ceiling = -((-maximum.numerator) // maximum.denominator)
    x = maximum / 512
    require(0 < x < F(2, 5) and maximum < degree + 2,
            "Frozen exponential and tail domains")
    term = F(1)
    for n in range(1, 50):
        _tick(tick, "remainder_term")
        term = term * x / n
    remainder = term / (1 - x / 50)
    require(0 < 512 * remainder < 1, "Seed relative perturbation domain")
    rho = 512 * remainder / (1 - 512 * remainder)
    _tick(tick, "power_of_two")
    rounded_exp = power_two(2 * maximum_ceiling - 512)
    width = 2 * rho + (2046 + 2 * degree) * rounded_exp
    weight_error = (1 + UNIT) * width / 2 + UNIT + (degree + 1) * TINY
    _tick(tick, "power_of_two")
    chernoff = power_two(2 * maximum_ceiling - degree - 1)
    tail = ((1 + rho) * chernoff + (degree + 1024) * rounded_exp) / (
        1 - maximum / (degree + 2))
    gp, sp = rounding(5 * degree + 3, tick)
    power_error = gp + sp
    gd, sd = rounding(2 * (degree + 1), tick)
    dot_error = gd * (1 + weight_error) * (1 + power_error) + sd
    initial_error = F(2, STORAGE_DEN)
    row_error = F(4, STORAGE_DEN)
    cdf = (tail + weight_error + (1 + weight_error) * power_error
           + dot_error + initial_error + maximum * row_error)
    gc, sc = rounding(6, tick)
    count = 6 * cdf + 6 * gc * (1 + cdf) + sc
    gm, sm = rounding(5, tick)
    mixed = count + gm * (6 + count) + sm
    return {
        "schema": "hepta.hcsn.ctmc.uniform-arithmetic-bound.v1",
        "grid": grid, "delta": delta, "K": degree, "D": D, "T": T,
        "nu": nu, "Z": maximum, "ceil_Z": maximum_ceiling, "X": x,
        "taylor_remainder": remainder, "relative_seed_error": rho,
        "fixed_point_exp_amplification": rounded_exp,
        "sum_interval_width": width, "weight_l1_error": weight_error,
        "poisson_chernoff_tail": chernoff,
        "recorded_geometric_tail": tail,
        "power_and_initial_dot_error": power_error,
        "weighted_sum_arithmetic_error": dot_error,
        "initial_storage_l1_error": initial_error,
        "matrix_storage_row_l1_error": row_error,
        "semigroup_storage_error": maximum * row_error,
        "cdf_error": cdf, "count_error": count, "mixed_error": mixed,
        "tail_gate": tail <= TAIL_GATE,
        "numeric_gate": mixed <= NUMERIC_GATE,
        "required_assumptions": {
            "binary64_round_to_nearest": True,
            "gradual_underflow": True,
            "unfused_explicit_arithmetic_order": True,
            "exact_fraction_time_and_refractory_shift": True,
            "nonnegative_row_stochastic_dyadic_storage": True,
            "at_most_three_matrix_slots": True,
            "at_most_two_initial_slots": True,
            "at_most_six_count_terms": True,
            "fraction_to_float_error_checked_per_weight": True,
        },
    }
