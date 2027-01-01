"""Native F32 gates and explicitly approximate four-mass KL measurements."""
from fractions import Fraction
import hashlib
import math
import numpy as np
from kl_io import ROWS, V, require, outside_bytes, fraction_record, exact_float_hex


def native_row(array):
    require(array.dtype == np.float32 and array.shape == (V,) and np.isfinite(array).all(), "FINITE_NATIVE_F32_ROW")


def logits_metrics(logits, target):
    native_row(logits)
    require(type(target) is int and target in ROWS, "TARGET_FIXED_EDITED_ROW")
    other = logits.copy()
    other[target] = -np.inf
    competitor = int(np.argmax(other))
    argmax = int(np.argmax(logits))
    gap = Fraction(float(logits[target]))-Fraction(float(logits[competitor]))
    outside = np.ones(V, dtype=bool)
    outside[list(ROWS)] = False
    outside_max = float(np.max(logits[outside]))
    compressed_competitor = max([outside_max]+[float(logits[j]) for j in ROWS if j != target])
    compressed = Fraction(float(logits[target]))-Fraction(compressed_competitor)
    require(compressed == gap, "FULL_COMPRESSED_MARGIN_DISAGREE")
    return {"target": target, "argmax": argmax, "competitor": competitor,
            "margin_exact": fraction_record(gap), "margin_at_least_one": gap >= 1,
            "compressed_margin_exactly_matches": True}


def scalar_retention(before_edited, after, before_argmax):
    native_row(after)
    require(before_edited.dtype == np.float32 and before_edited.shape == (3,) and
            np.isfinite(before_edited).all(), "BEFORE_EDITED_F32")
    differences = [Fraction(float(after[j]))-Fraction(float(before_edited[i])) for i,j in enumerate(ROWS)]
    maximum = max(abs(x) for x in differences)
    oscillation = max([Fraction(0)]+differences)-min([Fraction(0)]+differences)
    kl_bound = oscillation*oscillation/8
    same = int(np.argmax(after)) == before_argmax
    changed = sum(int(after[j].view(np.uint32)) != int(before_edited[i].view(np.uint32))
                  for i,j in enumerate(ROWS))
    return {"edited_differences_exact": [fraction_record(x) for x in differences],
            "changed_edited_logit_bit_patterns": changed,
            "max_abs_difference_exact": fraction_record(maximum),
            "max_difference_at_most_1_over_5000": maximum <= Fraction(1,5000),
            "argmax_unchanged": same, "after_argmax": int(np.argmax(after)),
            "parent_to_candidate_kl_upper_exact": fraction_record(kl_bound),
            "kl_upper_scope": "pointwise finite native logits after full unedited-coordinate equality gate",
            "passed": maximum <= Fraction(1,5000) and same}


def cached_retention(meta, before_edited, after):
    native_row(after)
    outside = hashlib.sha256(outside_bytes(after)).hexdigest()
    require(outside == meta["outside_sha256"], "CACHED_NONEDITED_LOGITS_CHANGED")
    record = scalar_retention(before_edited, after, meta["argmax"])
    record.update(non_edited_bit_identity="fixed full raw outside SHA matched",
                  before_logits_sha256=meta["logits_sha256"], outside_sha256=outside)
    return record


def measured_retention(before, after):
    native_row(before)
    native_row(after)
    require(outside_bytes(before) == outside_bytes(after), "NEW_PREFIX_NONEDITED_LOGITS_CHANGED")
    record = scalar_retention(before[list(ROWS)], after, int(np.argmax(before)))
    record["non_edited_bit_identity"] = "full raw outside bytes compared directly"
    return record


