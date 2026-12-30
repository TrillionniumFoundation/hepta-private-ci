"""Controlled observability and quantization test on a handwritten temporal law.

All trajectories are synthetic. The stress set intentionally probes the teacher
boundary. No device is controlled and no evidence of natural-task transfer is
implied. Run with the repository root and pinned Hepta on PYTHONPATH.
"""
from fractions import Fraction
from functools import lru_cache
import json

import numpy as np

from hia_action import choose, _typed, _function
from hepta.hia_program import SCHEMA_V9, execute_program, verify_program
from tools.hcsn.theta_memory_20261229.memory import from_tolerance
from tools.parameter_field.observable_readout import solve_observable_readout


# A specified binary law, not hidden parameters of any pretrained model.
TARGET = (-0.3333, 0.87, -0.11)


def features(memory, events):
    """Return present drive, unit-DC theta memory and a bias feature."""
    state = memory.initial()
    for value, duration in events:
        state = memory.lowpass_step(state, duration, value=value)
    return (float(events[-1][0]), float(memory.output(state)), 1.0)


def solve(rows):
    h = np.asarray(rows, dtype=np.float64)
    gap = h @ TARGET
    logits = np.column_stack((gap, np.zeros(len(rows))))
    log_p = logits - np.logaddexp.reduce(logits, axis=1, keepdims=True)
    result = solve_observable_readout(h, log_p)
    # Common-row offsets cancel from the binary decision.
    w = (result.field[0] - result.field[1]).tolist()
    if max(map(abs, w)) > 1:
        raise ArithmeticError("Quantization proof assumes normalized coefficients")
    return w, {
        "rows": len(rows), "rank": result.diagnostics["numerical_rank"],
        "unidentified_dimensions": result.diagnostics["remaining_parameter_dimensions"],
        "fit_max_abs": float(np.abs(h @ w - gap).max()),
        "coefficient_max_abs_error": float(np.abs(np.subtract(w, TARGET)).max()),
        "binary_readout": w,
    }


def exact_gap(x, w):
    return sum(Fraction(a)*Fraction(b) for a, b in zip(x, w, strict=True))


def label(gap):
    return 0 if gap > 0 else 1 if gap < 0 else -1


@lru_cache(maxsize=1)
def refinement_core():
    """Specialized HIA fallback for one binary gap with three Q28 inputs."""
    ops = []

    def emit(op, *args, **attrs):
        name = f"v{len(ops)}"
        typ = "bool" if op.startswith("compare.") else "i64"
        ops.append({"op": op, "args": list(args), "attrs": attrs,
                    "out": [_typed(name, typ)]})
        return name

    zero = emit("const", value=0)
    one = emit("const", value=1)
    reject = emit("const", value=-1)
    margin = 3*(1 << 28) + 1
    pos = emit("const", value=margin)
    neg = emit("const", value=-margin)
    score = zero
    for i in range(3):
        product = emit("int.mul.checked", f"x{i}", f"w{i}")
        score = emit("int.add.checked", score, product)
    upper = emit("compare.ge", score, pos)
    lower = emit("compare.le", score, neg)
    take = emit("select", upper, zero, emit("select", lower, one, reject))
    params = ["x0", "x1", "x2", "w0", "w1", "w2"]
    fn = _function("refine", params, ops, [take, score])
    return verify_program({"schema": SCHEMA_V9, "module": "binary_refine",
                           "exports": ["refine"], "functions": [fn]})


def refine(x, w):
    scale = 1 << 28
    data = [round(v*scale) for v in (*x, *w)]
    if len(data) != 6 or max(map(abs, data)) > scale:
        raise ValueError("Refinement profile violated")
    receipt = execute_program(refinement_core(), "refine", data)
    choice, score = receipt["values"]
    if abs(score - exact_gap(x, w)*scale**2) > 3*(scale+Fraction(1, 4)):
        raise AssertionError("Refinement bound violated")
    return choice


