"""Exact dyadic signs and directed binary64 thresholds; no Torch."""
from fractions import Fraction
import math

IMAGE_LO = float.fromhex("0x1.5555555555556p-2")
IMAGE_HI = float.fromhex("0x1.5555555555555p-1")
SPEECH_ABS_HI = float.fromhex("0x1.5555555555555p-2")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact_fraction_fields(pair):
    numerator, denominator = pair
    require(denominator > 0, "positive exact denominator")
    common = math.gcd(numerator, denominator)
    return {"numerator": str(numerator // common), "denominator": str(denominator // common)}


def as_pair(fields):
    return int(fields["numerator"]), int(fields["denominator"])


def less(left, right):
    return left[0] * right[1] < right[0] * left[1]


def thresholds():
    third, two_thirds = Fraction(1, 3), Fraction(2, 3)
    require(Fraction.from_float(IMAGE_LO) >= third, "ceil third lower check")
    require(Fraction.from_float(math.nextafter(IMAGE_LO, -math.inf)) < third,
            "ceil third predecessor check")
    require(Fraction.from_float(IMAGE_HI) <= two_thirds, "floor two thirds upper check")
    require(Fraction.from_float(math.nextafter(IMAGE_HI, math.inf)) > two_thirds,
            "floor two thirds successor check")
    require(Fraction.from_float(SPEECH_ABS_HI) <= third, "floor third upper check")
    require(Fraction.from_float(math.nextafter(SPEECH_ABS_HI, math.inf)) > third,
            "floor third successor check")
    return {name: {"binary64_hex": value.hex(),
                   "exact_binary64_rational": exact_fraction_fields(value.as_integer_ratio())}
            for name, value in (("image_lower_ceil_one_third", IMAGE_LO),
                                ("image_upper_floor_two_thirds", IMAGE_HI),
                                ("speech_absolute_upper_floor_one_third", SPEECH_ABS_HI))}


def bracket_pair(kind, value, target):
    n, d = value.as_integer_ratio()
    nt, dt = target.as_integer_ratio()
    if kind == "image":
        numerator = -3 * n * n * dt + 2 * (dt + nt) * n * d - nt * d * d
    elif kind == "speech":
        numerator = d * d * dt - 3 * n * n * dt + 2 * nt * n * d
    else:
        raise ValueError("fixed image or speech modality")
    return numerator, d * d * dt


def summarize_row(kind, values, targets, row_index, total_width):
    require(len(values) == len(targets) and 0 < len(values) <= total_width,
            "fixed nonempty row length")
    lower, upper = (IMAGE_LO, IMAGE_HI) if kind == "image" else (-SPEECH_ABS_HI, SPEECH_ABS_HI)
    below = above = positive = zero = negative = boundary = negative_interior = 0
    minimum = maximum = None
    value_min, value_max = math.inf, -math.inf
    for value, target in zip(values, targets):
        require(type(value) is float and type(target) is float
                and math.isfinite(value) and math.isfinite(target), "finite binary64 scalar")
        below += int(value < lower)
        above += int(value > upper)
        pair = bracket_pair(kind, value, target)
        positive += int(pair[0] > 0)
        zero += int(pair[0] == 0)
        negative += int(pair[0] < 0)
        saturated = value in (0.0, 1.0) if kind == "image" else abs(value) == 1.0
        boundary += int(saturated)
        negative_interior += int(pair[0] < 0 and not saturated)
        if minimum is None or less(pair, minimum):
            minimum = pair
        if maximum is None or less(maximum, pair):
            maximum = pair
        value_min, value_max = min(value_min, value), max(value_max, value)
    count = len(values)
    require(positive + zero + negative == count, "exact sign count partition")
    return {
        "sample_index": row_index, "coordinates_checked": count,
        "padding_coordinates_excluded": total_width - count,
        "domain_inside_count": count - below - above,
        "domain_below_count": below, "domain_above_count": above,
        "all_coordinates_in_sufficient_box": below == 0 and above == 0,
        "reconstruction_min": value_min, "reconstruction_min_hex": value_min.hex(),
        "reconstruction_max": value_max, "reconstruction_max_hex": value_max.hex(),
        "exact_bracket_positive_count": positive, "exact_bracket_zero_count": zero,
        "exact_bracket_negative_count": negative,
        "exact_bracket_min": exact_fraction_fields(minimum),
        "exact_bracket_max": exact_fraction_fields(maximum),
        "saturated_output_boundary_count": boundary,
        "negative_bracket_at_nonsaturated_coordinate_count": negative_interior,
    }


def summarize_rows(rows):
    require(len(rows) == 64, "exactly 64 saved development rows")
    names = ("coordinates_checked", "padding_coordinates_excluded", "domain_inside_count",
             "domain_below_count", "domain_above_count", "exact_bracket_positive_count",
             "exact_bracket_zero_count", "exact_bracket_negative_count",
             "saturated_output_boundary_count", "negative_bracket_at_nonsaturated_coordinate_count")
    result = {name: sum(row[name] for row in rows) for name in names}
    minimum, maximum = as_pair(rows[0]["exact_bracket_min"]), as_pair(rows[0]["exact_bracket_max"])
    for row in rows[1:]:
        low, high = as_pair(row["exact_bracket_min"]), as_pair(row["exact_bracket_max"])
        if less(low, minimum):
            minimum = low
        if less(maximum, high):
            maximum = high
    value_min = min(row["reconstruction_min"] for row in rows)
    value_max = max(row["reconstruction_max"] for row in rows)
    result.update(sample_count=64,
        samples_all_coordinates_in_sufficient_box=sum(row["all_coordinates_in_sufficient_box"] for row in rows),
        samples_with_negative_bracket=sum(row["exact_bracket_negative_count"] > 0 for row in rows),
        all_coordinates_in_sufficient_box=result["domain_below_count"] == 0 and result["domain_above_count"] == 0,
        reconstruction_min=value_min, reconstruction_min_hex=value_min.hex(),
        reconstruction_max=value_max, reconstruction_max_hex=value_max.hex(),
        exact_bracket_min=exact_fraction_fields(minimum), exact_bracket_max=exact_fraction_fields(maximum))
    return result
