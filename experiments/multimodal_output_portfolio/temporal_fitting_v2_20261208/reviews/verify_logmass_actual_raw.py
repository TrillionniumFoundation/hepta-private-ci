"""Independent read-only verification of original Colab tensor witnesses.

Torch is used only for weights_only deserialization, dtype checks and RNG-state
observation. There are no model, kernel, autograd, optimizer or sampling calls.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback

import torch


SOURCE = "2b2be7278596974e8090f06f597634310d0b5b230c1476bb687127aca56a5b0a"
REFERENCE = "8e4f65fd31236508d4772d2e274e0e44dc4edf2fcb42eaecf1a16ca67bf3edb3"
PARAMETERS = ("x", "b", "mu", "sigma", "dt", "reset")
FIELDS = ("voltage", "log_hit_mass", "hit", "unreset_endpoint",
          "conditional_bridge_probability", "transport_analytic_error",
          "transport_method", "hit_probability", "survival_probability")
PROFILES = {
    "old": "hepta.sampled-interval-end-reset.implicit-gradient.research.v3",
    "new": "hepta.sampled-interval-end-reset.implicit-gradient.log-complement.research.v4",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(path):
    return json.loads(Path(path).read_bytes())


def same_bytes(left, right):
    return (left.dtype == right.dtype and tuple(left.shape) == tuple(right.shape)
            and left.detach().cpu().contiguous().numpy().tobytes()
            == right.detach().cpu().contiguous().numpy().tobytes())


def compare(value, reference, relative, absolute, label):
    expected = float(reference)
    require(math.isfinite(value) and math.isfinite(expected), "Nonfinite " + label)
    if expected == 0:
        require(value == 0, "Exact zero changed: " + label)
        return 0.0
    error = abs(value - expected)
    require(error <= absolute + relative * abs(expected), "Reference mismatch: " + label)
    return error / abs(expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--retention", required=True)
    parser.add_argument("--retention-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {"schema": "hepta.actual-logmass-raw-independent-root-review.v1",
              "status": "failed", "source_manifest_sha256": SOURCE,
              "reference_sha256": REFERENCE, "new_kernel_calls": 0,
              "new_autograd_calls": 0, "neural_model_calls": 0,
              "optimizer_updates": 0, "random_draws": 0,
              "tensor_deserialization_only": True,
              "candidate_or_original_qualifier_imported": False,
              "reviewer_python": platform.python_version(),
              "reviewer_torch": str(torch.__version__),
              "verifier_sha256": sha(__file__), "call_reviews": []}
    try:
        receipt_path = Path(args.retention)
        require(sha(receipt_path) == args.retention_sha256, "Retention receipt changed")
        retention = read(receipt_path)
        require(retention["byte_retention_status"] == "verified"
                and retention["scientific_status"] == "qualified_numerical_profile"
                and retention["source_manifest_sha256"] == SOURCE,
                "Complete original numerical qualification required")
        root = Path(retention["extracted_root"])
        require(sha(root / "source/LOGMASS_SOURCE_MANIFEST.json") == SOURCE, "Source pin changed")
        reference_path = root / "inputs/HIGH_PRECISION_REFERENCE.json"
        require(sha(reference_path) == REFERENCE, "Reference pin changed")
        reference_rows = read(reference_path)["rows"]
        reference = {row["point"]["point_id"]: row for row in reference_rows}
        require(len(reference) == len(reference_rows) == 72, "Reference population differs")
        scientific_dir = root / "scientific_result"
        scientific_path = scientific_dir / "RESULTS.json"
        require(sha(scientific_path) == retention["scientific_result_sha256"], "Original RESULT changed")
        scientific = read(scientific_path)
        plan = read(scientific_dir / "PLAN.json")
        population = plan["population"]
        require({key: len(rows) for key, rows in population.items()}
                == {"captured": 32, "ordinary": 16, "rare": 24, "unsupported": 8}, "Fixed population differs")
        require(identity(population) == scientific["population_sha256"], "Population identity changed")
        expected_calls = [("new", population["captured"], None)]
        for point in population["ordinary"]:
            expected_calls.extend([("old", [point], None), ("new", [point], None)])
        for point in population["rare"]:
            expected_calls.extend([
                ("old", [point], ["FloatingPointError", "First-passage probabilities outside strict numerical interior"]),
                ("new", [point], None),
            ])
        for point in population["unsupported"]:
            expected_calls.append(("new", [point], point["expected_error"]))
        require(len(expected_calls) == len(scientific["calls"]) == 89, "Call inventory incomplete")
        rng_before = torch.random.get_rng_state().clone()
        raw_read_count, gradients_count, scalar_gradient_count, rejected = 0, 0, 0, 0
        successes = {}

        def load_packet(item):
            nonlocal raw_read_count
            path = scientific_dir / item["path"]
            require(path.resolve().is_relative_to(scientific_dir.resolve()) and not path.is_symlink(), "Unsafe packet")
            require(path.stat().st_size == item["bytes"] and sha(path) == item["sha256"], "Original packet bytes changed")
            packet = torch.load(path, weights_only=True, map_location="cpu")
            raw_read_count += 1
            return packet

        for index, (role, points, error) in enumerate(expected_calls):
            original = scientific["calls"][index]
            ids = [p["point_id"] for p in points]
            check = {"index": index, "role": role, "point_ids": ids, "status": "failed"}
            result["call_reviews"].append(check)
            try:
                require(original["index"] == index and original["role"] == role
                        and original["point_ids"] == ids and original["expected_error"] == error,
                        "Ordered original call differs")
                require(original["case_id"] == identity(["hepta.log-complement-kernel-qualification.v1", role, points]),
                        "Case identity differs")
                if error is not None:
                    require(original["exception"]["type"] == error[0]
                            and original["exception"]["message"] == error[1]
                            and original["autograd_calls"] == 0
                            and "raw_witness" not in original and "raw_forward" not in original,
                            "Expected rejected API call returned or changed")
                    rejected += 1
                    check["status"] = "expected_rejection_verified"
                    continue
                raw = load_packet(original["raw_witness"])
                forward = load_packet(original["raw_forward"])
                require(raw["module_profile"] == forward["module_profile"] == PROFILES[role]
                        and raw["receipt_identity"] == forward["receipt_identity"] == original["case_id"]
                        and raw["points"] == forward["points"] == points,
                        "Witness metadata differs")
                require(tuple(raw["outputs"]) == FIELDS and tuple(forward["outputs"]) == FIELDS,
                        "Output tensor fields differ")
                count = len(points)
                for name in PARAMETERS:
                    value = raw["inputs"][name]
                    require(value.dtype == torch.float64 and value.shape == (count,)
                            and not value.requires_grad and same_bytes(value, forward["inputs"][name]), "Input tensor differs")
                    require([float(v).hex() for v in value.tolist()]
                            == [p["input_binary64_hex"][name] for p in points], "Exact input hex differs")
                for field in ("gaussian", "uniform"):
                    require(same_bytes(raw[field], forward[field]) and raw[field].dtype == torch.float64
                            and raw[field].shape == (count,) and not raw[field].requires_grad,
                            "Owned innovations changed")
                    require([float(v).hex() for v in raw[field].tolist()]
                            == [p[field + "_binary64_hex"] for p in points], "Owned innovation hex differs")
                for field in FIELDS:
                    tensor = raw["outputs"][field]
                    dtype = torch.bool if field == "hit" else torch.int64 if field == "transport_method" else torch.float64
                    shape = (count, 6) if field == "transport_analytic_error" else (count,)
                    require(tensor.dtype == dtype and tuple(tensor.shape) == shape and not tensor.requires_grad
                            and same_bytes(tensor, forward["outputs"][field]), "Forward witness mismatch: " + field)
                    require(all(math.isfinite(float(v)) for v in tensor.reshape(-1).tolist()), "Nonfinite raw output")
                require(set(raw["gradients"]) == {"score", "transport"}, "Derivative groups differ")
                for group in ("score", "transport"):
                    block = load_packet(original["raw_gradient_blocks"][group])
                    require(tuple(block["parameters"]) == PARAMETERS
                            and len(block["gradients"]) == len(raw["gradients"][group]) == 6, "Derivative layout differs")
                    for a, b in zip(block["gradients"], raw["gradients"][group], strict=True):
                        require(a.dtype == torch.float64 and a.shape == (count,)
                                and not a.requires_grad and same_bytes(a, b), "Derivative packet changed")
                    gradients_count += 6
                max_score, max_transport, max_mass, max_log = 0.0, 0.0, 0.0, 0.0
                for position, point in enumerate(points):
                    known = reference[point["point_id"]]
                    require(known["point"] == point, "Reference point mismatch")
                    require(bool(raw["outputs"]["hit"][position]) == known["expected_hit"], "Actual bridge event mismatch")
                    values = known["reference"]
                    compare(float(raw["outputs"]["voltage"][position]), values["voltage"], 2e-12, 2e-12, point["point_id"] + "/voltage")
                    for field, key in (("hit_probability", "probability_hit"), ("survival_probability", "probability_survival")):
                        max_mass = max(max_mass, compare(float(raw["outputs"][field][position]), values[key], 2e-10, 0, point["point_id"] + "/" + field))
                    max_log = max(max_log, compare(float(raw["outputs"]["log_hit_mass"][position]), values["log_mass"], 2e-10, 0, point["point_id"] + "/log_mass"))
                    for group in ("score", "transport"):
                        for coordinate, parameter in enumerate(PARAMETERS):
                            value = float(raw["gradients"][group][coordinate][position])
                            difference = compare(value, values[group][parameter], 2e-9, 0, point["point_id"] + "/" + group + "/" + parameter)
                            if group == "score":
                                max_score = max(max_score, difference)
                            else:
                                max_transport = max(max_transport, difference)
                            scalar_gradient_count += 1
                check.update(status="raw_numerical_witness_passed", maximum_relative_score_error=max_score,
                             maximum_relative_transport_error=max_transport,
                             maximum_relative_probability_error=max_mass,
                             maximum_relative_log_mass_error=max_log,
                             returned_gradient_arrays=12, gradient_scalar_components=count * 12)
                successes[(role, tuple(ids))] = raw
            except BaseException as exc:
                check["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        parity = []
        for point in population["ordinary"]:
            key = (point["point_id"],)
            old, new = successes.get(("old", key)), successes.get(("new", key))
            require(old is not None and new is not None, "Missing ordinary pair")
            checks = {name: same_bytes(old["outputs"][name], new["outputs"][name]) for name in FIELDS}
            checks.update({group + "/" + name: same_bytes(old["gradients"][group][i], new["gradients"][group][i])
                           for group in ("score", "transport") for i, name in enumerate(PARAMETERS)})
            require(all(checks.values()), "Ordinary tensor-byte parity failed")
            parity.append({"point_id": point["point_id"], "all_21_arrays_exactly_equal": True})
        require(same_bytes(rng_before, torch.random.get_rng_state()), "Raw reader consumed global randomness")
        require((raw_read_count, gradients_count, scalar_gradient_count, rejected)
                == (228, 684, 1056, 32), "Original full population count mismatch")
        require(len(successes) == 57 and len(parity) == 16
                and all(x["status"] != "failed" for x in result["call_reviews"]), "An original fixed call failed independent review")
        result.update(status="all_original_raw_numerical_witnesses_passed",
                      raw_packets_read=raw_read_count, gradient_tensor_arrays=gradients_count,
                      scalar_gradient_components=scalar_gradient_count,
                      expected_rejections_verified=rejected, ordinary_byte_parity=parity,
                      original_scientific_result_sha256=sha(scientific_path),
                      original_retention_receipt_sha256=sha(receipt_path),
                      actual_scientific_environment=scientific["environment"],
                      reader_global_rng_unchanged=True,
                      no_cross_runtime_execution_equivalence_claim=True,
                      no_full_tail_or_roundoff_certificate=True,
                      not_temporal_training_qualification=True)
    except BaseException as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    result["wall_seconds"] = time.monotonic() - started
    target = destination / "REVIEW.json"
    with target.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"path": str(target), "sha256": sha(target), "status": result["status"],
                      "wall_seconds": result["wall_seconds"], "failure": result.get("failure")}))
    return 0 if result["status"] == "all_original_raw_numerical_witnesses_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
