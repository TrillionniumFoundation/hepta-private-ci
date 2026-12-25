# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Bounded F64 word-preserving snapshot comparison and staged patch contract."""
import struct

MAGIC = int.from_bytes(b"HPWORD49", "little")
TARGET = "wsp_f64_words_stage_v1"
MAX_WORDS = 8192
MAX_EDITS = 1024
EXPONENT = 0x7ff0000000000000


def finite(word):
    return word & EXPONENT != EXPONENT


def pack(current, expected, edits):
    if len(current) != len(expected):
        raise ValueError("snapshot lengths differ")
    header = struct.pack("<8Q", MAGIC, 1, len(current), len(edits), 64, 0, 0, 0)
    words = struct.pack("<%dQ" % (len(current) * 2), *current, *expected)
    return header + words + b"".join(struct.pack("<3Q", *edit) for edit in edits)


def reference(wire, output_length):
    unchanged = b"\xa5" * output_length
    if len(wire) < 64:
        return 1, unchanged
    magic, version, count, changes, dtype, r0, r1, r2 = struct.unpack_from("<8Q", wire)
    if (magic, version, dtype, r0, r1, r2) != (MAGIC, 1, 64, 0, 0, 0):
        return 2, unchanged
    if not (1 <= count <= MAX_WORDS and changes <= MAX_EDITS and changes <= count):
        return 3, unchanged
    if len(wire) != 64 + 16 * count + 24 * changes or output_length != 8 * count:
        return 1, unchanged
    current = list(struct.unpack_from("<%dQ" % count, wire, 64))
    expected = struct.unpack_from("<%dQ" % count, wire, 64 + 8 * count)
    for actual, prior in zip(current, expected):
        if actual != prior:
            return 4, unchanged
        if not finite(actual):
            return 7, unchanged
    previous = -1
    edits = []
    for i in range(changes):
        index, old, new = struct.unpack_from("<3Q", wire, 64 + 16 * count + 24 * i)
        if index >= count or index <= previous:
            return 5, unchanged
        if old != current[index]:
            return 6, unchanged
        if not finite(new):
            return 7, unchanged
        previous = index
        edits.append((index, new))
    for index, new in edits:
        current[index] = new
    return 0, struct.pack("<%dQ" % count, *current)
