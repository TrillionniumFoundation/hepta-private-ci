"""Recheck a saved margin-zero witness at both precisely declared ball centers."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def frac(value):
    return Fraction.from_float(float(value))


def pack(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def unpack(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def upward_float(value):
    if not value:
        return 0.0
    number = float(value)
    if frac(number) < value:
        number = math.nextafter(number, math.inf)
    if frac(number) < value:
        raise ArithmeticError("Failed to obtain a conservative displayed upper bound")
    return number


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", default="/tmp/hepta_pft_stable_9712/private_laya_inputs")
    parser.add_argument("--private-dir", default="/tmp/hepta_pft_stable_9712/shared_margin_bounds.private")
    parser.add_argument("--qualification", default="/tmp/hepta_pft_stable_9712/laya_qualification")
    parser.add_argument("--output")
    args = parser.parse_args()
    started = time.perf_counter()
    here, inputs = Path(__file__).resolve().parent, Path(args.inputs)
    private_dir, qualification = Path(args.private_dir), Path(args.qualification)
    search = json.loads((here / "shared_margin_bound_results.json").read_text())
    zero = next(row for row in search["records"] if row["margin_label"] == "zero")
    source_bytes = (inputs / "LAYA_SHARED_SCORER_MINIMAL.private.npz").read_bytes()
    binding_bytes = (inputs / "LAYA_SHARED_SCORER_BINDING.private.json").read_bytes()
    result_bytes = (qualification / "LAYA_RESULTS.json").read_bytes()
    archive_bytes = (qualification / "LAYA_CANDIDATES.private.npz").read_bytes()
    binding, historical = json.loads(binding_bytes), json.loads(result_bytes)
    if sha(source_bytes) != search["input_sha256"] or sha(binding_bytes) != search["binding_sha256"]:
        raise ValueError("Captured inputs or binding changed")
    if sha(result_bytes) != search["historical_results_sha256"]:
        raise ValueError("Frozen experiment result changed")
    if sha(archive_bytes) != historical["candidate_archive_sha256"]:
        raise ValueError("Frozen candidate archive changed")
    alpha_path = private_dir / "alpha_zero.private.npy"
    if sha(alpha_path.read_bytes()) != zero["alpha_file_sha256"]:
        raise ValueError("Saved witness identity changed")
    alpha_float = np.load(alpha_path, allow_pickle=False)
    if alpha_float.dtype != np.float64 or not np.isfinite(alpha_float).all() or np.any(alpha_float < 0):
        raise ValueError("Witness must contain finite nonnegative float64 values")
    alpha = [frac(x) for x in alpha_float]
    with np.load(inputs / "LAYA_SHARED_SCORER_MINIMAL.private.npz", allow_pickle=False) as arrays:
        base = arrays["base_scorer3_weight_f32"][0].copy()
        a, b = arrays["child_scorer3_A"].copy(), arrays["child_scorer3_B"].copy()
        features = [arrays[group["prefix"] + "_child_h3"][0].copy() for group in binding["groups"]]
    with np.load(qualification / "LAYA_CANDIDATES.private.npz", allow_pickle=False) as archive:
        declared_prior = archive["retain_parent__unchanged__physical64"].copy()
        other_prior = archive["historical_target__unchanged__physical64"].copy()
    replayed_prior = base.astype(np.float64) + float(b[0, 0]) * a[0].astype(np.float64)
    if not np.array_equal(declared_prior, replayed_prior) or not np.array_equal(declared_prior, other_prior):
        raise ValueError("Archived ball center does not match the frozen runner formula")
    if declared_prior.dtype != np.float64 or declared_prior.shape != (768,):
        raise ValueError("Unexpected archived physical center")
    exact_prior = [frac(base[j]) + frac(b[0, 0]) * frac(a[0, j]) for j in range(768)]
    declared_exact = [frac(x) for x in declared_prior]
    drift = [reference - ideal for reference, ideal in zip(declared_exact, exact_prior)]
    drift_l1 = sum((abs(value) for value in drift), Fraction(0))
    drift_l2_squared = sum((value * value for value in drift), Fraction(0))
    if drift_l1 * drift_l1 < drift_l2_squared:
        raise ArithmeticError("Invalid exact center-drift norm bound")
    vector = [Fraction(0) for _ in range(768)]
    index = 0
    for g, group in enumerate(binding["groups"]):
        target = group["slot_to_semantic"].index(group["target_semantic_class"])
        for competitor in range(7):
            if competitor == target:
                continue
            coefficient = alpha[index]
            index += 1
            if coefficient:
                for j in range(768):
                    vector[j] += coefficient * (frac(features[g][target, j]) - frac(features[g][competitor, j]))
    if index != len(alpha):
        raise ValueError("Witness and constraint ordering disagree")
    numerator_ideal = -sum((v * w for v, w in zip(vector, exact_prior)), Fraction(0))
    numerator_declared = -sum((v * w for v, w in zip(vector, declared_exact)), Fraction(0))
    denominator_squared = sum((v * v for v in vector), Fraction(0))
    old = json.loads((private_dir / "margin_zero_exact.private.json").read_text())
    original_matches = (numerator_ideal == unpack(old["numerator"])
                        and denominator_squared == unpack(old["denominator_squared"]))
    if not original_matches:
        raise ArithmeticError("Original exact witness values do not reproduce")
    selected = next(row for row in historical["records"] if row["id"] == search["budget_source_record"])
    limit = frac(selected["stored_budget_limit"])
    inflated = limit + drift_l1
    direct_excess = numerator_declared ** 2 - limit ** 2 * denominator_squared
    inflated_excess = numerator_ideal ** 2 - inflated ** 2 * denominator_squared
    numerator_drift = numerator_declared - numerator_ideal
    drift_inner_product_check = numerator_drift ** 2 <= denominator_squared * drift_l1 ** 2
    direct_pass = numerator_declared > 0 and direct_excess > 0 and all(x >= 0 for x in alpha)
    inflated_pass = numerator_ideal > 0 and inflated_excess > 0 and all(x >= 0 for x in alpha)
    receipt = dict(schema="hepta.shared-scorer-center-bound.private.v1",
        input_sha256=sha(source_bytes), binding_sha256=sha(binding_bytes),
        historical_results_sha256=sha(result_bytes), candidate_archive_sha256=sha(archive_bytes),
        alpha_file_sha256=zero["alpha_file_sha256"],
        declared_center_bytes_sha256=sha(np.asarray(declared_prior, dtype="<f8").tobytes()),
        declared_center_dtype="little-endian float64", declared_center_shape=[768],
        declared_center_archive_key="retain_parent__unchanged__physical64",
        ideal_center_definition="Exact dyadic base_F32+B_F32*A_F32",
        declared_center_definition="Exact dyadic values of the archived F64 merged prior",
        center_drift_l1=pack(drift_l1), center_drift_l2_squared=pack(drift_l2_squared),
        numerator_ideal=pack(numerator_ideal), numerator_declared=pack(numerator_declared),
        denominator_squared=pack(denominator_squared), radius_limit=pack(limit),
        inflated_radius=pack(inflated), declared_center_strict_excess=pack(direct_excess),
        inflated_ideal_center_strict_excess=pack(inflated_excess),
        original_exact_values_match=original_matches,
        exact_direct_inequality_passed=direct_pass,
        exact_inflated_inequality_passed=inflated_pass)
    private_receipt = private_dir / "margin_zero_center_bound.private.json"
    private_receipt.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    result = dict(schema="hepta.shared-scorer-center-bound.v1",
        source_sha256=sha(Path(__file__).read_bytes()), input_sha256=sha(source_bytes),
        binding_sha256=sha(binding_bytes), historical_results_sha256=sha(result_bytes),
        candidate_archive_sha256=sha(archive_bytes), alpha_file_sha256=zero["alpha_file_sha256"],
        private_receipt_sha256=sha(private_receipt.read_bytes()),
        declared_center_bytes_sha256=receipt["declared_center_bytes_sha256"],
        budget_source_record=selected["id"], margin=0, metric="identity",
        original_exact_values_match=original_matches,
        archived_center_matches_frozen_runner_formula=True,
        prior_coordinates_differing=sum(value != 0 for value in drift),
        center_drift_l1_upper_float=upward_float(drift_l1),
        radius_limit_float=selected["stored_budget_limit"],
        inflated_radius_upper_float=upward_float(inflated),
        all_alpha_nonnegative=all(x >= 0 for x in alpha),
        declared_center_numerator_positive=numerator_declared > 0,
        ideal_center_numerator_positive=numerator_ideal > 0,
        exact_declared_center_inequality_passed=direct_pass,
        exact_inflated_ideal_center_inequality_passed=inflated_pass,
        exact_center_inner_product_bound_passed=drift_inner_product_check,
        declared_center_lower_bound_float=float(numerator_declared) / math.sqrt(float(denominator_squared)),
        numerical_qp_rerun=False, input_or_production_modified=False,
        scope="Ideal real scoring on captured F32 features; exact archived F64 prior-centered ball including tolerance; excludes native arithmetic and changed encoders.",
        wall_seconds=time.perf_counter() - started)
    output = Path(args.output) if args.output else here / "shared_margin_center_bound_results.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    if not (direct_pass and inflated_pass and drift_inner_product_check):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
