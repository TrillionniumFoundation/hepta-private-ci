"""Full-flow HIA adapter; never used by the Python-control runner.

Call after both source trees and HIA admission/build/run artifacts freeze.
The caller supplies a fresh output directory and an external provider receipt.
"""

from pathlib import Path
import hashlib
import json
import resource
import time
import traceback

from .qualify import packed, preflight


def run(output_directory, hia_run_freeze_sha256, execution_context):
    if execution_context not in ("heptaruntime-colab", "heptaruntime-kaggle", "github-actions-fallback"):
        raise ValueError("predeclared provider execution context required")
    binding = preflight()
    from tools.hcsn.hia_joint_numeric_20261230.native import NativeJoint
    from tools.hcsn.hia_joint_numeric_20261230.journal import DurableJournal
    from .cases import specifications, payoffs
    from .model import build
    from .solver import propagate, moments
    from .fixed_point import flow, bounded_moments

    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[3]
    counters, gates = {}, []
    started_wall, started_cpu = time.monotonic(), time.process_time()
    journal = DurableJournal(directory/"native_calls.jsonl", {
        "joint_flow_source": binding, "hia_run_freeze_sha256": hia_run_freeze_sha256,
        "declared_execution_context": execution_context}, max_calls=4052, max_bytes=16*1024*1024)
    native = None
    report = {"status": "running", "source_binding": binding, "counters": counters,
              "gates": gates, "declared_execution_context": execution_context,
              "scope": "full HIA Q31 joint-law values; host interval derivatives are separate"}
    try:
        report["native_load_attempts"] = 1
        native = NativeJoint(root, journal, hia_run_freeze_sha256)
        report["native_load_completed"] = 1
        report["native_identity"] = native.identity
        case = next(row for row in specifications() if row["name"] == "inherited_instantaneous_coupling")
        values = payoffs()
        generator = build(case["weights"], counters=counters)
        strict_law = propagate(generator, case["initial"], case["time"], counters=counters)
        strict = {name: moments(strict_law, y, counters=counters) for name, y in values.items()}
        def step(probability, matrix):
            return native.step(probability, matrix, "joint_flow.step."+str(counters["fixed_point_step_attempts"]))
        result = flow(generator, case["initial"], case["time"], step, counters=counters)
        measured = {}
        for name, y in values.items():
            def dot(probability, coefficients):
                return native.dot(probability, coefficients,
                                  "joint_flow."+name+".dot."+str(counters["fixed_point_dot_attempts"]))
            measured[name] = bounded_moments(result, y, dot, counters=counters)
            for quantity in ("mean", "second", "variance", "F"):
                outer, inner = measured[name][quantity], strict[name][quantity]
                gates.append({"name": name+"."+quantity,
                              "passed": outer.lo <= inner.lo <= inner.hi <= outer.hi})
        gates.append({"name": "native_call_count", "passed": native.counts["call_completed"] == 4052})
        gates.append({"name": "probability_enclosures", "passed": all(
            a.lo <= b.lo <= b.hi <= a.hi for a, b in zip(result["distribution"].p, strict_law.p))})
        report.update({"strict_moments": strict, "native_flow_moments": measured,
                       "kernel": result["kernel"], "initial_l1_error": result["initial_l1_error"],
                       "finite_flow_l1_error": result["finite_flow_l1_error"], "tail": result["tail"],
                       "native_call_with_ctypes_ns": native.native_ns})
        report["status"] = "passed" if all(row["passed"] for row in gates) else "failed"
    except Exception as exception:
        report["status"] = "error"
        report["error"] = {"type": type(exception).__name__, "message": str(exception),
                           "traceback": traceback.format_exc()}
    finally:
        if native is not None:
            report["native_counts"] = native.counts
            report["native_call_with_ctypes_ns"] = native.native_ns
            native.close()
        if journal.pending is None and not journal.poisoned:
            report["journal"] = journal.seal("complete" if report["status"] == "passed" else "failed",
                                              {"status": report["status"], "gates": gates})
        else:
            journal.close_incomplete()
            raw = journal.path.read_bytes()
            report["journal"] = {"status": "incomplete_no_retry", "bytes": len(raw),
                                  "sha256": hashlib.sha256(raw).hexdigest()}
        report["wall_seconds"] = time.monotonic()-started_wall
        report["cpu_seconds"] = time.process_time()-started_cpu
        report["peak_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        raw = json.dumps(packed(report), indent=2, sort_keys=True, allow_nan=False).encode()
        if len(raw) > 8*1024*1024:
            raise RuntimeError("native-flow report exceeds 8 MiB; journal is separately bounded at 16 MiB")
        with (directory/"report.json").open("xb") as file:
            file.write(raw)
    return report
