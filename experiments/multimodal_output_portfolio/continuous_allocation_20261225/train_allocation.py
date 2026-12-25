"""Bounded warm-start continuous-control segments with full proposal history."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

import allocation_study as study
from projected_search import parameter_digest, projected_step


def metadata_array(metadata):
    return np.frombuffer(json.dumps(metadata, sort_keys=True, allow_nan=False,
                                   separators=(",", ":")).encode(), dtype=np.uint8)


def save_checkpoint(path, parameters, mean, metadata):
    np.savez(path, **parameters, observed_mean=mean, metadata_utf8=metadata_array(metadata))
    return study.sha(path)


def load_checkpoint(path, digest, identity):
    if study.sha(path) != digest:
        raise ValueError("changed preceding checkpoint bytes")
    with np.load(path, allow_pickle=False) as archive:
        if set(archive.files) != set(study.a.SHAPES)|{"observed_mean", "metadata_utf8"}:
            raise ValueError("checkpoint key set differs")
        parameters = {k: archive[k].copy() for k in study.a.SHAPES}
        mean = archive["observed_mean"].copy()
        metadata = json.loads(archive["metadata_utf8"].tobytes())
    study.a.model.validate_parameters(parameters, study.a.SHAPES, bound=16.)
    if (metadata["identity"] != identity or metadata["parameter_sha256"] != parameter_digest(parameters)
            or len(metadata["history"]) != metadata["attempted_updates"]
            or sum(bool(row["accepted"]) for row in metadata["history"]) != metadata["accepted_updates"]):
        raise ValueError("inconsistent checkpoint identity or optimization history")
    previous = None
    for number, row in enumerate(metadata["history"], 1):
        if (row.get("attempt") != number or (previous is not None and row["before_sha256"] != previous)
                or (not row["accepted"] and row["after_sha256"] != row["before_sha256"])):
            raise ValueError("broken optimization history parameter chain")
        previous = row["after_sha256"]
    if previous is None or previous != metadata["parameter_sha256"]:
        raise ValueError("last recorded proposal is not the stored checkpoint")
    return parameters, mean, metadata


def optimize(parameters, batch, arm, stop_step, history=(), *, announce=False):
    """No data/seed selection, no optimizer state outside returned values."""
    parameters = {k: v.copy() for k, v in parameters.items()}
    records = list(history)
    accepted_steps = sum(bool(row["accepted"]) for row in records)
    masks = study.trainable_masks(parameters, arm)
    while accepted_steps < stop_step:
        started = time.perf_counter()
        loss, gradients, _, _, metrics = study.evaluate(
            parameters, batch["centered"], batch["labels"], batch["targets"], arm, derivatives=True)
        def merit(candidate):
            return study.evaluate(candidate, batch["centered"], batch["labels"],
                                  batch["targets"], arm)[0]
        candidate, decision = projected_step(parameters, gradients, loss, merit, masks=masks)
        accepted_steps += int(decision["accepted"])
        record = {**decision, "attempt": len(records)+1, "accepted_updates": accepted_steps,
                  "before_metrics": metrics}
        records.append(record)
        parameters = candidate
        if announce:
            print(json.dumps({"attempt": record["attempt"], "accepted_updates": accepted_steps,
                              "status": decision["status"], "loss": decision["after_loss"],
                              "proposal_count": len(decision["proposals"]),
                              "wall_seconds": time.perf_counter()-started}), flush=True)
        if not decision["accepted"]:
            break
    return parameters, records


def main():
    if any(os.environ.get(k) != "1" for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("all frozen numerical thread settings must be1 before import")
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=study.ARMS, required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    parser.add_argument("--segment", type=int, choices=(1, 2, 3, 4), required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--mapped", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--resume-sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (args.segment == 1) != (args.resume is None and args.resume_sha256 is None):
        raise ValueError("first segment initializes; later segments require one exact checkpoint")
    if args.segment > 1 and (args.resume is None or args.resume_sha256 is None):
        raise ValueError("incomplete resume identity")
    qualification = json.loads(args.qualification.read_text())
    source = study.source_identity()
    if (qualification.get("schema") != "hepta.continuous-allocation.projected-qualification.v1"
            or qualification.get("status") != "passed" or qualification.get("source_sha256") != source
            or qualification.get("benchmark_rows_read") != 0):
        raise ValueError("source-matched projected qualification is required")
    identity = {"schema": "hepta.continuous-allocation.projected-training.v1", "arm": args.arm,
                "seed": args.seed, "source_sha256": source, "inputs_sha256": study.INPUT_SHA,
                "mapped_sha256": study.MAPPED_SHA[args.seed], "qualification_sha256": study.sha(args.qualification)}
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        batch = study.load_split(args.inputs, "model_fit")
        initial = study.initialize(args.seed, args.mapped)
        fixed = initial["body"][68:76].copy()
        history, prior_seconds = [], 0.
        if args.segment == 1:
            parameters = initial
        else:
            parameters, mean, previous = load_checkpoint(args.resume, args.resume_sha256, identity)
            history, prior_seconds = previous["history"], previous["cumulative_optimizer_seconds"]
            if (previous["accepted_updates"] != 60*(args.segment-1)
                    or not previous["history"][-1]["accepted"]
                    or not np.array_equal(mean, batch["mean"])):
                raise ValueError("preceding segment is not at the exact admitted resume boundary")
        if not np.array_equal(parameters["body"][68:76], fixed):
            raise ValueError("frozen initial-bias gauge changed")
        optimization_started = time.perf_counter()
        parameters, history = optimize(parameters, batch, args.arm, 60*args.segment, history, announce=True)
        elapsed = time.perf_counter()-optimization_started
        accepted = sum(bool(row["accepted"]) for row in history)
        proposals = sum(len(row["proposals"]) for row in history)
        status = "completed" if accepted == 240 else ("segment_completed" if history[-1]["accepted"]
                                                        else history[-1]["status"])
        metadata = {"identity": identity, "history": history, "accepted_updates": accepted,
                    "attempted_updates": len(history), "parameter_sha256": parameter_digest(parameters),
                    "cumulative_optimizer_seconds": prior_seconds+elapsed,
                    "previous_checkpoint_sha256": args.resume_sha256}
        digest = save_checkpoint(args.output/"checkpoint.npz", parameters, batch["mean"], metadata)
        summary = {**identity, "status": status, "segment": args.segment,
                   "previous_checkpoint_sha256": args.resume_sha256,
                   "accepted_updates": accepted, "attempted_updates": len(history),
                   "proposal_forward_passes": proposals,
                   "gradient_forward_passes": len(history),
                   "qvi_forward_tick_examples": (proposals+len(history))*512*32,
                   "qvi_reverse_tick_examples": len(history)*512*32,
                   "checkpoint_sha256": digest, "segment_optimizer_seconds": elapsed,
                   "cumulative_optimizer_seconds": prior_seconds+elapsed,
                   "source_direct_training_updates": 240, "validation_rows_forwarded": 0,
                   "confirmation_rows_forwarded": 0,
                   "wall_seconds_before_summary": time.perf_counter()-started,
                   "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
                   "global_optimality_claim": False}
        (args.output/"history.json").write_text(json.dumps(history, indent=2, allow_nan=False)+"\n")
        (args.output/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
        print(json.dumps(summary, allow_nan=False), flush=True)
    except Exception as error:
        (args.output/"failure.json").write_text(json.dumps({"status": "failed", "identity": identity,
            "error": repr(error), "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter()-started}, indent=2)+"\n")
        raise


if __name__ == "__main__":
    main()
