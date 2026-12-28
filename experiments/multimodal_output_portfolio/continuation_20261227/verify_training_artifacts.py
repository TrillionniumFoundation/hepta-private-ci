"""Reconcile frozen training artifacts; replay no new evaluation inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def manifest_check(root):
    manifest = read(root / "FILE_MANIFEST.json")
    files = manifest.get("files", manifest)
    for name, expected in files.items():
        path = root / name
        assert path.stat().st_size == expected["bytes"], name
        assert sha(path) == expected["sha256"], name
    return {"manifest_sha256": sha(root / "FILE_MANIFEST.json"), "checked_files": len(files)}


def close(actual, expected, tolerance=2e-12):
    assert np.isfinite(actual).all() and np.isfinite(expected).all()
    error = float(np.max(np.abs(np.asarray(actual) - np.asarray(expected))))
    assert error <= tolerance, (error, tolerance)
    return error


def r2_check(root, data):
    record = manifest_check(root)
    seal, candidates = read(root / "CANDIDATE_SEAL.json"), read(root / "CANDIDATES.json")
    history = read(root / "TRAINING_HISTORY.json")
    assert seal["candidate_sha256"] == sha(root / "CANDIDATES.json")
    assert seal["evaluation_arrays_parsed"] is False
    assert candidates["evaluation_arrays_parsed"] is False
    law = arrays(root / "TRAINING_LAWS.npz")
    assert np.array_equal(law["id"], data["id"])
    assert np.array_equal(candidates["training_ids"], data["id"])
    assert law["moment"].shape == (4, 1078) and (law["moment"] > 0).all()
    close(law["conditional_ce"], -np.log(law["moment"]) / 2)
    close(law["utility"], law["quality"] - 5e-6 * law["macs"])
    close(law["route_mass"].sum(axis=-1), np.ones((4, 1078)))
    assert (law["route_mass"] >= 0).all()
    record["metrics"] = {}
    for index, name in enumerate(law["names"].tolist()):
        metrics = {"global_ce": float(-np.log(law["moment"][index].mean()) / 2),
                   "mean_moment": float(law["moment"][index].mean()),
                   "mean_quality": float(law["quality"][index].mean()),
                   "mean_net_utility": float(law["utility"][index].mean()),
                   "mean_macs": float(law["macs"][index].mean())}
        for key, value in metrics.items():
            close(value, seal["training"][name][key], 5e-9 if key == "mean_macs" else 2e-12)
        record["metrics"][name] = metrics
    for head in ("after_t", "after_i"):
        for key in ("weight", "bias"):
            assert np.array_equal(candidates["incumbent"][head][key],
                                  candidates["policies"]["direct_root_only"][head][key])
    for name in ("direct_root_only", "direct_all_heads"):
        h = history[name]
        close(h["final_hard_moment"], record["metrics"][name]["mean_moment"])
        assert h["final_hard_moment"] <= h["initial_hard_moment"] + 2e-12
        assert h["final_hard_moment"] <= min(row["hard_moment"] for row in h["history"]) + 2e-12
    record["root_only_children_unchanged"] = True
    record["candidate_sha256"] = sha(root / "CANDIDATES.json")
    return record


def r3_check(root, data, source, joint):
    record = manifest_check(root)
    seal = read(root / "CANDIDATE_SEAL.json")
    assert seal["new_dataset_parsed"] is False and seal["new_dataset_read_authorized"] is False
    for name, expected in seal["source_sha256"].items():
        assert sha(source / name) == expected, name
    record["candidates"] = {}
    histories = []
    for name in ("initial_soft", "joint_expected_net", "joint_moment"):
        assert sha(root / (name + ".npz")) == seal["candidate_files"][name]
        parameters = arrays(root / (name + ".npz"))
        saved = arrays(root / (name + "_training_law.npz"))
        assert np.array_equal(saved["id"], data["id"])
        assert all(v.dtype == np.float64 and np.isfinite(v).all() for v in parameters.values())
        pieces = []
        for start in range(0, 1078, 32):
            part = slice(start, start + 32)
            pieces.append(joint.batch_objective(parameters, data["x"][part], data["target"][part],
                                                data["label"][part], seal["margin"], derivatives=False)[2])
        replay = {key: np.concatenate([piece[key] for piece in pieces]) for key in pieces[0]}
        errors = {key: close(replay[key], saved[key], 5e-9 if key == "macs" else 2e-12)
                  for key in replay}
        metrics = {"root_ce": float(-np.log(replay["moment"].mean()) / 2),
                   "mean_moment": float(replay["moment"].mean()),
                   "mean_net": float(replay["net"].mean()),
                   "mean_quality": float(replay["quality"].mean()),
                   "mean_selected_linear_macs": float(replay["macs"].mean())}
        sealed = seal["initial_training"] if name == "initial_soft" else seal["trained"][name]["selected_training"]
        for key, value in metrics.items():
            close(value, sealed[key], 5e-9 if key.endswith("macs") else 2e-12)
        if name != "initial_soft":
            h = read(root / (name + "_history.json"))
            assert h["gradient_steps"] == 272 and len(h["batch_history"]) == 272
            assert h["training_input_row_visits"] == sum(row["rows"] for row in h["batch_history"]) == 8624
            assert len(h["epoch_history"]) == 9 and len(h["order_identities"]) == 8
            score = (lambda row: row["mean_moment"]) if name == "joint_moment" else (lambda row: -row["mean_net"])
            selected, best = 0, score(h["epoch_history"][0])
            for row in h["epoch_history"][1:]:
                accepted = score(row) < best - 1e-12
                assert row["accepted"] == accepted
                if accepted:
                    selected, best = row["epoch"], score(row)
            assert selected == h["selected_epoch"]
            close(score(metrics), best)
            histories.append(h)
        record["candidates"][name] = {"sha256": seal["candidate_files"][name],
                                       "replay_max_abs_errors": errors, "metrics": metrics}
        print(json.dumps({"seed": seal["seed"], "candidate": name, "replayed_training_rows": 1078,
                          "root_ce": metrics["root_ce"]}), flush=True)
    assert histories[0]["order_identities"] == histories[1]["order_identities"]
    record["matched_updates_and_orders"] = True
    record["scope"] = "Same frozen source replay; independent scalar/path/derivative qualification is separate."
    return record


def main(args):
    started = time.monotonic()
    train = args.input_root / "old_bundle/data/train.npz"
    assert sha(train) == "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"
    data = arrays(train)
    sys.path.insert(0, str(args.joint_source))
    import joint_model as joint
    result = {"schema": "hepta.ndu.training-artifact-review.v1", "new_dataset_read": False,
              "original_training_sha256": sha(train), "full_joint_row_replays": 9702, "r2": {}, "r3": {}}
    for seed in (1103, 2207, 3301):
        result["r2"][str(seed)] = r2_check(args.results_root / f"r2_seed{seed}/result", data)
        result["r3"][str(seed)] = r3_check(args.results_root / f"r3_seed{seed}/result", data, args.joint_source, joint)
    result.update(passed=True, wall_seconds=time.monotonic() - started, verifier_sha256=sha(__file__))
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("results-root", "input-root", "joint-source", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    main(parser.parse_args())
