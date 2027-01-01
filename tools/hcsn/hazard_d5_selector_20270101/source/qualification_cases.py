"""Fixed algebraic panel. Construction is deferred until qualification runs."""
from fractions import Fraction
from itertools import product
import struct

import selector_d5 as C
from oracle_path_evidence import evidence


DATASETS = (
    ("empty", (((), 1),)),
    ("one_symbol", (((-1,), 1),)),
    ("low_boundary", (((-1, -1), 1),)),
    ("high_boundary", (((-1, 1), 1),)),
    ("long_same", (((-1, -1, -1, -1, -1), 1),)),
    ("alternating", (((-1, 1, -1, 1, -1), 1),)),
    ("mixed_short", (((-1, -1), 3), ((-1, 1), 2))),
    ("mixed_long", (((-1, -1, -1, -1, -1), 2), ((-1, 1, -1, 1, -1), 3))),
    ("interior_half", (((-1, -1, -1), 35), ((-1, -1, -1, 1), 61))),
    ("interior_off_grid", (((-1, -1, -1), 34), ((-1, -1, -1, 1), 60))),
    ("flat", (((), 3), ((-1,), 5))),
    ("overlap_is_only_an_algebraic_objective", (((-1,), 1), ((-1, -1), 1),
                ((-1, -1, -1), 1), ((-1, -1, -1, 1), 1))),
)


