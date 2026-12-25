"""One immutable 120-update segment of a 240-update controlled-QVI run."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

import controlled_adjoint
import controlled_qvi as model
import static_training
import training_checkpoint as checkpoint
from study_data import load_split, run_identity, source_identity, teacher_body

ARMS = ("joint", *static_training.ROUTES)


def ensure_threads():
    if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("launch a fresh process with all three frozen BLAS/OpenMP thread variables set to1")


def objective(arm, parameters, batch):
    arguments = (parameters, batch["observed"], batch["labels"], batch["targets"], batch["mean"])
    if arm == "joint":
        return controlled_adjoint.loss_and_grad(*arguments)
    if arm not in static_training.ROUTES:
        raise ValueError("undeclared training arm")
    return static_training.loss_and_grad(*arguments, route=static_training.ROUTES[arm])


def fit_segment(state, batch, arm, stop_step, history, *, announce=True):
    if not state.step < stop_step:
        raise ValueError("segment must advance global optimizer time")
    records = list(history)
    started = time.perf_counter()
    while state.step < stop_step:
        loss, gradients, _, metrics = objective(arm, state.parameters, batch)
        if not np.isfinite(loss):
            raise FloatingPointError("nonfinite training objective")
        state, update = checkpoint.update(state, gradients)
        record = {**update, "pre_update_loss": loss, **metrics}
        records.append(record)
        if announce and (state.step == 1 or state.step % 20 == 0 or state.step == stop_step):
            print(json.dumps({"training": record}, allow_nan=False), flush=True)
    return state, records, time.perf_counter()-started


def qualify_receipts(paths):
    if len(paths) != 3:
        raise ValueError("all three qualification receipts are required")
    base = Path(__file__).parent
    core_files = ("physics.py", "controlled_qvi.py", "controlled_objective.py", "controlled_adjoint.py",
                  "qualification_support.py", "qualification_negatives.py", "verify_controlled_qvi.py",
                  "PROTOCOL.json", "DESIGN_ZH.md")
    lazy_files = ("controlled_inference.py", "verify_controlled_inference.py", "LAZY_PROTOCOL.json",
                  "physics.py", "controlled_qvi.py", "qualification_support.py")
    expected = [
        ("hepta.controlled-qvi.synthetic-qualification.v1", {name: checkpoint.sha(base/name) for name in core_files}),
        ("hepta.controlled-qvi.lazy-qualification.v1", {name: checkpoint.sha(base/name) for name in lazy_files}),
        ("hepta.controlled-qvi.training-qualification.v1", source_identity())]
    result = []
    for path, (schema, sources) in zip(paths, expected):
        receipt = json.loads(Path(path).read_text())
        if (receipt.get("schema") != schema or receipt.get("status") != "passed"
                or receipt.get("source_sha256") != sources or receipt.get("benchmark_rows_read") != 0):
            raise ValueError("qualification receipt does not match the current frozen source")
        result.append({"sha256": checkpoint.sha(path), "schema": schema})
    return result


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--seed", choices=(17, 71), type=int, required=True)
    parser.add_argument("--segment", choices=(1, 2), type=int, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--core-receipt", type=Path, required=True)
    parser.add_argument("--lazy-receipt", type=Path, required=True)
    parser.add_argument("--training-receipt", type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--resume-sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if ((args.segment == 1 and (args.resume is not None or args.resume_sha256 is not None))
            or (args.segment == 2 and (args.resume is None or args.resume_sha256 is None))):
        raise ValueError("segment 1 initializes once; segment 2 requires exact checkpoint bytes")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    identity = run_identity(args.arm, args.seed)
    qualification = qualify_receipts((args.core_receipt, args.lazy_receipt, args.training_receipt))
    batch = load_split(args.inputs, "model_fit")
    body = teacher_body(args.teacher)
    prior_seconds, history = 0., []
    if args.segment == 1:
        state = checkpoint.initialize(model.initialize(args.seed, body))
    else:
        state, mean, _, history, prior_seconds, _ = checkpoint.load(args.resume, identity, args.resume_sha256)
        if not np.array_equal(mean, batch["mean"]):
            raise ValueError("resume normalizer differs from the original model_fit rows")
    start_step, stop_step = 120*(args.segment-1), 120*args.segment
    if state.step != start_step or not np.array_equal(state.base_initial, body[68:76]):
        raise ValueError("checkpoint does not begin the declared segment")
    try:
        state, history, elapsed = fit_segment(state, batch, args.arm, stop_step, history)
        metadata = {"segment": args.segment, "start_step": start_step, "stop_step": stop_step,
                    "previous_checkpoint_sha256": args.resume_sha256,
                    "qualification_receipts": qualification}
        digest = checkpoint.save(args.output/"checkpoint.npz", state, batch["mean"], identity,
                                 history, prior_seconds+elapsed, metadata)
        (args.output/"training_history.json").write_text(json.dumps(history, indent=2, allow_nan=False)+"\n")
        ticks_per_row = 96 if args.arm == "joint" else 16*len(static_training.ROUTES[args.arm])
        summary = {**identity, **metadata, "status": "completed", "checkpoint_sha256": digest,
                   "segment_optimizer_seconds": elapsed, "cumulative_optimizer_seconds": prior_seconds+elapsed,
                   "segment_training_contexts": 512*120, "cumulative_training_contexts": 512*state.step,
                   "segment_qvi_tick_examples": 512*120*ticks_per_row,
                   "cumulative_qvi_tick_examples": 512*state.step*ticks_per_row,
                   "stored_parameter_count": sum(v.size for v in state.parameters.values()),
                   "fixed_base_initial_bias_count": 8, "confirmation_forward_examples": 0,
                   "validation_forward_examples": 0, "confirmation_metrics_computed": False,
                   "wall_seconds_before_summary": time.perf_counter()-started,
                   "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
                                   "threads": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}}
        (args.output/"run_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
        print(json.dumps(summary, allow_nan=False), flush=True)
    except Exception as error:
        failure = {"status": "failed", "identity": identity, "segment": args.segment,
                   "error": repr(error), "traceback": traceback.format_exc(),
                   "wall_seconds": time.perf_counter()-started, "confirmation_metrics_computed": False}
        (args.output/"failure.json").write_text(json.dumps(failure, indent=2)+"\n")
        raise


if __name__ == "__main__":
    main()
