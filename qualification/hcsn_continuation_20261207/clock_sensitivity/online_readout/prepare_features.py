"""Fresh post-prefix events and labels; one encoder cache shared by all learners."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "event_continuation"))
sys.path.insert(0, str(HERE.parent / "typed_backend"))
from capsule_backend import source_module
from capsule_types import CapsuleIdentity, file_digest, target_tick
from event_backend import EventContinuationBackend
from event_stream import EventStreamV1, PERIOD_NS, canonical, sha
from online_rule import basis
from train_rank import PINS

CONTINUATIONS = (920811, 920813)
ORIGIN_MANIFEST = "910c965c03a231921e319efd5eb4333b7d67492eb317111e5141ebd329b75c56"
ORIGIN_ANCHOR = "c818150a6a6f30e5f8facee7bdfd399bec0e4e57e9e09c59fd9984ed8cf4d40d"
ALIGNMENT_MANIFEST = "1a7ba3878ed496cb0a975b5d1547420fe020152d29269146f71e19658e8aa7e8"
TEACHER_SHA = "b14490c3873e1b5710214ab1abf681c61bad00f536338be1a7fbd7e1f3efd912"


def write(path, value):
    path.write_bytes(canonical(value) + b"\n")


def inputs(original, seed):
    raw = np.zeros((4, 168, 5), dtype=np.float64)
    raw[:, :40] = original[:, :40]
    rng = np.random.default_rng(seed)
    for block in range(16):
        for member in range(4):
            channel = 2 * int(rng.integers(0, 2))
            value = float(rng.uniform(-1, 1))
            start = 40 + block * 8
            raw[member, start:start + 3, channel] = value
            raw[member, start:start + 3, channel + 1] = 1.
    return raw


def retained(training, alignment, arrays):
    for name, expected in PINS.items():
        if file_digest(training / name) != expected:
            raise ValueError("original_training_pin:" + name)
    if file_digest(alignment / "MANIFEST.json") != ALIGNMENT_MANIFEST:
        raise ValueError("original_alignment_manifest")
    manifest = json.loads((alignment / "MANIFEST.json").read_text())
    if file_digest(alignment / "training_arrays.npz") != manifest["training_arrays.npz"]:
        raise ValueError("original_label_cache")
    records = json.loads((training / "RESULTS.json").read_text())["records"]
    times = []
    with np.load(training / "heads.npz", allow_pickle=False) as heads, np.load(
            training / "learning_arrays.npz", allow_pickle=False) as cached, np.load(
            alignment / "training_arrays.npz", allow_pickle=False) as labels:
        for record in records:
            if record["arm"] not in ("hcsn", "ordinary_linear"):
                continue
            key = f"{record['seed']}__{record['arm']}"
            tag = "iteration0_axis0"
            for iteration in record["iterations"]:
                for trial in iteration["trials"]:
                    if trial["accepted"]:
                        tag = f"iteration{iteration['iteration']}_step{trial['step']}"
            scale, output_scale = heads[key + "__scale"], heads[key + "__output_scale"]
            for phase in ("train", "validation"):
                feature = cached[key + "__" + tag + "__" + phase + "_feature"]
                arrays[key + "__old_" + phase + "_x"] = feature / scale
                arrays[key + "__old_" + phase + "_y"] = labels[phase + "_target"] / output_scale
            u, singular, elapsed = basis(arrays[key + "__old_train_x"])
            arrays[key + "__initial_basis"] = u
            arrays[key + "__train_singular_values"] = singular
            arrays[key + "__initial_weight"] = heads[key + "__learned_weights"].copy()
            arrays[key + "__scale"] = scale.copy()
            arrays[key + "__output_scale"] = output_scale.copy()
            times.append({"model": key, "svd_seconds": elapsed, "selected_train_tag": tag})
    return times, manifest["training_arrays.npz"]


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    origin = args.original / "structural_migration_v1_retry/results/base"
    events = args.original / "cold_dynamics_v1_retry/prepared/EVENTS.npz"
    for path, expected in ((origin / "ANCHOR.json", ORIGIN_ANCHOR),
                           (origin / "capsule/MANIFEST.json", ORIGIN_MANIFEST)):
        if file_digest(path) != expected:
            raise ValueError("original_complete_state_pin")
    anchor = json.loads((origin / "ANCHOR.json").read_text())
    identity = CapsuleIdentity.from_verified(origin / "capsule", origin / "ANCHOR.json", anchor).record()
    members = tuple(f"original-900101-row-{i}" for i in range(4))
    with np.load(events, allow_pickle=False) as data:
        original = data["raw"]
    streams = {}
    for seed in CONTINUATIONS:
        episode = sha(b"hepta.online-readout-continuation.v1" + str(seed).encode() + bytes.fromhex(ORIGIN_MANIFEST))
        stream = EventStreamV1.from_array(episode, members, inputs(original, seed))
        path = args.output / f"INPUT-{seed}.events"
        path.write_bytes(stream.to_bytes())
        streams[seed] = stream
    source = {p.name: file_digest(p) for p in sorted(HERE.glob("*.py"))}
    source["LEARNING_PROTOCOL.md"] = file_digest(HERE / "LEARNING_PROTOCOL.md")
    write(args.output / "INPUT_SEAL.json", {"source_commit": args.source_commit, "source_sha256": source,
          "original_identity": identity, "continuation_seeds": CONTINUATIONS,
          "full_inputs": {p.name: file_digest(p) for p in args.output.glob("*.events")},
          "learning_frames": [40, 104], "future_frames": [104, 168], "independent_new_populations": 0,
          "new_postprefix_streams": 2, "old_unknown_recomputed": False})
    teacher_path = args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/dynamic_development/task_family.py"
    if file_digest(teacher_path) != TEACHER_SHA:
        raise ValueError("teacher_definition_changed")
    teacher = source_module("online_original_teacher", teacher_path)
    arrays = {}
    svd, label_sha = retained(args.original / "feedback_learning_v1/training",
                              args.original / "response_alignment_v1_retry/training", arrays)
    records = []
    for seed, stream in streams.items():
        raw = stream.raw()
        started = time.perf_counter()
        times = tuple((frame + 1) * .025 for frame in range(40, 168))
        targets = teacher.targets(raw, times, 10)
        check = teacher.targets(raw, times, 20)
        y = np.concatenate([targets[n] for n in teacher.FAMILIES], axis=-1)
        precise = np.concatenate([check[n] for n in teacher.FAMILIES], axis=-1)
        mismatch = float(abs(y - precise).max())
        teacher_seconds = time.perf_counter() - started
        arrays[f"{seed}__teacher_10"] = y
        arrays[f"{seed}__teacher_20"] = precise
        if mismatch > 1e-9:
            raise ArithmeticError("new_label_reference_not_converged")
        backend = EventContinuationBackend()
        backend.restore_origin(args.source_root, origin / "capsule", origin / "ANCHOR.json", identity,
                               events, stream.episode, stream.members)
        backend.history.admit(identity["manifest_sha256"], stream, 40 * PERIOD_NS, 168 * PERIOD_NS)
        per_model = {}
        started = time.perf_counter()
        for engine in backend.backend.engines:
            key = "__".join(engine.meta["id"].split("__")[:2])
            for name, original_name in (("head.weights", "initial_weight"), ("head.scale", "scale"), ("head.output_scale", "output_scale")):
                if not np.array_equal(engine.a[name], arrays[key + "__" + original_name]):
                    raise ArithmeticError("initial_readout_not_original:" + engine.meta["id"])
            feature = []
            for frame in range(40, 168):
                value = engine.advance(raw, target_tick(dict(engine.meta, tick=engine.tick), (frame + 1) * PERIOD_NS))
                feature.append(value["feature"] / engine.a["head.scale"])
            per_model.setdefault(key, []).append((engine.meta["dt"], np.asarray(feature)))
        encoder_seconds = time.perf_counter() - started
        for key, views in per_model.items():
            views.sort(reverse=True, key=lambda v: v[0])
            if [dt for dt, _ in views] != [.025, .0125]:
                raise ValueError("paired_physical_resolution_roster")
            arrays[f"{seed}__{key}__x"] = np.asarray([x for _, x in views])
            arrays[f"{seed}__{key}__y"] = y / arrays[key + "__output_scale"]
        backend.backend.time_ns = 168 * PERIOD_NS
        backend.stream = stream
        full_state = args.output / f"state-{seed}"
        full_state.mkdir()
        checkpoint = backend.save(full_state, stream)
        records.append({"seed": seed, "teacher_seconds": teacher_seconds, "teacher_maximum_error": mismatch,
                        "encoder_including_reads_seconds": encoder_seconds, "cost": backend.cost(),
                        "final_complete_checkpoint": checkpoint})
    np.savez_compressed(args.output / "FEATURES.npz", **arrays)
    result = {"schema": "hepta.new-event-online-features.v1", "source_commit": args.source_commit,
              "records": records, "initial_train_svd": svd, "train_svd_count": len(svd),
              "original_training_pins": PINS, "original_labels_sha256": label_sha,
              "array_count": len(arrays), "uncompressed_array_bytes": sum(a.nbytes for a in arrays.values()),
              "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "new_postprefix_streams": 2, "new_population_parameters": 0, "label_updates": 0,
              "authority": "UNANCHORED", "hcsn_utility": "HOLD", "old_clock_observed": 5, "old_clock_unknown": 1}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): file_digest(p)
          for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps({k: result[k] for k in ("records", "train_svd_count", "array_count", "seconds")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("original", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    run(parser.parse_args())
