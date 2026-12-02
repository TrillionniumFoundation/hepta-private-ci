"""Geometry of stored predictions under the deployed centered calibrator.

No model invocation, optimizer step, new label, or candidate is produced. The
exact rational calculation describes the real-arithmetic counterpart of the
deployed float64 algorithm; it is not an assertion of CUDA/ROCm parity.
"""
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def normalize(row, exact=False):
    assert len(row) == 7 and all(type(p) in (float, int) and math.isfinite(p) and 0 <= p <= 1 for p in row)
    assert abs(sum(row) - 1) <= 1e-5
    values = [F(x) for x in row] if exact else [float(x) for x in row]
    total = sum(values)
    return [v / total for v in values]


def apply_frozen(profile, row):
    raw = normalize(row)
    weight = profile["model_weight"]
    prior = profile["train_prior_probs"]
    if weight == 0:
        return prior[:]
    mean = profile["mean_training_raw_probs"]
    values = [p - weight * m + weight * x for p, m, x in zip(prior, mean, raw)]
    total = sum(values)
    assert all(math.isfinite(v) and v >= 0 for v in values) and abs(total - 1) <= 1e-5
    return [v / total for v in values]


def brier(matrix, targets):
    return sum(sum((p - int(k == y)) ** 2 for k, p in enumerate(row))
               for row, y in zip(matrix, targets)) / len(targets)


def metrics(matrix, targets):
    return {"mean_brier": brier(matrix, targets),
            "mean_nll": sum(-math.log(row[y]) for row, y in zip(matrix, targets)) / len(targets),
            "hits": sum(max(range(7), key=lambda k: row[k]) == y for row, y in zip(matrix, targets))}


def flat(matrix):
    return [v for row in matrix for v in row]


def dot(a, b):
    assert len(a) == len(b)
    return sum((x * y for x, y in zip(a, b)), F(0))


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def norm2(a):
    return dot(a, a)


def rational_record(value):
    value = F(value)
    return {"rational": str(value), "approx": float(value)}


def fit_exact(probabilities, targets, prior):
    n = len(targets)
    mean = [sum((row[k] for row in probabilities), F(0)) / n for k in range(7)]
    residual = [[x - mu for x, mu in zip(row, mean)] for row in probabilities]
    r = flat(residual)
    e = [F(k == y) - prior[k] for y in targets for k in range(7)]
    numerator, denominator = dot(r, e), norm2(r)
    maximum = min([F(1)] + [p / m for p, m in zip(prior, mean) if m > p])
    coefficient = min(maximum, max(F(0), numerator / denominator)) if denominator else F(0)
    prediction = [[p + coefficient * x for p, x in zip(prior, row)] for row in residual]
    assert all(sum(row) == 1 and min(row) >= 0 for row in prediction)
    assert all(sum(row[k] for row in residual) == 0 for k in range(7))
    loss = brier(prediction, targets)
    reference = brier([prior] * n, targets)
    assert reference - loss == (2 * coefficient * numerator - coefficient ** 2 * denominator) / n
    interior = 0 < coefficient < maximum
    if interior:
        assert reference - loss == numerator ** 2 / (n * denominator)
    return {"mean": mean, "r": r, "e": e, "N": numerator, "D": denominator,
            "lambda": coefficient, "lambda_max": maximum, "predictions": prediction,
            "brier": loss, "prior_brier": reference, "interior": interior}


