"""Retain the complete unit corpus and exercise the original row compatibility seam."""
from datetime_units_cases import unit_cases

MINIMUM, MAXIMUM = -(1 << 63), (1 << 63) - 1


def timestamp_cases():
    yield from unit_cases()
    # The production reader treats every value below this threshold as legacy
    # seconds, including negative values. Preserve that behavior exactly.
    for center in (1_577_836_800_000, -8334601228800, 8210266876799,
                   -8334601228800000, 8210266876799999,
                   MINIMUM // 1000, MAXIMUM // 1000):
        for delta in range(-257, 258):
            value = center + delta
            if MINIMUM <= value <= MAXIMUM:
                yield 2, value, 0
