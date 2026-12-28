"""Read-only old-data comparison: no identifier, network forward or sampling.

Teacher arrays are accessed only as an independent oracle for already completed
prefix results. They are never supplied to a learner by this review.
"""

import copy
import hashlib
import io
import json
import math
from pathlib import Path
import tarfile
import time

import numpy as np


def review(archive_path, completed_directory, output):
    started = time.perf_counter()
    archive_path, completed_directory, output = map(Path, (archive_path, completed_directory, output))
    source = Path(__file__).resolve().parent
    inputs = {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
              for name in ("event_identifier.py", "THEORY_ZH.md", "run_development.py")}
    archive_bytes = archive_path.read_bytes()
    archive_sha = hashlib.sha256(archive_bytes).hexdigest()
    if archive_sha != "42640e87a252f8d85e824ee86a5d94e95e6fac1e554b581b8fc1563073698817":
        raise ValueError("Unexpected original data archive")
    result = {"classification": "independent read-only old-data audit, no new samples or model calls",
              "source_sha256": inputs, "original_archive_sha256": archive_sha, "seeds": [],
              "identifier_calls": 0, "network_forward_calls": 0, "new_random_samples": 0}
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        for seed in (3301, 3302, 3303):
            old = json.loads(archive.extractfile(f"seed_{seed}/summary.json").read())
            with np.load(io.BytesIO(archive.extractfile(f"seed_{seed}/arrays.npz").read()), allow_pickle=False) as stored:
                arrays = {name: stored[name].copy() for name in stored.files}
            payload_path = completed_directory / f"seed_{seed}_LEARNER_PAYLOAD.json"
            completed_path = completed_directory / f"seed_{seed}_RESULT.json"
            payload = json.loads(payload_path.read_text())
            completed = json.loads(completed_path.read_text())
            identified = completed["identification"]
            masked = copy.deepcopy(old["template_config"])
            masked["W"][1][0] = masked["W"][2][1] = masked["H"][0][0] = None
            masked["cells"][2]["weight_call"] = masked["cells"][2]["weight_risk"] = None
            checks = {"only_five_unknowns_removed_from_original_template": payload["known_config"] == masked,
                      "same_parameter_bounds_as_original_BP": payload["parameter_bounds"] == old["protocol"]["bounds"],
                      "same_training_trajectory_count": len(payload["observations"]) == len(arrays["train_u"]),
                      "same_learner_observation_keys": old["learner_observation_keys"] == ["u", "x0", "b0", "target"],
                      "prefix_uses_only_training_cells_1_2_steps_0_1": identified["used_event_steps"] == [0, 1] and identified["used_event_cells"] == [1, 2]}
            comparisons = 0
            for j, row in enumerate(payload["observations"]):
                checks[f"keys_{j}"] = set(row) == {"u", "x0", "b0", "target"}
                for key in ("u", "x0", "b0", "target"):
                    restored = np.asarray(row[key], dtype=np.float64)
                    original = arrays["train_" + key][j]
                    checks[f"exact_observation_bits_{j}_{key}"] = restored.shape == original.shape and np.array_equal(restored.view(np.uint64), original.view(np.uint64))
                    comparisons += original.size
            cells = old["template_config"]["cells"]
            starts, cursor = [], 0
            for cell in cells:
                starts.append(cursor)
                cursor += cell["nodes"] + cell["queue_length"]
            cell = cells[2]
            decay, gain, h = cell["feature_decay"], cell["feature_gain"], cell["spacing"]
            z = decay*h*2
            call1, risk1 = gain/decay*(math.expm1(-z)+z), (1+z)*math.exp(-z)
            teacher = old["protocol"]["teacher_parameters"]
            gamma = -teacher[3]*call1+teacher[4]*risk1
            errors = []
            for j, inferred in enumerate(identified["trajectory_reconstructions"]):
                argument = arrays["train_u"][j, 0, 2] + teacher[1]*arrays["train_b0"][j, 1] + gamma
                down1 = (cell["diffusion"]**2/2)/h**2 + (cell["minimum_speed"]+(cell["maximum_speed"]-cell["minimum_speed"])/(1+math.exp(-argument)))/h
                if cell["nodes"] == 2:
                    down1 += (cell["diffusion"]**2/2)/h**2
                errors.append({
                    "cell1_first_mass_t1": abs(inferred["cell1_first_mass_t1"]-arrays["train_teacher_x"][j, 1, starts[1]]),
                    "cell2_first_mass_t1": abs(inferred["cell2_first_mass_t1"]-arrays["train_teacher_x"][j, 1, starts[2]]),
                    "cell0_boundary_t1": abs(inferred["cell0_boundary_t1"]-arrays["train_teacher_b"][j, 1, 0]),
                    "cell1_boundary_t1": abs(inferred["cell1_boundary_t1"]-arrays["train_teacher_b"][j, 1, 1]),
                    "cell2_second_down_t0": abs(inferred["cell2_second_down_t0"]-down1),
                    "gamma": abs(inferred["gamma"]-gamma)})
            maximum = max(float(value) for row in errors for value in row.values())
            checks["saved_inferred_prefix_matches_out_of_band_teacher"] = maximum <= 1e-10
            checks["no_reverse_or_parameter_updates"] = all(identified["counts"][key] == 0 for key in ("model_reverse_calls", "parameter_gradient_updates", "optimizer_iterations"))
            result["seeds"].append({"seed": seed, "checks": checks, "exact_compared_float_count": comparisons,
                "active_nodes": [c["nodes"] for c in cells], "prefix_oracle_errors": errors,
                "maximum_prefix_oracle_error": maximum, "identifier_counts_as_recorded": identified["counts"],
                "local_label_amplification_as_recorded": identified["local_label_to_parameter_linf_amplification"],
                "learner_payload_sha256": hashlib.sha256(payload_path.read_bytes()).hexdigest(),
                "completed_result_sha256": hashlib.sha256(completed_path.read_bytes()).hexdigest()})
    result["source_unchanged"] = inputs == {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in inputs}
    result["all_passed"] = result["source_unchanged"] and all(all(row["checks"].values()) for row in result["seeds"])
    result["wall_seconds"] = time.perf_counter()-started
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--completed-directory", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = review(args.archive, args.completed_directory, args.output)
    print(json.dumps({"passed": result["all_passed"], "compared_floats": sum(row["exact_compared_float_count"] for row in result["seeds"]),
          "maximum_prefix_error": max(row["maximum_prefix_oracle_error"] for row in result["seeds"]), "wall_seconds": result["wall_seconds"]}))
