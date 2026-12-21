"""Finite synthetic vector/owned-buffer plans; iteration is an execution step."""
from itertools import chain, combinations

ARMS, SCALES = ("confidence", "state", "blind"), (20, 24)
SIGN, ONE, LIMIT = 1 << 63, 0x3FF0000000000000, 0x4090000000000000
USED = ((0, 0), (ONE, 0), (0, ONE))
BOUNDARIES = (("negative_zero", SIGN), ("positive_min_subnormal", 1),
    ("one_inside", ONE - 1), ("one", ONE), ("one_outside", ONE + 1),
    ("negative_min_subnormal", SIGN | 1), ("negative_one_inside", SIGN | (ONE - 1)),
    ("negative_one", SIGN | ONE), ("negative_one_outside", SIGN | (ONE + 1)))
NONFINITE = (("positive_infinity", 0x7FF0000000000000),
    ("negative_infinity", 0xFFF0000000000000), ("quiet_nan", 0x7FF8000000000001),
    ("signaling_nan", 0x7FF0000000000001))
MATH_COUNTS = {"confidence": 1329, "state": 1329, "blind": 1295}
MATH_STATUSES = {
    "confidence": {0: 461, 12: 389, 13: 430, 14: 9, 15: 34, 16: 6},
    "state": {0: 452, 12: 389, 13: 439, 14: 9, 15: 34, 16: 6},
    "blind": {0: 137, 12: 388, 13: 756, 14: 8, 16: 6},
}
TOTAL_CALLS = 32236
TOTAL_STATUSES = {0: 8496, 10: 96, 11: 156, 12: 9328, 13: 13000,
    14: 208, 15: 544, 16: 144, 1 << 32: 96, 2 << 32: 72, 4 << 32: 96}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def base(arm, token=0, used=(0, 0)):
    values = [0] * 96
    if arm != "blind":
        values[16 + token] = ONE
    values[90:92] = used
    return values


def replace(values, changes):
    result = list(values)
    for index, value in changes:
        result[index] = value
    return result


def record(group, name, bits, **fields):
    return dict(id=group + ":" + name, group=group, bits=bits, layout="separate", **fields)


def continuous(arm, magnitude, negative):
    values = base(arm)
    signed = magnitude | (SIGN if negative else 0)
    if arm != "blind":
        values[:16] = [signed] * 16
        values[26:90] = [magnitude] * 64
    if arm == "confidence":
        values[93:96] = [magnitude] * 3
    values[92] = signed
    return values


def exact_dyadic_bits(numerator, power):
    """Encode only exactly representable small dyadics used by dense fixtures."""
    if numerator == 0:
        return 0
    magnitude = abs(numerator)
    highest = magnitude.bit_length() - 1
    exponent = highest + power + 1023
    require(highest <= 52 and 1 <= exponent <= 2046, "Exact normal fixture encoding")
    fraction = (magnitude << (52 - highest)) - (1 << 52)
    return (SIGN if numerator < 0 else 0) | (exponent << 52) | fraction


def mathematical_cases(arm, scale):
    require(arm in ARMS and type(scale) is int and scale in SCALES, "Fixture arm/scale")
    for token in range(1 if arm == "blind" else 10):
        for state, flags in enumerate(USED):
            yield record("anchors", f"token{token}_used{state}", base(arm, token, flags))
    for index in range(96):
        # Keep a different hot lane when testing any text lane, so signed zero
        # is legal and an inserted one tests the two-hot rejection explicitly.
        initial = base(arm, token=1 if index == 16 else 0)
        for label, bits in BOUNDARIES:
            yield record("lane_boundaries", f"lane{index}_{label}", replace(initial, [(index, bits)]))
        for label, bits in NONFINITE:
            yield record("nonfinite", f"lane{index}_{label}", replace(initial, [(index, bits)]))
    for parity, midpoint in enumerate(((1022 - scale) << 52,
                                      ((1023 - scale) << 52) | (1 << 51))):
        for neighbor in (-1, 0, 1):
            for negative in (False, True):
                yield record("midpoints", f"parity{parity}_neighbor{neighbor}_negative{int(negative)}",
                             continuous(arm, midpoint + neighbor, negative))
    for label, bits in (("minimum_normal", 1 << 52),
                        ("r54_maximum_mantissa", ((1021 - scale) << 52) | ((1 << 52) - 1))):
        for negative in (False, True):
            yield record("tiny_normals", label + "_negative" + str(int(negative)), continuous(arm, bits, negative))
    for k in range(8):
        values = base(arm, token=k % 10, used=USED[k % 3])
        if arm != "blind":
            for index in range(16):
                values[index] = exact_dyadic_bits((17 * index + 31 * k) % 257 - 128, -8)
            for index in range(26, 90):
                values[index] = exact_dyadic_bits((17 * index + 31 * k) % 257, -8)
        if arm == "confidence":
            for index in range(93, 96):
                values[index] = exact_dyadic_bits((17 * index + 31 * k) % 257, -8)
        values[92] = exact_dyadic_bits((311 * k) % 2049 - 1024, 0)
        yield record("dense_dyadics", str(k), values)
    for label, flags in (("both_used", (ONE, ONE)), ("fraction_left", (0x3FE0000000000000, 0)),
                         ("fraction_right", (0, 0x3FE0000000000000))):
        yield record("structure", label, base(arm, used=flags))
    if arm != "blind":
        for label, hot in (("zero_hot", ()), ("two_hot", (0, 1)), ("all_hot", tuple(range(10)))):
            values = base(arm)
            values[16:26] = [ONE if index in hot else 0 for index in range(10)]
            yield record("structure", label, values)
    for label, magnitude in (("limit_inside", LIMIT - 1), ("limit", LIMIT),
        ("limit_outside", LIMIT + 1), ("largest_finite", 0x7FEFFFFFFFFFFFFF), ("two_to_twenty", 0x4130000000000000)):
        for negative in (False, True):
            yield record("remaining", label + "_negative" + str(int(negative)),
                         replace(base(arm), [(92, magnitude | (SIGN if negative else 0))]))
    classes = [("nonfinite", [(95, 0xFFF8000000000001)], 12),
               ("continuous", [(26, SIGN | 1)], 13), ("used", [(90, ONE), (91, ONE)], 14)]
    if arm != "blind":
        classes.append(("onehot", [(i, 0) for i in range(16, 26)], 15))
    classes.append(("remaining", [(92, LIMIT + 1)], 16))
    for left, right in combinations(classes, 2):
        yield record("priority", left[0] + "_before_" + right[0],
                     replace(base(arm), left[1] + right[1]), planned_u64=left[2])
    yield record("priority", "all_errors", replace(base(arm), [pair for item in classes for pair in item[1]]),
                 planned_u64=12)


