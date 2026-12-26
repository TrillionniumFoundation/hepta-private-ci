"""Deterministic binary64 wire cases; no Python floating-point oracle."""
import json
from pathlib import Path
import struct

MASK = (1 << 64) - 1
POSITIVE = (
    0, 1, 2, 3, 0x0007ffffffffffff, 0x0008000000000000,
    0x000ffffffffffffe, 0x000fffffffffffff, 0x0010000000000000, 0x0010000000000001,
    0x3c9fffffffffffff, 0x3ca0000000000000, 0x3ca0000000000001,
    0x3fdfffffffffffff, 0x3fe0000000000000, 0x3fefffffffffffff,
    0x3ff0000000000000, 0x3ff0000000000001, 0x3ff0000000000002, 0x3ff0000000000003,
    0x3ff7ffffffffffff, 0x3ff8000000000000, 0x3ff8000000000001,
    0x4000000000000000, 0x7fdfffffffffffff, 0x7fe0000000000000,
    0x7feffffffffffffe, 0x7fefffffffffffff,
    0x7ff0000000000000, 0x7ff0000000000001, 0x7ff8000000000000, 0x7fffffffffffffff,
)


def wire(op, values):
    return struct.pack("<" + "Q" * (len(values) + 1), op, *values)


def next_word(state):
    state[0] = (state[0] + 0x9e3779b97f4a7c15) & MASK
    value = state[0]
    value = ((value ^ (value >> 30)) * 0xbf58476d1ce4e5b9) & MASK
    value = ((value ^ (value >> 27)) * 0x94d049bb133111eb) & MASK
    return value ^ (value >> 31)


def cases(repo):
    rows, counts = [], {}
    def push(group, frame):
        index = counts.get(group, 0)
        counts[group] = index + 1
        rows.append((f"{group}/{index}", frame))
    values = [word | sign for word in POSITIVE for sign in (0, 1 << 63)]
    for op in (0, 1):
        for a in values:
            for b in values:
                push("boundary-cross", wire(op, [a, b]))
    seed = [0xd67b49c3319ab52e]
    for _ in range(2048):
        a, b = next_word(seed), next_word(seed)
        for op in (0, 1):
            push("deterministic-full-bits", wire(op, [a, b]))
    for _ in range(512):
        push("ordered-affine", wire(2, [next_word(seed) for _ in range(15)]))
    push("non-fma-witness", wire(2, [
        0xbff0000000000000, 0x3ff0000002000000, *([0] * 6),
        0x3feffffffc000000, *([0] * 6),
    ]))
    push("multiply-overflow", wire(2, [
        0xffefffffffffffff, *([0x7fefffffffffffff] * 7), *([0x4000000000000000] * 7),
    ]))
    push("accumulation-overflow", wire(2, [
        0x7fefffffffffffff, 0x7fefffffffffffff, 0xffefffffffffffff, *([0] * 5),
        *([0x3ff0000000000000] * 7),
    ]))
    push("negative-zero-affine", wire(2, [
        1 << 63, *([1 << 63] * 7), *([0x3ff0000000000000] * 7),
    ]))
    assert len(rows) == 12804
    fixture = Path(repo) / "codex-rs/hepta-neuron/tests/fixtures"
    artifact = json.loads((fixture / "hcsn-readout-artifact.json").read_bytes())
    held = json.loads((fixture / "hcsn-readout-rows.json").read_bytes())
    assert len(held) == 48
    bias = artifact["readout"]["bias"]["bits"]
    weights = artifact["readout"]["weight"]["bits"]
    assert len(bias) == 1 and len(weights) == 7
    for row in held:
        assert len(row) == 10
        push("original-held-row", wire(2, [*bias, *weights, *row[:7]]))
    assert len(rows) == 12852 and len({name for name, _ in rows}) == len(rows)
    return rows


def malformed():
    valid = wire(0, [0, 0])
    rows = [
        ("original-23", bytes(23), 8, 2176, 0xffffffff),
        ("original-25", bytes(25), 8, 2176, 0xffffffff),
        ("original-op3-short", wire(3, [0, 0]), 8, 2176, 0xffffffff),
        ("original-output7", valid, 7, 2176, 0xfffffffd),
        ("original-workspace2175", valid, 8, 2175, 0xfffffffd),
        ("original-op3-affine", wire(3, [0] * 15), 8, 2176, 0xffffffff),
    ]
    for length in [0, 1, 7, 8, 16, 127, 129, 136]:
        for output in [0, 8]:
            rows.append((f"length/{length}/{output}", bytes(length), output, 2176, 0xffffffff))
    for output in range(7):
        rows.append((f"output/{output}", valid, output, 2176, 0xfffffffd))
    for workspace in [0, 1, 8, 1088, 2168]:
        rows.append((f"workspace/{workspace}", valid, 8, workspace, 0xfffffffd))
    rows.extend([
        ("op-affine-short", wire(2, [0, 0]), 8, 2176, 0xffffffff),
        ("op-add-affine", wire(0, [0] * 15), 8, 2176, 0xffffffff),
        ("op-mul-affine", wire(1, [0] * 15), 8, 2176, 0xffffffff),
        ("invalid-op-capacity-priority", wire(3, [0, 0]), 0, 2176, 0xfffffffd),
    ])
    assert len(rows) == 38 and len({name for name, *_ in rows}) == 38
    return rows
