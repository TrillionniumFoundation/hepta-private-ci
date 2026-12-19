"""Unsigned field boundaries; all differential answers are supplied by original Rust."""
import random
import struct

MAX = (1 << 64) - 1
U32 = (1 << 32) - 1


def request(row):
    return struct.pack("<12Q", 1, *row, 0, 0)


def cases():
    rows = set()
    widths = [0, 1, 5, (1 << 63) - 1, MAX]
    features = [0, 1, 511, 512, 513, MAX]
    modulators = [0, 1, 7, 8, 9, MAX]
    for state_width in widths:
        for native_width in widths:
            for feature in features:
                for modulator in modulators:
                    rows.add((state_width, native_width, feature, modulator,
                              1, MAX, 1, MAX, 1_000_000))
    latencies = [0, 1, 2, (1 << 63) - 1, 1 << 63, MAX - 1, MAX]
    budgets = [0, 1, 1 << 63, MAX]
    amplifications = [0, 999_999, 1_000_000, 1_000_001,
                      3_999_999, 4_000_000, 4_000_001, U32]
    for p95 in latencies:
        for p99 in latencies:
            for allocation in budgets:
                for checkpoint in budgets:
                    for amplification in amplifications:
                        rows.add((5, 5, 3, 4, p95, p99, allocation,
                                  checkpoint, amplification))
    rng = random.Random(0x434F4E46)
    for index in range(2048):
        row = [rng.getrandbits(64) for _ in range(8)] + [rng.getrandbits(32)]
        if index % 2 == 0:
            row[1] = row[0]
            row[2] = rng.choice(features)
            row[3] = rng.choice(modulators)
            row[8] = rng.choice(amplifications)
        if index % 4 == 0:
            row[2] = rng.randint(1, 512)
            row[3] = rng.randint(1, 8)
            row[4], row[5] = sorted([row[4], row[5]])
            row[8] = rng.randint(1_000_000, 4_000_000)
        rows.add(tuple(row))
    boundaries = [
        ("zero-width-equality-has-no-added-bound", (0, 0, 1, 1, 1, 1, 1, 1, 1_000_000), 0),
        ("maximum-width-equality-has-no-added-bound",
         (MAX, MAX, 512, 8, MAX, MAX, MAX, MAX, 4_000_000), 0),
        ("unsigned-width-mismatch", (MAX, 0, 1, 1, 1, 1, 1, 1, 1_000_000), 1),
        ("unsigned-latency-reversed", (5, 5, 3, 4, MAX, 1, 1, 1, 1_000_000), 1),
        ("amplification-below", (5, 5, 3, 4, 1, 1, 1, 1, 999_999), 1),
        ("amplification-above", (5, 5, 3, 4, 1, 1, 1, 1, 4_000_001), 1),
        ("full-u32-amplification-is-semantic-invalid",
         (5, 5, 3, 4, 1, 1, 1, 1, U32), 1),
    ]
    valid = (5, 5, 3, 4, 1, 1, 1, 1, 1_000_000)
    rows.add(valid)
    rows.update(row for _, row, _ in boundaries)
    return sorted(rows), boundaries, valid


def malformed(valid):
    raw = request(valid)
    for length in range(96):
        yield f"truncated-{length}", raw[:length]
    for extra in [1, 8, 33]:
        yield f"trailing-{extra}", raw + bytes(extra)
    words = list(struct.unpack("<12Q", raw))
    changes = {0: [0, 2, MAX], 9: [U32 + 1, MAX], 10: [1, MAX], 11: [1, MAX]}
    for index, values in changes.items():
        for value in values:
            changed = words.copy()
            changed[index] = value
            yield f"word-{index}-{value}", struct.pack("<12Q", *changed)