def buffer_cases(kind, arm):
    require(kind in ("diagnostic", "actor") and arm in ARMS, "Buffer fixture kind/arm")
    output = 768 if kind == "diagnostic" else 24
    specifications = [
        ("separate_valid", 0, {}), ("unaligned_valid", 0, {"layout": "unaligned"}),
        ("adjacent_forward", 0, {"layout": "adjacent_forward"}),
        ("adjacent_reverse", 0, {"layout": "adjacent_reverse"}),
        ("input_zero", 10, {"source_len": 0}), ("input_short", 10, {"source_len": 767}),
        ("input_over", 1 << 32, {"source_len": 769}),
        ("output_zero", 11, {"output_len": 0}), ("output_short", 11, {"output_len": output - 1}),
        ("output_over", 1 << 32, {"output_len": 769}),
        ("both_short", 10, {"source_len": 767, "output_len": output - 1}),
        ("nonfinite_bad_output", 11, {"output_len": output - 1, "nonfinite": True}),
        ("null_input", 2 << 32, {"source_null": True}),
        ("null_input_empty", 10, {"source_null": True, "source_len": 0}),
        ("null_output", 2 << 32, {"output_null": True}),
        ("null_output_empty", 11, {"output_null": True, "output_len": 0}),
        ("same_overlap", 4 << 32, {"layout": "same"}),
        ("overlap_forward", 4 << 32, {"layout": "overlap_forward"}),
        ("overlap_reverse", 4 << 32, {"layout": "overlap_reverse"}),
        ("empty_overlap", 11, {"layout": "same", "output_len": 0}),
        ("extent_before_null", 1 << 32, {"source_len": 769, "source_null": True}),
        ("input_null_before_output_extent", 2 << 32, {"source_null": True, "output_len": 769}),
        ("empty_input_before_output_extent", 1 << 32, {"source_len": 0, "source_null": True, "output_len": 769}),
        ("nonfinite_overlap", 4 << 32, {"layout": "same", "nonfinite": True}),
    ]
    if kind == "actor":
        specifications += [("output_extra", 11, {"output_len": 25}), ("output_maximum_extent", 11, {"output_len": 768})]
    for label, status, changes in specifications:
        values = base(arm)
        if changes.get("nonfinite", False):
            values[95] = 0x7FF8000000000001
        fields = dict(source_len=768, output_len=output, source_null=False, output_null=False)
        fields.update({key: value for key, value in changes.items() if key != "nonfinite"})
        layout = fields.pop("layout", "separate")
        result = record("buffers", label, values, planned_u64=status, **fields)
        result["layout"] = layout
        yield result


def planned_statuses(kind, arm):
    require(kind in ("diagnostic", "actor") and arm in ARMS, "Status-plan kind/arm")
    result = dict(MATH_STATUSES[arm])
    for code, count in {0: 4, 10: 4, 11: 5 if kind == "diagnostic" else 7,
                        1 << 32: 4, 2 << 32: 3, 4 << 32: 4}.items():
        result[code] = result.get(code, 0) + count
    return result


def cases(kind, arm, scale):
    require(kind in ("diagnostic", "actor") and arm in ARMS
            and type(scale) is int and scale in SCALES, "Complete fixture configuration")
    count, seen = 0, set()
    for item in chain(mathematical_cases(arm, scale), buffer_cases(kind, arm)):
        require(item["id"] not in seen, "Duplicate fixture ID")
        seen.add(item["id"])
        count += 1
        yield dict(ordinal=count, **item)
    require(count == MATH_COUNTS[arm] + (24 if kind == "diagnostic" else 26), "Fixture count drift")
