"""Narrow readback correction for retained mpmath quadrature diagnostics.

The caller supplies the original SHA-verified supervisor module. This adapter
does not replace its mp_value, numerical_gate, thresholds, record identities,
or scientific operands. mpmath 1.3.0 quad adds 20 working bits, restores the
requested precision, and returns (+v, err): only the diagnostic error estimate
may retain those guard bits. No mpmath import or floating conversion is used.
"""

import math
import re


_DIAGNOSTIC_PATHS = {
    "positive_bin": ("positive_quadrature", "reported_error_estimate"),
    "stationary_normalization": ("integral", "reported_error_estimate"),
    "ordered_killed_survival": ("integral", "reported_error_estimate"),
}
_DECLARED_PRECISIONS = {80: 269, 160: 535}
_LEGACY_MAX_BITS = 535


def make_validator(legacy):
    """Return a recursive validator and its diagnostic-only readback counters.

    Each call must receive the complete record at path="" to opt into the
    three exact diagnostic positions. Record identity is still checked by the
    original verify_records afterwards. The counters describe decoded tuples,
    not accepted scientific records or improved numerical accuracy.
    """
    need = legacy.need
    check_time = legacy.check_time
    ordinary_mp = legacy.mp_value
    exact = legacy.exact
    stats = {
        "extended_tuple_count": 0,
        "maximum_extended_bitcount": 0,
        "diagnostic_tuple_count": 0,
        "maximum_diagnostic_bitcount": 0,
        "legacy_mp_tuple_count": 0,
    }

    def diagnostic_mp(value, root):
        label, precision = root.get("precision_label"), root.get("precision_bits")
        need(type(label) is int and type(precision) is int
             and label in _DECLARED_PRECISIONS
             and precision == _DECLARED_PRECISIONS[label],
             "fixed diagnostic record precision must be 80/269 or 160/535")
        limit = precision + 20
        need(type(value) is dict and set(value) == {"mp"},
             "finite canonical diagnostic MP scalar required")
        row = value["mp"]
        need(type(row) is list and len(row) == 4, "diagnostic MP tuple layout")
        sign, mantissa, exponent, bits = row
        need(type(sign) is int and sign in (0, 1)
             and type(mantissa) is str and len(mantissa) <= (limit + 3) // 4
             and re.fullmatch(r"0|[1-9a-f][0-9a-f]*", mantissa)
             and type(exponent) is int and type(bits) is int
             and 0 <= bits <= limit,
             "diagnostic MP tuple exceeds its declared precision plus 20 guard bits")
        integer = int(mantissa, 16)
        need((row == [0, "0", 0, 0]) if integer == 0
             else (integer & 1 and integer.bit_length() == bits),
             "canonical diagnostic MP mantissa")
        need(abs(exponent) <= 1000000, "bounded saved diagnostic MP exponent")
        # The signed dyadic value is represented exactly by the retained tuple.
        # Diagnostic validation need not allocate a shifted Fraction or round it.
        stats["diagnostic_tuple_count"] += 1
        stats["maximum_diagnostic_bitcount"] = max(
            stats["maximum_diagnostic_bitcount"], bits)
        if bits > _LEGACY_MAX_BITS:
            stats["extended_tuple_count"] += 1
            stats["maximum_extended_bitcount"] = max(
                stats["maximum_extended_bitcount"], bits)

    def validate_lossless(value, deadline, path=""):
        # Segments, not concatenated JSON-pointer-like strings, authorize the
        # exception: a key containing '/' must not impersonate two nested keys.
        root = value if path == "" and type(value) is dict else None
        phase = root.get("phase") if root is not None else None
        allowed = _DIAGNOSTIC_PATHS.get(phase) if type(phase) is str else None

        def walk(item, current_path, segments):
            check_time(deadline)
            if type(item) is dict:
                if "mp" in item:
                    if allowed is not None and segments == allowed:
                        diagnostic_mp(item, root)
                    else:
                        ordinary_mp(item)
                        stats["legacy_mp_tuple_count"] += 1
                    return
                if "mp_special_raw" in item:
                    need(set(item) == {"mp_special_raw", "accepted_numerical_value"}
                         and item["accepted_numerical_value"] is False,
                         "explicit diagnostic MP special")
                    parts = item["mp_special_raw"]
                    need(type(parts) is list and len(parts) == 4
                         and all(type(x) is int for x in parts)
                         and parts[0] in (0, 1) and parts[1] == 0 and parts[3] < 0,
                         "diagnostic special layout")
                    # Preserve the original special-value rule verbatim. Such
                    # values remain explicitly unaccepted numerical diagnostics.
                    need("/points/" in current_path
                         or current_path.endswith("/reported_error_estimate"),
                         "MP special outside quadrature domain/estimate diagnostic")
                    return
                if "exact_rational" in item:
                    need(set(item) == {"exact_rational"}, "exact rational wrapper")
                    exact(item)
                    return
                for key, child in item.items():
                    walk(child, current_path + "/" + key, segments + (key,))
            elif type(item) is list:
                for index, child in enumerate(item):
                    walk(child, current_path + "/" + str(index), segments + (index,))
            else:
                need(item is None or type(item) in (bool, int, str, float),
                     "JSON evidence scalar")
                if type(item) is float:
                    need(math.isfinite(item), "finite system timing")

        walk(value, path, ())

    return validate_lossless, stats
