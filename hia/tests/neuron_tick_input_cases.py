"""Deterministic inputs; semantic answers come from the original Rust validator."""
import random
import struct

U64 = (1 << 64) - 1
BOUND = 8 << 24
REQUEST_BYTES = 4160


def request(sequence=1, time=1, values=(0,), *, count=None, checkpoint_zero=None,
            objective_zero=0, ndu_zero=0, modulator_zero=0, padding=0):
    count = len(values) if count is None else count
    checkpoint_zero = int(sequence == 1) if checkpoint_zero is None else checkpoint_zero
    words = [1, sequence, time, count, checkpoint_zero,
             objective_zero, ndu_zero, modulator_zero]
    words += [value & U64 for value in values[:512]]
    words += [padding & U64] * (520 - len(words))
    assert len(words) == 520
    return struct.pack("<520Q", *words)


def cases():
    rows = []
    seen = set()

    def add(frame):
        if frame not in seen:
            seen.add(frame)
            rows.append(frame)

    valid = request(values=(0, BOUND, -BOUND, 1, -1))
    add(valid)
    for sequence in [0, 1, 2, U64]:
        for time in [0, 1, U64]:
            for count in [0, 1, 511, 512, 513]:
                for flags in range(16):
                    add(request(sequence, time, values=(0,) * min(count, 512), count=count,
                                checkpoint_zero=flags & 1, objective_zero=(flags >> 1) & 1,
                                ndu_zero=(flags >> 2) & 1, modulator_zero=(flags >> 3) & 1))
    for count in [1, 2, 5, 31, 255, 511, 512]:
        for value in [-(1 << 63), -BOUND - 1, -BOUND, -1, 0, 1, BOUND, BOUND + 1, (1 << 63) - 1]:
            values = [0] * count
            values[-1] = value
            add(request(values=values))
    for index in range(512):
        values = [0] * 512
        values[index] = -BOUND - 1 if index % 2 else BOUND + 1
        add(request(values=values))
    for count in [1, 5, 31, 511]:
        for padding in [-(1 << 63), (1 << 63) - 1, BOUND + 1, -BOUND - 1]:
            add(request(values=[0] * count, padding=padding))
    for count in [513, 514, 1024, 4096]:
        add(request(values=[0] * 512, count=count))
    for value in [-BOUND, BOUND]:
        add(request(values=[value] * 512))
    rng = random.Random(0x4E4555524F4E5449)
    for _ in range(128):
        count = rng.choice([1, 2, 5, 31, 255, 511, 512])
        values = [rng.randint(-BOUND, BOUND) for _ in range(count)]
        if rng.randrange(3) == 0:
            values[rng.randrange(count)] = rng.choice([-(1 << 63), (1 << 63) - 1, -BOUND - 1, BOUND + 1])
        sequence = rng.getrandbits(64) or 1
        add(request(sequence, rng.getrandbits(64) or 1, values))
    assert all(len(frame) == REQUEST_BYTES for frame in rows)
    return rows, valid


def malformed(valid):
    for length in [0, 1, 8, 63, 64, 4159]:
        yield f"short-request-{length}", valid[:length]
    for extra in [1, 8, 4096]:
        yield f"long-request-{extra}", valid + bytes(extra)
    for schema in [0, 2, U64]:
        frame = bytearray(valid)
        struct.pack_into("<Q", frame, 0, schema)
        yield f"schema-{schema}", bytes(frame)
    for field in range(4, 8):
        for value in [2, 1 << 32, U64]:
            frame = bytearray(valid)
            struct.pack_into("<Q", frame, field * 8, value)
            yield f"boolean-{field}-{value}", bytes(frame)
