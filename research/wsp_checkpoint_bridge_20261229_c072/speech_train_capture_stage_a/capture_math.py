"""Exact domain admission for fixed captured binary64 preactivations only."""
from fractions import Fraction
import math


def bounds():
    lower = sum((Fraction(1, (2 * n + 1) * 3 ** (2 * n + 1)) for n in range(64)), Fraction(0))
    tail = Fraction(1, 129 * 3 ** 129) / (1 - Fraction(1, 9))
    return lower, lower + tail


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def check_domain(z, lengths, guard):
    lower, upper = bounds()
    rows, largest = [], Fraction(0)
    checked = inside = unresolved = outside = 0
    for index in range(64):
        guard()
        valid = int(lengths[index])
        a = b = c = 0
        maximum = Fraction(0)
        for value in z[index, :valid].tolist():
            if not math.isfinite(value):
                raise ValueError("nonfinite captured preactivation")
            n, d = abs(value).as_integer_ratio()
            if n * lower.denominator <= lower.numerator * d:
                a += 1
            elif n * upper.denominator <= upper.numerator * d:
                b += 1
            else:
                c += 1
            if n * maximum.denominator > maximum.numerator * d:
                maximum = Fraction(n, d)
        largest = max(largest, maximum)
        rows.append({"cache_row": index, "valid_coordinates": valid,
                     "inside_exact_A64": a, "above_A64_within_tail_interval": b,
                     "above_strict_atanh_upper": c, "all_valid_pass": a == valid,
                     "maximum_abs_z_hex": float(maximum).hex()})
        checked += valid
        inside += a
        unresolved += b
        outside += c
    if not 0 < checked <= 64 * 4096 or inside + unresolved + outside != checked:
        raise ValueError("complete exact valid-coordinate count")
    return {"method": "binary64 as_integer_ratio and exact integer cross-products",
            "atanh_one_third_strict_lower_A64": rational(lower),
            "atanh_one_third_strict_upper": rational(upper),
            "valid_coordinates": checked, "padding_excluded": 64 * 4096 - checked,
            "inside_exact_A64": inside, "above_A64_within_tail_interval": unresolved,
            "above_strict_atanh_upper": outside, "all_valid_pass": inside == checked,
            "maximum_abs_z": rational(largest), "maximum_abs_z_hex": float(largest).hex(),
            "scope": "captured binary64 z interpreted as exact reals; not the rounded edited-parameter graph",
            "samples": rows}
