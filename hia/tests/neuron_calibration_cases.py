"""Full-width integer and threshold inputs; expected values come only from Rust."""
import random
import struct

MAX = (1 << 64) - 1
U32 = (1 << 32) - 1
I64_MAX = (1 << 63) - 1
I64_MIN = -(1 << 63)
Q = 1 << 24
PPM = 1_000_000


def request(row):
    return struct.pack("<16Q", 1, *row, 0, 0)


def row(sequence, start, end, error, confidence_denominator, domain_denominator, thresholds):
    return (sequence, start, end, error & MAX, confidence_denominator & MAX,
            domain_denominator & MAX, *thresholds)


def cases():
    rows = set()
    windows = [(1, 32), (0, MAX), (MAX, MAX), (MAX, 0), (1 << 63, MAX)]
    sequences = [0, 1, 31, 32, 33, 1 << 63, MAX - 1, MAX]
    edge = MAX // PPM
    errors = [I64_MIN, -1, 0, 1, Q - 1, Q, Q + 1, 16 * Q,
              edge - 1, edge, edge + 1, I64_MAX]
    denominators = [(0, 0), (0, 1), (1, 0), (1, 1), (1, Q), (Q, 1),
                    (Q, Q), (I64_MIN, -1), (-1, I64_MIN), (I64_MAX, I64_MAX), (-1, -1)]
    thresholds = [(0, PPM, 0, PPM, U32, 0, 0),
                  (PPM, 0, 0, PPM, 0, 200_000, 0),
                  (500_000, 500_000, 100_000, 300_000, 8, 200_000, 8),
                  (500_000, 500_000, 100_000, 300_000, 8, 100_000, 8),
                  (500_000, 500_000, 100_000, 300_000, 8, 300_000, 9),
                  (0, U32, 0, U32, U32, U32, U32),
                  (U32, 0, U32, 0, 0, 0, U32)]
    for start, end in windows:
        for sequence in sequences:
            for error in errors:
                for confidence_denominator, domain_denominator in denominators:
                    for threshold in thresholds:
                        rows.add(row(sequence, start, end, error,
                                     confidence_denominator, domain_denominator, threshold))
    base = (0, PPM, 0, PPM, 100, 250_000, 1)
    for index in range(7):
        for value in [0, 1, 249_999, 250_000, 250_001, 499_999, 500_000,
                      500_001, 999_999, PPM, PPM + 1, U32]:
            changed = list(base)
            changed[index] = value
            rows.add(row(1, 1, 32, 1, 2, 4, changed))
    rng = random.Random(0x43414C49)
    for index in range(2048):
        sequence = rng.getrandbits(64)
        start, end = (0, MAX) if index % 2 else rng.choice(windows)
        error = rng.getrandbits(64)
        rows.add((sequence, start, end, error, rng.getrandbits(64), rng.getrandbits(64),
                  *(rng.getrandbits(32) for _ in range(7))))
    neutral = (0, PPM, 0, PPM, U32, 0, 0)
    precedence = [
        ("expiry-before-negative-and-zero", row(0, 1, 32, -1, 0, 0, neutral), 0),
        ("negative-before-zero", row(1, 1, 32, -1, 0, 0, neutral), 1),
        ("zero-confidence-denominator", row(1, 1, 32, 0, 0, 1, neutral), 2),
        ("zero-domain-denominator", row(1, 1, 32, 0, 1, 0, neutral), 2),
        ("saturation-and-negative-casts", row(1, 1, 32, I64_MAX, -1, -1, neutral), 0),
        ("inclusive-thresholds", row(1, 1, 32, 1, 2, 4,
                                    (500_000, 250_000, 250_000, 250_000, 1, 250_000, 1)), 0),
    ]
    valid = row(1, 1, 32, 0, 1, 1, neutral)
    rows.add(valid)
    rows.update(case for _, case, _ in precedence)
    return sorted(rows), precedence, valid


def malformed(valid):
    raw = request(valid)
    for length in range(128):
        yield f"truncated-{length}", raw[:length]
    for extra in [1, 8, 33]:
        yield f"trailing-{extra}", raw + bytes(extra)
    words = list(struct.unpack("<16Q", raw))
    changes = {0: [0, 2, MAX], 14: [1, MAX], 15: [1, MAX]}
    changes.update({index: [U32 + 1, MAX] for index in range(7, 14)})
    for index, values in changes.items():
        for value in values:
            changed = words.copy()
            changed[index] = value
            yield f"word-{index}-{value}", struct.pack("<16Q", *changed)