def approximate_summary(logits, work):
    """Measurement only, after candidate freeze. No mass is used to refit."""
    native_row(logits)
    values = logits.astype(np.float64)
    maximum = float(np.max(values))
    work["exp_batches_attempted"] = work.get("exp_batches_attempted",0)+1
    work["exp_scalar_arguments"] = work.get("exp_scalar_arguments",0)+V
    masses = np.exp(values-maximum)
    work["exp_batches_returned"] = work.get("exp_batches_returned",0)+1
    mask = np.ones(V, dtype=bool)
    mask[list(ROWS)] = False
    work["outside_sum_batches_attempted"] = work.get("outside_sum_batches_attempted",0)+1
    outside = float(np.sum(masses[mask], dtype=np.float64))
    work["outside_sum_batches_returned"] = work.get("outside_sum_batches_returned",0)+1
    selected = [float(masses[j]) for j in ROWS]
    positive = np.isfinite(masses).all() and outside > 0 and all(x > 0 and math.isfinite(x) for x in selected)
    if not positive:
        return {"available": False, "reason": "binary64_probability_underflow_or_nonfinite",
                "is_scientific_acceptance_gate": False}
    return {"available": True, "binary64_probability_summary": {
        "shift_hex": maximum.hex(), "edited_unnormalized_hex": [x.hex() for x in selected],
        "outside_unnormalized_hex": outside.hex(),
        "scope": "measurement NumPy F64 exp/sum; not an exact softmax enclosure"}}


def four_mass_kl(parent_meta, after_edited, work, target=None):
    """Parent||candidate, grouping unchanged outside ratios; approximate only."""
    if parent_meta.get("available", True) is False:
        return {"available": False, "reason": parent_meta["reason"], "is_scientific_acceptance_gate": False}
    try:
        summary = parent_meta["binary64_probability_summary"]
        mass = [Fraction(exact_float_hex(x, True)) for x in summary["edited_unnormalized_hex"]]
        outside = exact_float_hex(summary["outside_unnormalized_hex"], True)
        mass.append(Fraction(outside))
        total = sum(mass, Fraction(0))
        p = [x/total for x in mass]
        require(len(p) == 4 and all(x > 0 for x in p), "KL_FOUR_MASSES")
        require(len(after_edited) == 3 and all(math.isfinite(float(x)) for x in after_edited), "KL_THREE_SCORES")
        work["scalar_log_attempted"] = work.get("scalar_log_attempted",0)+1
        outside_log = math.log(outside)
        work["scalar_log_returned"] = work.get("scalar_log_returned",0)+1
        scores = [float(x) for x in after_edited]+[exact_float_hex(summary["shift_hex"])+outside_log]
        maximum = max(scores)
        exps = []
        for x in scores:
            work["scalar_exp_attempted"] = work.get("scalar_exp_attempted",0)+1
            exps.append(math.exp(x-maximum))
            work["scalar_exp_returned"] = work.get("scalar_exp_returned",0)+1
        denominator = math.fsum(exps)
        work["scalar_log_attempted"] += 1
        logden = math.log(denominator)
        work["scalar_log_returned"] += 1
        logq = [x-maximum-logden for x in scores]
        terms = []
        for probability, log_candidate in zip(p, logq):
            work["scalar_log_attempted"] += 1
            left = math.log(probability.numerator)
            work["scalar_log_returned"] += 1
            work["scalar_log_attempted"] += 1
            right = math.log(probability.denominator)
            work["scalar_log_returned"] += 1
            terms.append(float(probability)*(left-right-log_candidate))
        kl = math.fsum(terms)
        require(math.isfinite(kl), "APPROXIMATE_KL_FINITE")
        record = {"available": True, "parent_to_candidate_kl_binary64_approximate": kl,
                  "negative_roundoff_not_clamped": True, "is_scientific_acceptance_gate": False,
                  "real_softmax_error_enclosure": None,
                  "scope": "supplied F64 parent masses and F64 candidate logsumexp; outside native logits must match"}
        if target is not None:
            require(target in ROWS, "KL_TARGET_ROW")
            record["target_negative_log_probability_binary64_approximate"] = -logq[ROWS.index(target)]
        return record
    except (ValueError, OverflowError, ZeroDivisionError) as error:
        return {"available": False, "reason": "approximate_statistic_unavailable",
                "error_type": type(error).__name__, "error_message": str(error),
                "is_scientific_acceptance_gate": False}

