"""Inputs for the exact compiled Rust output-plan oracle; no numeric Python oracle."""
import struct

U64 = (1 << 64) - 1
U32 = (1 << 32) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1


def request(row):
    width, checkpoint, execution, allocation, latency_limit, allocation_limit, checkpoint_limit, amp_limit, abstain, activation = row
    assert len(activation) == width
    return struct.pack("<16Q", 1, width, checkpoint, execution, allocation, latency_limit,
                       allocation_limit, checkpoint_limit, amp_limit, abstain, 0, 0, 0, 0, 0, 0) + struct.pack(
                           f"<{width}q", *activation)


def cases():
    rows = []
    seen = set()

    def add(row):
        if row not in seen:
            rows.append(row)
            seen.add(row)
        return row

    def base(width=5):
        activation = tuple([1, 0, -1, I64_MIN, I64_MAX][i % 5] for i in range(width))
        return (width, 248 + 40 * width, 17, 2048, U64, U64, U64, U32, 0, activation)

    valid = add(base())
    for width in range(5, 257):
        patterns = [
            tuple([I64_MIN, -1, 0, 1, I64_MAX, 8 << 24, (8 << 24) + 1][i % 7]
                  for i in range(width)),
            (0,) * width,
            (-1,) * width,
            (I64_MAX,) * width,
            (1,) + (0,) * (width - 1),
            (0,) * (width - 1) + (1,),
        ]
        for activation in patterns:
            row = list(base(width))
            row[-1] = activation
            add(tuple(row))
    for width in [5, 249, 250, 256]:
        numerator = (304 + 16 * width) * 1_000_000
        for denominator in [0, 1, 2, numerator - 1, numerator, numerator + 1,
                            U32, U32 + 1, (1 << 63) - 1, 1 << 63, U64 - 1, U64]:
            for abstain in [0, 1]:
                row = list(base(width))
                row[1], row[8] = denominator, abstain
                add(tuple(row))
    unsigned = [0, 1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64 - 1, U64]
    for measured, limit in [(2, 4), (3, 5), (1, 6)]:
        for value in unsigned:
            for threshold in unsigned:
                for abstain in [0, 1]:
                    row = list(base())
                    row[measured], row[limit], row[8] = value, threshold, abstain
                    add(tuple(row))
    for denominator in [1, 2, 448, 384_000_000, U64]:
        for threshold in [0, 1, 857_142, 857_143, 857_144, 1_000_000, U32 - 1, U32]:
            for abstain in [0, 1]:
                row = list(base())
                row[1], row[7], row[8] = denominator, threshold, abstain
                add(tuple(row))
    state = 0x51B6C7D893A2F01E
    for i in range(192):
        def next_u64():
            nonlocal state
            state = (state * 6364136223846793005 + 1442695040888963407) & U64
            return state
        width = 5 + next_u64() % 252
        activation = []
        for _ in range(width):
            value = next_u64()
            activation.append(value if value < (1 << 63) else value - (1 << 64))
        row = (width, next_u64(), next_u64(), next_u64(), next_u64(),
               next_u64(), next_u64(), next_u64() & U32, i % 2, tuple(activation))
        add(row)
    boundaries = []
    equal = list(base())
    equal[4], equal[5], equal[6], equal[7] = 17, 2048, 448, 857_143
    equal = add(tuple(equal))
    boundaries.append(("all-four-equalities-accept", equal, 0, 0))
    for name, index in [("latency", 4), ("allocation", 5), ("checkpoint", 6), ("amplification", 7)]:
        row = list(equal)
        row[index] -= 1
        row = add(tuple(row))
        boundaries.append((f"{name}-one-below-measurement-abstains", row, 0, 1))
    row = list(equal)
    row[8] = 1
    row = add(tuple(row))
    boundaries.append(("calibrated-abstention-is-retained", row, 0, 1))
    row = list(base(256))
    row[1], row[4], row[7] = 1, 0, 0
    row = add(tuple(row))
    boundaries.append(("u32-conversion-precedes-budget-abstention", row, 1, 0))
    row = list(base(256))
    row[1], row[4], row[7] = 0, 0, 0
    row = add(tuple(row))
    boundaries.append(("zero-denominator-precedes-u32-conversion-and-budget", row, 2, 0))
    return rows, boundaries, valid


def malformed(valid):
    raw = request(valid)
    for length in range(128):
        yield f"short-header-{length}", raw[:length]
    for length in [128, 129, len(raw) - 8, len(raw) - 1]:
        yield f"short-tail-{length}", raw[:length]
    yield "trailing-byte", raw + b"\0"
    yield "trailing-word", raw + b"\0" * 8
    for word, values in [(0, [0, 2, U64]), (1, [0, 4, 257, U64]),
                         (8, [U32 + 1, U64]), (9, [2, U64])]:
        for value in values:
            frame = bytearray(raw)
            struct.pack_into("<Q", frame, word * 8, value)
            yield f"word-{word}-{value}", bytes(frame)
    for word in range(10, 16):
        frame = bytearray(raw)
        struct.pack_into("<Q", frame, word * 8, 1)
        yield f"reserved-{word}", bytes(frame)
