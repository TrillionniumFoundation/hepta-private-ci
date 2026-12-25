# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Exact F32 wire words; no floating-point conversion or subtractive rollback."""
import struct

MAGIC = int.from_bytes(b"HPF32PG1", "little")
TARGET = "wsp_f32_page_stage_v1"
SCALAR = "wsp_f32_word_payload_v1"
PAGE_WORDS = 1024
MAX_WORDS = 1048576
MAX_EDITS = 8192
EXPONENT = 0x7f800000


def finite(word):
    return word & EXPONENT != EXPONENT


def pack(current, expected, edits):
    if len(current) != len(expected):
        raise ValueError("snapshot lengths differ")
    header = struct.pack("<8Q", MAGIC, 1, len(current), len(edits), 32, 0, 0, 0)
    words = struct.pack("<%dI" % (2 * len(current)), *current, *expected)
    return header + words + b"".join(struct.pack("<QII", *edit) for edit in edits)


def reference(raw, output_length):
    unchanged = b"\xa5" * output_length
    if len(raw) < 64:
        return 1, unchanged
    magic, version, count, changes, dtype, a, b, c = struct.unpack_from("<8Q", raw)
    if (magic, version, dtype, a, b, c) != (MAGIC, 1, 32, 0, 0, 0):
        return 2, unchanged
    if not (1 <= count <= PAGE_WORDS and changes <= PAGE_WORDS and changes <= count):
        return 3, unchanged
    if len(raw) != 64 + 8 * count + 16 * changes or output_length != 4 * count:
        return 1, unchanged
    observed = list(struct.unpack_from("<%dI" % count, raw, 64))
    expected = struct.unpack_from("<%dI" % count, raw, 64 + 4 * count)
    for actual, old in zip(observed, expected):
        if actual != old:
            return 4, unchanged
        if not finite(actual):
            return 7, unchanged
    prior = -1
    edits = []
    for i in range(changes):
        index, old, new = struct.unpack_from("<QII", raw, 64 + 8 * count + 16 * i)
        if index >= count or index <= prior:
            return 5, unchanged
        if old != observed[index]:
            return 6, unchanged
        if not finite(new):
            return 7, unchanged
        prior = index
        edits.append((index, new))
    for index, new in edits:
        observed[index] = new
    return 0, struct.pack("<%dI" % count, *observed)


def scalar_reference(expected, observed, replacement):
    bits = int(expected != observed) | (2 * int(not finite(observed))) | (4 * int(not finite(replacement)))
    return (1 << 32) | bits if bits else replacement
