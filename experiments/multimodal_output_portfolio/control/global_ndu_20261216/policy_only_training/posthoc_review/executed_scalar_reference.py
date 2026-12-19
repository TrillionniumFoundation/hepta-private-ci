"""Exact rational scalar reference for the frozen 16-by-64 teacher comparison.

Inputs are saved finite F64 return words. The reference risk is exactly 7/10,
not the runtime's F64 0.7 word, and no actor, sampler or RNG is executed.
All reported rational endpoints use hexadecimal integers to avoid Python's
decimal integer-string conversion limit for legitimate subnormal F64 inputs.
"""
from fractions import Fraction
from math import isfinite, isqrt


PROMPTS = 16
REPLICAS = 64
SAMPLES = PROMPTS * REPLICAS
ETA = Fraction(7, 10)
EXP_DEGREE = 32
LOG_TERMS = 32
SQRT_BITS = 80
LOWER_HEX = "-0x1.eb851eb851eb8p-3"
UPPER_HEX = "0x1.0000000000000p+0"
RUNTIME_ETA_HEX = "0x1.6666666666666p-1"


def _rational(value):
    return {"numerator_hex": hex(value.numerator),
            "denominator_hex": hex(value.denominator)}


def _interval(value):
    lower, upper = value
    if lower > upper:
        raise ArithmeticError("reversed rational interval")
    return {"lower": _rational(lower), "upper": _rational(upper)}


def _f64(value, name):
    if type(value) is not float or not isfinite(value):
        raise ValueError(name + " must be an actual finite Python F64 word")
    return Fraction.from_float(value)


def _bounds(words):
    if type(words) not in (tuple, list) or len(words) != 2:
        raise ValueError("bounds must contain the two original profile words")
    lower, upper = (_f64(words[0], "lower"), _f64(words[1], "upper"))
    if words[0].hex() != LOWER_HEX or words[1].hex() != UPPER_HEX:
        raise ValueError("bounds differ from the frozen actor's computed F64 profile")
    return lower, upper


def _returns(words, count, name, bounds):
    if type(words) not in (tuple, list) or len(words) != count:
        raise ValueError(name + " has the wrong fixed prompt/replica length")
    snapshot = tuple(words)
    values = []
    for index, word in enumerate(snapshot):
        value = _f64(word, name + "[" + str(index) + "]")
        if not bounds[0] <= value <= bounds[1]:
            raise ValueError(name + " escaped the declared return bounds")
        values.append(value)
    return values, [word.hex() for word in snapshot]


def _exp_interval(x):
    if type(x) is not Fraction or abs(x) > 1:
        raise ValueError("the frozen exponential proof requires exact |x| <= 1")
    total = term = Fraction(1)
    for k in range(1, EXP_DEGREE + 1):
        term = term * x / k
        total += term
    remainder = 3 * abs(term * x) / (EXP_DEGREE + 1)
    lower, upper = total - remainder, total + remainder
    if lower <= 0 or lower > upper:
        raise ArithmeticError("positive exponential enclosure invariant failed")
    return lower, upper


def _utility_interval(reward):
    lower, upper = _exp_interval(-ETA * reward)
    return (1 - upper) / ETA, (1 - lower) / ETA


def _positive_log_interval(t):
    if type(t) is not Fraction or not 0 < t < 1:
        raise ValueError("positive atanh-series argument required")
    power, total = t, Fraction(0)
    square = t * t
    for k in range(LOG_TERMS):
        total += 2 * power / (2 * k + 1)
        power *= square
    remainder = 2 * power / ((2 * LOG_TERMS + 1) * (1 - square))
    return total, total + remainder


def _log40_interval():
    two = _positive_log_interval(Fraction(1, 3))
    five_fourths = _positive_log_interval(Fraction(1, 9))
    return (5 * two[0] + five_fourths[0],
            5 * two[1] + five_fourths[1])


