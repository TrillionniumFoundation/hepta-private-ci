"""Allocated-buffer domain/ABI controls for the independent full HIA profile."""

import ctypes
import struct


def bits64(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def bits32(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def domain_cases(parameters):
    base = [bits64(.25)] * 4 + list(parameters) + [1, 1, 0, 0]
    changes = [
        ("prior_nan", {0: bits64(float("nan"))}),
        ("prior_infinity", {0: bits64(float("inf"))}),
        ("prior_negative_zero", {0: bits64(-0.0)}),
        ("prior_negative", {0: bits64(-.1)}),
        ("prior_above_one", {0: bits64(1.1)}),
        ("prior_zero_mass", dict.fromkeys(range(4), 0)),
        ("prior_bad_mass", {0: bits64(.5)}),
        ("rate_below_f32_min", {4: bits32(1e-6) - 1}),
        ("rate_above_f32_max", {4: bits32(1e6) + 1}),
        ("rate_nan", {4: 0x7fc00000}),
        ("rate_negative", {4: bits32(-1.0)}),
        ("rate_high_word", {4: parameters[0] | (1 << 32)}),
        ("emission_below_f32_min", {5: bits32(2 ** -24) - 1}),
        ("emission_above_f32_max", {5: bits32(1 - 2 ** -24) + 1}),
        ("emission_not_complement", {5: base[5] + 1}),
        ("emission_wrong_group", {6: base[10], 10: base[6]}),
        ("emission_high_word", {5: base[5] | (1 << 32)}),
        ("emission_nan", {5: 0x7fc00000}),
        ("emission_infinity", {5: 0x7f800000}),
        ("emission_negative", {5: bits32(-.25)}),
        ("observation_code_three", {21: 3}),
        ("elapsed_above_exact_integer", {23: 2 ** 53}),
        ("horizon_above_exact_integer", {24: 2 ** 53}),
    ]
    cases = []
    for name, edits in changes:
        words = base.copy()
        for position, value in edits.items():
            words[position] = value
        cases.append((name, words))
    return base, cases


def rejection_inventory(parameters):
    _base, cases = domain_cases(parameters)
    return ([{"name": name, "words": words} for name, words in cases]
            + [{"name": name} for name in ("input_len_0", "input_len_199", "input_len_201",
                                          "output_len_71", "output_len_73", "input_extent_257",
                                          "output_extent_257", "alias_full", "alias_partial")])


def run_rejections(kernel, parameters, emit):
    base, cases = domain_cases(parameters)
    records = []

    def check(name, words, input_length=200, output_length=72):
        raw = struct.pack("<25Q", *words)
        input_size = max(200, input_length)
        raw += bytes(input_size - 200)
        output_size = max(72, output_length)
        expected = b"\xa5" * output_size
        source = ctypes.create_string_buffer(raw, input_size)
        output = ctypes.create_string_buffer(expected, output_size)
        status = kernel.call_buffers(source, input_length, output, output_length)
        row = {"name": name, "status": status, "abi_status": status >> 32,
               "core_status": status & 0xffffffff,
               "input_unchanged": source.raw == raw, "output_unchanged": output.raw == expected}
        row["passed"] = status != 0 and row["input_unchanged"] and row["output_unchanged"]
        records.append(row)
        emit(row)
        if not row["passed"]:
            raise AssertionError(row)

    for name, words in cases:
        check(name, words)
    for length in (0, 199, 201):
        check(f"input_len_{length}", base, input_length=length)
    for length in (71, 73):
        check(f"output_len_{length}", base, output_length=length)
    check("input_extent_257", base, input_length=257)
    check("output_extent_257", base, output_length=257)
    for name, offset in (("alias_full", 0), ("alias_partial", 160)):
        before = struct.pack("<25Q", *base) + b"\xa5" * 72
        allocation = ctypes.create_string_buffer(before, 272)
        status = kernel.call_buffers(allocation, 200, ctypes.byref(allocation, offset), 72)
        row = {"name": name, "status": status, "abi_status": status >> 32,
               "core_status": status & 0xffffffff, "input_unchanged": allocation.raw[:200] == before[:200],
               "output_unchanged": allocation.raw[offset:offset + 72] == before[offset:offset + 72],
               "entire_allocation_unchanged": allocation.raw == before}
        row["passed"] = status == (4 << 32) and row["entire_allocation_unchanged"]
        records.append(row)
        emit(row)
        if not row["passed"]:
            raise AssertionError(row)
    # Adjacent disjoint loans inside the same live allocation are legal.
    before = struct.pack("<25Q", *base) + b"\xa5" * 72
    allocation = ctypes.create_string_buffer(before, 272)
    status = kernel.call_buffers(allocation, 200, ctypes.byref(allocation, 200), 72)
    expected = struct.pack("<9d", .25, .25, .25, .25, 1.0, .25, .25, .25, .25)
    row = {"name": "same_allocation_disjoint", "status": status,
           "input_unchanged": allocation.raw[:200] == before[:200],
           "output_expected": allocation.raw[200:] == expected}
    row["passed"] = status == 0 and row["input_unchanged"] and row["output_expected"]
    records.append(row)
    emit(row)
    if not row["passed"]:
        raise AssertionError(row)
    return records
