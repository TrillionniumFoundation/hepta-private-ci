"""Deterministic case declarations; importing does not enumerate or run them."""
SCALES = (12, 16, 20, 24, 28)
GRID_COUNT, MIDPOINT_COUNT, R54_COUNT, EDGE_COUNT, BUFFER_COUNT = 81920, 1860, 20, 140, 95
TOTAL_CALLS = 84035


def case(kind, scale, magnitude, sign, **details):
    return dict(kind=kind, scale=scale, bits=magnitude | (sign << 63), **details)


def mathematical_cases():
    fractions = (0, 1, 1 << 51, (1 << 52) - 1)
    for scale in SCALES:
        for exponent in range(2048):
            for fraction in fractions:
                for sign in (0, 1):
                    yield case("exponent_grid", scale, (exponent << 52) | fraction, sign,
                               exponent=exponent, fraction=fraction)
    for scale in SCALES:
        for shift in range(42 - scale, 54):
            first = (1 << 52) // (1 << shift)
            for quotient in (first, first + 1):
                mantissa = (quotient << shift) + (1 << (shift - 1))
                if not (1 << 52) <= mantissa < (1 << 53):
                    continue
                exponent = 1075 - scale - shift
                midpoint = (exponent << 52) | (mantissa - (1 << 52))
                for neighbor in (-1, 0, 1):
                    for sign in (0, 1):
                        yield case("midpoint_neighbor", scale, midpoint + neighbor, sign,
                                   shift=shift, quotient=quotient, neighbor=neighbor)
        exponent = 1075 - scale - 54
        for fraction in (0, (1 << 52) - 1):
            for sign in (0, 1):
                yield case("r54", scale, (exponent << 52) | fraction, sign)
    one, limit, infinity = 0x3FF0000000000000, 0x4090000000000000, 0x7FF0000000000000
    edges = (0, 1, (1 << 52) - 1, 1 << 52, one - 1, one, one + 1,
             limit - 1, limit, limit + 1, infinity, infinity + 1,
             infinity + (1 << 51), infinity + (1 << 52) - 1)
    for scale in SCALES:
        for magnitude in edges:
            for sign in (0, 1):
                yield case("named_edge", scale, magnitude, sign)


def buffer_cases():
    """Layouts refer only to future worker-owned live allocations, never addresses."""
    fixtures = [
        ("adjacent_forward", 8, 8, False, False, 0, 0),
        ("adjacent_reverse", 8, 8, False, False, 0, 0),
        ("same", 8, 8, False, False, 0, 4 << 32),
        ("overlap_forward", 8, 8, False, False, 0, 4 << 32),
        ("overlap_reverse", 8, 8, False, False, 0, 4 << 32),
        ("separate", 8, 8, True, False, 0, 2 << 32),
        ("separate", 8, 8, False, True, 0, 2 << 32),
        ("separate", 0, 8, True, False, 0, 10),
        ("separate", 8, 0, False, True, 0, 11),
        ("separate", 0, 8, False, False, 0, 10),
        ("separate", 1, 8, False, False, 0, 10),
        ("separate", 7, 8, False, False, 0, 10),
        ("separate", 8, 0, False, False, 0, 11),
        ("separate", 8, 1, False, False, 0, 11),
        ("separate", 8, 7, False, False, 0, 11),
        ("separate", 9, 8, False, False, 0, 1 << 32),
        ("separate", 8, 9, False, False, 0, 1 << 32),
        ("separate", 0, 0, False, False, 0, 10),
        ("separate", 8, 0, False, False, 0x7FF0000000000001, 11),
    ]
    for scale in SCALES:
        for ordinal, (layout, source_len, output_len, source_null, output_null, bits, expected) in enumerate(fixtures):
            yield dict(kind="buffer", scale=scale, fixture=ordinal, layout=layout,
                       source_len=source_len, output_len=output_len, source_null=source_null,
                       output_null=output_null, bits=bits, expected_return=expected)