def _sqrt_interval(value):
    if type(value) is not Fraction or value < 0:
        raise ValueError("nonnegative exact square-root argument required")
    scale = 1 << SQRT_BITS
    scaled_numerator = value.numerator * scale * scale
    root = isqrt(scaled_numerator // value.denominator)
    exact = root * root * value.denominator == scaled_numerator
    return Fraction(root, scale), Fraction(root if exact else root + 1, scale)


def _radius(bounds):
    low_u, high_u = _utility_interval(bounds[0]), _utility_interval(bounds[1])
    width = high_u[0] - low_u[1], high_u[1] - low_u[0]
    if width[0] <= 0:
        raise ArithmeticError("utility width must be positive")
    logarithm = _log40_interval()
    root_lower = _sqrt_interval(logarithm[0] / (2 * SAMPLES))[0]
    root_upper = _sqrt_interval(logarithm[1] / (2 * SAMPLES))[1]
    radius = 2 * width[0] * root_lower, 2 * width[1] * root_upper
    return width, logarithm, (root_lower, root_upper), radius


def _comparison(candidate, baseline, radius, *, static):
    total_lower, total_upper = Fraction(0), Fraction(0)
    for index, current in enumerate(candidate):
        reference = baseline[index // REPLICAS if static else index]
        pair = current[0] - reference[1], current[1] - reference[0]
        total_lower += pair[0]
        total_upper += pair[1]
    mean = total_lower / SAMPLES, total_upper / SAMPLES
    conditional_lower = mean[0] - radius[1]
    return {
        "pair_order": "prompt_major_replica_minor",
        "pair_count": SAMPLES,
        "pair_interval_endpoints_saved": False,
        "pair_intervals_recomputable_from_saved_input_words": True,
        "empirical_mean_utility_difference_interval": _interval(mean),
        "conditional_hoeffding_gain_lower": _rational(conditional_lower),
        "scalar_lower_is_strictly_positive": conditional_lower > 0,
        "accepted": False,
        "probabilistic_and_totalization_contract_verified": False,
    }


def teacher_scalar_reference(candidate_returns, incumbent_returns, static_returns, *, bounds):
    """Enclose the two frozen comparisons; perform no experiment or acceptance.

    Arrays are original saved return words: 1024 candidate, 1024 incumbent,
    and 16 deterministic static returns. No alternate sample count, delta,
    reference eta, center, return bounds or baseline layout is admitted.
    Raw-file identity, complete-cohort provenance, a declared total payoff map,
    candidate freezing and the independent-world hypothesis are external.
    """
    admitted_bounds = _bounds(bounds)
    admitted = {
        "candidate": _returns(candidate_returns, SAMPLES, "candidate", admitted_bounds),
        "incumbent": _returns(incumbent_returns, SAMPLES, "incumbent", admitted_bounds),
        "static_stop": _returns(static_returns, PROMPTS, "static_stop", admitted_bounds),
    }
    utilities = {name: [_utility_interval(value) for value in values]
                 for name, (values, _) in admitted.items()}
    width, logarithm, root, radius = _radius(admitted_bounds)
    return {
        "schema": "hepta.teacher.saved_f64_exact_scalar_reference.v1",
        "arithmetic_complete": True,
        "reference_eta": _rational(ETA),
        "runtime_eta_word_not_identical_to_reference": RUNTIME_ETA_HEX,
        "reference_center": _rational(Fraction(0)),
        "bounds_words": [LOWER_HEX, UPPER_HEX],
        "input_return_words": {name: words for name, (_, words) in admitted.items()},
        "fixed_design": {"prompts": PROMPTS, "replicas": REPLICAS,
                         "pairs": SAMPLES, "comparisons": 2,
                         "one_sided_delta_each": _rational(Fraction(1, 40))},
        "method": {"exp_degree": EXP_DEGREE, "log_atanh_terms": LOG_TERMS,
                   "sqrt_grid_bits": SQRT_BITS, "integer_encoding": "hexadecimal"},
        "utility_width_interval": _interval(width),
        "log40_interval": _interval(logarithm),
        "sqrt_log40_over_2N_interval": _interval(root),
        "hoeffding_radius_interval": _interval(radius),
        "comparisons": {
            "incumbent": _comparison(utilities["candidate"], utilities["incumbent"],
                                     radius, static=False),
            "static_stop": _comparison(utilities["candidate"], utilities["static_stop"],
                                       radius, static=True),
        },
        "accepted": False,
        "actual_input_independence_proved": False,
        "totalized_execution_target_proved": False,
        "ideal_continuous_law_error_bound": None,
        "original_torch_scalar_words_reconstructed": False,
        "current_frozen_trial_acceptance_modified": False,
    }
