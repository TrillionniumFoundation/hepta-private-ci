"""Full-policy feasibility and bounded recording; no native account claim."""
from fractions import Fraction
import math
import time


def feasibility(q):
    if len(q) != 5 or any(len(row) != 4 for row in q):
        raise ValueError("five rows of four coordinates required")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for row in q for v in row):
        raise ValueError("finite numeric policy required")
    early = math.fsum(q[0])
    slack = [math.fsum([1.0]+[-v for v in q[0]]+[-v for v in row]) for row in q[1:]]
    minimum = min(v for row in q for v in row)
    return {"early_sum": early, "carry": 1-early, "late_slacks": slack,
            "minimum_coordinate": minimum, "observed_feasible": minimum >= 0 and min(slack) >= 0}


def exact_feasibility(q):
    early = sum((Fraction(v) for v in q[0]), Fraction())
    slacks = [1-early-sum((Fraction(v) for v in row), Fraction()) for row in q[1:]]
    return {"dyadic_feasible": min(v for row in q for v in row) >= 0 and min(slacks) >= 0,
            "early_sum_exact": str(early), "carry_slacks_exact": list(map(str, slacks))}


def support_full(gradient):
    return max(max(gradient[0]), math.fsum(max(0.0, *row) for row in gradient[1:]))


class Work:
    def __init__(self, maximum, deadline=None):
        self.maximum, self.deadline = maximum, deadline
        self.state = {"evaluation_attempts": 0, "evaluation_completions": 0,
                      "implicit_root_calls": 0, "implicit_iterations": 0,
                      "maximum_observed_root_residual": 0.0, "current_query": None,
                      "water_row_attempts": 0, "water_row_completions": 0,
                      "water_demand_calls": 0, "threshold_calls": 0,
                      "water_bisections": 0, "current_water": None}

    def check_time(self):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise TimeoutError("original absolute scientific deadline")

    def begin(self, kind, point):
        self.check_time()
        if self.state["current_query"] is not None:
            raise RuntimeError("unfinished previous query cannot be silently replaced")
        if self.state["evaluation_attempts"] >= self.maximum:
            raise RuntimeError("EvaluationLimit")
        self.state["evaluation_attempts"] += 1
        self.state["current_query"] = {"kind": kind, "input": point}

    def water(self, row, x):
        self.check_time()
        if self.state["water_row_attempts"] >= 4*self.maximum:
            raise RuntimeError("WaterRowLimit")
        self.state["water_row_attempts"] += 1
        record = {"row": row, "early": list(x), "complete": False, "queries": []}
        self.state["current_water"] = record
        return record

    def demand(self):
        self.check_time()
        if self.state["water_demand_calls"] >= 4*50*self.maximum:
            raise RuntimeError("WaterDemandLimit")
        self.state["water_demand_calls"] += 1

    def threshold(self):
        self.check_time()
        if self.state["threshold_calls"] >= 4*4*50*self.maximum:
            raise RuntimeError("ThresholdLimit")
        self.state["threshold_calls"] += 1

    def complete(self):
        self.state["evaluation_completions"] += 1
        self.state["current_query"] = None
        self.state["current_water"] = None

    def attach(self, error):
        error.diagnostics = {"work": dict(self.state), "cause": getattr(error, "diagnostics", None)}
