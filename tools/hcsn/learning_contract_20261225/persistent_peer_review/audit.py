"""Attempt, completion and cost records that survive numerical failures."""
import math
import time
import numpy as np


class BudgetStop(RuntimeError):
    pass


class CallLedger:
    """Count real computations before invocation; retain records in every exit path."""
    FULL_KINDS = frozenset(("posterior", "observed", "sensitivity"))

    def __init__(self, max_full_passes, max_seconds, *, after_compute=None):
        if (isinstance(max_full_passes, bool) or not isinstance(max_full_passes, int)
                or max_full_passes < 1 or not math.isfinite(max_seconds) or max_seconds <= 0):
            raise ValueError("positive full-pass and finite wall budgets required")
        self.max_full_passes, self.max_seconds = max_full_passes, max_seconds
        self.after_compute = after_compute
        self.started, self.cpu_started = time.perf_counter(), time.process_time()
        self.records, self.budget_events = [], []
        self.best_weights, self.best_value = None, float("inf")

    def full_attempts(self):
        return sum(r["phase"] == "training" and r["kind"] in self.FULL_KINDS for r in self.records)

    def call(self, kind, function, weights=None, *, phase="training", role=""):
        if phase not in ("training", "validation"):
            raise ValueError("training or validation phase required")
        reason = None
        if phase == "training":
            if kind in self.FULL_KINDS and self.full_attempts() >= self.max_full_passes:
                reason = "full_pass_budget"
            elif time.perf_counter()-self.started >= self.max_seconds:
                reason = "wall_budget"
        if reason:
            self.budget_events.append({"reason": reason, "kind": kind, "role": role,
                                       "elapsed_seconds": time.perf_counter()-self.started})
            raise BudgetStop(reason)
        record = {"attempt": len(self.records)+1, "phase": phase, "kind": kind, "role": role,
                  "status": "attempted", "computation_returned": False}
        if weights is not None:
            record["weights"] = np.asarray(weights).tolist()
        self.records.append(record)
        start, cpu_start = time.perf_counter(), time.process_time()
        try:
            result = function()
            record["computation_returned"] = True
            if self.after_compute is not None:
                self.after_compute(record, result)
            if kind in ("observed", "sensitivity"):
                value = float(result[0] if kind == "sensitivity" else result)
                if not math.isfinite(value):
                    raise ArithmeticError("non-finite observed objective")
                record["objective"] = value
                if phase == "training" and value < self.best_value:
                    self.best_value, self.best_weights = value, np.array(weights, copy=True)
            record["status"] = "completed"
            return result
        except Exception as exc:
            record.update({"status": "failed", "error_type": type(exc).__name__, "error": str(exc)})
            raise
        finally:
            record.update({"wall_seconds": time.perf_counter()-start,
                           "cpu_seconds": time.process_time()-cpu_start,
                           "elapsed_seconds": time.perf_counter()-self.started})

    def summary(self):
        counts = {}
        for row in self.records:
            key = row["phase"]+"/"+row["kind"]
            group = counts.setdefault(key, {"attempted": 0, "computed": 0, "completed": 0,
                                             "failed": 0, "wall_seconds": 0., "cpu_seconds": 0.})
            group["attempted"] += 1
            group["computed"] += int(row["computation_returned"])
            group["completed"] += int(row["status"] == "completed")
            group["failed"] += int(row["status"] == "failed")
            group["wall_seconds"] += row["wall_seconds"]
            group["cpu_seconds"] += row["cpu_seconds"]
        full = [r for r in self.records if r["phase"] == "training" and r["kind"] in self.FULL_KINDS]
        return {"counts": counts, "full_pass_attempts": len(full),
                "full_pass_completed": sum(r["status"] == "completed" for r in full),
                "elapsed_seconds": time.perf_counter()-self.started,
                "cpu_seconds": time.process_time()-self.cpu_started,
                "best_completed_weights": None if self.best_weights is None else self.best_weights.tolist(),
                "best_completed_objective": None if self.best_weights is None else self.best_value,
                "call_history": [dict(row) for row in self.records],
                "budget_events": [dict(row) for row in self.budget_events]}
