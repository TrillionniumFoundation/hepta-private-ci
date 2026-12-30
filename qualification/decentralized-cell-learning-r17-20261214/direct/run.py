"""Offline same-state direct-candidate comparison; floating candidates are untrusted."""
import argparse
import hashlib
import importlib.util
import io
import contextlib
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys
import time
import traceback

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

HERE = Path(__file__).resolve().parent
FAST_MANIFEST = "aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def arguments():
    sibling = HERE.parent / "fast"
    if not sibling.exists():
        sibling = HERE.parent / "r17_fast"
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", type=Path, default=sibling)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    parser.add_argument("--mode", choices=["unit", "full"], default="full")
    return parser.parse_args()


def load(args):
    manifest_path = args.fast / "FROZEN_IMPLEMENTATION.json"
    if sha(manifest_path) != FAST_MANIFEST:
        raise ValueError("R17 frozen implementation manifest mismatch")
    manifest = json.loads(manifest_path.read_text())["files"]
    sources = ["PROTOCOL.md", "BACKEND_CLARIFICATION.md", "fast_guard.py", "fast_blas.py",
               "test_fast.py", "references.py", "run.py"]
    for name in sources:
        if sha(args.fast / name) != manifest[name]:
            raise ValueError("frozen R17 source mismatch: " + name)
    sys.path.insert(0, str(args.fast))
    from references import import_checked, load_references
    # Explicit module name avoids confusion with this runner, also named run.py.
    frozen_runner = import_checked("r17_frozen_runner", args.fast / "run.py")
    data, inherited, canonical, expected = frozen_runner.defaults()
    guard, replay, xi, labels, baseline, restoration = load_references(inherited, data, canonical)
    return manifest, inherited, expected, guard, replay, xi, labels, baseline, restoration


