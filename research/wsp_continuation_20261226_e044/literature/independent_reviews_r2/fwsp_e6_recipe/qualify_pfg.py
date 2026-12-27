"""Prepared only. Run once only after independent review/protocol publication."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact_solve(matrix, rhs):
    """Independent tiny rational Gauss-Jordan oracle; no NumPy solve."""
    n = len(rhs)
    rows = [[F(x) for x in row] + [F(b)] for row, b in zip(matrix, rhs)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        p = rows[col][col]
        rows[col] = [x / p for x in rows[col]]
        for i in range(n):
            if i != col:
                c = rows[i][col]
                rows[i] = [x - c * y for x, y in zip(rows[i], rows[col])]
    return [row[-1] for row in rows]


def exact_kkt(A, mu, Q):
    n, k = len(mu), len(Q[0]) if Q else 0
    system = [[F(x) for x in A[i]] + [F(x) for x in Q[i]] for i in range(n)]
    system.extend([[F(Q[i][j]) for i in range(n)] + [F(0)] * k for j in range(k)])
    return exact_solve(system, list(mu) + [0] * k)[:n]


def qualify():
    import numpy as np
    import pfg_kernel as kernel
    records = []
    cases = [
        ("unprotected_diagonal", [[2, 0], [0, 4]], [1, 2], [[], []]),
        ("noncommuting_metric", [[2, 1, 0], [1, 3, 0], [0, 0, 4]],
         [1, 2, 3], [[1], [0], [0]]),
        ("two_protected_axes", [[2, 1, 0, 0], [1, 3, 0, 0],
                                [0, 0, 4, 1], [0, 0, 1, 5]],
         [1, 2, 3, 4], [[1, 0], [0, 0], [0, 1], [0, 0]]),
    ]
    for name, A, mu, Q in cases:
        expected = exact_kkt(A, mu, Q)
        result = kernel.protected_fisher_direction(A, mu, Q)
        assert result["status"] == "proposal"
        error = max(abs(float(x) - y) for x, y in zip(expected, result["raw"]))
        assert error < 2.0 ** -36
        assert result["numerical_kkt_residual_inf"] < 2.0 ** -36
        assert result["numerical_protection_leak_inf"] < 2.0 ** -36
        records.append({"case": name, "exact_raw": list(map(str, expected)),
                        "maximum_absolute_error": error})
    A = [[2, 1, 0], [1, 3, 0], [0, 0, 4]]
    for name, mu, Q, status in [
        ("protected_signal", [1, 0, 0], [[1], [0], [0]],
         "abstain_numerically_zero_direction"),
        ("zero_signal", [0, 0, 0], [[], [], []],
         "abstain_numerically_zero_direction"),
        ("full_protected_span", [1, 2, 3], np.eye(3),
         "abstain_full_protected_span")]:
        result = kernel.protected_fisher_direction(A, mu, Q)
        assert result["status"] == status and result["unit"] is None
        records.append({"case": name, "status": status})
    invalid = [
        ("indefinite", [[1, 0], [0, -1]], [1, 1], [[], []]),
        ("nonsymmetric", [[1, 1], [0, 1]], [1, 1], [[], []]),
        ("nonorthonormal", [[1, 0], [0, 1]], [1, 1], [[2], [0]]),
        ("nonfinite", [[1, 0], [0, 1]], [float("nan"), 1], [[], []]),
        ("finite_raw_norm_overflow", [[1, 0], [0, 1]], [1e200, 1e200], [[], []]),
    ]
    for name, A, mu, Q in invalid:
        try:
            kernel.protected_fisher_direction(A, mu, Q)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            records.append({"case": name, "rejected": True})
        else:
            raise AssertionError(name)
    # A 49-dimensional head-shape fixture, unrelated to any checkpoint.
    direction = np.zeros(49); direction[-1] = 1
    radius = F(708199901541993, 1125899906842624)
    for denominator in (8, 4, 2):
        delta = kernel.common_continuation_delta(direction, radius / denominator)
        assert delta.shape == (3, 49)
        assert np.array_equal(delta[0], delta[1]) and np.array_equal(delta[1], delta[2])
        certificate = kernel.requested_radius_check(delta, radius)
        assert certificate["passed"] and not certificate["certifies_effective_saved_delta"]
        records.append({"case": "requested_radius_" + str(denominator),
                        **{k: str(v) if isinstance(v, F) else v
                           for k, v in certificate.items()}})
    return {"cases": records, "case_count": len(records), "numpy_version": np.__version__,
            "model_forward_calls": 0, "world_generations": 0, "training_fits": 0,
            "native_calls": 0, "valid_kernel_calls": 6, "invalid_kernel_calls": 5,
            "not_authors_benchmark_reproduction": True}


def interrupted(signum, frame):
    raise TimeoutError("fixed functional-qualification resource cap")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "QUALIFICATION_PROTOCOL.json").read_bytes()
    p = json.loads(protocol_raw)
    for name, expected in p["sources"].items():
        assert identity((root / name).read_bytes()) == expected
    args.output.mkdir(parents=True, exist_ok=False)
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = "1"
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 19:
        os.nice(19 - current_nice)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 ** 2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.setitimer(signal.ITIMER_REAL, 15)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    result = {"completed": False}
    try:
        result.update(qualify(), completed=True)
    except BaseException as exc:
        result.update(error=repr(exc), traceback=traceback.format_exc())
    result.update(cpu_seconds=time.process_time() - started_cpu,
                  wall_seconds=time.monotonic() - started_wall,
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  protocol=identity(protocol_raw))
    assert (root / "QUALIFICATION_PROTOCOL.json").read_bytes() == protocol_raw
    for name, expected in p["sources"].items():
        assert identity((root / name).read_bytes()) == expected
    with (args.output / "RESULT.json").open("x") as f:
        json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps({"completed": result["completed"], "case_count": result.get("case_count"),
                      "cpu_seconds": result["cpu_seconds"]}), flush=True)
    signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
