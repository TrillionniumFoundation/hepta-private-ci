"""One new cold continuation after all 168 TRAIN-only conditional readout fits."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
for directory in (HERE, HERE.parent, HERE.parent.parent / "typed_backend",
                  HERE.parent.parent / "event_continuation"):
    sys.path.insert(0, str(directory))
from fit import PINS, SEEDS, digest, write
MANIFEST = PINS["train"][1]
BASIS_MANIFEST = PINS["bases"][1]
OLD_HEAD_MANIFEST = PINS["old"][1]
from fresh_profile import SUFFIX_SEEDS, RUN_NAMESPACE, TRAIN_END, FUTURE_END, fresh_stream, history_negatives, compare
from capsule_backend import source_module
from capsule_types import target_tick
from event_backend import EventContinuationBackend
from event_stream import EventStreamV1, PERIOD_NS
from observation import snapshot
from prepare_train import TEACHER_SHA
from evaluation import score

HEAD_MANIFEST = "bd547e7f06f3602e97669cd7cdfe7f5d8d2fcbda2149131a544800d2b1bf35f1"


def checked(folder, expected):
    if digest(folder / "MANIFEST.json") != expected:
        raise ValueError("original_manifest_pin")
    manifest = json.loads((folder / "MANIFEST.json").read_text())
    for name, value in manifest.items():
        path = folder / name
        if not path.resolve().is_relative_to(folder.resolve()) or digest(path) != value:
            raise ValueError("complete_original_artifact:" + name)
    return manifest


def run(args, progress):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    progress["created"] = True
    if (args.training.parent.parent / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifacts_appeared")
    train_manifest = checked(args.training, MANIFEST)
    checked(args.bases, BASIS_MANIFEST)
    checked(args.old_heads, OLD_HEAD_MANIFEST)
    checked(args.heads, HEAD_MANIFEST)
    checked(args.old_pca_heads, PINS["old_pca"][1])
    seal = json.loads((args.heads / "HEAD_SEAL.json").read_text())
    old_seal = json.loads((args.old_pca_heads / "HEAD_SEAL.json").read_text())
    if (seal["source_manifests"] != {key: value[1] for key, value in PINS.items()} or
            seal["future_exposed"] or os.getpid() in
            (seal["fit_pid"], seal["basis_fit_pid"], seal["old_pca_fit_pid"]) or
            seal["heads_sha256"] != digest(args.heads / "CV_HEADS.npz") or
            seal["all_search_sha256"] != digest(args.heads / "ALL_FOLD_HEADS_AND_PREDICTIONS.npz") or
            seal["source_state_checkpoints"] != old_seal["source_state_checkpoints"] or
            old_seal["bases_sha256"] != digest(args.bases / "BASES.npz") or
            old_seal["head_artifact_sha256"] != digest(args.old_pca_heads / "PCA_HEADS.npz") or
            old_seal["old_head_artifact_sha256"] != digest(args.old_heads / "HEADS.npz")):
        raise ValueError("complete_cold_CV_and_all_original_artifacts")
    for name, expected in seal["source_sha256"].items():
        if digest(HERE / name) != expected:
            raise ValueError("frozen_CV_rule_changed:" + name)
    for name, expected in old_seal["original_rule_sha256"].items():
        if digest(args.original_rules / name) != expected:
            raise ValueError("original_training_rule_changed:" + name)
    if digest(HERE.parent / "observation.py") != old_seal["original_rule_sha256"]["observation.py"]:
        raise ValueError("native_observation_snapshot_rule_changed")
    write(args.heads.parent / "FRESH_FUTURE_ONCE.json", {
        "namespace": RUN_NAMESPACE, "head_manifest_sha256": HEAD_MANIFEST,
        "basis_manifest_sha256": BASIS_MANIFEST, "pid": os.getpid(),
        "protocol_sha256": digest(HERE / "PROTOCOL.md"),
        "evaluation_source_sha256": digest(Path(__file__)),
        "fresh_profile_sha256": digest(HERE / "fresh_profile.py")})
    directory = os.open(args.heads.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    arrays, records, streams, roster = {}, [], {}, []
    with np.load(args.old_heads / "HEADS.npz", allow_pickle=False) as old, np.load(
            args.bases / "BASES.npz", allow_pickle=False) as bases, np.load(
            args.heads / "CV_HEADS.npz", allow_pickle=False) as heads, np.load(
            args.old_pca_heads / "PCA_HEADS.npz", allow_pickle=False) as old_pca:
        projection = old["fixed_projection"]
        for seed in SEEDS:
            name = f"TRAIN-{seed}.events"
            train = EventStreamV1.from_bytes((args.training / name).read_bytes(), train_manifest[name])
            stream = fresh_stream(train, seed, EventStreamV1)
            streams[seed] = stream
            (args.output / f"FRESH-{seed}-{SUFFIX_SEEDS[seed]}.events").write_bytes(stream.to_bytes())
            state = args.training / f"state-{seed}"
            expected = seal["source_state_checkpoints"][str(seed)]
            backend = EventContinuationBackend()
            progress["backends"].append(backend)
            backend.restore_event(args.source_root, state / "capsule", state / "ANCHOR.json", expected)
            negatives = history_negatives(backend, stream, expected["manifest_sha256"], PERIOD_NS, EventStreamV1)
            backend.history.admit(expected["manifest_sha256"], stream, TRAIN_END * PERIOD_NS, FUTURE_END * PERIOD_NS)
            raw, contexts = stream.raw(), []
            for engine in backend.backend.engines:
                model = "__".join(engine.meta["id"].split("__")[:2])
                prefix = f"{seed}__{model}"
                output_scale = heads[prefix + "__output_scale"]
                if (not np.array_equal(output_scale, old[prefix + "__output_scale"]) or
                        not np.array_equal(output_scale, old_pca[prefix + "__output_scale"])):
                    raise ValueError("frozen_output_scale_changed")
                if engine.meta["dt"] == .025:
                    roster.append((seed, model, output_scale.copy()))
                captured, receipts = {}, []
                started = time.perf_counter()
                for frame in range(TRAIN_END, FUTURE_END):
                    read = engine.advance(raw, target_tick(dict(engine.meta, tick=engine.tick), (frame + 1) * PERIOD_NS))
                    values, receipt = snapshot(engine, read, projection)
                    fast = values["aligned"][:, :224].reshape(4, 8, 28)
                    pca_started = time.perf_counter()
                    projected = (fast @ bases[prefix + "__basis"]).reshape(4, 24)
                    values["pca"] = np.column_stack((projected, values["aligned"][:, -2:]))
                    receipt["pca_observer_seconds"] = time.perf_counter() - pca_started
                    for arm in ("legacy", "fixed"):
                        key = prefix + "__" + arm
                        values[arm + "_prediction"] = (values[arm] / old[key + "__scale"]) @ old[key + "__weights"] * output_scale
                    values["pca_prediction"] = (values["pca"] / old_pca[prefix + "__scale"]) @ old_pca[prefix + "__weights"] * output_scale
                    values["cv_prediction"] = (values["pca"] / heads[prefix + "__scale"]) @ heads[prefix + "__weights"] * output_scale
                    for name, value in values.items():
                        captured.setdefault(name, []).append(value)
                    receipts.append(receipt)
                for name, value in captured.items():
                    arrays[f"{seed}__{engine.meta['id']}__{name}"] = np.asarray(value)
                contexts.append({"id": engine.meta["id"], "backend": engine.backend,
                    "state_steps": engine.steps, "kernel_calls": engine.kernel_calls,
                    "kernel_seconds": engine.kernel_seconds,
                    "wall_including_observers_and_heads_seconds": time.perf_counter() - started,
                    "old_snapshot_observer_seconds": sum(r["seconds"] for r in receipts),
                    "pca_observer_seconds": sum(r["pca_observer_seconds"] for r in receipts),
                    "pca_projection_scalar_multiplies": len(receipts) * 4 * 8 * 28 * 3,
                    "new_head_prediction_matmuls": 4 * len(receipts),
                    "captured_array_bytes": sum(np.asarray(v).nbytes for v in captured.values()),
                    "legacy_reconstruction_maximum": max(r["nested_observable_maximum"] for r in receipts)})
            backend.backend.time_ns = FUTURE_END * PERIOD_NS
            backend.stream = stream
            final = args.output / f"state-{seed}"
            final.mkdir()
            checkpoint = backend.save(final, stream)
            records.append({"seed": seed, "new_suffix_seed": SUFFIX_SEEDS[seed],
                "namespace": RUN_NAMESPACE, "retained_episode": train.episode,
                "retained_prefix_sha256": train.prefix(TRAIN_END), "prefix_bytes_equal": True,
                "negative_history_cases": negatives, "contexts": contexts, "cost": backend.cost(),
                "parent_checkpoint": expected, "final_full_checkpoint": checkpoint})
    np.savez_compressed(args.output / "PREDICTIONS.npz", **arrays)
    with (args.output / "PREDICTIONS.npz").open("rb") as prediction_file:
        os.fsync(prediction_file.fileno())
    write(args.output / "PREDICTION_SEAL.json", {
        "predictions_sha256": digest(args.output / "PREDICTIONS.npz"),
        "head_manifest_sha256": HEAD_MANIFEST, "basis_manifest_sha256": BASIS_MANIFEST,
        "old_head_manifest_sha256": OLD_HEAD_MANIFEST, "old_pca_head_manifest_sha256": PINS["old_pca"][1],
        "future_labels_generated": False,
        "evaluation_pid": os.getpid(), "fit_pid": seal["fit_pid"], "basis_fit_pid": seal["basis_fit_pid"],
        "new_input_sha256": {p.name: digest(p) for p in args.output.glob("*.events")},
        "source_sha256": {p.name: digest(p) for p in HERE.glob("*.py")}})
    output_directory = os.open(args.output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(output_directory)
    finally:
        os.close(output_directory)
    teacher_path = args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/dynamic_development/task_family.py"
    if digest(teacher_path) != TEACHER_SHA:
        raise ValueError("original_independent_teacher_source")
    teacher = source_module("cv_fresh_independent_teacher", teacher_path)
    labels = {}
    for seed, stream in streams.items():
        started = time.perf_counter()
        times = tuple((frame + 1) * .025 for frame in range(TRAIN_END, FUTURE_END))
        a, b = teacher.targets(stream.raw(), times, 10), teacher.targets(stream.raw(), times, 20)
        target = np.concatenate([a[n] for n in teacher.FAMILIES], axis=-1)
        precise = np.concatenate([b[n] for n in teacher.FAMILIES], axis=-1)
        discrepancy = float(abs(target - precise).max())
        if discrepancy > 1e-9:
            raise ArithmeticError("independent_new_label_discretization")
        labels[f"{seed}__target_10"], labels[f"{seed}__target_20"] = target, precise
        next(r for r in records if r["seed"] == seed).update(
            teacher_seconds=time.perf_counter() - started, teacher_reference_error=discrepancy)
    rows = compare(arrays, labels, roster, score)
    np.savez_compressed(args.output / "TARGETS.npz", **labels)
    h = [r for r in rows if r["model"].endswith("__hcsn")]
    result = {"schema": "hepta.cold-cv-readout-new-future.v1", "namespace": RUN_NAMESPACE,
        "rows": rows, "records": records, "h_cv_improvement_passes": sum(r["cv_improvement_gate"] for r in h),
        "h_matched_backend_accuracy_passes": sum(r["matched_backend_accuracy_gate"] for r in h),
        "h_contexts": len(h), "new_fits": 0, "future_evaluation_passes": 1,
        "pid": os.getpid(), "head_fit_pid": seal["fit_pid"], "basis_fit_pid": seal["basis_fit_pid"],
        "old_capability_retention": "NOT_ASSESSED", "authority": "UNANCHORED", "adoption": "HOLD",
        "old_clock_observed": 5, "old_clock_unknown": 1, "old_unknown_recomputed": False,
        "original_unknown_execution_cost": "UNKNOWN", "seconds": time.perf_counter() - began,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): digest(p)
        for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps({k: result[k] for k in ("rows", "h_cv_improvement_passes",
        "h_matched_backend_accuracy_passes", "h_contexts", "pid", "seconds")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("training", "bases", "heads", "old-heads", "old-pca-heads", "original-rules", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    progress = {"created": False, "backends": []}
    try:
        run(args, progress)
    except BaseException as error:
        if progress["created"]:
            write(args.output / "FAILURE_COST.json", {"error": type(error).__name__, "message": str(error),
                "observed_cost": [b.cost() for b in progress["backends"]], "new_fits": 0,
                "pid": os.getpid(), "future_replay_authorized": False})
        raise