def main(args):
    if not __debug__:
        raise RuntimeError("verification must not run under Python -O")
    entry_cpu, entry_wall = time.process_time_ns(), time.perf_counter_ns()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest, inherited, expected, _, replay, xi, labels, baseline, restoration = load(args)
    import numpy as np
    import scipy
    import fast_guard as fast
    from direct_guard import direct_run
    from test_direct import validate
    runtime = io.StringIO()
    with contextlib.redirect_stdout(runtime):
        np.show_config()
        if hasattr(np, "show_runtime"):
            np.show_runtime()
    result = dict(metadata=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                               platform=platform.platform(), numpy_runtime=runtime.getvalue(),
                               fast_manifest_sha256=FAST_MANIFEST,
                               source_sha256={name: sha(HERE / name) for name in ["PROTOCOL.md", "run.py", "direct_guard.py", "test_direct.py"]},
                               restoration=restoration, dataset_sha256=manifest["inputs/cases.npz"],
                               random_order_seed=17018, widths=[8, 256], repeats=3,
                               scope="known development panel; exact certificate, no floating oracle"), runs=[], summary={})
    result["unit"] = validate(args.output / "unit_results.json", inherited)
    dump(args.output / "results.json", result)
    if args.mode == "unit":
        result["completed_mode"] = "unit"
        dump(args.output / "results.json", result)
        return
    frozen = {}
    for width in [8, 256]:
        path = expected / f"predictions-{width}-q24_exact.npz"
        if sha(path) != manifest["expected/" + path.name]:
            raise ValueError("frozen R16 array mismatch")
        with np.load(path, allow_pickle=False) as data:
            frozen[width] = {key: data[key].copy() for key in data.files}
    rng = random.Random(17018)
    for width in [8, 256]:
        events = list(baseline["stream"](width))
        for repeat in range(3):
            arms = ["RLS_A", "DIRECT_A", "FLOAT_RESOLVE"]
            rng.shuffle(arms)
            for arm in arms:
                identity = f"w{width}-{arm}-r{repeat}"
                print(json.dumps(dict(start=identity)), flush=True)
                fast.COUNTERS.clear()
                if arm == "FLOAT_RESOLVE":
                    wall = time.perf_counter_ns()
                    prediction, phases = baseline["run"](events, "resolve")
                    report = dict(cpu_ns=sum(phases), wall_ns=time.perf_counter_ns() - wall, phase_cpu_ns=phases,
                                  prediction_sha256=hashlib.sha256(prediction.tobytes()).hexdigest())
                    arrays = dict(predictions=prediction)
                    diagnostic = dict(float_historical_disagreements=int((prediction != frozen[width]["float_resolve"]).sum()))
                else:
                    if arm == "RLS_A":
                        replay.IntegerRidgeState = fast.IntegerRidgeState
                        report, prediction, proposals, statuses = replay.guard_run(events, "q24_exact", xi, labels, baseline)
                    else:
                        report, prediction, proposals, statuses = direct_run(events, xi, labels, baseline)
                    arrays = dict(predictions=prediction, proposals=proposals, statuses=statuses)
                    accepted = prediction >= 0
                    old_accepted = frozen[width]["predictions"] >= 0
                    contradiction = accepted & old_accepted & (prediction != frozen[width]["predictions"])
                    diagnostic = dict(accepted_rows=int(accepted.sum()), abstained_rows=int((~accepted).sum()),
                                      abstention_ids=[np.flatnonzero(~accepted[phase]).tolist() for phase in [0, 1]],
                                      jointly_accepted_action_disagreements=int(contradiction.sum()),
                                      additional_accepted_rows=int((accepted & ~old_accepted).sum()),
                                      lost_accepted_rows=int((~accepted & old_accepted).sum()),
                                      changed_proposals=int((proposals != frozen[width]["proposals"]).sum()),
                                      changed_statuses=int((statuses != frozen[width]["statuses"]).sum()),
                                      certified_vs_float_diagnostic=int((accepted & (prediction != frozen[width]["float_resolve"])).sum()))
                    if arm == "RLS_A":
                        diagnostic["control_array_differences"] = {key: int((value != frozen[width][key]).sum()) for key, value in arrays.items()}
                report.update(identity=identity, width=width, repeat=repeat, arm=arm,
                              diagnostic=diagnostic, branch_counts=dict(fast.COUNTERS))
                path = args.output / (identity + ".npz")
                np.savez_compressed(path, **arrays)
                report["archive_sha256"] = sha(path)
                result["runs"].append(report)
                dump(args.output / "results.json", result)
                print(json.dumps(dict(done=identity, cpu_seconds=report["cpu_ns"] / 1e9, diagnostic=diagnostic)), flush=True)
                if diagnostic.get("jointly_accepted_action_disagreements", 0):
                    raise AssertionError("two exact certificates disagreed")
                if any(diagnostic.get("control_array_differences", {}).values()):
                    raise AssertionError("RLS_A control changed")
    for width in [8, 256]:
        selected = [row for row in result["runs"] if row["width"] == width]
        medians = {arm: statistics.median(row["cpu_ns"] for row in selected if row["arm"] == arm)
                   for arm in ["RLS_A", "DIRECT_A", "FLOAT_RESOLVE"]}
        pairs = []
        for repeat in range(3):
            values = {row["arm"]: row["cpu_ns"] for row in selected if row["repeat"] == repeat}
            pairs.append(dict(repeat=repeat, cpu_ns=values, rls_over_direct=values["RLS_A"] / values["DIRECT_A"],
                              direct_over_float=values["DIRECT_A"] / values["FLOAT_RESOLVE"]))
        result["summary"][str(width)] = dict(cpu_median_ns=medians, rls_over_direct=medians["RLS_A"] / medians["DIRECT_A"],
                                             direct_over_float=medians["DIRECT_A"] / medians["FLOAT_RESOLVE"], paired_repeats=pairs)
    result["completed_mode"] = "full"
    result["entrypoint_cpu_ns"] = time.process_time_ns() - entry_cpu
    result["entrypoint_wall_ns"] = time.perf_counter_ns() - entry_wall
    dump(args.output / "results.json", result)
    print(json.dumps(dict(complete=True, summary=result["summary"]), sort_keys=True), flush=True)


if __name__ == "__main__":
    parsed = arguments()
    try:
        main(parsed)
    except BaseException:
        parsed.output.mkdir(parents=True, exist_ok=True)
        (parsed.output / "failure.txt").write_text(traceback.format_exc())
        raise
