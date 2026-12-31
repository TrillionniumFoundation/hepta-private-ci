"""Deterministic input coverage; numerical answers come from complete original Rust."""
import struct

Q = 1 << 24
H = 8 * Q
LENGTHS = (1, 2, 3, 7, 8, 31, 32, 63, 64, 127, 256, 511, 512, 1023, 1024, 2048, 4096)


def raw_request(features, weights, bias):
    assert len(features) == len(weights)
    return struct.pack("<QQq", 1, len(features), bias) + struct.pack(
        f"<{len(features) * 2}q", *features, *weights)


def owner_request(width, rows, features, weights, bias, mode=0):
    values = (*features, *weights, *bias)
    return struct.pack("<6Q", width, rows, mode, len(features), len(weights), len(bias)) + (
        struct.pack(f"<{len(values)}q", *values) if values else b"")


def rows():
    boundary = (-H, -H + 1, -Q, -Q + 1, -1, 0, 1, Q - 1, Q, H - 1, H)
    for feature in boundary:
        for weight in boundary:
            for bias in (-H, -1, 0, 1, H):
                yield "scalar", [feature], [weight], bias
    for length in LENGTHS:
        for sign in (-1, 1):
            yield "wide-sign", [sign * H] * length, [H] * length, 0
        if length % 2 == 0:
            values = [H] * (length // 2) + [-H] * (length // 2)
            yield "wide-cancellation", values, [H] * length, 7
            yield "wide-cancellation-reversed", values[::-1], [H] * length, -7
        yield "zero-weights", [H] * length, [0] * length, H
    for sign in (-1, 1):
        for remainder in (1, Q // 2, Q - 1, Q, Q + 1):
            yield "post-truncation-limit", [remainder], [sign], sign * H
    for sign in (-1, 1):
        yield "one-final-truncation", [sign, sign], [Q // 2, Q // 2], 0
    state = 0x17317717849
    for index in range(1024):
        length = LENGTHS[index % len(LENGTHS)] if index < 68 else 1 + index % 64
        values = []
        for _ in range(2 * length + 1):
            state = (state * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
            values.append(state % (2 * H + 1) - H)
        yield "deterministic", values[:length], values[length:2 * length], values[-1]


def owner_extras():
    for width, count in ((4096, 64), (256, 1024)):
        yield "full-parameter-inventory", owner_request(
            width, count, [H] * width, [0] * (width * count), [3] * count), count
    yield "later-output-error", owner_request(1, 4, [H], [0, 1, H, 0], [0] * 4), 3
    yield "ordered-missing-modality", owner_request(2, 2, [Q, -Q], [Q, 0, 0, Q], [0, 0], 6), 2
    for mode in (1, 2, 3):
        yield "identity-rejection", owner_request(1, 1, [1], [1], [0], mode), 0
    for label, width, count, features, weights, bias in (
        ("empty-feature", 1, 1, [], [1], [0]),
        ("short-feature", 2, 1, [1], [1, 1], [0]),
        ("long-feature", 1, 1, [1, 1], [1], [0]),
        ("feature-range", 1, 1, [H + 1], [1], [0]),
        ("weight-range", 1, 1, [1], [-H - 1], [0]),
        ("bias-range", 1, 1, [1], [1], [H + 1]),
        ("width-zero", 0, 1, [], [], [0]),
        ("width-over", 4097, 1, [], [], [0]),
        ("rows-zero", 1, 0, [1], [], []),
        ("rows-over", 1, 1025, [1], [], []),
        ("parameter-limit", 4096, 65, [], [], []),
        ("weight-shape", 2, 1, [1, 1], [1], [0]),
        ("bias-shape", 1, 1, [1], [1], []),
    ):
        yield label, owner_request(width, count, features, weights, bias), 0


def malformed():
    valid = raw_request([1], [1], 0)
    for length in (0, 1, 7, 8, 15, 16, 23, 24, 31, 32, 39):
        yield f"length-{length}", valid[:length]
    for extra in (b"\0", bytes(8), bytes(63)):
        yield f"tail-{len(extra)}", valid + extra
    for version in (0, 2, (1 << 64) - 1):
        yield f"version-{version}", struct.pack("<Q", version) + valid[8:]
    for count in (0, 4097, (1 << 64) - 1):
        yield f"count-{count}", valid[:8] + struct.pack("<Q", count) + valid[16:]
