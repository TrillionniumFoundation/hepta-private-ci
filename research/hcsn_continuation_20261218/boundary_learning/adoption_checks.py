"""Frozen arithmetic checks for the post-review adoption guard.

No new trajectory generation, smoothing, fitting or decoding is performed.
"""
import copy
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from adoption import AdoptionError, validate_prefix_state
from model import Profile


ROOT = Path(__file__).resolve().parent


def main():
    output = ROOT / "adoption_checks_results.json"
    if output.exists():
        raise FileExistsError(output)
    frozen = json.loads((ROOT / "adoption_protocol.json").read_text())
    for filename, digest in frozen["source_sha256"].items():
        actual = hashlib.sha256((ROOT / filename).read_bytes()).hexdigest()
        if actual != digest:
            raise ValueError("frozen guard source changed: " + filename)
    protocol = json.loads((ROOT / "protocol.json").read_text())
    profile = Profile(protocol["known_profile"])
    guard = protocol["adoption_guard"]
    summary = json.loads((ROOT / "run_v1/summary.json").read_text())
    fits = {
        f'{f["measurement_step"]}:{f["boundary_noise_std"]}:{f["noise_seed"]}': f
        for f in summary["fits"]
    }
    raw = json.loads(gzip.decompress((ROOT / "run_v1/raw_data.json.gz").read_bytes()))
    accepted = []
    for item in raw["holdout"]:
        if "initial_inference" not in item:
            continue
        fit = fits[item["training_fit"]]
        weights = np.asarray(fit["weights"])
        if item["label"] == "zero_edges":
            weights = np.zeros_like(weights)
        validate_prefix_state(profile, item["initial_inference"], weights, fit["gains"], guard)
        accepted.append({"case": item["case"], "fit": item["training_fit"], "label": item["label"]})
    example = next(item for item in raw["holdout"] if "initial_inference" in item)
    fit = fits[example["training_fit"]]
    original = example["initial_inference"]
    originals_json = json.dumps(original, sort_keys=True)
    cases = []

    def state_case(name, field, index, value):
        result = copy.deepcopy(original)
        result[field][index] = value
        cases.append((name, result, np.asarray(fit["weights"]), np.asarray(fit["gains"])))

    state_case("negative_recovery", "state", 1, -1e-8)
    state_case("excess_recovery", "state", 1, fit["gains"][0] + 1e-8)
    state_case("negative_cropped_h0", "h0", 0, -1e-8)
    state_case("excess_cropped_h0", "h0", 0, fit["gains"][0] + 1e-8)
    state_case("margin_below_box", "state", 0, profile.low + profile.settings["guard_width"] - 1e-8)
    state_case("adaptation_above_box", "state", 2, 2 + 1e-8)
    state_case("nonfinite_state", "state", 0, float("nan"))
    result = copy.deepcopy(original)
    result["start_time"] = result["data_available_until"] + 1
    cases.append(("future_inference_time", result, np.asarray(fit["weights"]), np.asarray(fit["gains"])))
    for name, at, value in [("self_connection", (0, 0), .01), ("excess_row_budget", (0, 1), .09)]:
        weights = np.asarray(fit["weights"]).copy()
        weights[at] = value
        cases.append((name, copy.deepcopy(original), weights, np.asarray(fit["gains"])))
    for name, value in [("nonpositive_gain", 0.), ("excess_gain", 1.3), ("nonfinite_gain", float("nan"))]:
        gains = np.asarray(fit["gains"]).copy()
        gains[0] = value
        cases.append((name, copy.deepcopy(original), np.asarray(fit["weights"]), gains))
    rejected = []
    for name, result, weights, gains in cases:
        try:
            validate_prefix_state(profile, result, weights, gains, guard)
        except AdoptionError as error:
            rejected.append({"case": name, "reason": str(error)})
        else:
            raise AssertionError("guard admitted: " + name)
    if json.dumps(original, sort_keys=True) != originals_json:
        raise AssertionError("guard mutated input")
    record = {
        "schema": "boundary-adoption-checks-v1",
        "scope": "Saved-result validation plus declared invalid-state controls; no new trajectories or fitting.",
        "adoption_protocol_sha256": hashlib.sha256((ROOT / "adoption_protocol.json").read_bytes()).hexdigest(),
        "accepted_saved_predictions": accepted,
        "rejected_controls": rejected,
        "all_pass": len(accepted) == 8 and len(rejected) == 13,
    }
    if not record["all_pass"]:
        raise AssertionError("incomplete guard check record")
    output.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"accepted": len(accepted), "rejected": len(rejected), "all_pass": True}))


if __name__ == "__main__":
    main()
