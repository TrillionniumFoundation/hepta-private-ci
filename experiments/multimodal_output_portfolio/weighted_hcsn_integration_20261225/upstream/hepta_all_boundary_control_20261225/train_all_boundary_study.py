"""One 120-update segment of the separately identified all8 study."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import numpy as np

import all_boundary_adjoint as adjoint
import all_boundary_static as static
import all_boundary_study as study
from base_dependencies import adam, data


def ensure_threads():
    if any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")):
        raise ValueError("launch with all three fixed BLAS/OpenMP thread variables set to 1")


def objective(arm, parameters, batch):
    arguments = (parameters, batch["observed"], batch["labels"], batch["targets"], batch["mean"])
    if arm == "joint":
        return adjoint.loss_and_grad(*arguments)
    if arm not in static.ROUTES:
        raise ValueError("undeclared all8 arm")
    return static.loss_and_grad(*arguments, route=static.ROUTES[arm])


def fit_segment(state, batch, arm, stop_step, history, *, announce=True):
    if not state.step < stop_step:
        raise ValueError("segment must advance global optimizer time")
    records, started = list(history), time.perf_counter()
    while state.step < stop_step:
        loss, gradient, _, metrics = objective(arm, state.parameters, batch)
        if not np.isfinite(loss):
            raise FloatingPointError("nonfinite all8 training loss")
        state, update = adam.update(state, gradient)
        record = {**update, "pre_update_loss": loss, **metrics}
        records.append(record)
        if announce and (state.step == 1 or state.step % 20 == 0 or state.step == stop_step):
            print(json.dumps({"training": record}, allow_nan=False), flush=True)
    return state, records, time.perf_counter()-started


def qualification(path):
    record = json.loads(Path(path).read_text())
    if (record.get("schema") != "hepta.all-boundary-qvi.synthetic-qualification.v1"
            or record.get("status") != "passed" or record.get("benchmark_rows_read") != 0
            or record.get("source_sha256") != study.source_identity()):
        raise ValueError("all8 qualification does not match this frozen source")
    return {"schema": record["schema"], "sha256": adam.sha(path)}


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", choices=study.PANELS, required=True)
    parser.add_argument("--arm", choices=study.ARMS, required=True)
    parser.add_argument("--seed", choices=(17, 71), type=int, required=True)
    parser.add_argument("--segment", choices=(1, 2), type=int, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--qualification", type=Path, required=True)
    parser.add_argument("--warm-checkpoint", type=Path)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--resume-sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if ((args.segment == 1 and (args.resume is not None or args.resume_sha256 is not None))
            or (args.segment == 2 and (args.resume is None or args.resume_sha256 is None))
            or (args.segment == 2 and args.warm_checkpoint is not None)
            or (args.panel == "cold" and args.warm_checkpoint is not None)):
        raise ValueError("initialize once; continuation uses only the exact complete Adam checkpoint")
    args.output.mkdir(parents=True, exist_ok=False)
    started, identity = time.perf_counter(), study.run_identity(args.panel, args.arm, args.seed)
    try:
        qualified = qualification(args.qualification)
        batch, body = data.load_split(args.inputs, "model_fit"), data.teacher_body(args.teacher)
        prior_seconds, history = 0., []
        if args.segment == 1:
            state = study.initialize(args.panel, args.seed, body, batch["mean"], args.warm_checkpoint)
        else:
            state, mean, _, history, prior_seconds, _ = study.load_checkpoint(args.resume, identity, args.resume_sha256)
            if not np.array_equal(mean, batch["mean"]):
                raise ValueError("resume model-fit normalizer differs")
        first, last = 120*(args.segment-1), 120*args.segment
        if state.step != first or not np.array_equal(state.base_initial, body[68:76]):
            raise ValueError("resume global time or fixed base initial bias differs")
        state, history, elapsed = fit_segment(state, batch, args.arm, last, history)
        metadata = {"segment": args.segment, "start_step": first, "stop_step": last,
                    "previous_checkpoint_sha256": args.resume_sha256, "qualification": qualified}
        digest = study.save_checkpoint(args.output/"checkpoint.npz", state, batch["mean"], identity,
                                       history, prior_seconds+elapsed, metadata)
        (args.output/"training_history.json").write_text(json.dumps(history, indent=2, allow_nan=False)+"\n")
        ticks = 96 if args.arm == "joint" else 16*len(static.ROUTES[args.arm])
        summary = {**identity, **metadata, "status": "completed", "checkpoint_sha256": digest,
                   "segment_optimizer_seconds": elapsed, "cumulative_optimizer_seconds": prior_seconds+elapsed,
                   "segment_training_contexts": 512*120, "cumulative_training_contexts": 512*state.step,
                   "segment_qvi_tick_examples": 512*120*ticks, "cumulative_qvi_tick_examples": 512*state.step*ticks,
                   "stored_parameter_count": sum(v.size for v in state.parameters.values()),
                   "fixed_base_initial_bias_count": 8,
                   "pretraining_lineage_updates": 240 if args.panel == "warm" else 0,
                   "pretraining_cost_accounting": "shared once per seed; separately reported by validation selection",
                   "confirmation_forward_examples": 0, "validation_forward_examples": 0,
                   "confirmation_metrics_computed": False,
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
