"""58 fixed synthetic fixtures. No fixture is created at module import."""
SIGN = 1 << 63
ONE, TWO, HALF = 0x3ff0000000000000, 0x4000000000000000, 0x3fe0000000000000
MAXIMUM, INF, QNAN, SNAN = 0x7fefffffffffffff, 0x7ff0000000000000, 0x7ff8000000000001, 0x7ff0000000000001
ENVIRONMENTS = (
    ("nearest_clear", 0x000, 0x00), ("downward_sticky", 0x400, 0x25),
    ("upward_sticky", 0x800, 0x38), ("towardzero_all", 0xc00, 0x3d),
)
COUNTS = dict(unique_micro_cases=58, environments=4, micro_calls=232,
              retained_vectors=240, retained_route_decisions=54,
              retained_remaining=6, retained_calls=300, total_native_calls=532)
MICRO_STATUS_PER_ENV = {0: 22, 1: 10, 2: 3, 3: 9, 4: 6,
                        1 << 32: 3, 2 << 32: 3, 4 << 32: 2}


def pack(values):
    if not all(type(v) is int and 0 <= v < 1 << 64 for v in values):
        raise ValueError("Fixtures contain only explicit u64 words")
    return b"".join(v.to_bytes(8, "little") for v in values)


def make(name, group, xs=None, ws=None, bs=None, mask=7, lengths=(768, 2328, 32),
         layout="separate", null=None, expected=0, scores=None, action=None):
    x, parameters = [0] * 96, [0] * 291
    for i, value in (xs or {}).items():
        x[i] = value
    for (i, j), value in (ws or {}).items():
        parameters[3 * i + j] = value
    for j, value in (bs or {}).items():
        parameters[288 + j] = value
    return dict(name=name, group=group, x=pack(x), parameters=pack(parameters),
                mask=mask, lengths=tuple(lengths), layout=layout, null=null,
                expected_u64=expected, expected_scores=scores, expected_action=action)


