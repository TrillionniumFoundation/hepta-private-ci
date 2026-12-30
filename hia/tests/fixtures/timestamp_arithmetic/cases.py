"""Deterministic full-domain Timestamp arithmetic inputs; expected values come only from original Rust."""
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

    def timestamp_valid(seconds, nanos):
        return (MINIMUM <= seconds <= MAXIMUM and 0 <= nanos < 2 * BILLION
                and (nanos < BILLION or seconds % 60 == 59))

    def add(category, operation, seconds, nanos, right_seconds, right_fraction):
        assert operation in (1, 2, 3)
        assert timestamp_valid(seconds, nanos)
        if operation == 3:
            assert timestamp_valid(right_seconds, right_fraction)
        else:
            assert I64_MIN <= right_seconds <= I64_MAX
            assert -BILLION < right_fraction < BILLION
            assert right_seconds == 0 or right_fraction == 0 or (
                (right_seconds < 0) == (right_fraction < 0))
        values = (operation, seconds, nanos, right_seconds, right_fraction)
        if values not in seen:
            seen.add(values)
            result.append((f"{category}-{len(result):06d}", *values))

    def fractions(seconds):
        values = [0, 1, BILLION - 1]
        if seconds % 60 == 59:
            values += [BILLION, BILLION + 1, 3 * BILLION // 2, 2 * BILLION - 1]
        return values

    def duration_fractions(seconds):
        if seconds < 0:
            return [-BILLION + 1, -1, 0]
        if seconds > 0:
            return [0, 1, BILLION - 1]
        return [-BILLION + 1, -1, 0, 1, BILLION - 1]

    for seconds in range(-62, 63):
        for nanos in fractions(seconds):
            for duration in (-61, -60, -59, -2, -1, 0, 1, 2, 59, 60, 61):
                for fraction in duration_fractions(duration):
                    for operation in (1, 2):
                        add("minute-fraction", operation, seconds, nanos, duration, fraction)

    edge_seconds = [
        MINIMUM, MINIMUM + 1, MINIMUM + 58, MINIMUM + 59, MINIMUM + 60,
        MINIMUM + 61, MINIMUM + 86_399, MINIMUM + 86_400,
        -86_401, -86_400, -1, 0, 1, 59, 60, 86_399, 86_400,
        MAXIMUM - 86_400, MAXIMUM - 86_399, MAXIMUM - 61, MAXIMUM - 60,
        MAXIMUM - 59, MAXIMUM - 1, MAXIMUM,
    ]
    for seconds in edge_seconds:
        durations = {
            I64_MIN, I64_MIN + 1, -(1 << 53), -(1 << 32), -86_401, -86_400,
            -86_399, -1, 0, 1, 86_399, 86_400, 86_401, 1 << 32, 1 << 53,
            I64_MAX - 1, I64_MAX,
        }
        for distance in (MINIMUM - seconds, MAXIMUM - seconds):
            for delta in (-1, 0, 1):
                durations.add(distance + delta)
                durations.add(-distance + delta)
        for nanos in fractions(seconds):
            for duration in sorted(durations):
                for fraction in duration_fractions(duration):
                    for operation in (1, 2):
                        add("range-duration", operation, seconds, nanos, duration, fraction)

    # The earlier and later time-of-day relation is deliberately independent
    # of epoch order, including different dates and represented leap seconds.
    difference_times = []
    for day in (-2, -1, 0, 1, 2):
        for within in (0, 59, 60, 86_399):
            seconds = day * 86_400 + within
            for nanos in fractions(seconds):
                difference_times.append((seconds, nanos))
    for left in difference_times:
        for right in difference_times:
            add("cross-day-difference", 3, *left, *right)
    for left_seconds in edge_seconds:
        for right_seconds in (MINIMUM, -86_401, -1, 0, 59, 86_400, MAXIMUM):
            for left_nanos in fractions(left_seconds):
                for right_nanos in fractions(right_seconds):
                    add("range-difference", 3, left_seconds, left_nanos, right_seconds, right_nanos)

    state = 0x914A0177

    def next_integer():
        nonlocal state
        state = (state * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & U64_MAX
        return state

    for index in range(1_024):
        seconds = MINIMUM + next_integer() % (MAXIMUM - MINIMUM + 1)
        nanos = next_integer() % BILLION
        if index % 4 == 0:
            seconds = seconds - seconds % 60 + 59
            if seconds > MAXIMUM:
                seconds -= 60
            nanos += BILLION
        bits = next_integer()
        duration = bits if bits <= I64_MAX else bits - (1 << 64)
        fraction = next_integer() % BILLION
        if duration < 0:
            fraction = -fraction
        for operation in (1, 2):
            add("full-domain-spread", operation, seconds, nanos, duration, fraction)
        right_seconds = MINIMUM + next_integer() % (MAXIMUM - MINIMUM + 1)
        right_nanos = next_integer() % BILLION
        if index % 8 == 0:
            right_seconds = right_seconds - right_seconds % 60 + 59
            if right_seconds > MAXIMUM:
                right_seconds -= 60
            right_nanos += BILLION
        add("full-domain-difference", 3, seconds, nanos, right_seconds, right_nanos)

    assert len(result) == len(seen) and len(result) > 30_000
    assert {row[1] for row in result} == {1, 2, 3}
    assert any(row[1] == 2 and row[4] == I64_MIN for row in result)
    assert any(row[2] == MAXIMUM and row[3] >= BILLION and row[4] < 0 for row in result)
    return result


def metadata(rows, raw):
    return {
        "cases": len(rows),
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "operations": {str(op): sum(row[1] == op for row in rows) for op in (1, 2, 3)},
        "left_leap_fraction_inputs": sum(row[3] >= BILLION for row in rows),
        "duration_min_seconds_inputs": sum(row[1] in (1, 2) and row[4] == I64_MIN for row in rows),
        "duration_max_seconds_inputs": sum(row[1] in (1, 2) and row[4] == I64_MAX for row in rows),
        "cross_date_difference_inputs": sum(
            row[1] == 3 and row[2] // 86_400 != row[4] // 86_400 for row in rows),
        "timestamp_lower_edge_inputs": sum(row[2] == MINIMUM for row in rows),
        "timestamp_upper_edge_inputs": sum(row[2] == MAXIMUM for row in rows),
        "expected_results_embedded": False,
    }


def write(path):
    rows = cases()
    raw = "".join("\t".join(map(str, row)) + "\n" for row in rows).encode("ascii")
    with path.open("xb") as stream:
        stream.write(raw)
    return metadata(rows, raw)
