"""Single offline entry point for R17 correctness and prespecified timings."""
import argparse
import contextlib
import hashlib
import io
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

from references import DATA_SHA, PINNED, digest, load_references

HERE = Path(__file__).resolve().parent
EXPECTED = {
    1: "fcd901f0c6e5cf4e3e60fae9c85b09166026c94a6c150273c2b2733197d205ee",
    8: "856a9e5c6f91a1ec0c89952e2c625797d7ee9e07100339953adfb2c294ea665b",
    64: "dbd76c4d19d23466cd76276760fb48b97ff036c1f0606ee571faa322c4026bb8",
    256: "abac97444a1205ddb60cf832e3af9fa720c06c1ad323e5eb4b5f30f200d99958",
}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def defaults():
    if (HERE / "inputs/cases.npz").exists():
        return HERE / "inputs/cases.npz", HERE / "inherited", HERE / "inherited/r15_replay.py", HERE / "expected"
    qualification = HERE.parent.parent
    r16 = qualification / "decentralized-cell-learning-r16-20261213/residual"
    return (qualification / "decentralized-cell-learning-r13-20261212/wsp/cases.npz", r16,
            qualification / "decentralized-cell-learning-r15-20261213/recursive/replay.py", r16 / "results")


def arguments():
    data, r16, r15, expected = defaults()
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=data)
    parser.add_argument("--r16", type=Path, default=r16)
    parser.add_argument("--r15", type=Path, default=r15)
    parser.add_argument("--expected", type=Path, default=expected)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    parser.add_argument("--mode", choices=["unit", "full"], default="full")
    return parser.parse_args()


