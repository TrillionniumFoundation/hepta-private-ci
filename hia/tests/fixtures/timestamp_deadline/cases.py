"""Deterministic complete Timestamp/deadline inputs; results come only from Rust."""
import hashlib

MINIMUM = -8_334_601_228_800
MAXIMUM = 8_210_266_876_799
LIMIT_SECONDS = 9_223_372_036_854_775
U64_MAX = (1 << 64) - 1


def cases():
    result = []
    seen = set()

    def add(category, seconds, nanos, duration_seconds, duration_nanos):
        assert MINIMUM <= seconds <= MAXIMUM
        assert 0 <= nanos < 2_000_000_000
        assert nanos < 1_000_000_000 or seconds % 60 == 59
        assert 0 <= duration_seconds <= U64_MAX
        assert 0 <= duration_nanos < 1_000_000_000
        values = (seconds, nanos, duration_seconds, duration_nanos)
        if values not in seen:
            seen.add(values)
            result.append((f"{category}-{len(result):06d}", *values))

    seconds_grid = [
        MINIMUM, MINIMUM + 1, MINIMUM + 59, -62_167_219_200,
        -2_208_988_801, -1, 0, 1, 58, 59, 60, 86_399,
        951_782_399, 951_782_400, 1_609_459_199, 1_704_067_199,
        4_102_444_799, MAXIMUM - 59, MAXIMUM - 1, MAXIMUM,
    ]
    durations = [
        (0, 0), (0, 1), (0, 999_999_999), (1, 0), (1, 1),
        (1, 999_999_999), (2, 0), (59, 999_999_999), (60, 0),
        (86_399, 999_999_999), (86_400, 1), (31_536_000, 0),
        (LIMIT_SECONDS - 1, 999_999_999), (LIMIT_SECONDS, 806_999_999),
        (LIMIT_SECONDS, 807_000_000), (LIMIT_SECONDS, 807_000_001),
        (LIMIT_SECONDS, 999_999_999), (LIMIT_SECONDS + 1, 0),
        ((1 << 63) - 1, 0), (1 << 63, 0), (U64_MAX, 999_999_999),
    ]
    for seconds in seconds_grid:
        fractions = [0, 1, 999_999_999]
        if seconds % 60 == 59:
            fractions += [1_000_000_000, 1_000_000_001, 1_499_999_999,
                          1_999_999_998, 1_999_999_999]
        for nanos in fractions:
            for duration_seconds, duration_nanos in durations:
                add("grid", seconds, nanos, duration_seconds, duration_nanos)
            for delta in (-1, 0, 1):
                boundary_seconds = MAXIMUM - seconds + delta
                if boundary_seconds >= 0:
                    for fraction in (0, 1, 999_999_999):
                        add("calendar-edge", seconds, nanos, boundary_seconds, fraction)
            if nanos >= 1_000_000_000:
                for delta in (-1, 0, 1):
                    boundary_fraction = 2_000_000_000 - nanos + delta
                    if 0 <= boundary_fraction < 1_000_000_000:
                        add("leap-edge", seconds, nanos, 0, boundary_fraction)
    state = 0x914D34D

    def next_integer():
        nonlocal state
        state = (state * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & U64_MAX
        return state

    for index in range(384):
        seconds = MINIMUM + next_integer() % (MAXIMUM - MINIMUM + 1)
        nanos = next_integer() % 1_000_000_000
        if index % 4 == 0:
            seconds = seconds - seconds % 60 + 59
            nanos += 1_000_000_000
        duration_seconds = next_integer() % (86_401 if index % 2 == 0 else 1 << 45)
        add("spread", seconds, nanos, duration_seconds, next_integer() % 1_000_000_000)
    assert len(result) == len(seen) and len(result) > 3000
    return result


def write(path):
    rows = cases()
    raw = "".join("\t".join(map(str, row)) + "\n" for row in rows).encode("ascii")
    with path.open("xb") as stream:
        stream.write(raw)
    return {
        "cases": len(rows), "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "explicit_leap_inputs": sum(row[2] >= 1_000_000_000 for row in rows),
        "zero_duration_inputs": sum(row[3] == row[4] == 0 for row in rows),
        "full_u64_duration_inputs": sum(row[3] == U64_MAX for row in rows),
        "expected_results_embedded": False,
    }
