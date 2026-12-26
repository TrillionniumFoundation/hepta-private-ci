"""Frozen state oracles/timing boundaries with an explicit v2 factory."""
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

for name in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sources import load, require, sha


def save(args, report):
    (args.output / "results.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main(args):
    require(__debug__, "qualification must not run under Python -O")
    require(not args.output.exists(), "create-only output directory")
    args.output.mkdir(parents=True)
    cpu, wall = time.process_time_ns(), time.perf_counter_ns()
    report = dict(schema="hepta-r18-vector-v2-v1", mode=args.mode, complete=False, runs=[])
    try:
        manifest_path = HERE / "FROZEN_IMPLEMENTATION.json"
        manifest = json.loads(manifest_path.read_text())
        expected = {"PROTOCOL.md", "PROTOCOL_FREEZE.json", "vector_state.py", "run_vector.py",
                    "../PROTOCOL.md", "../PROTOCOL_FREEZE.json", "../sparse_state.py", "../sources.py",
                    "../verify.py", "../run.py", "../FROZEN_IMPLEMENTATION.json"}
        require(set(manifest["files"]) == expected, "v2 implementation manifest files")
        for name, digest in manifest["files"].items():
            require(sha(HERE / name) == digest, "v2 source identity: " + name)
        report["implementation_manifest_sha256"] = sha(manifest_path)
        before = time.process_time_ns()
        loaded, _ = load(args.fast, args.direct)
        _, _, _, _, _, xi, labels, baseline, restoration = loaded
        report["source_verification_and_load_cpu_ns"] = time.process_time_ns() - before
        import numpy as np
        from fast_guard import IntegerRidgeState as DenseState
        from references import import_checked
        from vector_state import VectorSparseState
        import verify
        verify.STATES = (DenseState, VectorSparseState)
        timer = import_checked("r18_v1_timing_boundary", HERE.parent / "run.py")
        report["metadata"] = dict(python=platform.python_version(), platform=platform.platform(),
            numpy=np.__version__, restoration=restoration,
            dataset_sha256=sha(args.fast / "inputs/cases.npz"),
            state_factories=[cls.__module__ + "." + cls.__name__ for cls in verify.STATES],
            adaptive_to_retained_v1_observations=True, pair_entry_limit=262144,
            pair_grid_bytes_cap=262144 * np.dtype(np.intp).itemsize,
            pair_mask_bytes_cap=262144, selected_pair_bytes_cap=262144 * np.dtype(np.intp).itemsize,
            additional_padded_support_validity_and_index_arrays=True,
            cap_is_not_total_process_memory=True)
        if args.mode == "verify":
            report["small"] = verify.small_checks()
            report["rejections"] = verify.rejection_checks()
            save(args, report)
            print(json.dumps(dict(small_passed=True, small=report["small"])), flush=True)
            report["panel"] = verify.panel_checks(xi, labels, baseline)
            print(json.dumps(dict(panel_passed=True, versions=[(r["width"], r["events"]) for r in report["panel"]])), flush=True)
        else:
            classes = dict(DENSE=DenseState, VECTOR=VectorSparseState)
            rng = random.Random(18024)
            report.update(order_seed=18024, repeats=3, event_preparation_cpu_ns={}, summary={})
            for width in (1, 8, 64, 256, 65_536):
                before = time.process_time_ns()
                events = list(baseline["stream"](width))
                report["event_preparation_cpu_ns"][str(width)] = time.process_time_ns() - before
                for repeat in range(3):
                    arms = list(classes)
                    rng.shuffle(arms)
                    for arm in arms:
                        before = time.process_time_ns()
                        result = timer.state_run(classes[arm], events, xi, labels)
                        result.update(arm=arm, width=width, repeat=repeat,
                                      outer_run_and_diagnostic_cpu_ns=time.process_time_ns() - before)
                        report["runs"].append(result)
                        save(args, report)
                        print(json.dumps(dict(width=width, repeat=repeat, arm=arm, cpu_ns=result["cpu_ns"])), flush=True)
                    require(report["runs"][-1]["boundary_digest"] == report["runs"][-2]["boundary_digest"], "timed state boundary mismatch")
                selected = [r for r in report["runs"] if r["width"] == width]
                medians = {arm: statistics.median(r["cpu_ns"] for r in selected if r["arm"] == arm) for arm in classes}
                pairs = [{arm: next(r["cpu_ns"] for r in selected if r["arm"] == arm and r["repeat"] == i)
                          for arm in classes} for i in range(3)]
                report["summary"][str(width)] = dict(cpu_median_ns=medians,
                    ratio_of_medians_dense_over_vector=medians["DENSE"] / medians["VECTOR"],
                    paired_dense_over_vector=[p["DENSE"] / p["VECTOR"] for p in pairs])
        report["complete"] = True
    except BaseException:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["entrypoint_cpu_ns"] = time.process_time_ns() - cpu
        report["entrypoint_wall_ns"] = time.perf_counter_ns() - wall
        save(args, report)
        print(json.dumps(dict(complete=report["complete"], mode=args.mode, output=str(args.output))), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("verify", "state"), default="verify")
    main(parser.parse_args())
