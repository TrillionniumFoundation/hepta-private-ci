"""Weight-only fixed-point design; no generator, training, or data access.

The certificate concerns the exact real linear map represented by stored F64
weights. It is not a theorem about NumPy's rounded softmax implementation.
"""
from fractions import Fraction
import math

SCHEMA = "hepta.quantized-actor.profile.v1"
INPUT_EXPONENTS = (12, 16, 20, 24, 28)
WEIGHT_EXPONENTS = tuple(range(31))
REMAINING_LIMIT = 1024
ACCUMULATOR_LIMIT = (1 << 62) - 1
ARMS = ("confidence", "state", "blind")


def rational(value):
    return Fraction.from_float(float(value))


def encode_fraction(value):
    return [str(value.numerator), str(value.denominator)]


def round_even(value):
    """Nearest integer, exact halfway ties to the even integer, including <0."""
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + int(2 * remainder > value.denominator or
                          (2 * remainder == value.denominator and quotient % 2))


def domain(arm):
    if arm not in ARMS:
        raise ValueError("Unknown visible-feature arm")
    upper = [1] * 96
    upper[92] = REMAINING_LIMIT
    discrete = set(range(16, 26)) | {90, 91}
    if arm != "confidence":
        upper[93:] = [0] * 3
    if arm == "blind":
        upper[:90] = [0] * 90
    return upper, discrete


def finite_parameters(weight, bias):
    if len(weight) != 96 or any(len(row) != 3 for row in weight) or len(bias) != 3:
        raise ValueError("Expected weight[96,3] and bias[3]")
    values = [float(v) for row in weight for v in row] + [float(v) for v in bias]
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Nonfinite frozen parameter")
    return [[rational(v) for v in row] for row in weight], [rational(v) for v in bias]


def candidate(weight, bias, arm, input_exponent, weight_exponent):
    upper, discrete = domain(arm)
    sx, sw = 1 << input_exponent, 1 << weight_exponent
    denominator = sx * sw
    integer_weight = [[round_even(v * sw) for v in row] for row in weight]
    integer_bias = [round_even(v * denominator) for v in bias]
    input_limit = [u * sx for u in upper]
    bounds = [abs(integer_bias[j]) + sum(input_limit[i] * abs(integer_weight[i][j])
              for i in range(96)) for j in range(3)]
    if (any(v < -(1 << 63) or v > (1 << 63) - 1 for row in integer_weight for v in row)
            or any(v > ACCUMULATOR_LIMIT for v in bounds)):
        return None
    error = []
    for j in range(3):
        value = abs(bias[j] - Fraction(integer_bias[j], denominator))
        for i in range(96):
            input_error = Fraction(0) if i in discrete or not upper[i] else Fraction(1, 2 * sx)
            value += abs(weight[i][j]) * input_error
            value += upper[i] * abs(weight[i][j] - Fraction(integer_weight[i][j], sw))
        error.append(value)
    thresholds = [[(denominator * (error[a] + error[b])).numerator //
                   (denominator * (error[a] + error[b])).denominator + 1
                   for b in range(3)] for a in range(3)]
    return dict(input_exponent=input_exponent, weight_exponent=weight_exponent,
                score_denominator=denominator, input_abs_limits=input_limit,
                integer_weight=integer_weight, integer_bias=integer_bias,
                accumulator_abs_bounds=bounds, real_logit_error=error,
                strict_gap_thresholds=thresholds)


def build_profile(weight, bias, arm, actor_id, weight_file_sha256):
    """Minimize a public-domain worst-error bound; never inspect input samples."""
    exact_weight, exact_bias = finite_parameters(weight, bias)
    choices = []
    feasible_count = 0
    for s in INPUT_EXPONENTS:
        for t in WEIGHT_EXPONENTS:
            item = candidate(exact_weight, exact_bias, arm, s, t)
            if item is not None:
                feasible_count += 1
                error = item["real_logit_error"]
                choices.append(((max(error), sum(error), -s, -t), item))
    if not choices:
        raise ValueError("No allowed scale has a proved i64 accumulation bound")
    _, chosen = min(choices, key=lambda pair: pair[0])
    chosen["real_logit_error"] = [encode_fraction(v) for v in chosen["real_logit_error"]]
    return dict(schema=SCHEMA, actor_id=actor_id, arm=arm,
                weight_file_sha256=weight_file_sha256,
                raw_weight_hex=[[float(v).hex() for v in row] for row in weight],
                raw_bias_hex=[float(v).hex() for v in bias],
                input_exponent_candidates=list(INPUT_EXPONENTS),
                weight_exponent_candidates=list(WEIGHT_EXPONENTS),
                feasible_format_count=feasible_count,
                scale_rule="min(max(E),sum(E),-s,-t), exact rational comparison",
                remaining_fast_domain=[-REMAINING_LIMIT, REMAINING_LIMIT],
                accumulator_limit=ACCUMULATOR_LIMIT,
                certification_target="exact-real-linear-argmax-only", **chosen)


