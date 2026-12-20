"""One frozen affine training arm; importing this module never trains.

Root supplies and separately verifies the published commit. Local Git byte
matching proves source identity, not remote publication.
"""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time
import numpy as np
from affine_objective import affine_objective

BUNDLE = Path(__file__).resolve().parent


def need(condition, message):
    if not condition:
        raise ValueError(message)


def byte_identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def identity(path):
    return byte_identity(path.read_bytes())


def read_json(path):
    return json.loads(path.read_text())


def write_new(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def now():
    return datetime.now(ZoneInfo("America/New_York")).isoformat()


def import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "module loader unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def bundle_plan():
    plan = read_json(BUNDLE / "PLAN.json")
    freeze = read_json(BUNDLE / "SOURCE_FREEZE.json")
    required = {"PLAN.json", "affine_objective.py", "run_affine.py",
                "score_affine.py", "test_affine_objective.py"}
    need(freeze["schema"] == "hepta.ndu.affine-source-freeze.v1", "source freeze schema")
    need({row["path"] for row in freeze["artifacts"]} == required, "incomplete source freeze")
    for row in freeze["artifacts"]:
        need(identity(BUNDLE / row["path"]) == {k: row[k] for k in ("bytes", "sha256")},
             "new source identity mismatch: " + row["path"])
    need(plan["schema"] == "hepta.ndu.affine-bridge-plan.v1", "plan schema")
    need(plan["training"]["steps"] == 100 and plan["training"]["maximum_training_attempts"] == 1,
         "the one-run 100-step protocol changed")
    need(plan["objective"]["discount_rate_delta"] == 0
         and plan["objective"]["h_scaling"] == "none", "unexpected gradient rescaling")
    return plan, freeze


def original_admission(repo, plan, include_score_labels=False):
    base = repo / plan["bridge_relative"]
    checked = []
    for row in plan["original_files"]:
        if row["role"] == "score_only_labels" and not include_score_labels:
            continue
        observed = identity(base / row["path"])
        need(observed == {k: row[k] for k in ("bytes", "sha256")},
             "original artifact changed: " + row["path"])
        checked.append({"path": row["path"], **observed})
    need(identity(repo / plan["selection_relative"]) == plan["selection_identity"],
         "original selection identity changed")
    return base, checked


def committed_source(repo, commit, freeze):
    need(re.fullmatch("[0-9a-f]{40}", commit) is not None, "full source commit required")
    for name in [row["path"] for row in freeze["artifacts"]] + ["SOURCE_FREEZE.json"]:
        path = (BUNDLE / name).resolve()
        need(path.is_relative_to(repo), "training source must be in the committed repository")
        relative = path.relative_to(repo).as_posix()
        committed = subprocess.check_output(["git", "show", commit + ":" + relative], cwd=repo)
        need(byte_identity(committed) == identity(path), "source differs from supplied commit: " + name)


def public_inputs(base, plan):
    inputs = read_json(base / "run/INPUTS.json")
    need(set(inputs) == set(plan["evaluation"]["splits"]), "split set mismatch")
    for split in plan["evaluation"]["splits"]:
        rows = inputs[split]
        need(len(rows) == plan["evaluation"]["contexts_per_split"], "context count mismatch")
        need(len({row["packet_index"] for row in rows}) == len(rows), "duplicate context")
        for row in rows:
            raw = row["damaged_text"].encode("ascii")
            need(hashlib.sha256(raw).hexdigest() == row["input_sha256"], "public mask identity")
            need(0 < row["damaged_text"].count("_") and len(raw) <= 63, "invalid public task")
    return inputs


def validate_logits(logits, plan):
    need(list(logits.shape) == plan["model"]["shape"], "model shape")
    need(logits.size == plan["model"]["parameters"] and logits.dtype == np.float64,
         "model parameter count or precision")
    need(np.isfinite(logits).all(), "nonfinite model")


def original_logits(base, plan, arm):
    relative = "run/models/" + arm + ".npz"
    expected = next(row for row in plan["original_files"] if row["path"] == relative)
    data = (base / relative).read_bytes()
    need(byte_identity(data) == {k: expected[k] for k in ("bytes", "sha256")},
         "checkpoint changed before load")
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        logits = archive["logits"].copy()
    validate_logits(logits, plan)
    return logits


def array_identity(array):
    data = np.asarray(array, dtype="<f8", order="C").tobytes(order="C")
    return {"shape": list(array.shape), "dtype": "little-endian float64", **byte_identity(data)}


def save_checkpoint(out, logits, chunk_limit):
    buffer = io.BytesIO()
    np.savez_compressed(buffer, logits=logits)
    data = buffer.getvalue()
    (out / "checkpoint").mkdir()
    chunks = []
    for index, offset in enumerate(range(0, len(data), chunk_limit)):
        piece = data[offset:offset + chunk_limit]
        name = "checkpoint/affine.npz.part" + str(index).zfill(4)
        with (out / name).open("xb") as stream:
            stream.write(piece)
            stream.flush()
            os.fsync(stream.fileno())
        chunks.append({"path": name, **byte_identity(piece)})
    receipt = {"logical_name": "affine.npz", **byte_identity(data), "chunks": chunks,
               "array": array_identity(logits)}
    write_new(out / "CHECKPOINT.json", receipt)
    return receipt


def read_checkpoint(run, plan):
    receipt, chunks = read_json(run / "CHECKPOINT.json"), []
    for row in receipt["chunks"]:
        path = run / row["path"]
        need(not Path(row["path"]).is_absolute() and path.resolve().is_relative_to(run.resolve()),
             "checkpoint path")
        data = path.read_bytes()
        need(byte_identity(data) == {k: row[k] for k in ("bytes", "sha256")}, "checkpoint chunk identity")
        need(len(data) <= plan["artifact_contract"]["checkpoint_chunk_max_bytes"], "checkpoint chunk bound")
        chunks.append(data)
    data = b"".join(chunks)
    need(byte_identity(data) == {k: receipt[k] for k in ("bytes", "sha256")}, "whole checkpoint identity")
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        logits = archive["logits"].copy()
    validate_logits(logits, plan)
    need(array_identity(logits) == receipt["array"], "checkpoint array identity")
    return logits


def time_bound(start, limit, label):
    if time.perf_counter() - start > limit:
        raise TimeoutError(label + " exceeded the frozen wall limit; no retry or resume")


def train(args):
    repo, out = args.repo_root.resolve(), args.out.resolve()
    plan, freeze = bundle_plan()
    committed_source(repo, args.source_commit, freeze)
    need(platform.python_version().startswith(plan["compute"]["python_major_minor"] + "."), "Python version")
    need(np.__version__ == plan["compute"]["numpy"], "NumPy version")
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        need(os.environ.get(key) == "1", "launch with " + key + "=1")
    base, checked = original_admission(repo, plan)
    qualification = read_json(args.qualification)
    need(identity(args.qualification) == plan["qualification"]["receipt_identity"],
         "qualification receipt differs from the single published artificial check")
    need(qualification["schema"] == "hepta.ndu.affine-objective-qualification.v1"
         and qualification["passed"] is True, "passed qualification required")
    for name, path in [("affine_objective.py", BUNDLE / "affine_objective.py"),
                       ("test_affine_objective.py", BUNDLE / "test_affine_objective.py"),
                       ("bridge.py", base / "bridge.py")]:
        need(qualification["source_identities"][name] == identity(path),
             "qualification used different source: " + name)
    inputs = public_inputs(base, plan)
    bridge = import_file("bridge", base / "bridge.py")
    labels_document = read_json(base / "reproduction/scoring_only/TARGETS_train.json")
    need(labels_document["experimental_split"] == "train", "train labels only")
    labels = {row["packet_index"]: row["target_text"] for row in labels_document["packets"]}
    need(len(labels_document["packets"]) == len(labels) == 32
         and set(labels) == {row["packet_index"] for row in inputs["train"]}, "training label coverage")
    topologies = [bridge.Topology(row["damaged_text"]) for row in inputs["train"]]
    targets = [labels[row["packet_index"]] for row in inputs["train"]]
    for topology, target in zip(topologies, targets):
        topology.target_tokens(target)
    initial = original_logits(base, plan, "initial")
    claim_path = Path(plan["training"]["attempt_claim_path"])
    need(claim_path.is_absolute() and claim_path.parent.is_dir(), "persistent attempt registry missing")
    need(not claim_path.exists(), "the single training attempt is already claimed; do not delete or retry")
    need(not out.exists(), "fresh output directory required")
    # One study-wide exclusive claim, independent of the caller's output path.
    # It is never removed, including failure/interruption/unknown completion.
    claim = {"schema": "hepta.ndu.affine-single-attempt.v1",
             "attempt_id": plan["training"]["attempt_id"], "claimed_at": now(),
             "out": str(out), "source_commit": args.source_commit,
             "source_freeze": identity(BUNDLE / "SOURCE_FREEZE.json"),
             "state": "intent before first update", "automatic_retry_or_resume": False}
    write_new(claim_path, claim)
    out.mkdir(parents=True, exist_ok=False)
    started, pipeline_wall, pipeline_cpu = now(), time.perf_counter(), time.process_time()
    last_step = 0
    try:
        shutil.copyfile(claim_path, out / "ATTEMPT_CLAIM.json")
        write_new(out / "TRAINING_INTENT.json", {
            "schema": "hepta.ndu.affine-training-intent.v1", "started_at": started,
            "source_commit": args.source_commit, "local_source_bytes_match_commit": True,
            "publication_attestation": "Root must retain actual GitHub publication evidence separately",
            "plan": identity(BUNDLE / "PLAN.json"), "source_freeze": identity(BUNDLE / "SOURCE_FREEZE.json"),
            "qualification": identity(args.qualification), "original_artifacts_checked": checked,
            "attempt_claim": identity(claim_path), "training_attempt": 1,
            "maximum_training_attempts": 1, "automatic_retry_or_resume": False,
            "evaluation_labels_opened_by_training": False,
        })
        (out / "source").mkdir()
        for name in [row["path"] for row in freeze["artifacts"]] + ["SOURCE_FREEZE.json"]:
            shutil.copyfile(BUNDLE / name, out / "source" / name)
        shutil.copyfile(base / "bridge.py", out / "source" / "original_bridge.py")
        shutil.copyfile(args.qualification, out / "QUALIFICATION.json")
        shutil.copyfile(base / "run/INPUTS.json", out / "INPUTS.json")
        config = plan["training"]
        fee = plan["objective"]["character_fee_numerator"] / plan["objective"]["character_fee_denominator"]
        theta, first, second = initial.copy(), np.zeros_like(initial), np.zeros_like(initial)
        initial_prob = bridge.probabilities(initial)
        first_loss = None
        training_wall, training_cpu = time.perf_counter(), time.process_time()
        with (out / "UPDATES.jsonl").open("x") as trace:
            for step in range(1, config["steps"] + 1):
                time_bound(training_wall, config["wall_limit_seconds"], "training")
                value, gradient, means = affine_objective(bridge.probabilities(theta), topologies, targets, fee)
                time_bound(training_wall, config["wall_limit_seconds"], "training")
                if first_loss is None:
                    first_loss = value
                first = config["beta1"] * first + (1 - config["beta1"]) * gradient
                second = config["beta2"] * second + (1 - config["beta2"]) * gradient * gradient
                update = config["learning_rate"] * (first / (1 - config["beta1"] ** step)) / (
                    np.sqrt(second / (1 - config["beta2"] ** step)) + config["epsilon"])
                before = theta.copy()
                theta -= update
                validate_logits(theta, plan)
                actual_update = theta - before
                record = {
                    "step": step, "pre_update_loss": value,
                    "pre_update_mean_missing_accuracy": math.fsum(means) / len(means),
                    "gradient_l2": float(np.linalg.norm(gradient)),
                    "actual_update_l2": float(np.linalg.norm(actual_update)),
                    "actual_update_max_abs": float(np.max(np.abs(actual_update))),
                    "actual_changed_parameters": int(np.count_nonzero(actual_update)),
                    "post_update_array": array_identity(theta),
                }
                trace.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
                trace.flush()
                os.fsync(trace.fileno())
                last_step = step
                if step % 10 == 0:
                    print(json.dumps({"step": step, "pre_update_loss": value}), flush=True)
        final_prob = bridge.probabilities(theta)
        final_loss, final_gradient, final_means = affine_objective(final_prob, topologies, targets, fee)
        time_bound(training_wall, config["wall_limit_seconds"], "training")
        training_seconds = time.perf_counter() - training_wall
        training_cpu_seconds = time.process_time() - training_cpu
        delta = theta - initial
        changed = int(np.count_nonzero(delta))
        probability_change = float(np.max(np.abs(final_prob - initial_prob)))
        need(changed > 0 and probability_change > 0, "no actual model/distribution update")
        checkpoint = save_checkpoint(out, theta, plan["artifact_contract"]["checkpoint_chunk_max_bytes"])
        training = {
            "schema": "hepta.ndu.affine-training-result.v1", "arm": plan["arm"], "steps": last_step,
            "parameters": int(theta.size), "initial_array": array_identity(initial),
            "final_array": array_identity(theta), "final_checkpoint": checkpoint,
            "changed_parameters": changed, "parameter_delta_l2": float(np.linalg.norm(delta)),
            "parameter_delta_max_abs": float(np.max(np.abs(delta))),
            "probability_max_abs_change": probability_change,
            "initial_loss": first_loss, "final_loss": final_loss,
            "train_expected_return_change": first_loss - final_loss,
            "final_mean_missing_accuracy": math.fsum(final_means) / len(final_means),
            "final_gradient_l2": float(np.linalg.norm(final_gradient)),
            "wall_seconds": training_seconds, "cpu_seconds": training_cpu_seconds,
            "python": platform.python_version(), "numpy": np.__version__,
            "evaluation_labels_opened_by_training": False,
            "intermediate_weight_snapshots_saved": False,
        }
        write_new(out / "TRAINING.json", training)
        generate_and_freeze(out, plan, bridge, inputs, final_prob, args.source_commit,
                            started, pipeline_wall, pipeline_cpu, last_step)
        print(json.dumps({"completed": True, "arm": plan["arm"], "steps": last_step,
                          "changed_parameters": changed, "outputs": plan["generation"]["expected_new_outputs"]}),
              flush=True)
    except Exception as error:
        try:
            write_new(out / "FAILURE.json", {
                "schema": "hepta.ndu.affine-run-failure.v1", "at": now(),
                "error_type": type(error).__name__, "message": str(error), "completed_updates": last_step,
                "automatic_retry_or_resume": False, "evaluation_labels_opened_by_training": False,
                "attempt_claim_retained": str(claim_path),
                "wall_seconds": time.perf_counter() - pipeline_wall,
            })
        except Exception:
            pass  # An unavailable failure log must not replace the original exception.
        raise


def generate_and_freeze(out, plan, bridge, inputs, prob, commit,
                        started, pipeline_wall, pipeline_cpu, steps):
    rows, generation_start, generation_cpu_start = [], time.perf_counter(), time.process_time()
    with (out / "GENERATION.jsonl").open("x") as journal:
        for split_index, split in enumerate(plan["evaluation"]["splits"]):
            for packet in inputs[split]:
                topology = bridge.Topology(packet["damaged_text"])
                for mode in plan["generation"]["modes"]:
                    seeds = [0] if mode == "map" else plan["generation"]["sample_seeds"]
                    for base_seed in seeds:
                        time_bound(generation_start, plan["generation"]["wall_limit_seconds"], "generation")
                        seed = base_seed + 10000 * split_index + 100 * packet["packet_index"]
                        wall, cpu = time.perf_counter(), time.process_time()
                        text = bridge.generate(prob, topology, mode, seed)
                        row = {"arm": plan["arm"], "split": split, "packet_index": packet["packet_index"],
                               "mode": mode, "seed": seed, "text": text,
                               "input_sha256": packet["input_sha256"],
                               "wall_seconds": time.perf_counter() - wall,
                               "cpu_seconds": time.process_time() - cpu}
                        rows.append(row)
                        journal.write(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                                 allow_nan=False) + "\n")
                        journal.flush()
                        os.fsync(journal.fileno())
    time_bound(generation_start, plan["generation"]["wall_limit_seconds"], "generation")
    need(len(rows) == plan["generation"]["expected_new_outputs"], "generation coverage")
    write_new(out / "OUTPUTS.json", {"schema": "hepta.ndu.affine-outputs.v1", "rows": rows})
    generation_stage_wall = time.perf_counter() - generation_start
    generation_stage_cpu = time.process_time() - generation_cpu_start
    write_new(out / "EXECUTION.json", {
        "started_at": started, "finished_at": now(), "source_commit": commit,
        "pipeline_wall_seconds": time.perf_counter() - pipeline_wall,
        "pipeline_cpu_seconds": time.process_time() - pipeline_cpu,
        "generation_call_wall_seconds_sum": math.fsum(row["wall_seconds"] for row in rows),
        "generation_call_cpu_seconds_sum": math.fsum(row["cpu_seconds"] for row in rows),
        "generation_stage_wall_seconds": generation_stage_wall,
        "generation_stage_cpu_seconds": generation_stage_cpu,
        "timing_scope": "Pipeline starts after source/input admission, training-label load, initial-model load and exclusive claim; ends immediately before EXECUTION write and final manifest hashing. Generation stage includes topology, calls, journals and OUTPUTS write. Generation and training are contained in pipeline, not additive to it; this is not full process cold-start time.",
        "new_training_arms": 1, "new_output_rows": len(rows),
        "old_checkpoints_retrained": False, "evaluation_labels_opened_by_training": False,
    })
    artifacts = [
        {"path": path.relative_to(out).as_posix(), **identity(path)}
        for path in sorted(out.rglob("*")) if path.is_file()
    ]
    write_new(out / "FIXED_BEFORE_SCORING.json", {
        "schema": "hepta.ndu.affine-predictions-fixed.v1", "completed_at": now(),
        "source_commit": commit, "artifacts": artifacts,
        "output_rows": len(rows), "steps": steps,
        "evaluation_labels_opened_by_training": False,
    })


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    train(parser.parse_args())


if __name__ == "__main__":
    main()
