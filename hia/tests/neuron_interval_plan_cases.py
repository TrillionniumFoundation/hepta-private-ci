"""Boundary inputs only; expected arithmetic comes from the compiled Rust fixture."""
import random
import struct

MAX = (1 << 64) - 1
MAX_DELTA = (1 << 53) - 1


def request(row):
    return struct.pack("<12Q", 1, *row, 0, 0, 0)


def cases():
    rows = set()
    starts = [0, 1, (1 << 32) - 1, (1 << 63) - 1, 1 << 63,
              MAX - MAX_DELTA, MAX - 1, MAX]
    profiles = []
    for gap in [1, 10_000, MAX_DELTA]:
        for horizon in [1, MAX_DELTA]:
            profiles.append((0, gap, horizon, 0, 0))
            for mode in [1, 2]:
                for step in sorted({1, min(2, gap), gap}):
                    for limit in [1, 2, 4096]:
                        profiles.append((mode, gap, horizon, step, limit))
    for mode, gap, horizon, step, limit in profiles:
        edge = min(MAX, step * limit)
        deltas = {0, 1, max(0, step - 1), step, step + 1, gap, gap + 1,
                  edge, min(MAX, edge + 1), MAX}
        for start in starts:
            for sequence in [0, MAX - 1, MAX]:
                for delta in deltas:
                    rows.add((mode, sequence, start, (start + delta) & MAX,
                              gap, horizon, step, limit))
    rng = random.Random(0x4843534E)
    for _ in range(1024):
        mode, gap, horizon, step, limit = rng.choice(profiles)
        start = rng.getrandbits(64)
        delta = rng.choice([rng.randrange(gap + 2), rng.getrandbits(64)])
        rows.add((mode, rng.getrandbits(64), start, (start + delta) & MAX,
                  gap, horizon, step, limit))
    # Explicit interacting errors, each checked against the old implementation.
    precedence = [
        ("sequence-before-nonincreasing", (1, MAX, 20, 10, 100, 1, 3, 1), 1),
        ("nonincreasing-before-gap", (0, 0, MAX, 0, 1, 1, 0, 0), 2),
        ("gap-before-forecast", (0, 0, MAX - 10, MAX, 1, 1, 0, 0), 3),
        ("forecast-before-grid", (1, 0, MAX - 5, MAX, 100, 1, 3, 1), 1),
        ("alignment-before-budget", (1, 0, 0, 5, 100, 1, 3, 1), 4),
        ("grid-budget", (1, 0, 0, 6, 100, 1, 3, 1), 5),
        ("age-ceiling-budget", (2, 0, 0, 4, 100, 1, 3, 1), 5),
        ("age-preserves-event-budget", (2, 0, 0, 4, 100, 1, 3, 4096), 0),
    ]
    valid = (0, 0, 0, 1, 1, 1, 0, 0)
    rows.add(valid)
    rows.update(row for _, row, _ in precedence)
    return sorted(rows), precedence, valid


def malformed(valid):
    raw = request(valid)
    for length in range(96):
        yield f"truncated-{length}", raw[:length]
    for extra in [1, 8, 33]:
        yield f"trailing-{extra}", raw + bytes(extra)
    words = list(struct.unpack("<12Q", raw))
    changes = {0: [0, 2, MAX], 1: [3, MAX], 5: [0, MAX_DELTA + 1, MAX],
               6: [0, MAX_DELTA + 1, MAX], 7: [1, MAX], 8: [1, MAX],
               9: [1, MAX], 10: [1, MAX], 11: [1, MAX]}
    for index, values in changes.items():
        for value in values:
            changed = words.copy()
            changed[index] = value
            yield f"word-{index}-{value}", struct.pack("<12Q", *changed)
    for mode in [1, 2]:
        for step, limit in [(0, 1), (2, 1), (1, 0), (1, 4097), (MAX, 1), (1, MAX)]:
            changed = words.copy()
            changed[1], changed[7], changed[8] = mode, step, limit
            yield f"sampled-{mode}-{step}-{limit}", struct.pack("<12Q", *changed)
