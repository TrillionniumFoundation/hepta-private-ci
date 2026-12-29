"""Pinned implicit_root control flow with actual HIA leaves.

Initial bracket divisions, subtraction/bisection and logcosh/tanh are host F64.
Each iteration orders residual -> convergence/limit -> slope -> division.
"""
import math
from frozen_reference import scalar_control as reference
from .identity import ROOT_TOLERANCE, word


def solve_root(owner, row, rhs, a, b, stats):
    stats["implicit_root_calls"] += 1
    lo, hi = (rhs/(a+b) if rhs >= 0 else rhs/(a-b)), rhs/a
    if not all(math.isfinite(v) for v in (lo, hi)) or lo > hi:
        raise ArithmeticError("nonfinite or reversed implicit bracket")
    x = hi
    row["root_iterations"] = []
    for it in range(65):
        owner.meter.checkpoint()
        stats["implicit_residual_evaluations"] = stats.get("implicit_residual_evaluations", 0)+1
        attempt = {"index": it, "x_hex": f"{word(x):016x}",
                   "bracket_hex": [f"{word(lo):016x}", f"{word(hi):016x}"],
                   "residual_returned": False, "accepted": False,
                   "slope_started": False, "division_started": False}
        row["root_iterations"].append(attempt)
        ell = reference.logcosh(x)
        expected_h = a*x+b*ell
        expected_r = expected_h-rhs
        h, r = owner._call(row, "residual", (a, b, x, ell, rhs),
                           (expected_h, expected_r), "root-residual:"+str(it))
        attempt.update(residual_returned=True, h_hex=f"{word(h):016x}",
                       residual_hex=f"{word(r):016x}", logcosh_hex=f"{word(ell):016x}")
        if not math.isfinite(x) or not math.isfinite(r):
            raise ArithmeticError("nonfinite implicit root")
        threshold = ROOT_TOLERANCE*(1+abs(x))
        attempt["threshold_hex"] = f"{word(threshold):016x}"
        if abs(r) <= threshold:
            attempt["accepted"] = True
            stats["implicit_root_completions"] = stats.get("implicit_root_completions", 0)+1
            stats["maximum_observed_root_residual"] = max(
                stats["maximum_observed_root_residual"], abs(r))
            return x, r, it, h, ell
        if it == 64:
            raise ArithmeticError("implicit root iteration limit")
        if r < 0:
            lo = x
        else:
            hi = x
        t = math.tanh(x)
        attempt["slope_started"] = True
        slope, = owner._call(row, "slope", (a, b, t), (a+b*t,), "newton-slope:"+str(it))
        attempt.update(tanh_hex=f"{word(t):016x}", slope_hex=f"{word(slope):016x}")
        if not math.isfinite(slope) or slope <= 0:
            raise ArithmeticError("nonpositive or nonfinite implicit slope")
        attempt["division_started"] = True
        quotient, = owner._call(row, "division", (r, slope), (r/slope,),
                                "newton-direct-division:"+str(it))
        proposal = x-quotient
        next_x = proposal if lo < proposal < hi else lo+(hi-lo)/2
        attempt.update(quotient_hex=f"{word(quotient):016x}",
                       proposal_hex=f"{word(proposal):016x}",
                       next_x_hex=f"{word(next_x):016x}",
                       used_newton=lo < proposal < hi)
        if not lo < next_x < hi or next_x == x:
            raise ArithmeticError("implicit bracket stagnation before residual acceptance")
        x = next_x
        stats["implicit_iterations"] += 1
    raise AssertionError("unreachable bounded root loop")