def cases():
    # Every number is an explicit binary64 word, not a host-float calculation.
    yield make("zero_first_tie", "normal", scores=[0, 0, 0], action=0)
    yield make("zero_only_I", "normal", mask=4, scores=[0, 0, 0], action=2)
    yield make("masked_largest", "normal", bs={0: ONE, 1: TWO, 2: 0x4008000000000000},
               mask=3, scores=[ONE, TWO, 0x4008000000000000], action=1)
    yield make("normal_exact", "normal", xs={0: TWO, 1: SIGN | 0x4008000000000000},
        ws={(0, 0): HALF, (0, 1): SIGN | ONE, (0, 2): TWO,
            (1, 0): ONE, (1, 1): TWO, (1, 2): SIGN | HALF},
        bs={0: 0x3fd0000000000000, 1: SIGN | HALF, 2: ONE},
        scores=[0xbffc000000000000, 0xc021000000000000, 0x401a000000000000], action=2)
    yield make("ordered_cancellation", "normal",
        xs={0: 0x4340000000000000, 1: ONE, 2: SIGN | 0x4340000000000000},
        ws={(i, j): ONE for i in range(3) for j in (0, 1)}, bs={1: ONE},
        scores=[0, ONE, 0], action=1)
    yield make("separate_mul_add", "normal",
        xs={0: 0x3ff0000002000000, 1: SIGN | ONE},
        ws={(0, 0): 0x3feffffffc000000, (1, 0): ONE},
        scores=[0, 0, 0], action=0)
    yield make("minimum_subnormal", "normal", xs={0: 1}, ws={(0, 0): ONE},
               scores=[1, 0, 0], action=0)
    yield make("normal_to_subnormal", "normal", xs={0: 0x0010000000000000},
               ws={(0, 0): HALF}, scores=[0x0008000000000000, 0, 0], action=0)
    yield make("underflow_even_zero", "normal", xs={0: 1}, ws={(0, 0): HALF},
               scores=[0, 0, 0], action=0)
    yield make("underflow_odd_up", "normal", xs={0: 3}, ws={(0, 0): HALF},
               scores=[2, 0, 0], action=0)
    yield make("negative_zero_input", "normal", xs={i: SIGN for i in range(96)},
               bs={j: SIGN for j in range(3)}, scores=[0, 0, 0], action=0)
    yield make("all_negative", "normal",
               bs={0: SIGN | 0x4008000000000000, 1: SIGN | TWO, 2: SIGN | ONE}, action=2)
    yield make("positive_equal", "normal", bs={j: ONE for j in range(3)}, action=0)
    yield make("negative_equal_masked", "normal", bs={j: SIGN | ONE for j in range(3)},
               mask=6, action=1)
    yield make("large_finite", "normal", xs={0: MAXIMUM}, ws={(0, 0): HALF}, action=0)
    yield make("neighboring_logits", "normal", bs={0: ONE, 1: ONE + 1}, action=1)
    yield make("tiny_positive_logit", "normal", bs={1: 0x3c90000000000000}, mask=3, action=1)
    yield make("bias_after_reduction", "normal",
        xs={0: 0x4340000000000000, 1: SIGN | 0x4340000000000000},
        ws={(0, 0): ONE, (1, 0): ONE}, bs={0: ONE}, scores=[ONE, 0, 0], action=0)

    for sign, label in ((0, "positive"), (SIGN, "negative")):
        yield make(label + "_product_overflow", "overflow", xs={0: sign | MAXIMUM},
                   ws={(0, 0): TWO}, expected=4)
        yield make(label + "_sum_overflow", "overflow",
                   xs={0: sign | MAXIMUM, 1: sign | MAXIMUM},
                   ws={(0, 0): ONE, (1, 0): ONE}, expected=4)
        yield make(label + "_bias_overflow", "overflow", xs={0: sign | MAXIMUM},
                   ws={(0, 0): ONE}, bs={0: sign | MAXIMUM}, expected=4)
    for name, options in (
        ("x_qnan", dict(xs={0: QNAN})), ("x_snan_last", dict(xs={95: SNAN})),
        ("x_positive_inf", dict(xs={20: INF})), ("x_negative_inf", dict(xs={95: SIGN | INF})),
        ("weight_qnan", dict(ws={(0, 2): QNAN})),
        ("weight_snan_last", dict(ws={(95, 2): SNAN})),
        ("bias_positive_inf", dict(bs={0: INF})), ("bias_negative_inf", dict(bs={2: SIGN | INF})),
    ):
        yield make(name, "nonfinite", expected=3, **options)
    for index, name in enumerate(("x", "parameters", "out")):
        for delta, suffix in ((-1, "short"), (1, "long")):
            lengths = [768, 2328, 32]
            lengths[index] += delta
            yield make(name + "_" + suffix, "length", lengths=lengths, expected=1)
        lengths = [768, 2328, 32]
        lengths[index] = 0
        yield make(name + "_empty_null", "length", lengths=lengths, null=name, expected=1)
    yield make("mask_empty", "mask", mask=0, expected=2)
    yield make("mask_outside", "mask", mask=8, expected=2)
    yield make("shape_before_mask_domain", "priority", xs={0: SNAN},
               mask=0, lengths=(767, 2328, 32), expected=1)
    yield make("mask_before_domain", "priority", xs={0: SNAN}, mask=0, expected=2)
    yield make("global_domain_before_overflow", "priority",
               xs={0: MAXIMUM, 95: SNAN}, ws={(0, 0): TWO}, expected=3)
    for index, name in enumerate(("x", "parameters", "out")):
        lengths = [768, 2328, 32]
        lengths[index] = 4097
        yield make(name + "_abi_extent", "abi", lengths=lengths, expected=1 << 32)
        yield make(name + "_abi_null", "abi", null=name, expected=2 << 32)
    yield make("out_overlaps_x", "abi", layout="out_overlaps_x", expected=4 << 32)
    yield make("out_overlaps_parameters", "abi", layout="out_overlaps_parameters", expected=4 << 32)
    for layout in ("unaligned", "out_adjacent_after_x", "out_adjacent_before_x", "readonly_overlap"):
        yield make(layout, "layout", layout=layout, scores=[0, 0, 0], action=0)
