"""Deterministic epoch and clock inputs; all expected results come from real Rust."""
import hashlib

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
U64_MAX = (1 << 64) - 1
MINIMUM = -8_334_601_228_800
MAXIMUM = 8_210_266_876_799
BILLION = 1_000_000_000


def cases():
    result = []
    seen = set()

    def add(category, operation, a, b=0, c=0):
        assert 1 <= operation <= 6
        if operation == 1:
            assert I64_MIN <= a <= I64_MAX and b == c == 0
        elif operation in (2, 3, 6):
            assert MINIMUM <= a <= MAXIMUM and 0 <= b < 2 * BILLION and c == 0
            assert b < BILLION or a % 60 == 59
        elif operation == 4:
            assert 0 <= a <= U64_MAX and 0 <= b < BILLION and c == 0
        else:
            assert a in (0, 1) and 0 <= b <= U64_MAX and 0 <= c < BILLION
        values = operation, a, b, c
        if values not in seen:
            seen.add(values)
            result.append((f"{category}-{len(result):06d}", *values))

    for milliseconds in range(-2_001, 2_002):
        add("millisecond-floor", 1, milliseconds)
    for base in (I64_MIN, I64_MAX, MINIMUM * 1_000, MAXIMUM * 1_000 + 999):
        for delta in (-1_001, -1_000, -999, -2, -1, 0, 1, 2, 999, 1_000, 1_001):
            value = base + delta
            if I64_MIN <= value <= I64_MAX:
                add("millisecond-edge", 1, value)
    for bit in range(64):
        for sign in (-1, 1):
            for delta in (-1, 0, 1):
                value = sign * (1 << bit) + delta
                if I64_MIN <= value <= I64_MAX:
                    add("millisecond-wide", 1, value)

    fractions = (
        0, 1, 999, 999_999, 1_000_000, 1_000_001,
        145_224_191, 145_224_192, 145_224_193, 500_000_000,
        854_775_806, 854_775_807, 854_775_808, BILLION - 1,
    )
    timestamp_seconds = set(range(-62, 63))
    for base in (
        MINIMUM, MAXIMUM, -86_400, 86_400,
        -9_223_372_037, -9_223_372_036, 9_223_372_036, 9_223_372_037,
    ):
        for delta in (-61, -60, -59, -2, -1, 0, 1, 2, 59, 60, 61):
            if MINIMUM <= base + delta <= MAXIMUM:
                timestamp_seconds.add(base + delta)
    for bit in range(43):
        for sign in (-1, 1):
            value = sign * (1 << bit)
            if MINIMUM <= value <= MAXIMUM:
                timestamp_seconds.add(value)
    for seconds in sorted(timestamp_seconds):
        nanos_values = list(fractions)
        if seconds % 60 == 59:
            nanos_values += [BILLION, BILLION + 1, 1_250_000_000, 1_500_000_000, 2 * BILLION - 1]
        for nanos in nanos_values:
            for operation in (2, 3, 6):
                add("timestamp-reading", operation, seconds, nanos)

    duration_seconds = {0, 1, 59, 60, I64_MAX, I64_MAX + 1, U64_MAX}
    for base in (MINIMUM * -1, MAXIMUM, 9_223_372_036_854_775):
        for delta in (-1, 0, 1):
            duration_seconds.add(base + delta)
    for bit in range(64):
        for delta in (-1, 0, 1):
            value = (1 << bit) + delta
            if 0 <= value <= U64_MAX:
                duration_seconds.add(value)
    duration_nanos = (0, 1, 999_999, 1_000_000, 806_999_999, 807_000_000, 807_000_001, BILLION - 1)
    for seconds in sorted(duration_seconds):
        for nanos in duration_nanos:
            add("standard-duration", 4, seconds, nanos)
            for direction in (0, 1):
                add("clock-magnitude", 5, direction, seconds, nanos)

    state = 0x914E90C4

    def next_integer():
        nonlocal state
        state = (state * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & U64_MAX
        return state

    for index in range(1_024):
        bits = next_integer()
        signed = bits if bits <= I64_MAX else bits - (1 << 64)
        add("wide-milliseconds", 1, signed)
        seconds = MINIMUM + next_integer() % (MAXIMUM - MINIMUM + 1)
        nanos = next_integer() % BILLION
        if index % 4 == 0:
            seconds = seconds - seconds % 60 + 59
            if seconds > MAXIMUM:
                seconds -= 60
            nanos += BILLION
        for operation in (2, 3, 6):
            add("wide-timestamp", operation, seconds, nanos)
        magnitude = next_integer()
        fraction = next_integer() % BILLION
        add("wide-duration", 4, magnitude, fraction)
        add("wide-clock", 5, index % 2, magnitude, fraction)
    assert len(result) == len(seen) and len(result) > 10_000
    assert {row[1] for row in result} == set(range(1, 7))
    assert any(row[1] == 1 and row[2] == I64_MIN for row in result)
    assert any(row[1] == 4 and row[2] == U64_MAX for row in result)
    assert any(row[1] == 5 and row[3] == U64_MAX for row in result)
    return result


def metadata(rows, raw):
    return {
        "cases": len(rows),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "operations": {str(op): sum(row[1] == op for row in rows) for op in range(1, 7)},
        "negative_millisecond_inputs": sum(row[1] == 1 and row[2] < 0 for row in rows),
        "represented_leap_inputs": sum(row[1] in (2, 3, 6) and row[3] >= BILLION for row in rows),
        "maximum_u64_duration_inputs": sum(row[1] == 4 and row[2] == U64_MAX for row in rows),
        "maximum_u64_clock_inputs": sum(row[1] == 5 and row[3] == U64_MAX for row in rows),
        "std_duration_exact_upper_edge_inputs": sum(row[1] == 4 and row[2:4] == (9_223_372_036_854_775, 807_000_000) for row in rows),
        "expected_results_embedded": False,
    }


def write(path):
    rows = cases()
    raw = "".join("\t".join(map(str, row)) + "\n" for row in rows).encode("ascii")
    with path.open("xb") as stream:
        stream.write(raw)
    return metadata(rows, raw)
