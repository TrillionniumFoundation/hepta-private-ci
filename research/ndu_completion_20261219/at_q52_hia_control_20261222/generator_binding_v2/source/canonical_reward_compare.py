"""Same-mu finite saved-context bounds; no model, exp, log or claim of physical pricing."""
import math
import time
from canonical_reward_math import PROFILE, need, ceil_div

GRID = 1 << 160
NAMES = ("moment", "negative_quality", "pixel", "normalized_linear_mac", "raw_linear_mac")
BINDING_KEYS = ("canonical_freeze_sha256", "input_archive_sha256", "public_sha256",
                "target_sha256", "label_sha256", "index", "identity")


def new_compare_work():
    return dict(schema="hepta.canonical-reward.compare-work.v1", started=False,
        completed=False, context_pairs_reserved=0, context_pairs_returned=0,
        vertices_reserved=0, vertices_returned=0, integer_expression_units_reserved=0,
        first_error=None, reward_moment_exp_calls=0, new_model_calls=0, log_calls=0)


def read_ratio(row, lower, upper):
    need(type(row) is dict, "comparison_exact_ratio")
    values = []
    for key in ("numerator_hex", "denominator_hex"):
        text = row[key]
        need(type(text) is str and 0 < len(text) <= 900, "comparison_ratio_text")
        value = int(text, 16)
        need(hex(value) == text and value.bit_length() <= 3584, "comparison_ratio_bits")
        values.append(value)
    n, d = values
    need(d > 0 and lower * d <= n <= upper * d, "comparison_metric_domain")
    return n, d


def moment(row):
    need(type(row) is dict and row["denominator_power"] == 160, "comparison_moment_grid")
    values = []
    for key in ("lo", "hi"):
        text = row[key]
        need(type(text) is str and 0 < len(text) <= 64, "comparison_moment_text")
        value = int(text)
        need(str(value) == text, "comparison_canonical_decimal")
        values.append(value)
    lo, hi = values
    need(0 < lo <= hi < (1 << 164), "comparison_positive_moment")
    return lo, hi


def projected_difference(before, after, bounds):
    a, b = read_ratio(before, *bounds), read_ratio(after, *bounds)
    numerator, denominator = a[1] * b[0] - a[0] * b[1], a[1] * b[1]
    need(max(numerator.bit_length(), denominator.bit_length()) <= 7169, "comparison_cross_bits")
    numerator <<= 160
    return numerator // denominator, ceil_div(numerator, denominator)


def ratio(n, d):
    need(type(n) is int and type(d) is int and d > 0, "comparison_ratio")
    return dict(numerator_hex=hex(n), denominator_hex=hex(d), reduction_required=False)
