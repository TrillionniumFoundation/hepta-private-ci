"""Independent dyadic/owned-layout reference; no codegen or prior oracle import."""
from fractions import Fraction


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dyadic(bits):
    require(type(bits) is int and 0 <= bits < (1 << 64), "Exact unsigned binary64 bits")
    exponent, fraction = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    require(exponent != 2047, "Nonfinite has no dyadic reference value")
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = Fraction(mantissa << power) if power >= 0 else Fraction(mantissa, 1 << -power)
    return -value if bits >> 63 else value


def nearest_even(value):
    """Signed floor plus nonnegative remainder, including negative halfway ties."""
    floor = value.numerator // value.denominator
    remainder = value.numerator - floor * value.denominator
    doubled = 2 * remainder
    return floor + int(doubled > value.denominator or
                       (doubled == value.denominator and floor % 2 != 0))


def vector_reference(bits, arm, scale):
    require(arm in ("confidence", "state", "blind") and type(scale) is int
            and scale in (20, 24), "Reference arm/scale")
    require(len(bits) == 96 and all(type(v) is int and 0 <= v < (1 << 64) for v in bits),
            "Reference vector must contain 96 u64 values")
    if any(((v >> 52) & 2047) == 2047 for v in bits):
        return 12, None
    x = [dyadic(v) for v in bits]
    for i, value in enumerate(x):
        if i == 92:
            continue
        hidden = (arm == "blind" and i < 90) or (arm != "confidence" and i >= 93)
        lower, upper = ((0, 0) if hidden else (-1, 1) if i < 16 else (0, 1))
        if value < lower or value > upper:
            return 13, None
    if any(x[i] not in (0, 1) for i in (90, 91)) or x[90] + x[91] > 1:
        return 14, None
    if arm != "blind" and (any(v not in (0, 1) for v in x[16:26]) or sum(x[16:26]) != 1):
        return 15, None
    if abs(x[92]) > 1024:
        return 16, None
    return 0, [nearest_even(v * (1 << scale)) for v in x]


def integer_scores(integers, profile):
    weight, bias = profile["integer_weight"], profile["integer_bias"]
    limits, bounds = profile["input_abs_limits"], profile["accumulator_abs_bounds"]
    require(len(weight) == len(integers) == len(limits) == 96 and len(bias) == len(bounds) == 3
            and all(len(row) == 3 for row in weight), "Reference actor shape")
    require(all(type(v) is int for row in weight for v in row)
            and all(type(v) is int for v in [*integers, *bias, *limits, *bounds]), "Integer reference coefficients")
    require(all(abs(v) <= limit for v, limit in zip(integers, limits)), "Reference input box")
    calculated = [abs(bias[j]) + sum(limits[i] * abs(weight[i][j]) for i in range(96)) for j in range(3)]
    require(calculated == bounds and max(bounds) <= (1 << 62) - 1, "Reference absolute prefix bound")
    result = list(bias)
    for i, value in enumerate(integers):
        for j in range(3):
            result[j] += value * weight[i][j]
            require(abs(result[j]) <= bounds[j], "Reference prefix exceeded the retained bound")
    return result


def owned_layout(kind, layout):
    """Allocation indices/offsets, not arbitrary process addresses; each is 2048B."""
    require(kind in ("diagnostic", "actor"), "Reference export kind")
    output = 768 if kind == "diagnostic" else 24
    positions = {
        "separate": (0, 32, 1, 32, 2), "unaligned": (0, 33, 1, 35, 2),
        "adjacent_forward": (0, 32, 0, 800, 1),
        "adjacent_reverse": (0, 32 + output, 0, 32, 1),
        "same": (0, 32, 0, 32, 1), "overlap_forward": (0, 32, 0, 33, 1),
        "overlap_reverse": (0, 33, 0, 32, 1),
    }
    require(layout in positions, "Unknown owned layout")
    return positions[layout]


def reference_case(case, arm, scale, kind, profile=None):
    """Full packed-u64 expectation with source-then-output ABI guard priority."""
    nominal_output = 768 if kind == "diagnostic" else 24
    source_len, output_len = case.get("source_len", 768), case.get("output_len", nominal_output)
    source_null, output_null = case.get("source_null", False), case.get("output_null", False)
    require(all(type(n) is int and 0 <= n <= 769 for n in (source_len, output_len))
            and type(source_null) is bool and type(output_null) is bool, "Owned fixture lengths/null flags")
    si, so, oi, oo, allocations = owned_layout(kind, case.get("layout", "separate"))
    require(so + max(source_len, 768) <= 2048 and oo + output_len <= 2048
            and 0 <= si < allocations and 0 <= oi < allocations, "Fully owned claimed ranges")
    status = 0
    for length, null in ((source_len, source_null), (output_len, output_null)):
        if length > 768:
            status = 1 << 32
            break
        if length and null:
            status = 2 << 32
            break
    if not status and source_len and output_len and si == oi and so + source_len > oo and oo + output_len > so:
        status = 4 << 32
    if not status:
        status = 10 if source_len != 768 else 11 if output_len != nominal_output else 0
    integers, output = None, None
    if not status:
        status, integers = vector_reference(case["bits"], arm, scale)
        if status == 0:
            if kind == "actor":
                require(profile is not None and profile["arm"] == arm and profile["input_exponent"] == scale,
                        "Retained profile must match this reference invocation")
                values = integer_scores(integers, profile)
            else:
                values = integers
            output = b"".join(v.to_bytes(8, "little", signed=True) for v in values)
    if "planned_u64" in case:
        require(status == case["planned_u64"], "Declared buffer/priority expectation disagrees with reference")
    return dict(returned_u64=status, abi_status=status >> 32, core_status=status & 0xFFFFFFFF,
                integers=integers, output_hex=None if output is None else output.hex())