def positive_cases():
    catalog, records, visits = {}, [], 0
    for t in range(6):
        for history in product((-1, 1), repeat=t):
            (a, b), paths = evidence(history)
            catalog[history] = (a, b)
            row = C.exact_row(a, b, 1, t)
            visits += paths
            records.append({"history": history, "low": a, "high": b,
                            "low_units": row.low_units, "high_units": row.high_units,
                            "hidden_path_visits": paths})
    cases = []
    for history, (a, b) in catalog.items():
        cases.append({"id": "history_" + ("".join("m" if x < 0 else "p" for x in history) or "empty"),
                      "rows": (C.exact_row(a, b, 1, len(history)),),
                      "bits": 4, "incumbent": 8, "brute_grid": True})
    datasets = {}
    for name, data in DATASETS:
        datasets[name] = tuple(C.exact_row(*catalog[history], count, len(history)) for history, count in data)
    for bits in (4, 6, 8):
        for name, rows in datasets.items():
            cases.append({"id": name + "_q" + str(bits), "rows": rows,
                          "bits": bits, "incumbent": (1 << bits) // 2, "brute_grid": True})
    tie_rows = (C.exact_row(Fraction(1, 3), Fraction(2, 3), 1, 5),
                C.exact_row(Fraction(31, 48), Fraction(5, 16), 1, 5))
    for incumbent in (6, 9):
        cases.append({"id": "tie_q4_inc" + str(incumbent), "rows": tie_rows,
                      "bits": 4, "incumbent": incumbent, "brute_grid": True})
    q = 1 << 24
    for name in ("interior_half", "interior_off_grid", "low_boundary", "high_boundary", "flat"):
        cases.append({"id": name + "_q24", "rows": datasets[name], "bits": 24,
                      "incumbent": q // 4 + 17 if name == "flat" else q // 2, "brute_grid": False})
    large = (
        ("maximum_flat", tuple(C.Row(C.D5, C.D5, 8, 5) for _ in range(32))),
        ("maximum_increasing", tuple(C.Row(1, C.D5, 8, 5) for _ in range(32))),
        ("maximum_decreasing", tuple(C.Row(C.D5, 1, 8, 5) for _ in range(32))),
        ("maximum_balanced", tuple(C.Row(1, C.D5, 8, 5) for _ in range(16)) +
                             tuple(C.Row(C.D5, 1, 8, 5) for _ in range(16))),
    )
    for name, rows in large:
        cases.append({"id": name, "rows": rows, "bits": 24,
                      "incumbent": q // 2 + 17, "brute_grid": False})
    return cases, records, visits


def primitive_cases():
    multiply, addition, subtraction = [], [], []
    for capacity in (1, 3, 94, 752):
        maximum = (1 << (16 * capacity)) - 1
        high = 1 << (16 * (capacity - 1))
        alternate = sum(65535 << (16 * i) for i in range(0, capacity, 2))
        for name, value in (("zero", 0), ("one", 1), ("maximum", maximum),
                            ("alternate", alternate), ("highest_digit", high)):
            for factor in (0, 1, 65535, 65536, (1 << 31) - 1, (1 << 47) - 1):
                multiply.append((capacity, name, value, factor))
        for a, b in ((0, 0), (0, maximum), (maximum, 1), (maximum, maximum), (1, high)):
            addition.append((capacity, a, b))
        for a, b in ((0, 0), (maximum, 0), (maximum, 1), (0, 1), (high, 1)):
            subtraction.append((capacity, a, b))
    return multiply, addition, subtraction


def adapter_rejections():
    """The four +/-2**-200 cases are outside D5, not legal-domain fits."""
    q = 1 << 24
    eps = Fraction(1, 1 << 200)
    rows = []
    for bits in (4, 24):
        a = Fraction(31, 48) if bits == 4 else Fraction(2 * q + 1, 3 * q)
        b = Fraction(5, 16) if bits == 4 else Fraction(q + 1, 3 * q)
        for sign in (-1, 1):
            rows.append(("generic_f64_q" + str(bits) + "_" + str(sign),
                         (a, b + sign * eps, 1, 5)))
    rows.extend((
        ("denominator_seven", (Fraction(1, 7), Fraction(1, 2), 1, 5)),
        ("declared_t_six", (Fraction(1, 2), Fraction(1, 2), 1, 6)),
        ("bool_t", (Fraction(1, 2), Fraction(1, 2), 1, True)),
        ("bool_multiplicity", (Fraction(1, 2), Fraction(1, 2), True, 5)),
        ("float_evidence", (0.5, Fraction(1, 2), 1, 5)),
        ("zero_evidence", (Fraction(), Fraction(1, 2), 1, 5)),
        ("above_one", (Fraction(2), Fraction(1, 2), 1, 5)),
        ("integer_width", (Fraction(1, (1 << 257) - 1), Fraction(1, 2), 1, 5)),
    ))
    return rows


def invalid_packets():
    packet = C.encode_input((C.Row(C.D5 // 2, C.D5 // 2, 1, 1),), 4, 8)
    def change(word, value):
        result = bytearray(packet)
        struct.pack_into("<Q", result, 8 * word, value)
        return bytes(result)
    # ABI status is separate from the lower Core result. Work larger than the
    # declared foreign extent is rejected by the original ABI before Core.
    rows = [(name, change(word, value), C.OUTPUT_BYTES, C.WORK_BYTES, 0, C.BAD_INPUT)
            for name, word, value in (
                ("magic", 0, 0), ("schema", 1, 2), ("denominator", 2, C.D5 + 1),
                ("reserved", 7, 1), ("bits_low", 3, 1), ("bits_high", 3, 25),
                ("incumbent_low", 4, 3), ("incumbent_high", 4, 13),
                ("rows_zero", 5, 0), ("rows_high", 5, 33),
                ("total_zero", 6, 0), ("total_high", 6, 257), ("total_wrong", 6, 2),
                ("low_zero", 8, 0), ("low_high", 8, C.D5 + 1),
                ("high_zero", 9, 0), ("high_high", 9, C.D5 + 1),
                ("n_zero", 10, 0), ("n_high", 10, 257), ("t_high", 11, 6),
                ("unused_nonzero", 12, 1),
            )]
    rows.extend((
        ("input_short", packet[:-1], C.OUTPUT_BYTES, C.WORK_BYTES, 0, C.BAD_INPUT),
        ("input_long", packet + b"\0", C.OUTPUT_BYTES, C.WORK_BYTES, 0, C.BAD_INPUT),
        ("output_short", packet, C.OUTPUT_BYTES - 1, C.WORK_BYTES, 0, C.BAD_INPUT),
        ("output_long", packet, C.OUTPUT_BYTES + 1, C.WORK_BYTES, 0, C.BAD_INPUT),
        ("work_short", packet, C.OUTPUT_BYTES, C.WORK_BYTES - 1, 0, C.BAD_INPUT),
        ("work_above_foreign_extent", packet, C.OUTPUT_BYTES, C.WORK_BYTES + 1, 1, 0),
    ))
    return rows
