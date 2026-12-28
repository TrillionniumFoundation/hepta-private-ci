"""Fixed two-arm joint weight training, using original training rows only."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time

for _variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_variable] = "1"

import numpy as np

import joint_model as joint


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def identity(value):
    value = np.ascontiguousarray(value)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def load_training(root, protocol, seed):
    if seed not in protocol["frozen_checkpoint_seeds"]:
        raise ValueError("Checkpoint seed was not registered")
    root = Path(root)
    train = root / protocol["original_training"]["path"]
    checkpoint = root / "old_bundle/run/training" / f"seed_{seed}" / "joint.npz"
    policy_file = root / "v2_selection/policies.json"
    for path, expected in ((train, protocol["original_training"]["sha256"]),
                           (checkpoint, protocol["checkpoint_sha256"][str(seed)]),
                           (policy_file, protocol["original_policy_sha256"])):
        if sha256(path) != expected:
            raise ValueError("Frozen input identity mismatch: " + str(path))
    with np.load(train, allow_pickle=False) as archive:
        data = {key: archive[key].copy() for key in archive.files}
    if len(data["id"]) != protocol["original_training"]["rows"] or len(np.unique(data["id"])) != len(data["id"]):
        raise ValueError("Original training row IDs differ")
    with np.load(checkpoint, allow_pickle=False) as archive:
        weights = {key: archive[key].copy() for key in archive.files}
    policy = json.loads(policy_file.read_text())[str(seed)]["policies"]["100"]
    return data, joint.initial_parameters(weights, policy), float(policy["margin"])


def append_progress(path, value):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")


def summarize_rows(rows):
    moment = float(rows["moment"].mean())
    return {"root_ce": float(-np.log(moment) / joint.ETA), "mean_moment": moment,
            "mean_conditional_ce": float((-np.log(rows["moment"]) / joint.ETA).mean()),
            "mean_quality": float(rows["quality"].mean()), "mean_net": float(rows["net"].mean()),
            "mean_selected_linear_macs": float(rows["macs"].mean()),
            "maximum_mass_error": float(np.max(np.abs(rows["mass"] - 1.0)))}


def evaluate_training(parameters, data, margin, batch_rows):
    pieces = []
    for start in range(0, len(data["id"]), batch_rows):
        stop = start + batch_rows
        pieces.append(joint.batch_objective(parameters, data["x"][start:stop],
                                             data["target"][start:stop], data["label"][start:stop],
                                             margin, derivatives=False)[2])
    rows = {key: np.concatenate([piece[key] for piece in pieces]) for key in pieces[0]}
    return rows, summarize_rows(rows)


def fit_arm(initial, data, margin, seed, arm, contract, output):
    started, cpu_started = time.monotonic(), time.process_time()
    objective = {"joint_moment": "moment", "joint_expected_net": "negative_net"}[arm]
    parameters = {key: value.copy() for key, value in initial.items()}
    first = {key: np.zeros_like(value) for key, value in parameters.items()}
    second = {key: np.zeros_like(value) for key, value in parameters.items()}
    best = {key: value.copy() for key, value in parameters.items()}
    batch_rows = contract["batch_rows"]
    rng = np.random.default_rng(np.random.SeedSequence([2026122704, seed]))
    rows, summary = evaluate_training(parameters, data, margin, contract["full_law_selection_batch_rows"])
    progress = output / (arm + "_progress.jsonl")
    append_progress(progress, {"event": "initial", "seed": seed, "arm": arm, **summary})
    best_score = summary["mean_moment"] if objective == "moment" else -summary["mean_net"]
    best_epoch, history, batches, order_ids = 0, [{"epoch": 0, "accepted": True, **summary}], [], []
    beta1, beta2, epsilon = contract["beta1"], contract["beta2"], contract["epsilon"]
    step, clipped_steps = 0, 0
    for epoch in range(1, contract["epochs"] + 1):
        order = rng.permutation(len(data["id"]))
        order_ids.append(identity(data["id"][order]))
        for start in range(0, len(order), batch_rows):
            indices = order[start:start + batch_rows]
            loss, gradient, _ = joint.batch_objective(parameters, data["x"][indices],
                                                     data["target"][indices], data["label"][indices],
                                                     margin, objective)
            norm = float(np.sqrt(sum((value * value).sum() for value in gradient.values())))
            if not np.isfinite(norm):
                raise FloatingPointError("Nonfinite gradient norm")
            scale = min(1.0, contract["global_gradient_norm_clip"] / max(norm, np.finfo(float).tiny))
            clipped_steps += int(scale < 1.0)
            step += 1
            for key in parameters:
                value = gradient[key] * scale
                first[key] = beta1 * first[key] + (1.0 - beta1) * value
                second[key] = beta2 * second[key] + (1.0 - beta2) * value * value
                rate = contract["generator_learning_rate"] if key.startswith("g/") else contract["controller_learning_rate"]
                parameters[key] -= rate * (first[key] / (1.0 - beta1 ** step)) / (
                    np.sqrt(second[key] / (1.0 - beta2 ** step)) + epsilon)
                if not np.isfinite(parameters[key]).all():
                    raise FloatingPointError("Nonfinite updated parameter: " + key)
            batch_record = {"epoch": epoch, "step": step, "rows": len(indices),
                            "loss": loss, "gradient_norm": norm, "clip_scale": scale}
            batches.append(batch_record)
            append_progress(progress, {"event": "completed_update", **batch_record})
        rows, summary = evaluate_training(parameters, data, margin, contract["full_law_selection_batch_rows"])
        score = summary["mean_moment"] if objective == "moment" else -summary["mean_net"]
        accepted = score < best_score - 1e-12
        if accepted:
            best_score, best_epoch = score, epoch
            best = {key: value.copy() for key, value in parameters.items()}
        history.append({"epoch": epoch, "accepted": bool(accepted), **summary})
        append_progress(progress, {"event": "epoch", **history[-1]})
        print(json.dumps({"seed": seed, "arm": arm, "epoch": epoch, "accepted": bool(accepted),
                          "training_root_ce": summary["root_ce"], "training_mean_net": summary["mean_net"]}), flush=True)
    final_rows, final_summary = evaluate_training(best, data, margin, contract["full_law_selection_batch_rows"])
    record = {"arm": arm, "objective": objective, "seed": seed, "selected_epoch": best_epoch,
              "epoch_history": history, "batch_history": batches, "order_identities": order_ids,
              "gradient_steps": step, "clipped_steps": clipped_steps,
              "training_input_row_visits": len(data["id"]) * contract["epochs"],
              "complete_terminal_leaves_per_row": 320,
              "backward_parameter_count": sum(value.size for value in parameters.values()),
              "generator_delta_l2": float(np.sqrt(sum(((best[key] - initial[key]) ** 2).sum()
                                                      for key in best if key.startswith("g/")))),
              "controller_delta_l2": float(np.sqrt(sum(((best[key] - initial[key]) ** 2).sum()
                                                       for key in best if key.startswith("p/")))),
              "selected_training": final_summary, "wall_seconds": time.monotonic() - started,
              "process_cpu_seconds": time.process_time() - cpu_started,
              "cost_scope": "Inference reports selected-path linear MACs. Training times include full-law forward/reverse and optimizer; no training FLOP/speed advantage claimed."}
    np.savez_compressed(output / (arm + ".npz"), **best)
    np.savez_compressed(output / (arm + "_training_law.npz"), id=data["id"], **final_rows)
    write_json(output / (arm + "_history.json"), record)
    return record


def run(args):
    run_started, run_cpu_started = time.monotonic(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    sources, records, phase = {}, {}, "source_identity"
    try:
        source_names = ("reverse_array.py", "joint_model.py", "execution.py", "train_joint.py", "PROTOCOL.json")
        sources = {name: sha256(Path(__file__).with_name(name)) for name in source_names}
        if sha256(args.protocol) != sources["PROTOCOL.json"]:
            raise ValueError("Pass the co-located frozen protocol")
        protocol = json.loads(args.protocol.read_text())
        contract = protocol["training"]
        if contract["temperature"] != joint.TEMPERATURE or contract["moment_eta"] != joint.ETA:
            raise ValueError("Model and protocol temperature/eta differ")
        phase = "load_training"
        data, initial, margin = load_training(args.root, protocol, args.seed)
        phase = "initial_full_training_evaluation"
        np.savez_compressed(args.output / "initial_soft.npz", **initial)
        initial_rows, initial_summary = evaluate_training(initial, data, margin, contract["full_law_selection_batch_rows"])
        np.savez_compressed(args.output / "initial_soft_training_law.npz", id=data["id"], **initial_rows)
        for arm in ("joint_moment", "joint_expected_net"):
            phase = arm
            records[arm] = fit_arm(initial, data, margin, args.seed, arm, contract, args.output)
        phase = "candidate_seal"
        if records["joint_moment"]["order_identities"] != records["joint_expected_net"]["order_identities"]:
            raise AssertionError("Matched training arms saw different minibatch orders")
        seal = {"schema": "hepta.ndu.joint-training.candidate-seal.v1", "seed": args.seed,
                "created_utc": datetime.now(timezone.utc).isoformat(), "margin": margin,
                "source_sha256": sources, "training_array_identities": {key: identity(value) for key, value in data.items()},
                "candidate_files": {name: sha256(args.output / (name + ".npz"))
                                    for name in ("initial_soft", "joint_moment", "joint_expected_net")},
                "initial_training": initial_summary,
                "trained": {name: {key: value for key, value in record.items()
                                    if key not in ("epoch_history", "batch_history", "order_identities")}
                            for name, record in records.items()},
                "environment": {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
                                "blas_threads": {key: os.environ[key] for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
                "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "wall_seconds_before_seal_write": time.monotonic() - run_started,
                "process_cpu_seconds_before_seal_write": time.process_time() - run_cpu_started,
                "generator_weights_updated": any(record["generator_delta_l2"] > 0 for record in records.values()),
                "new_dataset_parsed": False,
                "selection_inputs": "Original1078 training only", "new_dataset_read_authorized": False}
        write_json(args.output / "CANDIDATE_SEAL.json", seal)
        phase = "file_manifest"
        write_json(args.output / "FILE_MANIFEST.json", {path.name: {"bytes": path.stat().st_size, "sha256": sha256(path)}
                   for path in sorted(args.output.iterdir()) if path.is_file()})
    except Exception as error:
        write_json(args.output / "FAILED_RUN.json", {"error_type": type(error).__name__, "error": str(error),
                   "seed": args.seed, "source_sha256": sources, "phase": phase,
                   "completed_arms": list(records), "new_dataset_parsed": False})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("PROTOCOL.json"))
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
