"""Predeclared cloud-sized interval jobs; no post-run selection of checks."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time
import uuid

import numpy as np


HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("phase_adjoint_interval_qualification", HERE / "qualify.py")
Q = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(Q)
MAX_CALLS, MAX_SECONDS = 70, 480.


class BoundedCalls(Q.Calls):
    def evaluate(self, case, method, **changes):
        if len(self.rows) >= MAX_CALLS or time.perf_counter() - self.started > MAX_SECONDS:
            raise RuntimeError("Predeclared interval budget exhausted before model call")
        return super().evaluate(case, method, **changes)


def run(interval):
    started_at = datetime.now(timezone.utc).isoformat()
    name = {"one-period": "original_period", "three-period": "three_reference_periods"}[interval]
    paths = Q.source_paths() + [Path(__file__).resolve()]
    fingerprint = lambda: {str(p.relative_to(Q.ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    before = fingerprint()
    calls, row, failure = BoundedCalls(), None, None
    try:
        frozen = {"model.py": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711",
                  "feature_chart.py": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e"}
        for source, expected in frozen.items():
            if before[str((Q.M.FC.HERE / source).relative_to(Q.ROOT))] != expected:
                raise ValueError("Frozen source identity changed")
        row, actual = Q.qualify_case(Q.cases.build_case(name), calls)
        if interval == "three-period":
            refined = calls.evaluate(Q.cases.build_case(name, tolerance_factor=.1), "adjoint")
            row["tenfold_tolerance_refinement"] = Q.compare_gradients(refined, actual)
            row["checks"]["long_horizon_tolerance_refinement"] = max(
                x["relative_l2"] for x in row["tenfold_tolerance_refinement"].values()) < 3e-6
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    expected_calls = 66 if interval == "one-period" else 67
    checks = {"complete_declared_interval": failure is None and len(calls.rows) == expected_calls,
              "all_interval_checks": row is not None and all(row["checks"].values()),
              "source_bytes_unchanged": before == fingerprint()}
    return {"schema": "hepta.hcsn.phase-adjoint-interval.v1",
            "execution_id": str(uuid.uuid4()), "started_at_utc": started_at,
            "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local audit CPU"),
            "interval": interval, "case": row, "failure": failure,
            "source_sha256": before, "model_calls": calls.rows,
            "runtime_seconds": time.perf_counter() - calls.started,
            "budget": {"expected_model_calls": expected_calls, "maximum_model_calls": MAX_CALLS,
                       "maximum_seconds_checked_before_call": MAX_SECONDS,
                       "scope": "Pre-call budget, not an interrupt of an in-flight ODE solve. External runtime deadline is separate."},
            "scope": "Full predeclared interval checks. Nondefault-chart, isolated-observation and decoupling controls are in the separate short qualification.",
            "performance_scope": "Single sequential samples; no statistical speed or constant-memory claim.",
            "environment": {"python": Q.platform.python_version(), "numpy": np.__version__,
                            "scipy": Q.scipy.__version__,
                            "openblas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                            "omp_threads": os.environ.get("OMP_NUM_THREADS")},
            "checks": checks, "acceptance": all(checks.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", choices=("one-period", "three-period"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = run(args.interval)
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False,
                                      default=lambda value: value.tolist() if isinstance(value, np.ndarray) else value.item()) + "\n")
    print(json.dumps({key: output[key] for key in ("execution_id", "interval", "acceptance", "failure", "checks", "runtime_seconds")}))
    raise SystemExit(0 if output["acceptance"] else 1)
