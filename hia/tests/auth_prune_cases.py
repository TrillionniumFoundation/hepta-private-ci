"""Retain every calendar operand plus the three production offset boundaries."""
from test_datetime_calendar import constructor_cases

MASK = (1 << 64) - 1


def offset_cases():
    yield from constructor_cases()
    for center in (-8334601228800 + 7 * 86400, -8334601228800 + 8 * 86400,
                   8210266876799 - 5 * 60):
        for seconds in range(center - 2, center + 3):
            for nanos in (0, 1, 999999999, 1000000000, 1999999999, 2000000000):
                yield seconds, nanos