def assess(rows, w, bits, guard, *, slow=False):
    scale = 1 << bits
    # For |x|, |w| <= 1 each integer product has error <= scale + 1/4.
    # The entire second candidate is zero and incurs no rounding error.
    bound = len(w)*(scale + Fraction(1, 4))
    margin = int(bound) + 1 if guard else 0
    wi = [round(a*scale) for a in w]
    out = {"rows": len(rows), "guard_margin": margin, "abstained": 0,
           "selected_correct": 0, "selected_wrong": 0, "float_wrong": 0,
           "selected_disagrees_with_float": 0}
    if slow:
        out["slow_vm_calls"] = 0
    for x in rows:
        if max(map(abs, x)) > 1:
            raise ArithmeticError("Features outside the quantization profile")
        xi = [round(a*scale) for a in x]
        gold = label(exact_gap(x, TARGET))
        learned = exact_gap(x, w)
        index, scores = choose([xi, [0]*len(xi)], wi, 0, margin)
        if scores[1] != 0 or abs(scores[0] - learned*scale**2) > bound:
            raise AssertionError("Integer gap exceeded the derived bound")
        if slow and index == -1:
            index = refine(x, w)
            out["slow_vm_calls"] += 1
        out["float_wrong"] += int(label(learned) != gold)
        if index < 0:
            out["abstained"] += 1
        else:
            out["selected_correct" if index == gold else "selected_wrong"] += 1
            out["selected_disagrees_with_float"] += int(index != label(learned))
    if guard and out["selected_disagrees_with_float"]:
        raise AssertionError("Guard failed to preserve the fitted decision")
    return out


def run():
    memory = from_tolerance(0.01)
    single = [features(memory, [(k/5, 1)]) for k in range(-5, 6)]
    extra = [features(memory, [(k, 2), (0, 0.5)]) for k in (-1, 1)]
    grid = [features(memory, [(a/4, 4), (b/4, 0.125)])
            for a in range(-4, 5) for b in range(-4, 5)]
    # The two-step memory is affine in the first drive when the last is fixed.
    # Place examples symmetrically around the continuous teacher boundary.
    def probe(first):
        return features(memory, [(first, 4), (0.25, 0.125)])
    offset = probe(0)[1]
    gain = probe(1)[1] - offset
    stress = []
    for sign in (-1, 1):
        for power in range(4, 26):
            gap = sign*2.0**(-power)
            m = (gap - 0.25*TARGET[0] - TARGET[2])/TARGET[1]
            initial = (m - offset)/gain
            if abs(initial) > 1:
                raise ArithmeticError("Stress input outside [-1,1]")
            stress.append(probe(initial))
    out = {"source": "hand-authored binary trajectory task", "modes": int(memory.size),
           "target": TARGET, "vm_calls": 0, "device_actions": 0, "arms": {}}
    for name, train in (("single", single), ("two_extra", single+extra)):
        w, fit = solve(train)
        arm = out["arms"][name] = {"fit": fit}
        for panel, rows in (("grid", grid), ("boundary", stress)):
            panel_results = arm[panel] = {}
            for bits, guard in ((8, False), (8, True), (16, False), (16, True)):
                key = f"q{bits}_" + ("guard" if guard else "raw")
                panel_results[key] = assess(rows, w, bits, guard)
                out["vm_calls"] += len(rows)
            hybrid = assess(rows, w, 16, True, slow=True)
            panel_results["q16_guard_then_q28"] = hybrid
            out["vm_calls"] += len(rows) + hybrid["slow_vm_calls"]
    if (out["arms"]["single"]["fit"]["rank"] != 2
            or out["arms"]["two_extra"]["fit"]["rank"] != 3):
        raise AssertionError("Unexpected observable ranks")
    fixture = out["arms"]["two_extra"]["boundary"]
    if not (fixture["q16_raw"]["selected_wrong"] > 0
            and fixture["q16_guard"]["abstained"] > 0
            and fixture["q16_guard_then_q28"]["selected_correct"] == len(stress)):
        raise AssertionError("Boundary fixture changed")
    # Directly probe the slow path at cancellation and at both extremes.
    for x, expected in [([1, 1, 1], 0), ([-1, -1, -1], 1), ([-1, 0, 1], -1)]:
        if refine(x, [1, 1, 1]) != expected:
            raise AssertionError("Q28 edge control failed")
        out["vm_calls"] += 1
    import hashlib
    out["q28_core_sha256"] = hashlib.sha256(refinement_core().canonical_bytes).hexdigest()
    return out


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True, allow_nan=False))
