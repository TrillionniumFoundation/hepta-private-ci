"""Pinned report reader; no raw arrays, models, solves or new forwards."""
from fractions import Fraction
import hashlib
import json
import math
from backend_perturbation import U64, sqrt_upper

EXPECTED_SHA256 = "43497af057b9e4c7830069c8cfd93d9e585c0e2c33417961689550d5af562fc9"
A_CACHE = "5d97e29d1a974e0e9ac5284cd5b91c46070e25a6832f03e49dc897e52347faa3"
B_CACHE = "b5f9b45c47f18d03e6183326a56fbda1d11ae464837e19aa18ae4ed48bfbc92d"


def encoded(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate_display_only": format(float(value), ".17g")}


def observed_hidden_bound(raw):
    if type(raw) is not bytes or len(raw) > 128 * 1024:
        raise ValueError("bounded original report bytes required")
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise ValueError("original comparison SHA differs")
    x = json.loads(raw)
    if (x["schema"] != "hepta.cache-backend-comparison.v1"
            or x["a_cache_sha256"] != A_CACHE or x["b_cache_sha256"] != B_CACHE):
        raise ValueError("original comparison identity differs")
    for flag in ("b_matches_historical_cache", "historical_root_cause_proved",
                 "historical_raw_arrays_available", "original_scientific_gate_replaced"):
        if x[flag] is not False:
            raise ValueError("unchanged scientific scope required")
    if x["fit_calls"] != 0 or x["additional_forward_calls"] != 0:
        raise ValueError("comparison must remain a no-forward/no-fit read")
    if len(x["batches"]) != 100:
        raise ValueError("complete fixed batch roster required")
    total_squared = Fraction()
    maximum = Fraction()
    changed = elements = 0
    for index, row in enumerate(x["batches"]):
        if row["batch_index"] != index or row["elements"] != 512 * 32:
            raise ValueError("original ordered shape differs")
        c = row["changed_words"]
        if type(c) is not int or not 0 <= c <= row["elements"]:
            raise ValueError("changed-word count invalid")
        m = row["maximum_absolute_difference"]
        if type(m) not in (int, float) or not math.isfinite(m) or m < 0:
            raise ValueError("finite nonnegative recorded maximum required")
        if c == 0 and m != 0:
            raise ValueError("unchanged batch cannot have a nonzero maximum")
        # All finite F32 inputs convert exactly to F64; a nonzero difference
        # cannot underflow or overflow F64. Under RN, |exact| <= |fl|/(1-u).
        upper = Fraction(m) / (1 - U64)
        total_squared += c * upper * upper
        maximum = max(maximum, upper)
        changed += c
        elements += row["elements"]
    if changed != x["changed_hidden_words"] or changed != 642030 or elements != 1638400:
        raise ValueError("complete observed count differs")
    return {
        "schema": "hepta.backend-perturbation.observed-hidden-bound.v1",
        "comparison_sha256": EXPECTED_SHA256,
        "comparison_source_commit": "748eedbc5a47ae640fc84c212842c2188a591cb0",
        "a_cache_sha256": A_CACHE, "b_cache_sha256": B_CACHE,
        "same_as_r3_a_cache": True, "b_matches_historical_cache": False,
        "shape": [51200, 32], "batches": 100, "elements": elements,
        "changed_words": changed, "binary64_unit_roundoff": encoded(U64),
        "entrywise_absolute_upper": encoded(maximum),
        "frobenius_squared_upper": encoded(total_squared),
        "frobenius_upper": encoded(sqrt_upper(total_squared)),
        "row_l2_uniform_upper": encoded(sqrt_upper(32 * maximum * maximum)),
        "row_l2_rms_upper": encoded(sqrt_upper(total_squared / 51200)),
        "norm_relation": "spectral norm <= Frobenius upper; only this retained panel",
        "rounding_premise": "producer binary64 RN subtraction of finite F32; correct report float round-trip",
        "raw_arrays_read_by_this_reader": False,
        "missing_for_downstream_numeric_guarantee": [
            "actual common normalizers and outward scale bounds",
            "actual normalized design/query norm bounds",
            "actual quadratic weights and fixed bias identity",
            "true normal residuals or stored-system discrepancy certificates",
            "spectral certificate for the chosen matrix interpretation",
            "actual score and probability implementation residual certificates"],
        "downstream_ridge_or_utility_numeric_bound_available": False,
        "extra_model_forwards": 0, "scientific_fit_calls": 0,
        "original_exact_hash_gate_replaced": False,
        "historical_root_cause_proved": False,
        "population_or_all_hardware_equivalence_claimed": False,
    }
