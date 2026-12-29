"""Three fixed pure controller fixtures; no physical or original model calls."""
import numpy as np
from fg_engine import Value
from fg_parameters import SHAPES, identity, snapshot
from fg_scientific_stage import train_steps

class PrefixedStore:
    def __init__(self, store, prefix):
        self.base, self.prefix = store, prefix
    def capture(self, name, value):
        self.base.capture(self.prefix + "_" + name, value)
    def event(self, tag, value):
        self.base.event(self.prefix + "_" + tag, value)

class PureEngine:
    def __init__(self, case, store, parameters):
        self.case, self.store = case, store
        self.baseline_ce, self.baseline_id = 0.0, identity(parameters)
        self.sequence, self.calls = 0, []
    def check(self):
        return None
    def assess(self, parameters, *, gradient_kind=None):
        index = self.sequence
        self.sequence += 1
        p = snapshot(parameters)
        h, e = float(p["head_b"][0]), float(p["encoder_b"][0])
        if self.case == "all_rejected":
            ce, ndu = -1.0, -1.0
        elif self.case == "restoration_then_ndu":
            ce, ndu = h - .2, e
        else:
            ce, ndu = (1.0 if h == 0.0 else -1.0), h
        gradient = None
        if gradient_kind is not None:
            gradient = {key: np.zeros(shape, dtype=np.float64) for key, shape in SHAPES.items()}
            if self.case == "restoration_then_ndu":
                gradient["head_b" if gradient_kind == "external" else "encoder_b"][0] = -1.0
            elif self.case == "ndu_reject_broken_ce":
                gradient["head_b"][0] = -1.0
        self.calls.append({"kind": gradient_kind, "parameter_id": identity(p)})
        return Value(self, identity(p), p, ndu, ce, gradient, gradient_kind, (index,))

def run_controls(store):
    rows = []
    for case in ("all_rejected", "restoration_then_ndu", "ndu_reject_broken_ce"):
        p = {key: np.zeros(shape, dtype=np.float64) for key, shape in SHAPES.items()}
        engine = PureEngine(case, PrefixedStore(store, "CONTROL_" + case), p)
        initial, final, history = train_steps(engine, p)
        row = {"case": case, "iterations": len(history), "mock_assessments": len(engine.calls),
            "trial_count": sum(len(item["trials"]) for item in history),
            "accepted": sum(item["accepted"] for item in history),
            "restoration": sum(item["phase"] == "restoration" for item in history),
            "ndu": sum(item["phase"] == "ndu" for item in history),
            "gradient_requests": sum(call["kind"] is not None for call in engine.calls),
            "initial_id": initial.parameter_id, "final_id": final.parameter_id,
            "real_graphs": 0, "real_operator_calls": 0}
        store.capture("CONTROL_RESULT_" + case, row)
        expected = {"all_rejected": (0, 1, 0), "restoration_then_ndu": (16, 1, 15),
                    "ndu_reject_broken_ce": (0, 0, 1)}[case]
        expected_iterations = 16 if case == "restoration_then_ndu" else 1
        if ((row["accepted"], row["restoration"], row["ndu"]) != expected
                or row["iterations"] != expected_iterations or row["trial_count"] != 3 * expected_iterations
                or row["mock_assessments"] != 5 * expected_iterations
                or row["gradient_requests"] != expected_iterations):
            raise AssertionError("Fixed schedule, zero proposal, or phase/CE gate failed")
        rows.append(row)
    return rows