def visible_input(values, arm):
    """Validate raw deployment coordinates; an out-of-range finite r is allowed."""
    upper, _ = domain(arm)
    if len(values) != 96:
        raise ValueError("Expected exactly 96 raw features")
    x = [float(v) for v in values]
    if not all(math.isfinite(v) for v in x):
        raise ValueError("Nonfinite actor input")
    for i, value in enumerate(x):
        if i == 92:
            continue
        lower = -upper[i] if i < 16 else 0
        if not lower <= value <= upper[i]:
            raise ValueError("Feature outside its public raw domain: " + str(i))
    if any(x[i] not in (0.0, 1.0) for i in (90, 91)) or sum(x[90:92]) > 1:
        raise ValueError("Invalid pre-decision used flags")
    if arm != "blind" and (any(v not in (0.0, 1.0) for v in x[16:26]) or sum(x[16:26]) != 1):
        raise ValueError("Invalid one-hot text context")
    return x


def quantize_input(values, profile):
    x = visible_input(values, profile["arm"])
    if abs(x[92]) > REMAINING_LIMIT:
        return None
    # Positive power-of-two scaling is exact for this bounded F64 input domain.
    result = [round(math.ldexp(v, profile["input_exponent"])) for v in x]
    if any(abs(v) > limit for v, limit in zip(result, profile["input_abs_limits"])):
        raise ArithmeticError("Quantized input escaped its proved integer box")
    return result


def integer_oracle(integers, profile):
    """Qualification only: exact Python integers, never a native substitute."""
    if len(integers) != 96 or any(type(v) is not int for v in integers):
        raise ValueError("Invalid integer oracle input")
    if any(abs(v) > lim for v, lim in zip(integers, profile["input_abs_limits"])):
        raise ValueError("Oracle input outside proved box")
    result = list(profile["integer_bias"])
    for i, value in enumerate(integers):
        for j in range(3):
            result[j] += value * profile["integer_weight"][i][j]
            if abs(result[j]) > profile["accumulator_abs_bounds"][j]:
                raise ArithmeticError("Intermediate accumulator violated proof")
    return result


def exact_real_oracle(values, profile, legal):
    """Qualification only: exact dyadic logits, with first-index tie breaking."""
    x = visible_input(values, profile["arm"])
    weight = [[rational(float.fromhex(v)) for v in row] for row in profile["raw_weight_hex"]]
    bias = [rational(float.fromhex(v)) for v in profile["raw_bias_hex"]]
    logits = [bias[j] + sum(rational(x[i]) * weight[i][j] for i in range(96)) for j in range(3)]
    allowed = [i for i, keep in enumerate(legal) if keep]
    if len(legal) != 3 or not allowed:
        raise ValueError("Invalid oracle menu")
    return max(allowed, key=lambda i: (logits[i], -i)), logits


def certify_integer_action(scores, legal, profile):
    if len(scores) != 3 or any(type(v) is not int for v in scores):
        raise ValueError("Expected three exact signed integer scores")
    if len(legal) != 3 or any(type(v) is not bool for v in legal) or not legal[0]:
        raise ValueError("STOP must belong to a three-action Boolean menu")
    if any(abs(v) > bound for v, bound in zip(scores, profile["accumulator_abs_bounds"])):
        raise ArithmeticError("Native result outside proved accumulator range")
    allowed = [i for i, keep in enumerate(legal) if keep]
    selected = max(allowed, key=lambda i: (scores[i], -i))
    passed = all(scores[selected] - scores[i] >= profile["strict_gap_thresholds"][selected][i]
                 for i in allowed if i != selected)
    return selected, passed
