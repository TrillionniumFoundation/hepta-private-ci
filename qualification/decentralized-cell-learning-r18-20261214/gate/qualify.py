"""One correctness qualification; instrumented timings are not a performance comparison."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

HERE = Path(__file__).resolve().parent
FAST_MANIFEST = "aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"
DIRECT_MANIFEST = "ed73d142b31cbc882d639dbeabc4e4ebe7a0f18e3b6f054df92e777386298cd4"
PROTOCOL_SHA = "f78f29881f059df31ada3dd9295e7d0cb77e96f8b21b98c74d89b5ba0980ba9d"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    path = Path(path)
    pending = path.with_name(path.name+".pending")
    with pending.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(pending, path)


def sources(args):
    frozen = json.loads((HERE/"FROZEN_QUALIFICATION.json").read_text())
    if sha(HERE/"PROTOCOL.md") != PROTOCOL_SHA:
        raise ValueError("new protocol changed")
    for name, digest in frozen["files"].items():
        if sha(HERE/name) != digest:
            raise ValueError("new source changed: "+name)
    if sha(args.fast/"FROZEN_IMPLEMENTATION.json") != FAST_MANIFEST:
        raise ValueError("R17 fast manifest changed")
    fm = json.loads((args.fast/"FROZEN_IMPLEMENTATION.json").read_text())["files"]
    for name in ("PROTOCOL.md", "BACKEND_CLARIFICATION.md", "fast_guard.py", "fast_blas.py",
                 "test_fast.py", "references.py", "run.py"):
        if sha(args.fast/name) != fm[name]:
            raise ValueError("R17 source changed: "+name)
    if sha(args.direct/"FROZEN_DIRECT.json") != DIRECT_MANIFEST:
        raise ValueError("R17 Direct manifest changed")
    dm = json.loads((args.direct/"FROZEN_DIRECT.json").read_text())["files"]
    for name in ("PROTOCOL.md", "direct_guard.py", "run.py", "test_direct.py"):
        if sha(args.direct/name) != dm["direct/"+name]:
            raise ValueError("Direct source changed: "+name)
    sys.path.insert(0, str(args.fast))
    from references import import_checked, load_references
    old_runner = import_checked("r18_gate_frozen_fast_runner", args.fast/"run.py")
    data, inherited, canonical, expected = old_runner.defaults()
    _, replay, xi, labels, baseline, restoration = load_references(inherited, data, canonical)
    import fast_guard as fast
    direct = import_checked("direct_guard", args.direct/"direct_guard.py")
    fraction_test = import_checked("r18_gate_frozen_fraction_test", args.direct/"test_direct.py")
    return frozen, fm, inherited, expected, replay, xi, labels, baseline, restoration, fast, direct, fraction_test


def main(args):
    if not __debug__:
        raise RuntimeError("verification cannot run under Python -O")
    started, wall = time.process_time_ns(), time.perf_counter_ns()
    args.output.mkdir(parents=True, exist_ok=False)
    (manifest, fast_manifest, inherited, expected, replay, xi, labels, baseline,
     restoration, fast, direct, fraction_test) = sources(args)
    import numpy as np
    import scipy
    import norm_gate as gate
    from test_gate import validate
    details = io.StringIO()
    with contextlib.redirect_stdout(details):
        np.show_config()
        if hasattr(np, "show_runtime"):
            np.show_runtime()
    result = {
        "schema": "r18-cached-norm-qualification-v1",
        "metadata": {
            "source_manifest_sha256": sha(HERE/"FROZEN_QUALIFICATION.json"),
            "sources": manifest["files"], "fast_manifest_sha256": FAST_MANIFEST,
            "direct_manifest_sha256": DIRECT_MANIFEST,
            "dataset_sha256": fast_manifest["inputs/cases.npz"],
            "restoration": restoration, "python": platform.python_version(),
            "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform(),
            "numpy_runtime": details.getvalue(), "threads": {
                key: os.environ[key] for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
            "order": ["RLS8", "DIRECT8", "RLS256", "DIRECT256"],
            "performance_claim": False, "sparse_state_enabled": False,
            "scope": "Historical development stream; duplicate shadow work and correctness checks included, not a timing arm"},
        "runs": []
    }
    dump(args.output/"results.json", result)
    gate.reset_counters(); fast.COUNTERS.clear()
    result["synthetic"] = validate(args.output/"synthetic_results.json")
    dump(args.output/"results.json", result)
    gate.reset_counters(); fast.COUNTERS.clear()
    direct.IntegerRidgeState = gate.AuditedIntegerRidgeState
    result["fraction"] = fraction_test.validate(args.output/"fraction_results.json", inherited)
    result["fraction_gate_counts"] = dict(gate.COUNTERS)
    result["fraction_gate_detail_cpu_ns"] = dict(gate.DETAIL_CPU_NS)
    if gate.COUNTERS["shadow_mismatches"]:
        raise AssertionError("Fraction witness mismatch")
    dump(args.output/"results.json", result)
    old_arrays = {}
    for width in (8, 256):
        path = expected/("predictions-"+str(width)+"-q24_exact.npz")
        if sha(path) != fast_manifest["expected/"+path.name]:
            raise ValueError("original array archive changed")
        with np.load(path, allow_pickle=False) as archive:
            old_arrays[width] = {name: archive[name].copy() for name in ("predictions", "proposals", "statuses")}
    for arm, width in (("RLS", 8), ("DIRECT", 8), ("RLS", 256), ("DIRECT", 256)):
        identity = arm+str(width)
        print(json.dumps({"start": identity}), flush=True)
        gate.reset_counters(); fast.COUNTERS.clear()
        events = list(baseline["stream"](width))
        if arm == "RLS":
            replay.IntegerRidgeState = gate.AuditedIntegerRidgeState
            report, prediction, proposals, statuses = replay.guard_run(
                events, "q24_exact", xi, labels, baseline)
        else:
            direct.IntegerRidgeState = gate.AuditedIntegerRidgeState
            report, prediction, proposals, statuses = direct.direct_run(events, xi, labels, baseline)
        arrays = dict(predictions=prediction, proposals=proposals, statuses=statuses)
        diffs = {}
        for name, value in arrays.items():
            old = old_arrays[width][name]
            if value.shape != old.shape or value.dtype != old.dtype:
                raise AssertionError("array shape/dtype differs: "+name)
            diffs[name] = int((value != old).sum())
        accepted, old_accepted = prediction >= 0, old_arrays[width]["predictions"] >= 0
        archive_path = args.output/(identity+".npz")
        with archive_path.open("xb") as handle:
            np.savez_compressed(handle, **arrays)
        accounting = sum(report["cost_ns"].values()) + report["measured_other_cpu_ns"] == report["cpu_ns"]
        if not accounting or sum(report["phase_cpu_ns"]) != report["cpu_ns"]:
            raise AssertionError("inherited online cost accounting mismatch")
        report.update(
            identity=identity, arm=arm, width=width, differences_from_frozen=diffs,
            arrays={name: dict(shape=list(value.shape), dtype=str(value.dtype),
                               elements=value.size, sha256=hashlib.sha256(value.tobytes()).hexdigest())
                    for name, value in arrays.items()},
            archive_sha256=sha(archive_path),
            accepted_rows=int(accepted.sum()), refused_rows=int((~accepted).sum()),
            additional_accepted_rows=int((accepted & ~old_accepted).sum()),
            lost_accepted_rows=int((~accepted & old_accepted).sum()),
            abstention_ids=[np.flatnonzero(~accepted[phase]).tolist() for phase in (0, 1)],
            gate_counts=dict(gate.COUNTERS), gate_detail_cpu_ns=dict(gate.DETAIL_CPU_NS),
            frozen_branch_counts=dict(fast.COUNTERS), shadow_work_inside_online_clock=True,
            detail_cpu_is_nested_not_additive=True, performance_claim=False)
        result["runs"].append(report)
        dump(args.output/"results.json", result)
        print(json.dumps({"done": identity, "differences": diffs,
                          "refusals": report["refused_rows"],
                          "coarse_accepted": gate.COUNTERS["coarse_accepted_rows"],
                          "frozen_fallback_rows": gate.COUNTERS["frozen_fallback_rows"]}), flush=True)
        if any(diffs.values()) or gate.COUNTERS["shadow_mismatches"]:
            raise AssertionError("gate changed original frozen semantics")
    result["complete"] = True
    result["entry_cpu_ns_before_final_write"] = time.process_time_ns()-started
    result["entry_wall_ns_before_final_write"] = time.perf_counter_ns()-wall
    result["online_clock_cpu_ns_sum"] = sum(r["cpu_ns"] for r in result["runs"])
    result["entry_cpu_outside_online_clocks_ns"] = (
        result["entry_cpu_ns_before_final_write"]-result["online_clock_cpu_ns_sum"])
    result["qualification_note"] = "Whole child CPU/wall, including this final write, is recorded by run_qualification.py."
    dump(args.output/"results.json", result)
    print(json.dumps({"complete": True, "streams": len(result["runs"]),
                      "array_differences": sum(sum(r["differences_from_frozen"].values()) for r in result["runs"])}), flush=True)


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", type=Path, default=HERE.parent/"r17_fast")
    parser.add_argument("--direct", type=Path, default=HERE.parent/"r17_direct")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


if __name__ == "__main__":
    parsed = arguments()
    try:
        main(parsed)
    except BaseException:
        failure = traceback.format_exc()
        print(failure, file=sys.stderr, flush=True)
        try:
            with (parsed.output/"failure.txt").open("x") as handle:
                handle.write(failure)
        except OSError:
            pass
        raise
