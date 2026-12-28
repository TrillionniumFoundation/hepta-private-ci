"""Canonical bounded NDU paths and separate malformed raw ABI frames."""
import itertools
import random
import struct

Q = 1 << 32
MIN = -(1 << 63)
MAX = (1 << 63) - 1
MASK = (1 << 64) - 1


def frame(value):
    events = value["events"]
    return struct.pack("<8Q", 1, len(events), value["terminal"] & MASK,
                       value["lower"] & MASK, value["upper"] & MASK, 0, 0, 0) + b"".join(
        struct.pack("<qq", instant, discount) for instant, discount in events)


def valid():
    return dict(label="one-event", terminal=3, lower=-16, upper=16, events=((0, Q // 2),))


def cases():
    result = {}

    def add(label, terminal, lower, upper, events):
        value = dict(label=label, terminal=terminal, lower=lower, upper=upper,
                     events=tuple(events))
        assert MIN <= lower < upper <= MAX and lower <= terminal <= upper
        assert 1 <= len(value["events"]) <= 512
        assert all(lower <= instant <= upper and 0 <= discount <= Q
                   for instant, discount in value["events"])
        result.setdefault(frame(value), value)

    base = valid()
    add(**base)
    original = ((Q // 2, 3_435_973_837), (Q // 4, 3_435_973_837))
    add("original-gv001", Q, -8 * Q, 8 * Q, original)
    add("original-negative", -Q, -8 * Q, 8 * Q,
        ((-instant, discount) for instant, discount in original))
    add("original-zero-discount", Q, -8 * Q, 8 * Q, ((i, 0) for i, _ in original))
    add("original-unit-discount", Q, -8 * Q, 8 * Q, ((i, Q) for i, _ in original))
    add("original-projection", Q, -8 * Q, Q, original)
    edges = (MIN, MIN + 1, MIN + Q - 1, -(1 << 62), -Q - 1, -Q, -Q + 1,
             -17, -3, -2, -1, 0, 1, 2, 3, 17, Q - 1, Q, Q + 1,
             (1 << 62) - 1, MAX - Q, MAX - 1, MAX)
    instants = (MIN, MIN + 1, -Q, -1, 0, 1, Q, MAX - 1, MAX)
    discounts = (0, 1, Q // 2 - 1, Q // 2, Q // 2 + 1, Q - 1, Q)
    for index, (terminal, instant, discount) in enumerate(
            itertools.product(edges, instants, discounts)):
        add(f"wide-{index}", terminal, MIN, MAX, ((instant, discount),))
    for terminal in range(-33, 34, 2):
        for instant in (-3, -1, 0, 1, 3):
            add(f"ties-even-{terminal}-{instant}", terminal, -64, 64,
                ((instant, Q // 2),))
    for lower, upper in ((MIN, MIN + 1), (-9, -2), (-1, 0), (0, 1),
                         (2, 9), (MAX - 1, MAX)):
        for terminal, instant, discount in itertools.product(
                (lower, upper), (lower, upper), (0, 1, Q // 2, Q)):
            add(f"narrow-{lower}-{terminal}-{instant}-{discount}",
                terminal, lower, upper, ((instant, discount),))
    add("positive-signed-overflow-before-clamp", MAX, MIN, MAX, ((MAX, Q),) * 2)
    add("negative-signed-overflow-before-clamp", MIN, MIN, MAX, ((MIN, Q),) * 2)
    add("canonical-last-event-512", 3, -16, 16, ((0, Q // 2),) * 512)
    ordered = ((3, Q // 2), (-7, Q), (11, Q // 4), (-13, 0))
    add("backward-order", 17, -32, 32, ordered)
    add("reversed-order", 17, -32, 32, reversed(ordered))
    for length in (1, 2, 3, 7, 31, 127, 511, 512):
        add(f"horizon-high-{length}", MAX, MIN, MAX, ((MAX, Q),) * length)
        add(f"horizon-low-{length}", MIN, MIN, MAX, ((MIN, Q),) * length)
        add(f"horizon-alternating-{length}", -1, MIN, MAX,
            ((MIN if i % 2 else MAX, discounts[i % len(discounts)]) for i in range(length)))
    rng = random.Random(0x4E445552)
    for index in range(128):
        length = (1, 2, 3, 7, 31, 127, 511, 512)[index % 8]
        add(f"seeded-{index}", rng.randrange(MIN, MAX + 1), MIN, MAX,
            ((rng.randrange(MIN, MAX + 1), rng.randrange(Q + 1)) for _ in range(length)))
    return list(result.values())


def malformed(value):
    original = frame(value)
    n = len(value["events"])
    lengths = sorted(set(range(min(80, len(original)))) |
                     {len(original) - 1, len(original) + 1, len(original) + 8, len(original) + 16})
    for size in lengths:
        if size != len(original):
            yield f"length-{size}", original[:size] + bytes(max(0, size - len(original)))

    def word(offset, values, label):
        for bits in dict.fromkeys(values):
            raw = bytearray(original)
            struct.pack_into("<Q", raw, offset, bits & MASK)
            yield f"{label}-{bits}", bytes(raw)

    yield from word(0, (0, 2, MASK), "version")
    yield from word(8, (0, 513, 1 << 32, 1 << 63, MASK), "horizon")
    for index in (5, 6, 7):
        yield from word(8 * index, (1, MASK), f"reserved-{index}")
    lower, upper = value["lower"], value["upper"]
    yield from word(24, (upper, MAX), "lower-invalid")
    yield from word(32, (lower, MIN), "upper-invalid")
    if lower > MIN:
        yield from word(16, (lower - 1,), "terminal-low")
    if upper < MAX:
        yield from word(16, (upper + 1,), "terminal-high")
    for index in sorted({0, n // 2, n - 1}):
        if lower > MIN:
            yield from word(64 + 16 * index, (lower - 1,), f"instant-low-{index}")
        if upper < MAX:
            yield from word(64 + 16 * index, (upper + 1,), f"instant-high-{index}")
        yield from word(72 + 16 * index, (-1, Q + 1, MIN, MAX), f"discount-{index}")
    empty = bytearray(original[:64])
    struct.pack_into("<Q", empty, 8, 0)
    yield "zero-horizon-exact-length", bytes(empty)
    too_many = bytearray(original[:64])
    struct.pack_into("<Q", too_many, 8, 513)
    yield "513-horizon-exact-length", bytes(too_many) + struct.pack("<qq", 0, 0) * 513


CASE_COUNT = 1873
CORPUS_SHA256 = '5ae8699b2d665b9da86c1a5ce713ec968e0ea6e3836a4d3a6717268f0c909cc5'
EXPECTED_NATIVE_COUNTS = {'oracle': 1873, 'output-short': 169, 'workspace-short': 94, 'tails': 18, 'malformed': 3760, 'replay': 8, 'concurrent': 256}
