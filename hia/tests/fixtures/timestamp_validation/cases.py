"""Deterministic complete Timestamp constructor inputs; results come only from Rust."""
import hashlib

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1
MINIMUM = -8_334_601_228_800
MAXIMUM = 8_210_266_876_799


def cases():
    result = []
    seen = set()

    def add(category, seconds, nanos):
        assert I64_MIN <= seconds <= I64_MAX and 0 <= nanos <= U32_MAX
        values = (seconds, nanos)
        if values not in seen:
            seen.add(values)
            result.append((f"{category}-{len(result):06d}", seconds, nanos))

    fractions = [
        0, 1, 999_999, 1_000_000, 999_999_998, 999_999_999,
        1_000_000_000, 1_000_000_001, 1_499_999_999,
        1_999_999_998, 1_999_999_999, 2_000_000_000, 2_000_000_001,
        (1 << 31) - 1, 1 << 31, U32_MAX - 1, U32_MAX,
    ]
    for seconds in range(-181, 181):
        for nanos in fractions:
            add("minute", seconds, nanos)
    for boundary in (I64_MIN, MINIMUM, -86_400, 0, 86_400, MAXIMUM, I64_MAX):
        for delta in (-61, -60, -59, -2, -1, 0, 1, 2, 59, 60, 61):
            seconds = boundary + delta
            if I64_MIN <= seconds <= I64_MAX:
                for nanos in fractions:
                    add("range-edge", seconds, nanos)
    for seconds in [
        -62_167_219_200, -2_208_988_801, -2_208_988_800, -2_147_483_648,
        951_782_399, 951_782_400, 1_609_459_199, 1_704_067_199,
        2_147_483_647, 2_147_483_648, 4_102_444_799, 4_102_444_800,
        MINIMUM + 31_536_000, MAXIMUM - 31_536_000,
    ]:
        for nanos in fractions:
            add("calendar", seconds, nanos)
    state = 0x914C0A57

    def next_integer():
        nonlocal state
        state = (state * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & U64_MAX
        return state

    for index in range(768):
        bits = next_integer()
        if index % 2:
            seconds = bits if bits <= I64_MAX else bits - (1 << 64)
        else:
            seconds = MINIMUM + bits % (MAXIMUM - MINIMUM + 1)
        nanos = next_integer() & U32_MAX
        if index % 4 == 0:
            seconds = seconds - seconds % 60 + 59
            nanos = 1_000_000_000 + nanos % 1_000_000_000
        add("spread", seconds, nanos)
    assert len(result) == len(seen) and len(result) > 7000
    return result


def write(path):
    rows = cases()
    raw = "".join("\t".join(map(str, row)) + "\n" for row in rows).encode("ascii")
    with path.open("xb") as stream:
        stream.write(raw)
    return {
        "cases": len(rows), "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "leap_fraction_inputs": sum(1_000_000_000 <= row[2] < 2_000_000_000 for row in rows),
        "out_of_range_seconds_inputs": sum(not MINIMUM <= row[1] <= MAXIMUM for row in rows),
        "oversized_nanosecond_inputs": sum(row[2] >= 2_000_000_000 for row in rows),
        "full_u32_nanosecond_inputs": sum(row[2] == U32_MAX for row in rows),
        "expected_results_embedded": False,
    }
