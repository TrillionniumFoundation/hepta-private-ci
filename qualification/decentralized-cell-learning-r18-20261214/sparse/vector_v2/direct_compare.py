"""Frozen full Direct path, changing only the dense/vector state factory."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys
import time
import traceback

THREADS = ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
for name in THREADS:
    os.environ[name] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sources import load, require, sha


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def identities():
    freeze = HERE / "DIRECT_FROZEN.json"
    outer = json.loads(freeze.read_text())
    expected = {"DIRECT_PROTOCOL.md", "DIRECT_PROTOCOL_FREEZE.json", "direct_compare.py", "FROZEN_IMPLEMENTATION.json"}
    require(set(outer["files"]) == expected, "Direct comparison manifest files")
    for name, digest in outer["files"].items():
        require(sha(HERE / name) == digest, "Direct comparison identity: " + name)
    nested = json.loads((HERE / "FROZEN_IMPLEMENTATION.json").read_text())
    expected = {"PROTOCOL.md", "PROTOCOL_FREEZE.json", "vector_state.py", "run_vector.py",
                "../PROTOCOL.md", "../PROTOCOL_FREEZE.json", "../sparse_state.py", "../sources.py",
                "../verify.py", "../run.py", "../FROZEN_IMPLEMENTATION.json"}
    require(set(nested["files"]) == expected, "v2 implementation manifest files")
    for name, digest in nested["files"].items():
        require(sha(HERE / name) == digest, "v2 implementation identity: " + name)
    return dict(direct_comparison_manifest_sha256=sha(freeze),
                implementation_manifest_sha256=sha(HERE / "FROZEN_IMPLEMENTATION.json"),
                prior_observations=outer["prior_observations"])


def comparison(runs, field):
    def value(row):
        return row["cost_ns"][field] if field == "integer_state_update_ns" else row[field]
    medians = {arm: statistics.median(value(r) for r in runs if r["arm"] == arm) for arm in ("DENSE", "VECTOR")}
    pairs = [{arm: next(value(r) for r in runs if r["arm"] == arm and r["repeat"] == i)
              for arm in medians} for i in range(3)]
    return dict(median_ns=medians, ratio_of_medians_dense_over_vector=medians["DENSE"] / medians["VECTOR"],
                paired_dense_over_vector=[p["DENSE"] / p["VECTOR"] for p in pairs])


def main(args):
    require(__debug__, "qualification must not run under Python -O")
    require(not args.output.exists(), "create-only output directory")
    args.output.mkdir(parents=True)
    cpu, wall = time.process_time_ns(), time.perf_counter_ns()
    result = dict(schema="hepta-r18-vector-direct-v1", complete=False, runs=[], summary={},
                  order_seed=18022, repeats=3, event_preparation_cpu_ns={},
                  scope="same exposed historical numerical consumer; no production adoption or utility claim")
    try:
        result.update(identities())
        before = time.process_time_ns()
        loaded, direct = load(args.fast, args.direct)
        _, _, expected, _, _, xi, labels, baseline, restoration = loaded
        result["source_verification_and_load_cpu_ns"] = time.process_time_ns() - before
        import numpy as np
        import scipy
        from fast_guard import IntegerRidgeState as DenseState
        from vector_state import VectorSparseState
        classes = dict(DENSE=DenseState, VECTOR=VectorSparseState)
        result["metadata"] = dict(python=platform.python_version(), platform=platform.platform(),
            numpy=np.__version__, scipy=scipy.__version__, restoration=restoration,
            dataset_sha256=sha(args.fast / "inputs/cases.npz"), direct_source_sha256=sha(args.direct / "direct_guard.py"),
            state_factories={key: cls.__module__ + "." + cls.__name__ for key, cls in classes.items()},
            thread_limits={name: os.environ[name] for name in THREADS},
            adaptive_to_preceding_state_observations=True)
        rng = random.Random(18022)
        for width in (8, 256):
            before = time.process_time_ns()
            events = list(baseline["stream"](width))
            result["event_preparation_cpu_ns"][str(width)] = time.process_time_ns() - before
            with np.load(expected / f"predictions-{width}-q24_exact.npz", allow_pickle=False) as data:
                frozen = {key: data[key].copy() for key in ("predictions", "proposals", "statuses")}
            for repeat in range(3):
                arms = list(classes)
                rng.shuffle(arms)
                for arm in arms:
                    identity = f"w{width}-{arm}-r{repeat}"
                    before_cpu, before_wall = time.process_time_ns(), time.perf_counter_ns()
                    direct.IntegerRidgeState = classes[arm]
                    try:
                        report, predictions, proposals, statuses = direct.direct_run(events, xi, labels, baseline)
                    finally:
                        direct.IntegerRidgeState = DenseState
                    arrays = dict(predictions=predictions, proposals=proposals, statuses=statuses)
                    require(all(np.array_equal(value, frozen[key]) for key, value in arrays.items()), "Direct changed frozen decisions")
                    path = args.output / (identity + ".npz")
                    np.savez_compressed(path, **arrays)
                    report.update(identity=identity, arm=arm, width=width, repeat=repeat,
                        archive_sha256=sha(path), frozen_arrays_equal=True,
                        abstention_ids=[np.flatnonzero(predictions[p] < 0).tolist() for p in (0, 1)],
                        outer_run_and_diagnostic_cpu_ns=time.process_time_ns() - before_cpu,
                        outer_run_and_diagnostic_wall_ns=time.perf_counter_ns() - before_wall)
                    result["runs"].append(report)
                    save(args.output / "results.json", result)
                    print(json.dumps(dict(done=identity, cpu_ns=report["cpu_ns"])), flush=True)
            selected = [r for r in result["runs"] if r["width"] == width]
            result["summary"][str(width)] = {field: comparison(selected, field) for field in
                ("cpu_ns", "wall_ns", "integer_state_update_ns", "outer_run_and_diagnostic_cpu_ns", "outer_run_and_diagnostic_wall_ns")}
        require(len(result["runs"]) == 12, "complete predeclared run set")
        result["complete"] = True
    except BaseException:
        result["failure"] = traceback.format_exc()
        raise
    finally:
        result["entrypoint_cpu_ns"] = time.process_time_ns() - cpu
        result["entrypoint_wall_ns"] = time.perf_counter_ns() - wall
        save(args.output / "results.json", result)
        print(json.dumps(dict(complete=result["complete"], runs=len(result["runs"]))), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
