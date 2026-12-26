"""Train one fixed direct restart; validation and confirmation are not forwarded."""
import argparse
import json
from pathlib import Path
import time
from frozen_direct import model, sha, source_identity
import restart_core as core
import restart_io as records


def qualification(path, digest):
    if sha(path) != digest:
        raise ValueError("Explicit first qualification identity required")
    q = json.loads(Path(path).read_text())
    if (q["passed"] is not True or q["source"] != source_identity()
            or q["real_data_forward_examples"] != 0 or q["confirmation_forward_examples"] != 0):
        raise ValueError("The complete synthetic qualification has not passed")


def main():
    records.ensure_threads()
    parser = argparse.ArgumentParser()
    for name in ("inputs", "original-checkpoint", "original-summary", "qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--qualification-sha256", required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    parser.add_argument("--stop-step", type=int, choices=(120, 240), default=240)
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--resume-sha256")
    args = parser.parse_args()
    started = time.perf_counter()
    if source_identity()["manifest_sha256"] != args.source_manifest_sha256:
        raise ValueError("Owner-published source manifest differs")
    qualification(args.qualification, args.qualification_sha256)
    batch, run_id = records.data(args.inputs, "model_fit"), records.identity(args.seed)
    state, prior_cost = records.original(args.seed, args.original_checkpoint, args.original_summary, batch["mean"])
    history, previous_seconds, previous = [], 0., None
    if bool(args.resume) != bool(args.resume_sha256):
        raise ValueError("Resume path and explicit digest must be supplied together")
    if args.resume:
        state, mean, meta = records.load(args.resume, args.resume_sha256, run_id, numerical_resume=True)
        if (state.step != 120 or args.stop_step != 240 or not core.same_words(mean, batch["mean"])
                or meta["provenance"]["status"] != "completed"
                or meta["provenance"]["qualification_sha256"] != args.qualification_sha256
                or meta["provenance"]["original_cost"] != prior_cost):
            raise ValueError("Only a complete matching 120-step restart can continue to 240")
        history, previous_seconds, previous = meta["history"], meta["optimizer_seconds"], args.resume_sha256
    args.output.mkdir(parents=True, exist_ok=False)
    start_step = state.step
    optimizer_started = time.perf_counter()
    while state.step < args.stop_step:
        if time.perf_counter() - started > 520:
            raise TimeoutError("Stop before the native task deadline; retain the failed attempt")
        history.append(core.advance(state, batch["centered"], batch["labels"], batch["targets"][:, model.MISSING]))
        if state.step == start_step + 1 or state.step % 20 == 0:
            print(json.dumps({"training": history[-1]}, allow_nan=False), flush=True)
    segment_seconds = time.perf_counter() - optimizer_started
    total_seconds = previous_seconds + segment_seconds
    provenance = {"status": "completed", "original_cost": prior_cost,
                  "qualification_sha256": args.qualification_sha256, "previous_checkpoint_sha256": previous}
    checkpoint_sha = records.save(args.output / "checkpoint.npz", state, batch["mean"], run_id,
                                  history, total_seconds, provenance)
    (args.output / "training_history.json").write_text(json.dumps(history, indent=2, allow_nan=False) + "\n")
    summary = {"schema": "hepta.direct-restart.training.v1", "identity": run_id, "status": "completed",
        "start_step": start_step, "stop_step": state.step, "checkpoint_sha256": checkpoint_sha,
        "previous_checkpoint_sha256": previous, "qualification_sha256": args.qualification_sha256,
        "full_history_sha256": sha(args.output / "training_history.json"),
        "new_training_forward_examples": 512 * (state.step - start_step),
        "cumulative_new_training_forward_examples": 512 * state.step,
        "new_training_qvi_tick_examples": 0, "segment_optimizer_seconds": segment_seconds,
        "cumulative_optimizer_seconds": total_seconds, "original_cost_once": prior_cost,
        "aggregate_optimizer_seconds_including_original": total_seconds + prior_cost["optimizer_seconds"],
        "lineage_updates": 240 + state.step, "parameter_count": 751,
        "wall_seconds_before_summary": time.perf_counter() - started, "environment": records.environment(),
        "validation_forward_examples": 0, "confirmation_forward_examples": 0,
        "confirmation_metrics_computed": False, "global_optimality_claim": False}
    (args.output / "run_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
