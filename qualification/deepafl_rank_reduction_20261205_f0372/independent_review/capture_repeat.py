"""Re-execute retained exploratory source once to capture exact input matrices.

This is evidence capture and numerical reproducibility, not a timing benchmark.
The original stdout and initial execution record are never overwritten.
"""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import platform
import runpy
import sys
import time

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits


ROOT = Path(__file__).resolve().parent


def main():
    output = ROOT / "recorded_repeat"
    output.mkdir(exist_ok=False)
    source = ROOT / "exploratory_initial.py"
    report = {
        "schema": "hepta.deepafl-rank-independent-capture-v1",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "scope": "One exact source replay to capture the already observed eleven exploratory cases",
        "speed_benchmark": False,
        "held_out_data_accessed": False,
        "python": sys.version,
        "numpy": np.__version__,
        "platform": platform.platform(),
        "status": "RUNNING",
    }
    stdout, stderr = io.StringIO(), io.StringIO()
    started = time.monotonic_ns()
    try:
        with threadpool_limits(1), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            report["threadpools"] = threadpool_info()
            namespace = runpy.run_path(str(source))
            arrays = {}
            for name, f, w, residual, gamma in namespace["cases"]:
                arrays.update({name + "_F": f.copy(), name + "_W": w.copy(),
                               name + "_R": residual.copy(), name + "_gamma": np.array(gamma)})
            name, f, w, residual, gamma = next(
                case for case in namespace["cases"] if case[0] == "tiny_gamma_rank_deficient")
            arrays["negative_omega_full"] = namespace["full"](f, w, residual, gamma)
            arrays["negative_omega_reduced"] = namespace["reduced"](f, w, residual, gamma)
            a, c, d = f.T @ f, w @ w.T, f.T @ residual @ w.T
            normal = np.kron(c, a) + gamma * np.eye(a.shape[0] * c.shape[0])
            arrays["negative_omega_kronecker"] = np.linalg.solve(
                normal, d.ravel(order="F")).reshape(d.shape, order="F")
            np.savez_compressed(output / "exact_matrices.npz", **arrays)
            exact = {
                "case": name, "seed": 20261206, "gamma_hex": float(gamma).hex(),
                "format": "Python float.hex; exact binary64 input elements in C order",
                "arrays": {key: {"shape": list(value.shape), "values_hex": [float(v).hex() for v in value.ravel()]}
                           for key, value in {"F": f, "W": w, "R": residual}.items()},
            }
            (output / "negative_matrices.hex.json").write_text(json.dumps(exact, indent=2) + "\n")
        report["stdout_matches_initial_bytes"] = stdout.getvalue().encode() == (
            ROOT / "exploratory_initial.stdout.jsonl").read_bytes()
        report["case_count"] = len(namespace["cases"])
        report["status"] = "CAPTURED" if report["stdout_matches_initial_bytes"] else "CAPTURED_NUMERICAL_DIFFERENCE"
    except Exception as error:
        report.update(status="FAILED", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        report["wall_ns_including_capture_not_performance_measurement"] = time.monotonic_ns() - started
        (output / "stdout.jsonl").write_text(stdout.getvalue())
        (output / "stderr").write_text(stderr.getvalue())
        report["artifacts"] = {
            path.name: {"bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sorted(output.iterdir()) if path.is_file()
        }
        (output / "execution.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: report[key] for key in ("status", "case_count", "stdout_matches_initial_bytes")}))


if __name__ == "__main__":
    main()