def main():
    wall = time.monotonic()
    cpu = time.process_time()
    source_raw = (ROOT / "INPUT.private.json").read_bytes()
    source = json.loads(source_raw)
    candidate = source["actual_checkpoint"]
    assert candidate["adapter_sha256"] == "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"
    assert sha((ROOT / "latest_adapter.safetensors").read_bytes()) == candidate["adapter_sha256"]
    parent_profile = candidate["parent_calibration_comparator"]["calibration"]
    child_profile = candidate["price_calibration"]
    assert sha((ROOT / "parent_adapter.safetensors").read_bytes()) == parent_profile["adapter_sha256"]
    child_receipts = candidate["final_price_raw_forward_receipts"]
    parent_by_id = {r["training_row_id"]: r for r in candidate["parent_price_forward_receipts"]}
    assert len(child_receipts) == len(parent_by_id) == 32
    assert len({r["training_row_id"] for r in child_receipts}) == 32
    assert set(parent_by_id) == {r["training_row_id"] for r in child_receipts}
    parent_receipts = [parent_by_id[r["training_row_id"]] for r in child_receipts]
    for parent, child in zip(parent_receipts, child_receipts):
        assert parent["price_input_id"] == child["price_input_id"]
        assert parent["price_input_profile"] == child["price_input_profile"] == "LEGACY_RAW_CAUSAL_QUOTES_V1"
        assert type(child["target_class"]) is int and 0 <= child["target_class"] < 7
        assert child["anchor_ms"] < child["outcome_available_at_ms"] <= child_profile["training_cutoff_ms"]
    targets = [r["target_class"] for r in child_receipts]
    counts = Counter(targets)
    n = len(targets)
    prior = [F(counts[k] + 1, n + 7) for k in range(7)]
    assert parent_profile["real_target_class_counts"] == child_profile["real_target_class_counts"] == [counts[k] for k in range(7)]
    raw = {"parent": [r["raw_probs"] for r in parent_receipts],
           "child": [r["raw_probs"] for r in child_receipts]}
    fixed, exact, float_raw = {}, {}, {}
    for name, profile in (("parent", parent_profile), ("child", child_profile)):
        fixed[name] = [apply_frozen(profile, row) for row in raw[name]]
        float_raw[name] = [normalize(row) for row in raw[name]]
        exact[name] = fit_exact([normalize(row, exact=True) for row in raw[name]], targets, prior)
        assert exact[name]["interior"], "the radial-invariance result requires an interior coefficient"
    p, c = exact["parent"], exact["child"]
    assert p["e"] == c["e"]
    dr = sub(c["r"], p["r"])
    radial_coefficient = dot(dr, p["r"]) / p["D"]
    radial = [radial_coefficient * value for value in p["r"]]
    transverse = sub(dr, radial)
    assert dot(transverse, p["r"]) == 0
    assert norm2(dr) == norm2(radial) + norm2(transverse)
    delta_mean = sub(c["mean"], p["mean"])
    mean_energy = n * norm2(delta_mean)
    exact_raw_delta = sub(flat([normalize(row, exact=True) for row in raw["child"]]),
                          flat([normalize(row, exact=True) for row in raw["parent"]]))
    assert norm2(exact_raw_delta) == mean_energy + norm2(dr)
    calibrated_delta = sub(flat(c["predictions"]), flat(p["predictions"]))
    identity = [(c["lambda"] - p["lambda"]) * old + c["lambda"] * change
                for old, change in zip(p["r"], dr)]
    assert identity == calibrated_delta
    cosine = float(dot(p["r"], c["r"])) / math.sqrt(float(p["D"] * c["D"]))
    fits = {}
    for name in ("parent", "child"):
        q = exact[name]
        fits[name] = {key: rational_record(q[key]) for key in ("N", "D", "lambda", "lambda_max", "brier", "prior_brier")}
        fits[name]["interior"] = q["interior"]
        fits[name]["gain_over_prior"] = rational_record(q["prior_brier"] - q["brier"])
        fits[name]["cosine_squared_to_label_residual"] = rational_record(q["N"] ** 2 / (q["D"] * norm2(q["e"])))
    frozen_metrics = {name: metrics(fixed[name], targets) for name in ("parent", "child")}
    raw_metrics = {name: metrics(float_raw[name], targets) for name in ("parent", "child")}
    recorded_child = candidate["price_calibration_training_measurement"]["models"]["calibrated_child"]
    differences = {key: frozen_metrics["child"][key] - recorded_child[key] for key in recorded_child}
    assert abs(differences["mean_brier"]) <= 2e-15 and abs(differences["mean_nll"]) <= 2e-15 and differences["hits"] == 0
    raw_gain = raw_metrics["parent"]["mean_brier"] - raw_metrics["child"]["mean_brier"]
    calibrated_gain = frozen_metrics["parent"]["mean_brier"] - frozen_metrics["child"]["mean_brier"]
    geometry = {
        "total_normalized_probability_delta_energy": rational_record(norm2(exact_raw_delta)),
        "mean_component_energy": rational_record(mean_energy),
        "centered_component_energy": rational_record(norm2(dr)),
        "parent_radial_component_energy": rational_record(norm2(radial)),
        "transverse_component_energy": rational_record(norm2(transverse)),
        "mean_fraction_of_total": float(mean_energy / norm2(exact_raw_delta)),
        "radial_fraction_of_centered": float(norm2(radial) / norm2(dr)),
        "transverse_fraction_of_total": float(norm2(transverse) / norm2(exact_raw_delta)),
        "radial_coefficient": rational_record(radial_coefficient),
        "parent_child_centered_cosine_approx": cosine,
        "parent_child_centered_angle_degrees_approx": math.degrees(math.acos(min(1., max(-1., cosine)))),
        "calibrated_delta_energy": rational_record(norm2(calibrated_delta)),
        "exact_brier_gain_child_over_parent": rational_record(p["brier"] - c["brier"]),
        "all_centering_projection_and_loss_identities_exact": True,
    }
    result = {
        "schema": "hepta.pocket4.centered-calibration-geometry.v1", "status": "COMPLETE_STORED_PREDICTION_ANALYSIS",
        "source_input_sha256": sha(source_raw), "adapter_sha256": candidate["adapter_sha256"],
        "parent_adapter_sha256": parent_profile["adapter_sha256"], "joined_rows": n,
        "input_profile_and_identity_same": True, "targets_histogram": [counts[k] for k in range(7)],
        "scope": "retrospective same 32 unique training rows; not held-out; no new model evaluation",
        "existing_deployed_calibrator_source_sha256": "623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96",
        "deployed_calibrator_is_preexisting": True,
        "frozen_profile_python_float64_replication": {"raw": raw_metrics, "calibrated": frozen_metrics,
            "child_minus_recorded_metrics": differences, "raw_parent_minus_child_brier": raw_gain,
            "calibrated_parent_minus_child_brier": calibrated_gain,
            "raw_gain_divided_by_calibrated_gain": raw_gain / calibrated_gain,
            "raw_argmax_changes": sum(max(range(7), key=lambda k: a[k]) != max(range(7), key=lambda k: b[k])
                                      for a, b in zip(float_raw["parent"], float_raw["child"])),
            "calibrated_argmax_changes": sum(max(range(7), key=lambda k: a[k]) != max(range(7), key=lambda k: b[k])
                                             for a, b in zip(fixed["parent"], fixed["child"]))},
        "real_arithmetic_geometry": geometry, "exact_refits": fits,
        "new_model_forwards": 0, "new_optimizer_steps": 0, "new_labels": 0,
        "training_or_quality_optimality_beyond_scalar_calibration_claimed": False,
        "actual_GPU_forward_parity_established": False, "live_files_modified": False,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall,
    }
    full = ROOT / "CALIBRATION_GEOMETRY.private.json"
    raw_report = json.dumps(result, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n"
    with full.open("xb") as stream:
        stream.write(raw_report)
    def approx_only(value):
        if isinstance(value, dict):
            if set(value) == {"rational", "approx"}:
                return value["approx"]
            return {key: approx_only(item) for key, item in value.items()}
        if isinstance(value, list):
            return [approx_only(item) for item in value]
        return value
    summary = approx_only(result)
    summary["exact_private_certificate_sha256"] = sha(raw_report)
    summary["exact_private_certificate_bytes"] = len(raw_report)
    destination = ROOT / "CALIBRATION_GEOMETRY.json"
    safe_raw = json.dumps(summary, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n"
    with destination.open("xb") as stream:
        stream.write(safe_raw)
    print(json.dumps({"path": str(destination), "bytes": len(safe_raw), "sha256": sha(safe_raw),
                      "raw_and_frozen": summary["frozen_profile_python_float64_replication"],
                      "geometry": summary["real_arithmetic_geometry"],
                      "cpu_seconds": result["cpu_seconds"], "wall_seconds": result["wall_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
