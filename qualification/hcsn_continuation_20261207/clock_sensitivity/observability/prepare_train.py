"""First exposure of new TRAIN prefixes; retain every native fast-state coordinate."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
for directory in (HERE, HERE.parent / "typed_backend", HERE.parent / "event_continuation"):
    sys.path.insert(0, str(directory))
from capsule_backend import source_module
from capsule_types import CapsuleIdentity, file_digest, target_tick
from event_backend import EventContinuationBackend
from event_stream import EventStreamV1, PERIOD_NS, canonical, sha
from observation import SEEDS, TRAIN_END, inputs, fixed_projection, snapshot

ORIGIN_MANIFEST = "910c965c03a231921e319efd5eb4333b7d67492eb317111e5141ebd329b75c56"
ORIGIN_ANCHOR = "c818150a6a6f30e5f8facee7bdfd399bec0e4e57e9e09c59fd9984ed8cf4d40d"
TEACHER_SHA = "b14490c3873e1b5710214ab1abf681c61bad00f536338be1a7fbd7e1f3efd912"


def write(path, value):
    path.write_bytes(canonical(value) + b"\n")


def run(args):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    origin = args.original / "structural_migration_v1_retry/results/base"
    event_path = args.original / "cold_dynamics_v1_retry/prepared/EVENTS.npz"
    for path, expected in ((origin / "ANCHOR.json", ORIGIN_ANCHOR),
                           (origin / "capsule/MANIFEST.json", ORIGIN_MANIFEST)):
        if file_digest(path) != expected:
            raise ValueError("immutable_original_checkpoint")
    anchor = json.loads((origin / "ANCHOR.json").read_text())
    identity = CapsuleIdentity.from_verified(origin / "capsule", origin / "ANCHOR.json", anchor).record()
    with np.load(event_path, allow_pickle=False) as data:
        original = data["raw"].copy()
    teacher_path = args.source_root / "qualification/hcsn_continuation_20261207/clock_sensitivity/dynamic_development/task_family.py"
    if file_digest(teacher_path) != TEACHER_SHA:
        raise ValueError("independent_teacher_source")
    teacher = source_module("observation_independent_teacher", teacher_path)
    projection, qr_seconds = fixed_projection()
    arrays = {"fixed_projection": projection}
    np.save(args.output / "FIXED_PROJECTION.npy", projection, allow_pickle=False)
    members = tuple(f"original-900101-row-{i}" for i in range(4))
    streams = {}
    for seed in SEEDS:
        episode = sha(b"hepta.observability.v1" + str(seed).encode() + bytes.fromhex(ORIGIN_MANIFEST))
        stream = EventStreamV1.from_array(episode, members, inputs(original, seed, TRAIN_END))
        (args.output / f"TRAIN-{seed}.events").write_bytes(stream.to_bytes())
        streams[seed] = stream
    write(args.output / "INPUT_SEAL.json", {
        "source_commit": args.source_commit, "protocol_sha256": file_digest(HERE / "PROTOCOL.md"),
        "source_sha256": {p.name: file_digest(p) for p in HERE.glob("*.py")},
        "original_identity": identity, "fixed_projection_sha256": file_digest(args.output / "FIXED_PROJECTION.npy"),
        "input_sha256": {p.name: file_digest(p) for p in args.output.glob("*.events")},
        "train_frames": [40, TRAIN_END], "future_generated": False})
    records = []
    for seed, stream in streams.items():
        raw = stream.raw()
        times = tuple((frame + 1) * .025 for frame in range(40, TRAIN_END))
        started = time.perf_counter()
        reference, precise = teacher.targets(raw, times, 10), teacher.targets(raw, times, 20)
        target = np.concatenate([reference[n] for n in teacher.FAMILIES], axis=-1)
        check = np.concatenate([precise[n] for n in teacher.FAMILIES], axis=-1)
        discrepancy = float(abs(target - check).max())
        if discrepancy > 1e-9:
            raise ArithmeticError("independent_label_discretization")
        teacher_seconds = time.perf_counter() - started
        arrays[f"{seed}__target_10"], arrays[f"{seed}__target_20"] = target, check
        backend = EventContinuationBackend()
        backend.restore_origin(args.source_root, origin / "capsule", origin / "ANCHOR.json", identity,
                               event_path, stream.episode, stream.members)
        backend.history.admit(identity["manifest_sha256"], stream, 40 * PERIOD_NS, TRAIN_END * PERIOD_NS)
        contexts = []
        for engine in backend.backend.engines:
            values, observations = {}, []
            start_steps, start_kernel = engine.steps, engine.kernel_calls
            started = time.perf_counter()
            for frame in range(40, TRAIN_END):
                read = engine.advance(raw, target_tick(dict(engine.meta, tick=engine.tick), (frame + 1) * PERIOD_NS))
                captured, receipt = snapshot(engine, read, projection)
                for name, value in captured.items():
                    values.setdefault(name, []).append(value)
                observations.append(receipt)
            wall_seconds = time.perf_counter() - started
            key = f"{seed}__{engine.meta['id']}"
            for name, value in values.items():
                arrays[key + "__" + name] = np.asarray(value)
            arrays[key + "__output_scale"] = engine.a["head.output_scale"].copy()
            contexts.append({"id": engine.meta["id"], "backend": engine.backend,
                "dt": engine.meta["dt"], "state_steps": engine.steps - start_steps,
                "kernel_calls": engine.kernel_calls - start_kernel, "kernel_seconds": engine.kernel_seconds,
                "wall_including_native_reads_seconds": wall_seconds,
                "new_observer_seconds": sum(x["seconds"] for x in observations),
                "exported_array_bytes": sum(x["exported_array_bytes"] for x in observations),
                "maximum_legacy_reconstruction_error": max(x["nested_observable_maximum"] for x in observations),
                "observer_dimension_receipt": {k: v for k, v in observations[0].items()
                    if k not in ("seconds", "exported_array_bytes", "nested_observable_maximum")},
                "physical_samples": len(observations), "member_count": len(members)})
        backend.backend.time_ns = TRAIN_END * PERIOD_NS
        backend.stream = stream
        final = args.output / f"state-{seed}"
        final.mkdir()
        checkpoint = backend.save(final, stream)
        records.append({"seed": seed, "teacher_seconds": teacher_seconds,
                        "teacher_reference_error": discrepancy, "contexts": contexts,
                        "cost": backend.cost(), "train_end_full_checkpoint": checkpoint})
    np.savez_compressed(args.output / "TRAIN.npz", **arrays)
    result = {"schema": "hepta.complete-state-observability-train.v1", "source_commit": args.source_commit,
        "records": records, "fixed_qr_count": 1, "fixed_qr_seconds": qr_seconds,
        "fitted_projection_parameters": 0, "fixed_projection_constants": 84,
        "new_head_fits": 0, "new_diagnostic_oracle_projections": 0, "future_generated": False,
        "array_count": len(arrays), "uncompressed_bytes": sum(a.nbytes for a in arrays.values()),
        "seconds": time.perf_counter() - began, "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "old_clock_observed": 5, "old_clock_unknown": 1, "old_unknown_recomputed": False,
        "authority": "UNANCHORED", "hcsn_utility": "HOLD"}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): file_digest(p)
          for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("original", "source-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    run(parser.parse_args())
