"""Generate input frames only; expected values come from compiled original Rust."""
import itertools
import random
import struct

U64 = (1 << 64) - 1
U16 = (1 << 16) - 1


def cases():
    edge = [0, 1, 2, 999, 1000, 1024, U16, (1 << 32) - 1,
            (1 << 63) - 1, 1 << 63, U64 - 1, U64]
    rows = [(1, first, interval, 0, 0, 0) for first, interval in itertools.product(edge, edge)]
    for baseline, interval in itertools.product(edge, edge):
        clocks = sorted({0, max(0, baseline - 1), baseline, min(U64, baseline + 1),
                         min(U64, baseline + interval), U64 - 1, U64})
        for now in clocks:
            rows.extend((step, baseline, interval, now, 0, 0) for step in (2, 3))
            rows.extend((4, baseline, interval, now, maximum, 0) for maximum in (0, 1, 2, 1024, U16 - 1, U16))
    # Division/multiplication boundaries are inputs; this generator returns no answers.
    for interval in [1, 2, 3, 1000, (1 << 32) - 1, 1 << 63, U64]:
        for baseline in [0, 1, 1000, U64 - 1, U64]:
            quotient = (U64 - baseline) // interval
            aligned = baseline + quotient * interval
            for now in sorted({max(0, aligned - 1), aligned, min(U64, aligned + 1)}):
                rows.extend((step, baseline, interval, now, 0, 0) for step in (2, 3))
    rng = random.Random(0x4155544F4D415445)
    for _ in range(2048):
        baseline = rng.getrandbits(64)
        interval = rng.choice([0, 1, 1000, U64, rng.getrandbits(64)])
        now = rng.choice([0, baseline, U64, rng.getrandbits(64)])
        rows.extend(((1, baseline, interval, 0, 0, 0),
                     (2, baseline, interval, now, 0, 0),
                     (3, baseline, interval, now, 0, 0),
                     (4, baseline, interval, now, rng.getrandbits(16), 0)))
    return list(dict.fromkeys(rows))


def request(row):
    return struct.pack("<8Q", 1, *row, 0)


def malformed(valid):
    raw = request(valid)
    for size in list(range(64)) + [65, 66, 72, 128]:
        yield f"length-{size}", raw[:size] + bytes(max(0, size - len(raw)))
    for word, values in [(0, [0, 2, U64]), (1, [0, 5, U64]), (6, [1, U64]), (7, [1, U64])]:
        for value in values:
            words = list(struct.unpack("<8Q", raw))
            words[word] = value
            yield f"header-{word}-{value}", struct.pack("<8Q", *words)
    for row in [(1, 0, 0, 1, 0, 0), (1, 0, 0, 0, 1, 0),
                (2, 0, 1, 0, 1, 0), (3, 0, 1, 0, 1, 0),
                (4, 0, 1, 0, U16 + 1, 0), (4, 0, 1, 0, U64, 0)]:
        yield "noncanonical-" + "-".join(map(str, row)), request(row)
