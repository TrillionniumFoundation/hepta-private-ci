"""Separate pre-unblinding, time-uniform supplement; not original full-family completion."""
from collections import Counter
from fractions import Fraction
import hashlib
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
import fixed_statistics as F

SIZES = {"IID": 4096, "OOD": 2496}
CONTRASTS = ("EDIT-KEEP", "EDIT-GD128_EIGHTH")
FAMILY = tuple((d, c) for d in ("IID", "OOD") for c in CONTRASTS)
DELTA = Fraction.from_float(1e-8)
BAD = Fraction.from_float(-0.05)
P0 = Fraction(1, 100)


def rational(q):
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}


def tail_numbers(n, bad, probability, work, budget):
    """Mixture of four nonnegative Bernoulli likelihood-ratio supermartingales."""
    if (type(n) is not int or type(bad) is not int or not 1 <= n <= 4096
            or not 0 <= bad <= n or not isinstance(probability, Fraction)
            or not 0 < probability < 1 or probability.denominator > 100):
        raise ValueError("bounded tail hypothesis")
    a, q = probability.numerator, probability.denominator
    den_factor = 4 * (q - a)
    components = []
    for rnum in (0, 1, 2, 3):
        # pow(0, 0) = 1 represents an absent bad observation, not division by zero.
        bad_part = F.power(rnum * (q - a), bad, work, budget)
        good_part = F.power(4 * q - rnum * a, n - bad, work, budget)
        components.append(F.product([bad_part, good_part], work, budget))
    numerator = sum(w * v for w, v in zip((4, 2, 1, 1), components))
    denominator = 8 * F.power(den_factor, n, work, budget)
    if max(numerator.bit_length(), denominator.bit_length() + 8) > F.MAX_BITS:
        raise OverflowError("bounded exact tail comparison")
    return numerator, denominator, components


def tail(n, bad, work, budget):
    numerator, denominator, components = tail_numbers(n, bad, P0, work, budget)
    return numerator > 160 * denominator, {
        "numerator": F.integer_pin(numerator),
        "denominator": F.integer_pin(denominator),
        "component_numerators": [F.integer_pin(v) for v in components],
        "null_tail_probability": rational(P0),
        "alternative_ratios": ["0", "1/4", "1/2", "3/4"],
        "weights": ["1/2", "1/4", "1/8", "1/8"],
        "strict_rejection_threshold": 160,
    }


def summarize(values, domain, work, budget):
    if (domain not in SIZES or type(values) not in (list, tuple)
            or not 1 <= len(values) <= 4096):
        raise ValueError("bounded declared contrast")
    bound = F.BOUNDS[domain]
    counts, total, raw, bad = Counter(), Fraction(), bytearray(), 0
    pos = neg = zero = 0
    minimum = None
    for value in values:
        budget()
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("finite original binary64 difference")
        v = Fraction.from_float(value)
        if not -bound <= v <= bound:
            raise ValueError("original source bound; no clipping")
        counts[v] += 1
        total += v
        raw.extend(struct.pack("<d", value))
        bad += v < BAD
        pos += v > 0
        neg += v < 0
        zero += v == 0
        if minimum is None or v < minimum[0]:
            minimum = (v, struct.pack("<d", value).hex())
    work["paired_words_checked"] = work.get("paired_words_checked", 0) + len(values)
    mean_pass, mean_certificate = F.mixture(counts, bound, DELTA, work, budget)
    tail_pass, tail_certificate = tail(len(values), bad, work, budget)
    mean = total / len(values)
    return {
        "n": len(values),
        "difference_words_sha256": hashlib.sha256(raw).hexdigest(),
        "bound": rational(bound),
        "mean_exact": rational(mean),
        "mean_display": float(mean),
        "worst_difference_word": minimum[1],
        "positive": pos, "negative": neg, "zero": zero,
        "bad_tail_count": bad,
        "mean_e_process_gate": mean_pass,
        "tail_e_process_gate": tail_pass,
        "empirical_no_below_minus_005": bad == 0,
        "mean_certificate": mean_certificate,
        "tail_certificate": tail_certificate,
    }


def evaluate(family, work=None, budget=lambda: None):
    work = {} if work is None else work
    if type(family) is not dict or set(family) != set(FAMILY):
        raise ValueError("all four fixed contrasts required")
    if any(type(v) not in (list, tuple) or len(v) != SIZES[d]
           for (d, _), v in family.items()):
        raise ValueError("exact original complete prefix4096/2496")
    results = {d + "/" + c: summarize(family[d, c], d, work, budget)
               for d, c in FAMILY}
    statistics = all(x["mean_e_process_gate"] and x["tail_e_process_gate"]
                     for x in results.values())
    empirical = all(x["empirical_no_below_minus_005"] for x in results.values())
    return {
        "schema": "hepta-fit53-preunblinding-prefix-time-uniform-supplement-v1",
        "status": ("SUPPLEMENTARY_GATES_PASSED" if statistics and empirical else
                   "STATISTICAL_GATES_PASSED_EMPIRICAL_REGRESSION_FAILED" if statistics else
                   "SUPPLEMENTARY_GATES_NOT_PASSED"),
        "original8192_family_complete": False,
        "original8192_confirmatory_result": "INCOMPLETE_UNKNOWN_SUFFIX",
        "all_eight_statistical_gates": statistics,
        "all_four_empirical_gates": empirical,
        "prefix": {"first_batch": 0, "last_batch": 102, "IID": 4096, "OOD": 2496},
        "source_sampling_assumptions_inherited_not_proved_by_arithmetic": True,
        "nulls": {"conditional_mean_upper": rational(DELTA),
                  "conditional_bad_probability_lower": rational(P0),
                  "bad_threshold": rational(BAD)},
        "per_test_error": "1/160", "eight_test_union_error_bound": "1/20",
        "time_uniform_for_each_fixed_predeclared_process": True,
        "new_training": 0, "new_head_or_hidden": 0, "new_DP": 0,
        "new_candidate_or_alpha_selection": 0, "production_adoption": False,
        "results": results, "work": dict(work),
    }

