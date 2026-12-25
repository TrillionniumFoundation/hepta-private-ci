"""Fixed literal boundaries and fixed-coordinate real model controls."""
import struct
from binary64_reference import affine_reference

INVALID = 0xffffffff
CAPACITY = 0xfffffffe
NONFINITE_INPUT = 0xfffffffb
NONFINITE_RESULT = 0xfffffffa
FILL_WORD = 0x5a5a5a5a5a5a5a5a

# name, op, left bits, right bits, literal result bits; None means input refusal.
LITERALS = (
    ("S01_add_opposite_zeros", 0, 0, 0x8000000000000000, 0),
    ("S02_add_negative_zeros", 0, 0x8000000000000000, 0x8000000000000000, 0x8000000000000000),
    ("S03_add_even_half", 0, 0x3ff0000000000000, 0x3ca0000000000000, 0x3ff0000000000000),
    ("S04_add_odd_half", 0, 0x3ff0000000000001, 0x3ca0000000000000, 0x3ff0000000000002),
    ("S05_add_min_subnormals", 0, 1, 1, 2),
    ("S06_add_normal_boundary", 0, 0x000fffffffffffff, 1, 0x0010000000000000),
    ("S07_add_cancellation", 0, 0x3ff0000000000000, 0xbff0000000000000, 0),
    ("S08_add_overflow", 0, 0x7fefffffffffffff, 0x7fefffffffffffff, 0x7ff0000000000000),
    ("S09_mul_negative_zero", 2, 0x8000000000000000, 0x3ff0000000000000, 0x8000000000000000),
    ("S10_mul_to_subnormal", 2, 0x0010000000000000, 0x3fe0000000000000, 0x0008000000000000),
    ("S11_mul_even_underflow", 2, 1, 0x3fe0000000000000, 0),
    ("S12_mul_odd_underflow", 2, 3, 0x3fe0000000000000, 2),
    ("S13_mul_overflow", 2, 0x7fefffffffffffff, 0x4000000000000000, 0x7ff0000000000000),
    ("S14_mul_negative_underflow", 2, 0x8000000000000001, 0x3fe0000000000000, 0x8000000000000000),
    ("S15_refuse_nan", 0, 0x7ff8000000000001, 0x3ff0000000000000, None),
    ("S16_refuse_infinity", 2, 0x7ff0000000000000, 0x3ff0000000000000, None),
)


def case(name, module, source, output, returned, workspace=0, counters=None, scope="literal"):
    return {"name": name, "module": module, "source": source,
            "capacity": len(output), "workspace_size": workspace,
            "expected_output": output, "expected_return": returned,
            "expected_counters": counters, "scope": scope}


def all_cases(wire, reference):
    result = []
    for name, op, left, right, expected in LITERALS:
        if expected is not None:
            actual = reference.apply(op, left, right)
            if actual != expected:
                raise ValueError("independent_reference_literal_disagreement:" + name)
        result.append(case(name, "scalar", struct.pack("<3Q", op, left, right),
                           b"\xa5" * 8 if expected is None else struct.pack("<Q", expected),
                           INVALID if expected is None else 8))
    word = lambda offset: int.from_bytes(wire[offset:offset + 8], "little")
    model_operations = [
        ("M01_first_coordinate", 2, word(6680), word(119864)),
        ("M02_first_mask_coordinate", 2, word(6680 + 8 * 64), word(119864 + 8 * 64)),
        ("M03_last_coordinate", 2, word(6680 + 8 * 4095), word(119864 + 8 * 127)),
    ]
    first_product = None
    for name, op, left, right in model_operations:
        expected = reference.apply(op, left, right)
        if first_product is None:
            first_product = expected
        result.append(case(name, "scalar", struct.pack("<3Q", op, left, right),
                           struct.pack("<Q", expected), 8, scope="fixed_real_model_scalar"))
    left, right = word(6424), first_product
    expected = reference.apply(0, left, right)
    result.append(case("M04_first_bias_plus_first_product", "scalar",
                       struct.pack("<3Q", 0, left, right), struct.pack("<Q", expected),
                       8, scope="fixed_real_model_scalar"))
    expected = affine_reference(wire, reference)
    result.append(case("A00_real_encoder0_row0", "affine", wire, expected, 256,
                       288, [4096, 4096, 32, 1], "real_seed7103_id1059"))
    untouched = b"\xa5" * 256
    result.append(case("A01_short_input", "affine", wire[:-1], untouched,
                       INVALID, 288, [FILL_WORD] * 4, "modified_bytes_refusal"))
    result.append(case("A02_short_output", "affine", wire, untouched[:-1],
                       CAPACITY, 288, [FILL_WORD] * 4, "modified_bytes_refusal"))
    result.append(case("A03_short_workspace", "affine", wire, untouched,
                       CAPACITY, 287, [FILL_WORD] * 4, "modified_bytes_refusal"))
    controls = (
        ("A04_nan_first_input", [(119864, 0x7ff8000000000001)],
         NONFINITE_INPUT, [0, 0, 0, 0]),
        ("A05_nan_last_weight", [(6680 + 8 * 4095, 0x7ff8000000000001)],
         NONFINITE_INPUT, [4095, 4095, 31, 0]),
        ("A06_infinite_last_bias", [(6424 + 8 * 31, 0x7ff0000000000000)],
         NONFINITE_INPUT, [4096, 4096, 31, 0]),
        ("A07_finite_product_overflow", [(119864 + 8 * 127, 0x4000000000000000),
                                        (6680 + 8 * 4095, 0x7fefffffffffffff)],
         NONFINITE_RESULT, [4096, 4095, 31, 0]),
    )
    for name, edits, returned, counters in controls:
        mutated = bytearray(wire)
        for offset, value in edits:
            mutated[offset:offset + 8] = struct.pack("<Q", value)
        result.append(case(name, "affine", bytes(mutated), untouched, returned,
                           288, counters, "modified_bytes_refusal"))
    if len(result) != 28 or len({item["name"] for item in result}) != 28:
        raise ValueError("fixed_case_inventory")
    if sum(reference.returned.values()) != 8242:
        raise ValueError("fixed_reference_work")
    return result
