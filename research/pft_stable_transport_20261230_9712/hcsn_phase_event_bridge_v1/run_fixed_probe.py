"""Prepared single-process Phase4 event probe. Root must review before execution."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

OUT_CAP = 1048576
MEMORY_CAP = 512 * 1024 * 1024


class BudgetStop(RuntimeError):
    pass


def stop(_signum, _frame):
    raise BudgetStop("fixed process deadline")


def limits():
    if sys.platform != "linux":
        raise RuntimeError("Linux resource accounting required")
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_CAP, MEMORY_CAP))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    signal.signal(signal.SIGXCPU, stop)
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(120)
    available = os.sched_getaffinity(0)
    if not available:
        raise RuntimeError("no available CPU")
    os.sched_setaffinity(0, {min(available)})
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = "1"


def no_process_or_network(event, args):
    if event in ("subprocess.Popen", "os.system", "os.fork", "os.forkpty",
                 "os.posix_spawn", "socket.connect", "socket.connect_ex"):
        raise RuntimeError("no child process or network is part of this protocol")


def scientific(root, result):
    from source_lock import load_modules
    feature, event, geometry = load_modules(root, result["io"])
    from phase_bridge import PhaseBridge, make_ledger
    import numpy as np
    ledger = make_ledger()
    result["ledger"] = ledger
    bridge = PhaseBridge(feature, event, geometry, ledger)
    physical = [.08, .02, .23, .6, .27, .01, 61.68]
    baseline_parameters = np.array(physical + physical + [1 / 8, -4.], dtype=np.float64)
    base = bridge.run(baseline_parameters, name="baseline", differentiate=True)
    forward = np.array(base["forward_gradient"])
    reverse = np.array(base["reverse_gradient"])
    diff = np.abs(forward - reverse)
    allowance = 5e-7 + 2e-6 * np.maximum(np.abs(forward), np.abs(reverse))
    checks = {
        "all_16_forward_reverse": bool(np.all(diff <= allowance)),
        "forward_reverse_max_absolute": float(np.max(diff)),
        "forward_reverse_allowances": allowance.tolist(),
        "clock_omission_detected": bool(base["omitted_clock_reset_only_difference"] > 1e-3),
        "finite_differences": [],
    }
    result["checks"] = checks
    physical_direction = [
        .006, -.004, .025, .04, -.04, .002, 2.,
        -.006, .004, -.025, -.04, .04, -.002, -2., 0., 0.]
    directions = [
        ("physical14", np.array(physical_direction)),
        ("threshold", np.array([0.] * 14 + [1., 0.])),
        ("reset", np.array([0.] * 15 + [1.])),
    ]
    step = 2. ** -14
    for name, direction in directions:
        minus = bridge.run(baseline_parameters - step * direction,
                           name=name + "_minus")
        plus = bridge.run(baseline_parameters + step * direction,
                          name=name + "_plus")
        observed = (plus["value"] - minus["value"]) / (2 * step)
        predicted = float(reverse @ direction)
        allowed = 5e-6 + 5e-5 * max(abs(observed), abs(predicted))
        checks["finite_differences"].append(
            dict(name=name, step=step, direction=direction.tolist(),
                 central_difference=observed, adjoint_direction=predicted,
                 absolute_error=abs(observed - predicted), allowance=allowed,
                 passed=bool(abs(observed - predicted) <= allowed)))
    checks["fixed_counts"] = (
        ledger.get("hybrid_attempted") == ledger.get("hybrid_returned") == 7
        and ledger.get("integrations_attempted") == 16
        and ledger.get("integrations_returned") == 16
        and ledger.get("integrations_validated") == 16
        and ledger.get("exact_api_attempted") == ledger.get("exact_api_returned") == 5)
    checks["all_passed"] = bool(
        checks["all_16_forward_reverse"] and checks["clock_omission_detected"]
        and checks["fixed_counts"]
        and all(row["passed"] for row in checks["finite_differences"]))
    if not checks["all_passed"]:
        raise ValueError("fixed numerical gates did not all pass")
    result["numerical_validation_scope"] = (
        "One fixed deterministic Phase4 instance and three predeclared directional "
        "central differences. Not a uniform error certificate, Brownian path, "
        "native first-passage gradient, task improvement, or speed benchmark.")


def main():
    result = dict(schema="hepta.hcsn.phase-event-bridge.result.v1",
                  status="started", scientific_acceptance=False, errors=[], io={},
                  whole_process_cost=None,
                  cost_scope="Internal clocks stop before output serialization; outer terminal/cost receipt required.")
    started_wall = started_cpu = None
    root = None
    frozen = None
    verifier = None
    emitted = False
    try:
        started_wall, started_cpu = time.perf_counter(), time.process_time()
        root = Path(__file__).resolve().parent
        if len(sys.argv) != 3 or sys.argv[1] != "--freeze-sha":
            raise ValueError("usage: run_fixed_probe.py --freeze-sha EXPECTED")
        limits()
        sys.addaudithook(no_process_or_network)
        sys.path.insert(0, str(root))
        from source_lock import check_freeze, verify_files
        verifier = verify_files
        frozen = check_freeze(root, sys.argv[2], result["io"])
        result["source_before"] = verify_files(root, frozen, result["io"])
        cache_parents = {root / Path(row["path"]).parent for row in frozen["files"]}
        if any((directory / "__pycache__").exists() for directory in cache_parents):
            raise ValueError("fresh source-only staging without bytecode caches required")
        result["runtime"] = dict(
            python=sys.version, executable=sys.executable, platform=sys.platform,
            uname=list(os.uname()), affinity=sorted(os.sched_getaffinity(0)))
        scientific(root, result)
        result["status"] = "numerically_passed"
    except BaseException as error:
        result["status"] = "failed"
        result["errors"].append(dict(type=type(error).__name__, message=str(error)[:1024]))
    finally:
        if frozen is not None and verifier is not None:
            try:
                result["source_after"] = verifier(root, frozen, result["io"])
                result["source_unchanged"] = result["source_before"] == result["source_after"]
                if not result["source_unchanged"]:
                    raise ValueError("source changed")
            except BaseException as error:
                result["status"] = "failed"
                result["errors"].append(dict(stage="post_source", type=type(error).__name__,
                                             message=str(error)[:1024]))
        result["scientific_acceptance"] = bool(
            result["status"] == "numerically_passed"
            and result.get("source_unchanged") is True and not result["errors"])
        try:
            use = resource.getrusage(resource.RUSAGE_SELF)
            result["internal_cost"] = dict(
                wall_seconds=None if started_wall is None else time.perf_counter() - started_wall,
                cpu_seconds=None if started_cpu is None else time.process_time() - started_cpu,
                observed_process_rss_peak_kib=use.ru_maxrss,
                complete_process_cost=False)
        except BaseException as error:
            result["internal_cost"] = None
            result["status"] = "failed"
            result["scientific_acceptance"] = False
            result["errors"].append(dict(stage="cost", type=type(error).__name__))
    try:
        encoded = (json.dumps(result, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":")) + "\n").encode("utf-8")
        if len(encoded) > OUT_CAP:
            result = dict(schema=result["schema"], status="failed",
                          scientific_acceptance=False, output_budget_exceeded=True,
                          complete_result_not_emitted=True, bytes=len(encoded),
                          ledger_counts={k: v for k, v in result.get("ledger", {}).items()
                                         if type(v) is int},
                          internal_cost=result.get("internal_cost"))
            encoded = (json.dumps(result, separators=(",", ":")) + "\n").encode()
        emitted = True
        sys.stdout.buffer.write(encoded)
        sys.stdout.buffer.flush()
    except BaseException as error:
        try:
            message = dict(status="receipt_write_failed", error=type(error).__name__,
                           stdout_attempted=emitted, scientific_acceptance=False)
            sys.stderr.write(json.dumps(message)[:4095] + "\n")
            sys.stderr.flush()
        except BaseException:
            pass
        return 1
    return 0 if result.get("scientific_acceptance") else 1


if __name__ == "__main__":
    raise SystemExit(main())
