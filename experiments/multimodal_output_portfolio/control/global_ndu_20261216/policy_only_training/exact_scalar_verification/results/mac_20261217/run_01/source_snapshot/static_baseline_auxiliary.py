"""Predeclared static-baseline auxiliary arithmetic; no new data or acceptance.

Requires genuine, independently bound d797 output. Schema checks alone do not
prove that the base program ran. The original round and its 2V report stay intact.
"""
from fractions import Fraction

BASE_GIT_BLOB = "d797abc1679362e844f1251bda79dde2a30891e3"
ETA_TRANSFER = Fraction(1, 10 * (1 << 52))


def _read(record):
    if type(record) is not dict or set(record) != {"numerator_hex", "denominator_hex"}:
        raise ValueError("canonical exact rational record required")
    words = [record["numerator_hex"], record["denominator_hex"]]
    if any(type(x) is not str or not 1 <= len(x) <= 20000 for x in words):
        raise ValueError("rational word outside bounded string domain")
    numbers = [int(x, 16) for x in words]
    if any(hex(n) != x for n, x in zip(numbers, words)) or numbers[1] <= 0:
        raise ValueError("noncanonical rational word")
    value = Fraction(*numbers)
    if (value.numerator, value.denominator) != tuple(numbers):
        raise ValueError("rational must already be reduced")
    return value


def _write(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator)}


def static_baseline_auxiliary(report):
    if type(report) is not dict or report.get("schema") != "hepta.teacher.saved_f64_exact_scalar_reference.v1":
        raise ValueError("the frozen scalar report schema is required")
    if report.get("arithmetic_complete") is not True or report.get("accepted") is not False:
        raise ValueError("base arithmetic must be complete and must not claim acceptance")
    design = {"prompts": 16, "replicas": 64, "pairs": 1024, "comparisons": 2,
              "one_sided_delta_each": _write(Fraction(1, 40))}
    if report.get("fixed_design") != design or report.get("bounds_words") != [
            "-0x1.eb851eb851eb8p-3", "0x1.0000000000000p+0"]:
        raise ValueError("fixed design or original return bounds differ")
    if _read(report["reference_eta"]) != Fraction(7, 10) or _read(report["reference_center"]) != 0:
        raise ValueError("exact reference eta/center differ")
    radius = report["hoeffding_radius_interval"]
    radius_lower, radius_upper = _read(radius["lower"]), _read(radius["upper"])
    if not 0 < radius_lower <= radius_upper:
        raise ValueError("positive ordered base radius required")
    results = {}
    for name, divisor in (("incumbent", 1), ("static_stop", 2)):
        item = report["comparisons"][name]
        if item.get("pair_count") != 1024 or item.get("accepted") is not False:
            raise ValueError("comparison scope differs")
        mean = item["empirical_mean_utility_difference_interval"]
        lower, upper = _read(mean["lower"]), _read(mean["upper"])
        if lower > upper or _read(item["conditional_hoeffding_gain_lower"]) != lower - radius_upper:
            raise ValueError("base mean/radius/conditional lower are inconsistent")
        reference_lower = lower - radius_upper / divisor
        word_lower = reference_lower - ETA_TRANSFER
        results[name] = {
            "auxiliary_radius_upper": _write(radius_upper / divisor),
            "conditional_gain_lower_eta_7_over_10": _write(reference_lower),
            "conditional_gain_lower_eta_f64_as_exact_real": _write(word_lower),
            "reference_scalar_lower_is_positive": reference_lower > 0,
            "eta_word_scalar_lower_is_positive": word_lower > 0,
            "accepted": False}
    return {"schema": "hepta.teacher.static_baseline_auxiliary.v1",
            "declared_base_git_blob": BASE_GIT_BLOB,
            "base_execution_identity_verified": False,
            "static_deterministic_per_prompt_required": True,
            "independence_and_totalization_verified": False,
            "family_delta_upper_conditional_on_contract": _write(Fraction(1, 20)),
            "eta_word_transfer_budget": _write(ETA_TRANSFER),
            "comparisons": results, "accepted": False,
            "original_trial_or_base_report_modified": False}
