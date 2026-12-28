"""Field boundaries; expected decisions come from the frozen original Rust."""
import random
import struct

MAX = (1 << 64) - 1
U32 = (1 << 32) - 1
ERROR = 16 * (1 << 24)

def request(row):
    return struct.pack("<16Q", 1, *row, 0)

def cases():
    valid = (1, 1, 1, MAX, 1, ERROR, 500_000, 500_000, 0, 1_000_000,
             0, 1_000_000, 0, 1_000_000)
    rows = {valid}
    groups = [((0, 1), [1, 2, (1 << 63) - 1, 1 << 63, MAX]),
              ((2, 3), [0, 1, 2, (1 << 63) - 1, 1 << 63, MAX]),
              ((4, 5), [1 << 63, MAX, 0, 1, ERROR - 1, ERROR, ERROR + 1, (1 << 63) - 1])]
    ppm = [0, 1, 999_999, 1_000_000, 1_000_001, U32]
    groups += [(pair, ppm) for pair in [(8, 9), (10, 11), (12, 13)]]
    for (left, right), values in groups:
        for a in values:
            for b in values:
                row = list(valid); row[left] = a; row[right] = b
                rows.add(tuple(row))
    for index in range(6, 14):
        for value in ppm:
            row = list(valid); row[index] = value; rows.add(tuple(row))
    rng = random.Random(0x43414C50)
    for index in range(1024):
        row = [rng.getrandbits(64) for _ in range(6)] + [rng.getrandbits(32) for _ in range(8)]
        if index % 2 == 0:
            row[1] = row[0]
            row[2], row[3] = sorted(row[2:4])
            row[4:6] = [rng.randint(1, ERROR), rng.randint(1, ERROR)]
            row[6:8] = [rng.randint(0, 1_000_000), rng.randint(0, 1_000_000)]
            for a, b in [(8, 9), (10, 11), (12, 13)]:
                row[a], row[b] = sorted([rng.randint(0, 1_000_000), rng.randint(0, 1_000_000)])
        rows.add(tuple(row))
    boundaries = [
        ("inclusive-original-profile", valid, 0),
        ("negative-zero-error", (*valid[:4], MAX, *valid[5:]), 1),
        ("signed-minimum-maximum-error", (*valid[:5], 1 << 63, *valid[6:]), 1),
        ("zero-sequence-start", (*valid[:2], 0, *valid[3:]), 1),
        ("full-u32-confidence-is-semantic-invalid", (*valid[:6], U32, *valid[7:]), 1),
    ]
    rows.update(row for _, row, _ in boundaries)
    return sorted(rows), boundaries, valid

def malformed(valid):
    raw = request(valid)
    for length in range(128):
        yield f"truncated-{length}", raw[:length]
    for extra in [1, 8, 33]:
        yield f"trailing-{extra}", raw + bytes(extra)
    changes = {0: [0, 2, MAX], 15: [1, MAX]}
    changes.update({index: [U32 + 1, MAX] for index in range(7, 15)})
    words = list(struct.unpack("<16Q", raw))
    for index, values in changes.items():
        for value in values:
            changed = words.copy(); changed[index] = value
            yield f"word-{index}-{value}", struct.pack("<16Q", *changed)
