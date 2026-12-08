"""Cold TRAIN-end restore, sealed heads, new suffix, then one target evaluation."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
for directory in (HERE, HERE.parent / "typed_backend", HERE.parent / "event_continuation"):
    sys.path.insert(0, str(directory))
from capsule_backend import source_module
from capsule_types import file_digest, target_tick
from event_backend import EventContinuationBackend
from event_stream import EventStreamV1, PERIOD_NS
from observation import SEEDS, TRAIN_END, FUTURE_END, inputs, snapshot
from prepare_train import TEACHER_SHA, write
from evaluation import compare


def checked(folder):
    manifest = json.loads((folder / "MANIFEST.json").read_text())
    for name, expected in manifest.items():
        path = folder / name
        if not path.resolve().is_relative_to(folder.resolve()) or file_digest(path) != expected:
            raise ValueError("sealed_input_artifact:" + name)
    return manifest


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (args.training.parent.parent / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifacts_present_do_not_merge")
    train_manifest = checked(args.training)
    heads = args.analysis / "heads"
    checked(heads)
    seal = json.loads((heads / "HEAD_SEAL.json").read_text())
    if (seal["head_artifact_sha256"] != file_digest(heads / "HEADS.npz") or
            seal["fixed_projection_file_sha256"] != train_manifest["FIXED_PROJECTION.npy"] or
            seal["source_manifest_sha256"] != file_digest(args.training / "MANIFEST.json") or
            seal["source_input_seal_sha256"] != train_manifest["INPUT_SEAL.json"] or seal["future_exposed"]):
        raise ValueError("sealed_head_TRAIN_binding")
    for name, expected in seal["source_sha256"].items():
        if file_digest(HERE / name) != expected:
            raise ValueError("frozen_predictive_rule_changed:" + name)
    fit_process = json.loads((args.analysis / "heads.EXECUTION.json").read_text())
    if fit_process["exit_code"] != 0 or fit_process["pid"] == os.getpid():
        raise ValueError("fresh_process_after_complete_head_seal_required")
    with (args.analysis / "FUTURE_EVALUATION_ONCE.json").open("x") as claim:
        json.dump({"head_seal_sha256": file_digest(heads / "HEAD_SEAL.json"),
                   "evaluation_source_sha256": file_digest(Path(__file__)), "pid": os.getpid()}, claim)
        claim.flush()
        os.fsync(claim.fileno())
    directory = os.open(args.analysis, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    arrays, records, streams, roster = {}, [], {}, []
    with np.load(heads / "HEADS.npz", allow_pickle=False) as data:
        projection = data["fixed_projection"].copy()
        if not np.array_equal(projection, np.load(args.training / "FIXED_PROJECTION.npy", allow_pickle=False)):
            raise ValueError("fixed_observer_bytes_changed")
        for seed in SEEDS:
            train_name = f"TRAIN-{seed}.events"
            train = EventStreamV1.from_bytes((args.training / train_name).read_bytes(), train_manifest[train_name])
            raw = inputs(train.raw(), seed, FUTURE_END)
            stream = EventStreamV1.from_array(train.episode, train.members, raw)
            if stream.prefix(TRAIN_END) != train.prefix(TRAIN_END):
                raise ValueError("new_suffix_changed_consumed_history")
            streams[seed] = stream
            (args.output / f"FUTURE-{seed}.events").write_bytes(stream.to_bytes())
            state = args.training / f"state-{seed}"
            backend = EventContinuationBackend()
            expected = seal["source_state_checkpoints"][str(seed)]
            backend.restore_event(args.source_root, state / "capsule", state / "ANCHOR.json", expected)
            backend.history.admit(expected["manifest_sha256"], stream, TRAIN_END * PERIOD_NS, FUTURE_END * PERIOD_NS)
            contexts = []
            for engine in backend.backend.engines:
                model = "__".join(engine.meta["id"].split("__")[:2])
                prefix = f"{seed}__{model}"
                if engine.meta["dt"] == .025:
                    roster.append((seed, model, data[prefix + "__output_scale"].copy()))
                captured, observations = {}, []
                started = time.perf_counter()
                for frame in range(TRAIN_END, FUTURE_END):
                    read = engine.advance(raw, target_tick(dict(engine.meta, tick=engine.tick), (frame + 1) * PERIOD_NS))
                    values, receipt = snapshot(engine, read, projection)
                    for arm in ("legacy", "fixed"):
                        key = prefix + "__" + arm
                        values[arm + "_prediction"] = ((values[arm] / data[key + "__scale"]) @
                                                       data[key + "__weights"] * data[prefix + "__output_scale"])
                    for name, value in values.items():
                        captured.setdefault(name, []).append(value)
                    observations.append(receipt)
                elapsed = time.perf_counter() - started
                key = f"{seed}__{engine.meta['id']}"
                for name, value in captured.items():
                    arrays[key + "__" + name] = np.asarray(value)
                contexts.append({"id": engine.meta["id"], "backend": engine.backend,
                    "state_steps": engine.steps, "kernel_calls": engine.kernel_calls,
                    "kernel_seconds": engine.kernel_seconds, "wall_including_reads_and_predictions_seconds": elapsed,
                    "new_observer_seconds": sum(x["seconds"] for x in observations),
                    "exported_observation_bytes": sum(x["exported_array_bytes"] for x in observations),
                    "new_head_prediction_matmuls": 2 * len(observations),
                    "new_head_prediction_scalar_values": 2 * len(observations) * len(stream.members) * 4,
                    "legacy_reconstruction_maximum": max(x["nested_observable_maximum"] for x in observations)})
            backend.backend.time_ns = FUTURE_END * PERIOD_NS
            backend.stream = stream
            final = args.output / f"state-{seed}"
            final.mkdir()
            checkpoint = backend.save(final, stream)
            records.append({"seed": seed, "contexts": contexts, "cost": backend.cost(),
                            "final_full_checkpoint": checkpoint})
    np.savez_compressed(args.output / "PREDICTIONS.npz", **arrays)
    write(args.output / "PREDICTION_SEAL.json", {
        "head_seal_sha256": file_digest(heads / "HEAD_SEAL.json"),
        "predictions_sha256": file_digest(args.output / "PREDICTIONS.npz"),
        "future_labels_generated": False, "evaluation_pid": os.getpid(), "fit_pid": fit_process["pid"],
        "source_sha256": {p.name: file_digest(p) for p in HERE.glob("*.py")}})
    teacher_path = args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/dynamic_development/task_family.py"
    if file_digest(teacher_path) != TEACHER_SHA:
        raise ValueError("independent_teacher_source")
    teacher = source_module("observability_future_independent_teacher", teacher_path)
    labels = {}
    for seed, stream in streams.items():
        started = time.perf_counter()
        times = tuple((frame + 1) * .025 for frame in range(TRAIN_END, FUTURE_END))
        a, b = teacher.targets(stream.raw(), times, 10), teacher.targets(stream.raw(), times, 20)
        target = np.concatenate([a[n] for n in teacher.FAMILIES], axis=-1)
        precise = np.concatenate([b[n] for n in teacher.FAMILIES], axis=-1)
        maximum = float(abs(target - precise).max())
        if maximum > 1e-9:
            raise ArithmeticError("independent_future_label_discretization")
        labels[f"{seed}__target_10"], labels[f"{seed}__target_20"] = target, precise
        next(r for r in records if r["seed"] == seed).update(teacher_seconds=time.perf_counter() - started,
                                                            teacher_reference_error=maximum)
    rows = compare(arrays, labels, roster)
    np.savez_compressed(args.output / "TARGETS.npz", **labels)
    h_rows = [r for r in rows if r["model"].endswith("__hcsn")]
    result = {"schema": "hepta.cold-full-state-observability-future.v1", "rows": rows, "records": records,
        "h_contexts_passing": sum(r["fixed_state_observation_gate"] for r in h_rows), "h_contexts": len(h_rows),
        "all_h_observability_gate": all(r["fixed_state_observation_gate"] for r in h_rows),
        "pid": os.getpid(), "fit_pid": fit_process["pid"], "new_fits": 0, "future_evaluation_passes": 1,
        "original_retention": "NOT_ASSESSED", "authority": "UNANCHORED", "adoption": "HOLD",
        "prior_unknown_job": "1a254f84d60-e37d-1b714", "prior_unknown_cost": "UNKNOWN",
        "old_clock_observed": 5, "old_clock_unknown": 1, "old_unknown_recomputed": False,
        "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): file_digest(p)
          for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps({k: result[k] for k in ("rows", "h_contexts_passing", "h_contexts", "pid", "fit_pid", "seconds")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "analysis", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
