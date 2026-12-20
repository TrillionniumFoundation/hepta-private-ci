"""Development only: identify from old3301-3303 event labels and replay all data.

The original Colab qualification data are already observed. Reusing them here
is never called fresh qualification. No new random samples or optimization are
performed. All inputs, source bytes, failures and validation costs are retained.
"""

import time

PROGRAM_STARTED = time.perf_counter()

import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import tarfile

sys.dont_write_bytecode = True

import numpy as np

import event_identifier as method


ORIGINAL_SHA256 = "42640e87a252f8d85e824ee86a5d94e95e6fac1e554b581b8fc1563073698817"
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {k: serial(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(v) for v in value]
    return value


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(serial(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def learner_observations(arrays, split):
    return [{key: arrays[split+"_"+key][j].copy() for key in ("u", "x0", "b0", "target")}
            for j in range(len(arrays[split+"_u"]))]


def materialize(known, parameters):
    config = copy.deepcopy(known)
    config["W"][1][0], config["W"][2][1], config["H"][0][0] = map(float, parameters[:3])
    config["cells"][2]["weight_call"], config["cells"][2]["weight_risk"] = map(float, parameters[3:])
    return config


def evaluate(model, config, observations, scale):
    started = time.perf_counter()
    counts = {"forward_trajectories": 0, "scalar_qvi_solves": 0, "scalar_root_iterations": 0, "finite_cell_steps": 0}
    records = {k: [] for k in ("prediction", "boundary", "state", "mass")}
    for row in observations:
        trace = model.forward(config, row["u"], row["x0"], row["b0"])
        counts["forward_trajectories"] += 1
        for key, value in trace["counts"].items():
            counts[key] += value
        records["prediction"].append(trace["e"][:, 1:])
        records["boundary"].append(trace["b"])
        records["state"].append(trace["x"])
        records["mass"].append(trace["mass"])
    arrays = {k: np.stack(v) for k, v in records.items()}
    target = np.stack([x["target"] for x in observations])
    loss = float(np.mean((arrays["prediction"]-target)**2)/(2*scale**2))
    return {"loss": loss, "event_rmse": float(np.sqrt(np.mean((arrays["prediction"]-target)**2))),
            "mass_error": float(np.max(np.abs(arrays["mass"]-1))), "minimum_state": float(arrays["state"].min()),
            "counts": counts, "seconds": time.perf_counter()-started}, arrays


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = args.original_archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Development requires the exact old qualification archive")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source_paths = [HERE / name for name in ("event_identifier.py", "THEORY_ZH.md", "run_development.py")]
    source_paths += [HERE.parent / "qvi_dynamic_v1/qvi_dynamic.py", HERE.parent / "qvi_boundary_layer.py",
                     HERE.parents[1] / "hcsn_audit_20261219/causal_population_completion_v1/population_flow.py",
                     HERE.parents[1] / "hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
                     HERE.parents[1] / "hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py"]
    source_before = []
    for path in source_paths:
        content = path.read_bytes()
        relative = path.relative_to(REPO)
        snapshot = output / "source_snapshot" / relative
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(content)
        source_before.append({"path": str(relative), "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)})
    write_json(output / "BEFORE.json", {"sources": source_before, "original_archive_sha256": ORIGINAL_SHA256,
               "mode": "development_on_previously_seen_qualification_data", "new_seeds_generated": False,
               "python": sys.version, "numpy": np.__version__, "platform": platform.platform()})
    cases, checks, arrays_out, saved = [], [], {}, None
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for seed in (3301, 3302, 3303):
            old = json.loads(archive.extractfile(f"seed_{seed}/summary.json").read())
            with np.load(io.BytesIO(archive.extractfile(f"seed_{seed}/arrays.npz").read()), allow_pickle=False) as stored:
                arrays = {k: stored[k].copy() for k in stored.files}
            known = method.mask_unknowns(old["template_config"])
            train, heldout = learner_observations(arrays, "train"), learner_observations(arrays, "heldout")
            bounds = old["protocol"]["bounds"]
            write_json(output / f"seed_{seed}_LEARNER_PAYLOAD.json", {"known_config": known, "observations": train,
                       "parameter_bounds": bounds, "thresholds": method.DEFAULT_THRESHOLDS})
            case = {"seed": seed, "mode": "development", "learner_received_only_masked_payload": True}
            try:
                result = method.identify(known, train, parameter_bounds=bounds)
                case["identification"] = result
                model, _, _ = method.modules()
                candidate = materialize(known, result["parameters"])
                for split, observations in (("train", train), ("heldout", heldout)):
                    metrics, values = evaluate(model, candidate, observations, old["protocol"]["loss_scale"])
                    case[split] = metrics
                    for key, value in values.items():
                        arrays_out[f"seed_{seed}_{split}_{key}"] = value
                    checks.append({"name": f"seed_{seed}_{split}_full_replay", "passed": metrics["loss"] < 1e-16
                                   and metrics["mass_error"] <= 3e-13 and metrics["minimum_state"] >= 0})
                # Out-of-band truth is read only after the identifier returned.
                error = float(np.max(np.abs(result["parameters"]-np.asarray(old["protocol"]["teacher_parameters"]))))
                case["parameter_error_to_original_truth_after_identification"] = error
                checks.append({"name": f"seed_{seed}_parameter_recovery", "passed": error < 1e-8
                               and result["prefix_consistency_passed"]})
                if seed == 3301:
                    saved = (copy.deepcopy(known), copy.deepcopy(train), copy.deepcopy(bounds), result)
            except Exception as error:
                case["failure"] = {"type": type(error).__name__, "message": str(error),
                                   "evidence": getattr(error, "evidence", None)}
                checks.append({"name": f"seed_{seed}_identified", "passed": False})
            cases.append(case)
            write_json(output / f"seed_{seed}_RESULT.json", case)
            print(json.dumps({"seed": seed, "identified": "identification" in case,
                              "parameter_error": case.get("parameter_error_to_original_truth_after_identification")}), flush=True)
    guards, sensitivities = [], []
    if saved is not None:
        known, observed, bounds, original = saved
        for label in ("nonzero_Z2", "unknown_not_masked", "teacher_field", "rank_deficient_boundary", "noninterior_event", "short_prefix"):
            config, rows = copy.deepcopy(known), copy.deepcopy(observed)
            if label == "nonzero_Z2":
                config["Z"][2][4] = 1e-6
                expected = "unsupported_state_feedback"
            elif label == "unknown_not_masked":
                config["W"][1][0] = 999.
                expected = "unknowns_not_masked"
            elif label == "teacher_field":
                rows[0]["teacher_b"] = "forbidden sentinel, not a teacher trajectory"
                expected = "observation_fields"
            elif label == "rank_deficient_boundary":
                for row in rows:
                    row["b0"][1] = rows[0]["b0"][1]
                expected = "initial_boundary_rank"
            elif label == "noninterior_event":
                rows[0]["target"][0, 0] = 0.
                expected = "noninterior_rate"
            else:
                rows[0]["u"], rows[0]["target"] = rows[0]["u"][:1], rows[0]["target"][:1]
                expected = "observation_shape"
            item = {"case": label, "expected_code": expected}
            try:
                item["unexpected_candidate"] = method.identify(config, rows, parameter_bounds=bounds)
                passed = False
            except method.IdentificationRejected as error:
                item.update({"observed_code": error.code, "reason": str(error), "evidence": error.evidence})
                passed = error.code == expected
            guards.append(item)
            checks.append({"name": "guard_"+label, "passed": passed})
        dimension = original["observation_jacobian"].shape[1]
        for phase in (.3, 1.1, 2.7):
            direction = np.sin(np.arange(dimension)+phase)
            direction /= np.max(np.abs(direction))
            step, paired = 1e-8, []
            for sign in (-1, 1):
                rows = copy.deepcopy(observed)
                for j, row in enumerate(rows):
                    row["target"][:2] += sign*step*direction.reshape(-1, 2, 2)[j]
                paired.append(method.identify(known, rows, parameter_bounds=bounds))
            finite_difference = (paired[1]["parameters"]-paired[0]["parameters"])/(2*step)
            analytic = original["observation_jacobian"] @ direction
            error = float(np.max(np.abs(finite_difference-analytic)))
            scaled = error/max(1., float(np.max(np.abs(analytic))))
            sensitivities.append({"phase": phase, "direction": direction, "difference_step": step,
                                  "analytic": analytic, "finite_difference": finite_difference,
                                  "maximum_absolute_difference": error, "relative_to_unit_sensitivity": scaled,
                                  "paired_identifications": paired})
            checks.append({"name": "label_sensitivity_"+str(phase), "passed": scaled < 3e-4})
    np.savez_compressed(output / "FULL_REPLAY_ARRAYS.npz", **arrays_out)
    write_json(output / "REJECTIONS.json", guards)
    write_json(output / "SENSITIVITIES.json", sensitivities)
    unchanged = all(hashlib.sha256((REPO / row["path"]).read_bytes()).hexdigest() == row["sha256"] for row in source_before)
    checks.append({"name": "sources_unchanged", "passed": unchanged})
    summary = {"schema": "hcsn.event-prefix-id.development.v1", "mode": "development_on_old_qualification_data",
               "passed": len(cases) == 3 and saved is not None and all(x["passed"] for x in checks),
               "checks": checks, "cases": cases, "new_labels_generated": False, "new_seed_used": False,
               "rejection_cases": len(guards), "sensitivity_directions": len(sensitivities),
               "runtime_comparison_claimed": False, "runtime_note": "Local development identification and complete validation costs are recorded. Original BP ran on Colab; no cross-environment speed ratio is inferred.",
               "worker_wall_before_summary_seconds": time.perf_counter()-PROGRAM_STARTED}
    write_json(output / "SUMMARY.json", summary)
    write_json(output / "FILES.json", [{"path": str(p.relative_to(output)), "bytes": p.stat().st_size,
                                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                      for p in sorted(output.rglob("*")) if p.is_file()])
    print(json.dumps({"passed": summary["passed"], "checks": len(checks),
                      "worker_wall_seconds": time.perf_counter()-PROGRAM_STARTED}), flush=True)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
