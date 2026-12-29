"""Run the seven-coordinate delay graph through the retained HIA scalar kernel.

Reference and native histories evolve separately under the same exogenous
schedule. Each entire trace is also checked against the existing exact-rational
asynchronous bound. This is numerical integration evidence on synthetic graphs,
not a task-quality experiment or a seven-role production learning system.
"""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import time

from gain_bounds import check_trace
from native_fixed_gain import NativeFixedGain
from qualify import encode, generate


def generate_native(seed, delay, schedule, kernel):
    if type(seed) is not int or not 0 <= seed <= 10000:
        raise ValueError("bounded nonnegative seed required")
    if type(delay) is not int or not 0 <= delay <= 256:
        raise ValueError("bounded nonnegative delay required")
    if schedule not in ("synchronous", "round_robin"):
        raise ValueError("unsupported graph schedule")
    n = 7
    initial = [[(i + 1) * (1 << 24) + past * 97 for i in range(n)]
               for past in range(delay + 1)]
    history = list(initial)
    rng = random.Random(20261229 + seed * 101 + delay * 1009
                        + (1 if schedule == "round_robin" else 0))
    events = []
    for tick in range(420):
        mode = rng.randrange(2)
        active = list(range(n)) if schedule == "synchronous" else [(tick + seed) % n]
        delays = [[rng.randrange(delay + 1) for _ in range(n)] for _ in range(n)]
        nxt = list(history[-1])
        for i in active:
            neighbor = (i + (1 if mode == 0 else -1)) % n
            x = history[-1 - delays[i][i]][i]
            y = history[-1 - delays[i][neighbor]][neighbor]
            nxt[i] = kernel.step(x, y, mode, rng.randrange(9))
        events.append([mode, active, delays, nxt])
        history.append(nxt)
        history = history[-delay - 1:]
    return initial, events


def qualify_native(output, *, evidence_dir=None):
    start = time.perf_counter_ns()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    sources = {}
    for name in ("native_fixed_gain.py", "qualify_native.py", "test_native_fixed_gain.py",
                 "gain_bounds.py", "qualify.py"):
        data = Path(__file__).with_name(name).read_bytes()
        sources[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(sources))
    costs = {name: 0 for name in ("identity_check_and_load_ns", "reference_generation_ns",
                                  "native_graph_ns", "trace_comparison_and_bound_ns",
                                  "trace_serialization_write_ns")}
    stage = time.perf_counter_ns()
    kernel = NativeFixedGain(evidence_dir)
    costs["identity_check_and_load_ns"] = time.perf_counter_ns() - stage
    rows = []
    try:
        for seed in (0, 1, 17, 97):
            for delay in (0, 1, 3, 9):
                for schedule in ("synchronous", "round_robin"):
                    stage = time.perf_counter_ns()
                    bound, reference_initial, reference_events = generate(seed, delay, schedule)
                    costs["reference_generation_ns"] += time.perf_counter_ns() - stage
                    stage, before = time.perf_counter_ns(), kernel.native_calls
                    initial, events = generate_native(seed, delay, schedule, kernel)
                    run_ns = time.perf_counter_ns() - stage
                    costs["native_graph_ns"] += run_ns
                    stage = time.perf_counter_ns()
                    if initial != reference_initial or len(events) != len(reference_events):
                        raise ArithmeticError("native/reference initial state or trace length differs")
                    for index, (native, reference) in enumerate(zip(events, reference_events, strict=True)):
                        if native != reference:
                            raise ArithmeticError(f"complete native/reference trace differs at event {index}")
                    result = check_trace(bound, initial, events)
                    calls = kernel.native_calls - before
                    if calls != result["coordinate_updates"]:
                        raise ArithmeticError("native call count differs from actual coordinate updates")
                    costs["trace_comparison_and_bound_ns"] += time.perf_counter_ns() - stage
                    stage = time.perf_counter_ns()
                    payload = encode({"initial_history": initial, "events": events})
                    packed = gzip.compress(payload, mtime=0)
                    name = f"native_trace_{seed}_{delay}_{schedule}.json.gz"
                    (output / name).write_bytes(packed)
                    costs["trace_serialization_write_ns"] += time.perf_counter_ns() - stage
                    rows.append({"seed": seed, "max_delay": delay, "schedule": schedule,
                                 "native_calls": calls, "native_graph_wall_ns": str(run_ns),
                                 "complete_trace_equals_reference": True,
                                 "trace": name, "trace_bytes": len(payload),
                                 "trace_sha256": hashlib.sha256(payload).hexdigest(),
                                 "packed_sha256": hashlib.sha256(packed).hexdigest(), "check": result})
        description = kernel.describe()
    finally:
        kernel.close()
    summary = {
        "schema": "hepta.cell.native-asynchronous-gain-qualification.v1",
        "runs": len(rows), "transitions": sum(r["check"]["transitions"] for r in rows),
        "coordinate_updates": sum(r["native_calls"] for r in rows),
        "native_calls": description["native_calls"],
        "all_complete_traces_equal_reference": True, "all_bounds_checked": True,
        "common_contraction": "3/4", "normalized_disturbance_bound": "9", "steady_radius": "36",
        "native_consumer": description, "results": rows,
        "environment": {"system": platform.system(), "machine": platform.machine(),
                        "python": platform.python_version(), "libc": list(platform.libc_ver())},
        "costs": {**{name: str(value) for name, value in costs.items()},
                  "wall_ns_through_traces_and_cleanup": str(time.perf_counter_ns() - start),
                  "external_model_and_discovery_cost": None,
                  "full_research_cost_complete": False,
                  "note": "Stage times are nested inside total wall; graph time includes Python scheduling/FFI. No speedup comparison."},
        "scope": "HIA numerical updates in a Python-scheduled synthetic seven-coordinate comparison graph",
        "native_execution": True, "whole_graph_scheduling_native": False,
        "production_seven_role_network": False, "rsi_improvement_established": False,
        "new_lowering_proof_run": False,
    }
    (output / "RESULT.json").write_bytes(encode(summary))
    return {key: value for key, value in summary.items() if key not in ("results", "native_consumer")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify_native(args.output, evidence_dir=args.evidence_dir), indent=2))
