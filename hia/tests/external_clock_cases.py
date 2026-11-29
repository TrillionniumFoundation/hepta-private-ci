"""The complete qualified date/std-duration corpus plus external-clock edges."""
from cloud_deadline_cases import deadline_cases

MASK = (1 << 64) - 1
FIRST, LAST = -8334601228800, 8210266876799


def clock_cases():
    # Retain every complete earlier date/std-duration input, including inputs
    # outside typed DateTime or canonical std Duration. They remain explicit.
    yield from deadline_cases()
    durations = [(0, 0), (0, 1), (0, 999999999), (1, 0), (59, 999999999),
                 (60, 0), (86400, 0), (9223372036854775, 806999999),
                 (9223372036854775, 807000000), (9223372036854775, 807000001),
                 (9223372036854776, 0), (MASK, 0), (MASK, 999999999)]
    for center in [FIRST, FIRST + 59, -61, -1, 0, 59, LAST - 60, LAST]:
        for delta in [-1, 0, 1]:
            for nanos in [0, 1, 999999999, 1000000000, 1999999999]:
                for seconds, fraction in durations:
                    yield 2, (center + delta) & MASK, nanos, seconds, fraction
    # Preserve rejected seconds-only responses at both i64 and date limits.
    for seconds in [-(1 << 63), FIRST - 1, FIRST, FIRST + 1,
                    LAST - 1, LAST, LAST + 1, (1 << 63) - 1]:
        yield 3, seconds & MASK, 0, 0, 0
