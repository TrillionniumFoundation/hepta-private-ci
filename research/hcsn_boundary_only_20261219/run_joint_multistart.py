"""Two declared starts for joint-training stagnation; select by training loss.

Original v1 failures remain unchanged. Both starts and all their costs are
retained. This does not establish global optimization or real-task learning.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np
import run_experiment as original


PROTOCOL = {
    "schema": "hcsn.boundary-only.joint-multistart.v2",
    "development_seed": 1301,
    "development_note": "Previously exposed v1 qualification failure; no longer unseen.",
    "qualification_seeds": [2301, 2302, 2303],
    "initial_vectors": [[-0.5, 1.2, 0.2, 0.25, -0.05],
                        [0.5, 1.2, 0.2, 0.25, -0.05]],
    "selection": "Smallest finite final training loss; no heldout selection.",
    "maximum_iterations_per_start": 80,
    "minimum_train_loss_reduction": 1000.,
    "minimum_heldout_loss_reduction": 1000.,
    "reference_initial_loss": "Original negative-W start on the same data.",
    "baseline_scientific_commit": "02f19cdf8a9dd6a674a2e4030fdf15bfd1b161ba",
    "original_runner_sha256": "576210aae3d5d4785c9b961cce50ee893941152fd7710396b1d56c1f5d37c1f0",
    "cost_scope": "Both attempts, including generation, checks, verification and persistence.",
    "scope": "Noiseless matched two-cell generator; known prescribed full initial states.",
}


def selected_trial(trials):
    candidates = [(i, item["final_train_loss"]) for i, item in enumerate(trials)
                  if "final_train_loss" in item and np.isfinite(item["final_train_loss"])]
    return min(candidates, key=lambda item: item[1])[0] if candidates else None


def source_identity(commit=None):
    root = Path(__file__).resolve().parents[2]
    freeze = json.loads((Path(__file__).parent / "SOURCE_FREEZE.json").read_text())
    names = [item["path"] for item in freeze["files"]]
    names.append(Path(__file__).resolve().relative_to(root).as_posix())
    records = []
    for name in names:
        data = (root / name).read_bytes()
        if commit is not None:
            expected = subprocess.run(["git", "show", commit + ":" + name], cwd=root,
                                      capture_output=True, check=True).stdout
            if expected != data:
                raise ValueError("Source differs from frozen commit: " + name)
        records.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    if hashlib.sha256(Path(original.__file__).read_bytes()).hexdigest() != PROTOCOL["original_runner_sha256"]:
        raise ValueError("Original scientific runner changed")
    for frozen in freeze["files"]:
        actual = next(item for item in records if item["path"] == frozen["path"])
        if actual["sha256"] != frozen["sha256"]:
            raise ValueError("Original dependency changed: " + frozen["path"])
    return {"source_commit": commit, "files": records}


def data_identity(arrays):
    digest = hashlib.sha256()
    for suffix in ("train_u", "train_x", "train_b", "train_e",
                   "heldout_u", "heldout_x", "heldout_b", "heldout_e"):
        name = "bp_joint_" + suffix
        value = np.asarray(arrays[name])
        digest.update(name.encode())
        digest.update(str(value.shape).encode())
        digest.update(value.tobytes())
    return digest.hexdigest()


def run(output, mode, commit=None):
    if mode not in {"development", "qualification"}:
        raise ValueError("Mode must be development or qualification")
    if mode == "qualification" and commit is None:
        raise ValueError("Qualification requires a published source commit")
    identity = source_identity(commit)
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    original.write_json(output / "source_identity_before.json", identity)
    original.write_json(output / "protocol.json", PROTOCOL)
    original.write_json(output / "environment.json", {
        "python": sys.version, "numpy": np.__version__, "scipy": original.scipy.__version__,
        "platform": platform.platform(), "processor": platform.processor(),
        "threads": {key: os.environ.get(key) for key in
                    ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}})
    seeds = ([PROTOCOL["development_seed"]] if mode == "development"
             else PROTOCOL["qualification_seeds"])
    original_spec = copy.deepcopy(original.PROTOCOL["event_learning_joint"])
    records = []
    try:
        for seed in seeds:
            trials = []
            for index, initial in enumerate(PROTOCOL["initial_vectors"]):
                tick = time.perf_counter()
                specification = copy.deepcopy(original_spec)
                specification["initial_parameters"] = initial.copy()
                specification["maximum_iterations"] = PROTOCOL["maximum_iterations_per_start"]
                original.PROTOCOL["event_learning_joint"] = specification
                arrays = {}
                try:
                    result = original.event_learning(seed, arrays, joint=True)
                    result["data_identity"] = data_identity(arrays)
                except Exception as error:
                    result = {"passed": False, "error_type": type(error).__name__, "error": str(error)}
                array_path = output / f"seed_{seed}_start_{index}.npz"
                np.savez_compressed(array_path, **arrays)
                result.update({"start_index": index, "initial_vector": initial,
                               "complete_seconds": time.perf_counter() - tick,
                               "array_artifact": {"name": array_path.name,
                                                  "sha256": hashlib.sha256(array_path.read_bytes()).hexdigest(),
                                                  "bytes": array_path.stat().st_size}})
                original.write_json(output / f"seed_{seed}_start_{index}.json", result)
                trials.append(result)
            selected = selected_trial(trials)
            same_data = (all("data_identity" in item for item in trials)
                         and trials[0]["data_identity"] == trials[1]["data_identity"])
            record = {"seed": seed, "mode": mode, "selected_start": selected,
                      "same_data_across_starts": same_data,
                      "selection_field": "final_train_loss",
                      "total_attempt_seconds": sum(item["complete_seconds"] for item in trials)}
            if selected is not None and same_data:
                best, baseline = trials[selected], trials[0]
                train_ratio = baseline["initial_train_loss"] / max(best["final_train_loss"], np.finfo(float).tiny)
                heldout_ratio = baseline["initial_heldout_loss"] / max(best["final_heldout_loss"], np.finfo(float).tiny)
                record.update({"reference_initial_train_loss": baseline["initial_train_loss"],
                               "reference_initial_heldout_loss": baseline["initial_heldout_loss"],
                               "selected_final_train_loss": best["final_train_loss"],
                               "selected_final_heldout_loss": best["final_heldout_loss"],
                               "train_loss_reduction": train_ratio, "heldout_loss_reduction": heldout_ratio})
                checks = all(
                    item.get("gradient_absolute_error", np.inf) <= original_spec["gradient_absolute_tolerance"]
                    and np.linalg.norm(item.get("initial_sender_gradient", [0.])) > 1e-10
                    and np.all(np.asarray(item.get("detached_initial_sender_gradient", [1.])) == 0)
                    for item in trials)
                record["passed"] = bool(
                    checks and train_ratio >= PROTOCOL["minimum_train_loss_reduction"]
                    and heldout_ratio >= PROTOCOL["minimum_heldout_loss_reduction"])
            else:
                record["passed"] = False
            original.write_json(output / f"seed_{seed}_selection.json", record)
            records.append(record)
    finally:
        original.PROTOCOL["event_learning_joint"] = original_spec
    after = source_identity(commit)
    original.write_json(output / "source_identity_after.json", after)
    summary = {"schema": PROTOCOL["schema"], "mode": mode, "seeds": seeds, "results": records,
               "all_passed": identity == after and all(item["passed"] for item in records),
               "source_identity_unchanged": identity == after,
               "complete_elapsed_seconds": time.perf_counter() - started,
               "provider": "local_cpu_fallback", "automatic_retries": 0,
               "original_v1_results_replaced": False, "cost_scope": PROTOCOL["cost_scope"]}
    original.write_json(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--development", action="store_true")
    choice.add_argument("--qualification", action="store_true")
    parser.add_argument("--source-commit")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output, "development" if args.development else "qualification", args.source_commit)
    print(json.dumps(result))
    sys.exit(0 if result["all_passed"] else 1)