def main(args):
    if not __debug__:
        raise RuntimeError("verification must not run under Python -O")
    args.output.mkdir(parents=True, exist_ok=True)
    guard, replay, xi, labels, baseline, restoration = load_references(args.r16, args.data, args.r15)
    import numpy as np
    import scipy
    import fast_guard as fast
    from test_fast import validate
    configuration = io.StringIO()
    with contextlib.redirect_stdout(configuration):
        np.show_config()
        if hasattr(np, "show_runtime"):
            np.show_runtime()
    cpu = Path("/proc/cpuinfo")
    cpu_description = next((line.split(":", 1)[1].strip() for line in cpu.read_text().splitlines()
                            if line.startswith("model name")), "unknown") if cpu.exists() else platform.processor()
    source_files = ["PROTOCOL.md", "BACKEND_CLARIFICATION.md", "fast_guard.py", "fast_blas.py",
                    "test_fast.py", "references.py", "run.py"]
    metadata = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                    platform=platform.platform(), machine=platform.machine(), cpu=cpu_description,
                    numpy_runtime=configuration.getvalue(), dataset_sha256=DATA_SHA,
                    source_sha256={name: digest(HERE / name) for name in source_files},
                    inherited_sha256=PINNED, restoration=restoration,
                    threads={key: os.environ[key] for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
                    primary_engine="q24_i64", conditional_engine="q24_exact_blas",
                    random_order_seed=17014, timing_widths=[8, 256], timing_repeats=3,
                    scope="exposed development replay; exact implementation comparison, no new generalization or BP advantage")
    result = dict(metadata=metadata, semantic_replays=[], timing_runs=[], summary={})
    dump(args.output / "results.json", result)
    result["unit"] = validate(args.output / "unit", args.r16)
    dump(args.output / "results.json", result)
    if args.mode == "unit":
        result["completed_mode"] = "unit"
        dump(args.output / "results.json", result)
        return
    frozen = {}
    for width, expected_sha in EXPECTED.items():
        path = args.expected / f"predictions-{width}-q24_exact.npz"
        if digest(path) != expected_sha:
            raise ValueError(f"frozen R16 Q24 archive mismatch at width {width}")
        with np.load(path, allow_pickle=False) as archive:
            frozen[width] = {key: archive[key].copy() for key in archive.files}
    old_meta = args.expected / "r16_results.json"
    if not old_meta.exists():
        old_meta = args.expected / "results.json"
    if digest(old_meta) != "aad1b56d52838ca22ac2e55b37f811516ca84936e60dec7a5956dde9d800484e":
        raise ValueError("old timing metadata mismatch")
    result["historical_r16_costs_all_profiles"] = json.loads(old_meta.read_text())
    classes = {"r16_q24": guard.IntegerRidgeState, "q24_i64": fast.IntegerRidgeState,
               "q24_exact_blas": fast.ExactBlasIntegerRidgeState}
    events = {width: list(baseline["stream"](width)) for width in EXPECTED}

    def execute(stage, width, arm, repeat):
        identity = f"{stage}-w{width}-{arm}-r{repeat}"
        print(json.dumps(dict(start=identity)), flush=True)
        fast.COUNTERS.clear()
        if arm == "float_resolve":
            wall = time.perf_counter_ns()
            prediction, phase_cpu = baseline["run"](events[width], "resolve")
            report = dict(cpu_ns=sum(phase_cpu), phase_cpu_ns=phase_cpu,
                          wall_ns=time.perf_counter_ns() - wall,
                          prediction_sha256=hashlib.sha256(prediction.tobytes()).hexdigest())
            arrays = dict(predictions=prediction)
            expected_arrays = dict(predictions=frozen[width]["float_resolve"])
        else:
            replay.IntegerRidgeState = classes[arm]
            report, prediction, proposals, statuses = replay.guard_run(
                events[width], "q24_exact", xi, labels, baseline, progress=True)
            arrays = dict(predictions=prediction, proposals=proposals, statuses=statuses)
            expected_arrays = {key: frozen[width][key] for key in arrays}
            report["accepted_rows"] = int((prediction >= 0).sum())
            report["abstained_rows"] = int((prediction < 0).sum())
            report["abstention_ids"] = [np.flatnonzero(prediction[phase] < 0).tolist() for phase in [0, 1]]
        differences = {key: int((value != expected_arrays[key]).sum()) for key, value in arrays.items()}
        report.update(identity=identity, stage=stage, width=width, arm=arm, repeat=repeat,
                      differences_from_frozen= differences, branch_counts=dict(fast.COUNTERS))
        np.savez_compressed(args.output / (identity + ".npz"), **arrays)
        report["archive_sha256"] = digest(args.output / (identity + ".npz"))
        key = "semantic_replays" if stage == "semantic" else "timing_runs"
        result[key].append(report)
        dump(args.output / "results.json", result)
        print(json.dumps(dict(done=identity, cpu_seconds=report["cpu_ns"] / 1e9,
                              differences=differences, abstained=report.get("abstained_rows"))), flush=True)
        if any(differences.values()):
            raise AssertionError(f"platform or implementation difference at {identity}: {differences}")

    for width in EXPECTED:
        for arm in ["q24_i64", "q24_exact_blas"]:
            execute("semantic", width, arm, 0)
    rng = random.Random(17014)
    for width in [8, 256]:
        for repeat in range(3):
            order = list(classes) + ["float_resolve"]
            rng.shuffle(order)
            for arm in order:
                execute("timing", width, arm, repeat)
    for width in [8, 256]:
        selected = [run for run in result["timing_runs"] if run["width"] == width]
        medians = {arm: statistics.median(run["cpu_ns"] for run in selected if run["arm"] == arm)
                   for arm in list(classes) + ["float_resolve"]}
        comparison = dict(cpu_median_ns=medians, cpu_ratio_to_float={arm: value / medians["float_resolve"]
                                                                  for arm, value in medians.items()},
                          r16_cpu_over_engine={arm: medians["r16_q24"] / medians[arm]
                                              for arm in ["q24_i64", "q24_exact_blas"]},
                          paired_repeats=[])
        for repeat in range(3):
            paired = {run["arm"]: run["cpu_ns"] for run in selected if run["repeat"] == repeat}
            comparison["paired_repeats"].append(dict(repeat=repeat, cpu_ns=paired,
                r16_cpu_over_engine={arm: paired["r16_q24"] / paired[arm] for arm in ["q24_i64", "q24_exact_blas"]},
                cpu_ratio_to_float={arm: value / paired["float_resolve"] for arm, value in paired.items()}))
        result["summary"][str(width)] = comparison
    result["completed_mode"] = "full"
    dump(args.output / "results.json", result)
    print(json.dumps(dict(complete=True, summary=result["summary"]), sort_keys=True), flush=True)


if __name__ == "__main__":
    arguments_value = arguments()
    try:
        main(arguments_value)
    except BaseException:
        arguments_value.output.mkdir(parents=True, exist_ok=True)
        (arguments_value.output / "failure.txt").write_text(traceback.format_exc())
        raise
