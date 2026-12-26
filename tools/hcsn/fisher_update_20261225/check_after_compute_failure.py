"""A separate after-compute failure check; never rewrites the frozen panel."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "coupled_force_20261225"))
from fit import P, generate, model
from natural import fit_fisher


def run():
    current = model(generate(16701, 16))

    class AfterComputeFailure:
        """Run two actual sensitivity filters, then reject the second result."""
        def __init__(self, original):
            self.original = original
            self.completed_actual_filters = 0
            self.actual_filter_seconds = []

        def __getattr__(self, name):
            return getattr(self.original, name)

        def state(self, weights, *, gradient=False):
            started = time.perf_counter()
            result = self.original.state(weights, gradient=gradient)
            self.actual_filter_seconds.append(time.perf_counter() - started)
            self.completed_actual_filters += 1
            if self.completed_actual_filters == 2:
                raise ArithmeticError("declared failure after second actual sensitivity computation")
            return result

    wrapped = AfterComputeFailure(current)
    outcome = fit_fisher(wrapped, P["initializations"][0]["parameters"], P["lower"], P["upper"])
    assert wrapped.completed_actual_filters == 2
    assert outcome["status"] == "execution_failure"
    assert outcome["full_filter_attempts"] == outcome["full_filter_completed"] + 1
    assert len(outcome["history"]) == outcome["full_filter_attempts"]
    assert outcome["history"][-1]["status"] == "failed"
    assert outcome["history"][-1]["call_seconds"] >= wrapped.actual_filter_seconds[-1] > 0
    assert outcome["training_seconds"] >= sum(wrapped.actual_filter_seconds)
    completed = [r for r in outcome["history"] if r["status"] == "completed"]
    assert outcome["objective"] == min(r["objective"] for r in completed)
    weights = np.array(outcome["parameters"])
    assert abs(current.objective(weights) - outcome["objective"]) < 1e-12
    assert np.all(weights >= P["lower"]) and np.all(weights <= P["upper"])
    report = {
        "schema": "hcsn.explicit_fisher.after_compute_failure.v1",
        "status": "passed", "declared_fault_injection": True,
        "completed_actual_sensitivity_filters": wrapped.completed_actual_filters,
        "actual_filter_seconds": wrapped.actual_filter_seconds, "outcome": outcome,
        "historical_check_scope": "check.py rejects before the second sensitivity filter; this separate check rejects after it. Both retain prior real work. Neither is a fitted benchmark outcome.",
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (HERE / "natural.py", Path(__file__).resolve())},
    }
    (HERE / "AFTER_COMPUTE_FAILURE.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": report["status"], "actual_filters": 2,
                      "attempts": outcome["full_filter_attempts"],
                      "completed": outcome["full_filter_completed"]}))


if __name__ == "__main__":
    run()
