"""Frozen qualification and same-process comparisons for a sparse state kernel."""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import statistics
import time
import traceback

for name in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

from sources import load, require, sha

CLOCK = time.process_time_ns
HERE = Path(__file__).resolve().parent


def dump(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def state_run(cls, events, xi, labels):
    import hashlib
    import numpy as np
    snapshots = []
    start, wall = CLOCK(), time.perf_counter_ns()
    state = cls(62, 27, 16)
    costs = dict(construction=CLOCK() - start, insertion=0, removal=0, snapshot_copy=0)
    for position, (sign, ids, boundary) in enumerate(events):
        begin = CLOCK()
        if sign > 0:
            state.add(ids, xi[ids], labels[ids])
        else:
            state.remove(ids)
        costs["insertion" if sign > 0 else "removal"] += CLOCK() - begin
        if boundary:
            before = CLOCK()
            snapshots.append((position, state.live_count, *state.moments()))
            costs["snapshot_copy"] += CLOCK() - before
    cpu, wall = CLOCK() - start, time.perf_counter_ns() - wall
    require(state.live_count == 0 and np.array_equal(state.moments()[0], 16 * np.eye(62, dtype=np.int64))
            and not state.moments()[1].any(), "state timing final state")
    digest = hashlib.sha256()
    for position, live, gram, rhs in snapshots:
        digest.update(f"{position}/{live}/".encode())
        digest.update(gram.astype("<i8", copy=False).tobytes())
        digest.update(rhs.astype("<i8", copy=False).tobytes())
    return dict(cpu_ns=cpu, wall_ns=wall, cost_ns=costs,
                measured_other_cpu_ns=cpu - sum(costs.values()), version=state.version,
                boundary_count=len(snapshots), boundary_digest=digest.hexdigest(),
                support_index_and_owned_storage_included_in_insertion=True,
                removal_index_and_member_maintenance_included=True)


def main(args):
    if not __debug__:
        raise RuntimeError("qualification must not run under Python -O")
    require(not args.output.exists(), "create-only output directory")
    args.output.mkdir(parents=True)
    result = dict(schema="hepta-r18-sparse-qualification-v1", mode=args.mode, complete=False,
                  scope="exposed historical numerical state; no model utility or production adoption", runs=[])
    entry_cpu, entry_wall = CLOCK(), time.perf_counter_ns()
    try:
        manifest = json.loads(args.freeze.read_text())
        names = {"PROTOCOL.md", "PROTOCOL_FREEZE.json", "sparse_state.py", "sources.py", "verify.py", "run.py"}
        require(set(manifest["files"]) == names, "implementation manifest files")
        for name, digest in manifest["files"].items():
            require(sha(HERE / name) == digest, "implementation identity: " + name)
        result["implementation_manifest_sha256"] = sha(args.freeze)
        start = CLOCK()
        loaded, direct = load(args.fast, args.direct)
        _, _, expected, _, _, xi, labels, baseline, restoration = loaded
        result["source_verification_and_load_cpu_ns"] = CLOCK() - start
        import numpy as np
        import scipy
        from fast_guard import IntegerRidgeState as DenseState
        from sparse_state import SparseIntegerRidgeState
        from verify import small_checks, rejection_checks, panel_checks
        classes = dict(DENSE=DenseState, SPARSE=SparseIntegerRidgeState)
        result["metadata"] = dict(python=platform.python_version(), platform=platform.platform(),
                                  numpy=np.__version__, scipy=scipy.__version__, restoration=restoration,
                                  dataset_sha256=sha(args.fast / "inputs/cases.npz"),
                                  dense_constructor="unchanged R17 Engine A", direct_source_sha256=sha(args.direct / "direct_guard.py"))
        if args.mode == "verify":
            result["small"] = small_checks()
            result["rejections"] = rejection_checks()
            dump(args.output / "results.json", result)
            print(json.dumps(dict(small_passed=True, small=result["small"])), flush=True)
            result["panel"] = panel_checks(xi, labels, baseline)
            print(json.dumps(dict(panel_passed=True, versions=[(r["width"], r["events"]) for r in result["panel"]])), flush=True)
        else:
            seed = 18023 if args.mode == "state" else 18022
            rng = random.Random(seed)
            result.update(order_seed=seed, repeats=3, event_preparation_cpu_ns={}, summary={})
            widths = (1, 8, 64, 256, 65_536) if args.mode == "state" else (8, 256)
            for width in widths:
                before = CLOCK()
                events = list(baseline["stream"](width))
                result["event_preparation_cpu_ns"][str(width)] = CLOCK() - before
                if args.mode == "direct":
                    with np.load(expected / f"predictions-{width}-q24_exact.npz", allow_pickle=False) as data:
                        frozen = {key: data[key].copy() for key in ("predictions", "proposals", "statuses")}
                for repeat in range(3):
                    arms = list(classes)
                    rng.shuffle(arms)
                    for arm in arms:
                        identity = f"w{width}-{arm}-r{repeat}"
                        before = CLOCK()
                        if args.mode == "state":
                            report = state_run(classes[arm], events, xi, labels)
                        else:
                            direct.IntegerRidgeState = classes[arm]
                            try:
                                report, prediction, proposal, status = direct.direct_run(events, xi, labels, baseline)
                            finally:
                                direct.IntegerRidgeState = DenseState
                            arrays = dict(predictions=prediction, proposals=proposal, statuses=status)
                            require(all(np.array_equal(value, frozen[key]) for key, value in arrays.items()), "Direct changed fixed decisions")
                            path = args.output / (identity + ".npz")
                            np.savez_compressed(path, **arrays)
                            report.update(archive_sha256=sha(path), frozen_arrays_equal=True,
                                          abstention_ids=[np.flatnonzero(prediction[p] < 0).tolist() for p in (0, 1)])
                        report.update(identity=identity, arm=arm, width=width, repeat=repeat,
                                      outer_run_and_diagnostic_cpu_ns=CLOCK() - before)
                        result["runs"].append(report)
                        dump(args.output / "results.json", result)
                        print(json.dumps(dict(done=identity, cpu_ns=report["cpu_ns"])), flush=True)
                    if args.mode == "state":
                        require(result["runs"][-1]["boundary_digest"] == result["runs"][-2]["boundary_digest"], "timed state boundary mismatch")
                chosen = [r for r in result["runs"] if r["width"] == width]
                medians = {arm: statistics.median(r["cpu_ns"] for r in chosen if r["arm"] == arm) for arm in classes}
                pairs = [{arm: next(r["cpu_ns"] for r in chosen if r["arm"] == arm and r["repeat"] == i)
                          for arm in classes} for i in range(3)]
                result["summary"][str(width)] = dict(cpu_median_ns=medians,
                    ratio_of_medians_dense_over_sparse=medians["DENSE"] / medians["SPARSE"],
                    paired_dense_over_sparse=[pair["DENSE"] / pair["SPARSE"] for pair in pairs])
        result["complete"] = True
    except BaseException:
        result["failure"] = traceback.format_exc()
        raise
    finally:
        result["entrypoint_cpu_ns"] = CLOCK() - entry_cpu
        result["entrypoint_wall_ns"] = time.perf_counter_ns() - entry_wall
        dump(args.output / "results.json", result)
        print(json.dumps(dict(complete=result["complete"], mode=args.mode, output=str(args.output))), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast", type=Path, required=True)
    parser.add_argument("--direct", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, default=HERE / "FROZEN_IMPLEMENTATION.json")
    parser.add_argument("--mode", choices=("verify", "state", "direct"), default="verify")
    main(parser.parse_args())
